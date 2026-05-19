---
name: E-commerce — Reglas de canales y marketplaces
description: Reglas de negocio para canales de venta: Amazon, VTEX, Buscalibre, Promolibro, SIMEH. Precios, stock, estados y flujos de órdenes externas
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# E-commerce — Reglas de Canales y Marketplaces

---

## Arquitectura de canales

SIIEL_4 alimenta múltiples canales desde una fuente de verdad central:

| Canal | Tipo | Connection | Estado |
|---|---|---|---|
| Amazon US | Marketplace | 31 | Activo (listings). Órdenes Fase 1 |
| VTEX | E-commerce propio | 1 | Activo |
| Promolibro (Magento) | E-commerce propio | 57 | Activo |
| Buscalibre | Distribuidor online | — | Activo (CSV → pedido) |
| SIMEH | Plataforma editorial | — | Activo (push → SIIEL) |

---

## Amazon US

### Reglas de listado
- Solo se pueden agregar ofertas a ASINs **existentes** — no crear ASINs nuevos de libros (requiere aprobación ABIS_BOOK)
- `putListingsItem` con `requirements: 'LISTING_OFFER_ONLY'`, `productType: 'PRODUCT'`
- Precio en USD: `pvp_cop / (trm * (1 - decrementUsd))` — `decrementUsd=0.4` por defecto

### Estados de listing
| Estado | Comprable | Precio visible |
|---|---|---|
| BUYABLE | Sí | Sí |
| DISCOVERABLE | No | No (en catálogo pero sin oferta activa) |
| null (404) | No | No |

**Activar DISCOVERABLE:** enviar precio + stock juntos con `--action=offer`.

### Reglas de precio Amazon
- Precio mínimo configurado en Seller Central → si enviamos menos → issue "below minimum price threshold"
- Fix: Seller Central → Pricing → bajar mínimo; o reducir `decrementUsd` a 0.15-0.25
- TRM: tabla `informacion_trm` — si no hay registro de hoy → fallback al último; si ninguno → error

### Reglas de stock Amazon
- Stock = `warehouse_products.cantidad` de bodega 1
- Se actualiza via `patchListingsItem /attributes/fulfillment_availability`
- Si listing es DISCOVERABLE, el stock se actualiza pero no se ve el precio en Amazon.com

### Órdenes Amazon
- `orders_status = 20` (Reserva) al importar
- `external_order_origin = 'AMAZON'`
- `orders_type = 1` (venta_externa)
- Idempotente por `external_order_id + origin`
- Stock descontado de bodega 1, kardex tipo=8
- SKU Amazon (`SellerSKU`) debe coincidir con `products.products_id` de SIIEL

---

## VTEX

### Reglas críticas de negocio
- **El LinkId (URL del producto) NUNCA se modifica en updates** — rompe URLs, SEO y campañas
- `createProduct` genera LinkId y reintenta con suffix `-N` si hay conflicto
- `updateProduct` solo envía el LinkId existente (para preservarlo)
- Al crear exitosamente → guardar `url_vtex` en `warehouse_products`

### Sincronización vtex:sps
Sincroniza: stock, precio, estado. No metadata/SEO.
```bash
php artisan vtex:sps --connection=1 --sku=PRODUCTS_ID
```

### Flujo de detección de producto
```
getProductVtex(id)
├── null/"not found" → createProduct()
├── Id existe → usar ese Id
└── "same RefId with Product Id X" → usar X del regex
```

---

## Magento / Promolibro

### Diferencia clave vs vtex:sps
- `vtex:sps` y `mg2:sps` → solo stock/precio/estado
- `mg2:promolibro` → ficha completa (metadata, SEO, atributos, imágenes)

### Reglas de precio Magento
Precio redondeado a la decena más cercana (`round($precio / 10) * 10`).

### Reglas de categoría
Categoría Magento fija = 3 (raíz "Libros"). Sin mapeo dinámico SIIEL → Magento todavía.

### Modelos excluidos de Promolibro
e-book, Audiolibro, Calendario, e-reader, e-learning, Lámina, Mapa, Pdf, Película, Publicación electrónica. Solo libros impresos.

---

## Buscalibre

### Proceso de orden
1. Buscalibre envía CSV por correo a coordlogistica.ucl@hipertexto.com.co
2. `buscalibre:fetch-emails` captura y sube a OneDrive
3. `buscalibre:process-orders` parsea CSV, crea pedido en SIIEL, notifica Teams
4. Gregory hace picking manual
5. Al facturar en SIIEL → correo de novedades a Carolina (Buscalibre)

### Reglas de descuento
Precedencia: descuento global (`manufacturer_id IS NULL`) > descuento por editorial > fallback config (25%)

### Reglas de stock
- Iterar TODOS los warehouse_products con el mismo ISBN ordenados DESC por cantidad
- Nunca guardar stock negativo: `min(quantity_requested, max(0, real_stock))`
- Si stock agotado entre snapshot y lock → omitir silenciosamente (no interrumpir la orden)

### Customer ID fijo
Buscalibre siempre usa `customers_id = 91013`, `orders_type = 24`, `orders_prefix = 'PCLIB'`

---

## SIMEH

### Dirección del flujo
SIMEH push → SIIEL recibe. NO hay sincronización inversa (SIIEL no envía a SIMEH).

### Reglas de aceptación de productos
- `format` = `"print"` obligatorio (SIMEH también maneja digital pero usa otro canal)
- ISBN13 con `type="15"` obligatorio
- Manufacturer debe tener `simeh_id` en SIIEL (lookup por simeh_id del publisher)
- `products_price` no puede quedar vacío

### Identificación de manufactura
```php
Manufacturer::where('simeh_id', $publisher->id_role_01)
    ->orWhere('simeh_id', $publisher->id_role_04)
    ->first();
```

### Status de productos ONIX
- `status == "04"` (Available) → `products_status = 1` (activo)
- Cualquier otro estado → `products_status = 0` (inactivo)

---

## Reglas transversales de e-commerce

### Precio
- SIIEL es siempre la fuente de verdad del precio
- `warehouse_products.pvp` es el precio que se envía a los canales
- Conversión a USD (Amazon): `pvp_cop / (trm * (1 - decrementUsd))`
- Redondeo Magento: a la decena

### Stock
- `warehouse_products.cantidad` (bodega 1) = stock disponible para canales
- Packs: el stock del pack se calcula como el mínimo entre los secundarios
- Stock negativo: nunca permitir en órdenes automáticas

### SKU
En todos los canales, el `SellerSKU` o identificador externo = `products.products_id` de SIIEL (entero). El ISBN es información catalográfica, no el identificador de canal.

### Idempotencia
Toda sincronización debe ser idempotente:
- Si el producto ya está en el marketplace → actualizar, no duplicar
- Si la orden ya fue importada → retornar el ID existente, no crear otra
- Si el archivo ya fue procesado → skip por ID de archivo

### Manejo de errores en sincronización
- Observer o Job de integración falla → loguear + continuar → NO interrumpir flujos críticos
- API de marketplace devuelve 503 → retry con sleep
- API de marketplace devuelve 429 → bajar frecuencia del scheduler
- Respuesta vacía o nula → verificar tipo antes de comparar
