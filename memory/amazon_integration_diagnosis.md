---
name: amazon_integration_diagnosis
description: Amazon SP-API SIIEL — arquitectura definitiva al 30-abr-2026, solo Listings API (sin feeds), connection 31, observers, pendientes
type: project
originSessionId: cbf61716-a062-4313-a98e-eea2323b74f7
---
## Estado al 2026-04-30

**Conexión activa única:** `connection_id = 31` ("AMAZON USA", marketplace `ATVPDKIKX0DER`)
**SDK:** jlevers/selling-partner-api v4.3.5 (PHP 7.4, Laravel 7.x)
**App Amazon:** "Hipertexto SIIEL" — `amzn1.sp.solution.28b035dd...` — Borrador (privado, permanente)
**Seller:** libreria de la U — `merchant_token = AHDP0F4CQMFFO`

---

## ⚠️ Decisión arquitectural 2026-04-30: SOLO Listings Items API (sin feeds)

Se descartó el flujo `JSON_LISTINGS_FEED` (batch). Toda la integración usa **únicamente Listings Items API v2021-08-01** (1 SKU a la vez, síncrono).

**Razones:**
- Volumen de SIIEL no requiere batch (5 req/seg = 300/min sobra)
- Respuesta inmediata ACCEPTED/INVALID — sin polling
- Menos tablas que mantener (no se usan `marketplace_amazon_feeds` ni `marketplace_amazon_document_feed`)
- Diagnóstico directo via `getListingsItem` post-patch

**Lo que queda obsoleto pero NO se elimina (histórico):**
- Tabla `marketplace_amazon_feeds` — quieta, no se nutre más
- Tabla `marketplace_amazon_document_feed` — quieta, no se nutre más
- Comando `amazon:process_tail` (CheckTail.php) — código intacto, sin uso programado
- Comando `amazon:manage_feeds` (ManageFeeds.php) — código intacto, sin uso programado

---

## ⚠️ Estado actual del despliegue (2026-04-30, decisión final)

**Decisión arquitectural:** Mantener el sistema legacy de **triggers MySQL + `UpdateMarkets.php`** (`products:sync_markets`) como mecanismo automático para Amazon. Los **Observers PHP de Amazon están COMENTADOS** porque generaban duplicación funcional con el sistema legacy.

### Mecanismo activo (legacy, probado)

```
Trigger MySQL after_update_warehouse_products
    ↓ (cambios cantidad/pvp/estado)
INSERT siiel_4.products_tail (con columnas vtex/amazon/falabella/linio/mlb)
    ↓
Scheduler products:sync_markets --market=task (cada 1-3 min)
    ↓ UpdateMarkets::actualizarAmazon()
INSERT marketplace_amazon_products_tail (connection_id=31 hardcoded, type='price'+'stock')
```

### Mecanismo deshabilitado (comentado en local y prod)

```
WarehouseProductsObserver::queueAmazonUpdate() → bloque comentado
ProductObserver::queueAmazonUpdate()           → bloque comentado
```

**Por qué se eliminó:** los triggers MySQL ya hacen el mismo trabajo desde hace tiempo y están operando estables. Tener los Observers + triggers = duplicación de inserts en `marketplace_amazon_products_tail`.

### Bug en triggers (no tocar — opera estable)

Los triggers tienen un bug de precedencia de operadores:
```sql
IF NEW.estado <> OLD.estado OR
   NEW.cantidad <> OLD.cantidad OR
   NEW.pvp <> OLD.pvp AND          -- AND tiene precedencia > OR
   NEW.id_warehouse = 1 THEN
```
Se evalúa como `IF estado_cambió OR cantidad_cambió OR (pvp_cambió AND id_warehouse=1)`.
Resultado: el trigger inserta para CUALQUIER cambio de estado/cantidad sin importar la bodega. **No tocar** — está operando así hace tiempo y los reportes muestran que funciona.

---

## Causa raíz del FK error en observers (2026-04-24, 2026-04-30)

**Error:**
```
SQLSTATE[23000]: Integrity constraint violation: 1452
Cannot add or update a child row: a foreign key constraint fails
(marketplace_amazon_products_tail.connection_id → connections.id)
```

**FKs en `marketplace_amazon_products_tail`:**
```sql
CONSTRAINT FK_1 FOREIGN KEY (product_id)    REFERENCES products (products_id)
CONSTRAINT FK_2 FOREIGN KEY (connection_id) REFERENCES connections (id)
```

**Causa real:** Registros en `marketplace_amazon_products` con `connection_id = 0` (default de MySQL para `bigint(20) unsigned NOT NULL` cuando el campo no estaba en `$fillable` del entity).

Cuando observer trataba de insertar al tail, `connection_id = 0` no existe en `connections` → FK falla → excepción rompía facturación.

**Fix antes de reactivar observers en producción:**

```sql
-- 1. Diagnosticar
SELECT
    COUNT(*) AS total_invalid,
    SUM(CASE WHEN connection_id = 0    THEN 1 ELSE 0 END) AS con_cero,
    SUM(CASE WHEN connection_id IS NULL THEN 1 ELSE 0 END) AS con_null
FROM marketplace_amazon_products
WHERE connection_id IS NULL
   OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);

-- 2. Limpiar (asignar todos a Amazon US = 31)
UPDATE marketplace_amazon_products
SET connection_id = 31
WHERE connection_id IS NULL
   OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);
```

---

## ManageProductsTail — procesador (consumer) batch + single SKU

**Comando:** `php artisan amazon:manage_products_tail --connection=31 --action=X [--sku=ID]`

**BATCH_SIZE = 100** registros por ejecución (constante de la clase).

**Modos:**
- Sin `--sku`: procesa hasta 100 SKUs del tail con esa action
- Con `--sku=ID`: procesa solo ese SKU si está en el tail (ideal para debug/force-sync)

**Output incluye:**
- `[N/total] SKU: X` por cada item
- Diagnóstico post-ACCEPTED via `getListingsItem` (ASIN, URL, estado, issues)
- Resumen: `OK | con error | total` al final

**Tiempo estimado para 100 SKUs:**
- create: ~40 seg (getAsin + putListingsItem por cada uno)
- price/stock: ~40 seg (patchListingsItem + getListingsItem por cada uno)
- Margen amplio para scheduler horario

## Arquitectura definitiva — Solo Listings Items API

### FRENTE 1 — Producto nuevo → crear oferta en ASIN existente

```
Manual: php artisan amazon:manage_products --connection=31 --action=create [--sku=ID]
  → busca products sin registro en marketplace_amazon_products
  → AmazonProduct::addProductToTail()
      → CatalogApi::searchCatalogItems(isbn)
      ├─→ ASIN encontrado:
      │   - INSERT marketplace_amazon_products_tail (type='create')
      │   - INSERT/UPDATE marketplace_amazon_products
      │     (last_message="ASIN:X | En cola para crear oferta")
      └─→ ASIN NO encontrado:
          - INSERT/UPDATE marketplace_amazon_products
            (last_message="ISBN no encontrado en catálogo Amazon US")

Scheduler c/3min: amazon:manage_products_tail --action=create
  → ManageProductsTail::handleCreate(tail)
      → ListingsApi::putListingsItem(LISTING_OFFER_ONLY, productType='PRODUCT')
      ├─→ ACCEPTED → marketplace_amazon_products last_message="Oferta creada"
      ├─→ INVALID  → marketplace_amazon_products last_message="INVALID: ..."
      └─→ Exception → marketplace_amazon_products last_message="Error: ..."
      Siempre: elimina del tail
```

### FRENTE 2 — Stock cambia (automático via observer)

```
WarehouseProductsObserver::updated()
  → wasChanged('cantidad') → queueAmazonUpdate(productId, 'stock', null)
      → Filtra marketplace_amazon_products WHERE connection_id > 0 AND existe en connections
      → INSERT marketplace_amazon_products_tail (type='stock', connection_id=31)
      → try-catch para NO interrumpir facturación

Scheduler c/2min: amazon:manage_products_tail --action=stock
  → ListingsApi::patchListingsItem(/attributes/fulfillment_availability)
  → ACCEPTED + getListingsItem → confirma BUYABLE/DISCOVERABLE
  → Si null → re-encola como type='create' automáticamente
```

### FRENTE 3 — Precio cambia (automático via observer)

```
WarehouseProductsObserver::updated()
  → wasChanged('pvp') → queueAmazonUpdate(productId, null, 'price')
      → INSERT marketplace_amazon_products_tail (type='price', connection_id=31)

Scheduler c/2min: amazon:manage_products_tail --action=price
  → ListingsApi::patchListingsItem(/attributes/purchasable_offer)
  → Si below minimum threshold → retry con minimum_seller_allowed_price de Amazon
```

### FRENTE 4 — Cambios en tabla products directa

```
ProductObserver::updated()
  → wasChanged('products_quantity') → tail type='stock'
  → wasChanged('products_price')    → tail type='price'
```

### FRENTE 5 — Imágenes

```
Manual / Scheduler c/15min: amazon:manage_products_tail --action=image
  → ListingsApi::patchListingsItem(/attributes/main_product_image_locator)
```

---

## APIs SP-API en uso (definitivas)

| Operación | API | Endpoint |
|---|---|---|
| Buscar ASIN por ISBN | Catalog v2020-12-01 | `searchCatalogItems(isbn, [mkp], ['identifiers'])` |
| Crear oferta en ASIN existente | Listings v2021-08-01 | `putListingsItem` LISTING_OFFER_ONLY, productType='PRODUCT' |
| Actualizar precio | Listings v2021-08-01 | `patchListingsItem` /attributes/purchasable_offer |
| Actualizar stock | Listings v2021-08-01 | `patchListingsItem` /attributes/fulfillment_availability |
| Actualizar imagen | Listings v2021-08-01 | `patchListingsItem` /attributes/main_product_image_locator |
| Verificar listing | Listings v2021-08-01 | `getListingsItem` — ASIN, URL, BUYABLE/DISCOVERABLE, issues |
| Test auth | Sellers | `getMarketplaceParticipations` |

**APIs/feeds que NO se usan más (código presente pero sin uso programado):**
- ❌ `JSON_LISTINGS_FEED` via Feeds API (`createJsonListingsFeed` en AmazonHandler — código intacto)
- ❌ `checkFeed` para chequear status de feeds (sin uso programado)

---

## Restricciones confirmadas

- **Crear nuevos ASINs de libros:** Requiere ser publicador + aprobación Amazon (ABIS_BOOK). NO implementado.
- **Feed types XML legacy:** Removidos por Amazon jul-2025 — `POST_PRODUCT_PRICING_DATA`, etc. retornan 403.
- **productType para Listings API patches/put:** Siempre `'PRODUCT'`. No usar `'BOOK'` para offer-only.
- **TRM:** Tabla `informacion_trm`. Si no hay registro de hoy → fallback al último; si no hay ninguno → error.
- **Connection única:** Solo 31 (Amazon US). Cualquier otro `connection_id` en `marketplace_amazon_products` es legacy/data sucia y debe normalizarse.

---

## Observers — código completo en local, comentado en producción

| Observer | Local | Producción |
|---|---|---|
| `WarehouseProductsObserver` | Activo (cantidad → stock, pvp → price) | Comentado |
| `ProductObserver` | Activo (products_quantity → stock, products_price → price) | Comentado |

Ambos tienen:
- Filtro `connection_id > 0` (excluye 0, NULL e inválidos)
- Validación FK previa (verifica existencia en `connections`)
- Try-catch que solo loguea — nunca interrumpe facturación

---

## Archivos clave

| Archivo | Función | Estado |
|---|---|---|
| `app/Integrations/Amazon/AmazonHandler.php` | Cliente SP-API completo | Activo |
| `app/Integrations/Amazon/AmazonProduct.php` | Builders de patches/atributos | Activo |
| `app/Observers/WarehouseProductsObserver.php` | Trigger automático cantidad/pvp | Activo en local, comentado en prod |
| `app/Observers/ProductObserver.php` | Trigger automático products_quantity/products_price | Activo en local, comentado en prod |
| `app/Console/Commands/Marketplace/Amazon/ManageProducts.php` | Scan + populate tail (`--sku=ID` para específico) | Activo |
| `app/Console/Commands/Marketplace/Amazon/ManageProductsTail.php` | Processor 1 a 1: create/price/stock/offer/image | Activo |
| `app/Console/Commands/Marketplace/Amazon/CheckTail.php` | ⚠️ Batch JSON_LISTINGS_FEED — sin uso programado | Inactivo |
| `app/Console/Commands/Marketplace/Amazon/ManageFeeds.php` | ⚠️ Polling de feeds — sin uso programado | Inactivo |
| `app/Console/Commands/Marketplace/Amazon/DiagnoseConnection.php` | Diagnóstico auth + 5 APIs | Activo |
| `app/Console/Kernel.php` | Scheduler Amazon comentado, listo para activar tras deploy | Pendiente |

---

## Tablas Amazon en BD

| Tabla | Estado | Notas |
|---|---|---|
| `marketplace_amazon_products` | **Activa, central** | `last_message` con estado actual. FK: `connection_id → connections.id`. Único: `product_id` |
| `marketplace_amazon_products_tail` | **Activa, central** | Cola: type ∈ (create, price, stock, image). FK: `product_id`, `connection_id` |
| `marketplace_amazon_feeds` | Inactiva (histórico) | Solo se llenaba con JSON_LISTINGS_FEED — ya no se usa |
| `marketplace_amazon_document_feed` | Inactiva (histórico) | Idem anterior |

---

## Pasos para activar en producción

1. **Limpieza BD:** ejecutar el `UPDATE` de `connection_id = 31` para registros con 0/NULL/inválidos
2. **Deploy:** push del código actual (observers activos + Kernel con scheduler comentado)
3. **Verificar:** correr `php artisan amazon:diagnose --connection=31` en servidor
4. **Activar scheduler:** descomentar las 4 líneas en `Kernel.php` y deploy
5. **Monitorear:** revisar `storage/logs/amazon/` por las primeras 24 horas

---

## Flujo de Órdenes — Fase 1 funcionando (2026-05-01)

### Arquitectura

```
amazon:get_orders --connection=31 --created_at=YYYY-MM-DD [--order_id=X] [--process=false]
    ↓
AmazonHandler::getOrders($fecha) → lista de órdenes
    ↓ por cada orden:
AmazonHandler::getOrderItems($orderId)  (skip si Canceled)
    ↓
new AmazonOrder($handler, $order, $orderItems, $connection)
    ↓
$amazonOrder->importOrder()
    ├── Idempotente: si existe en orders, retorna existing->id
    ├── Si Canceled → handleCanceledFromAmazon()
    ├── validateItems() — SellerSKU debe = products.products_id
    │   └── Si algún SKU no existe → marketplace_amazon_strange_orders
    └── Si todos válidos:
        ├── convertOrder() → Order::create con state=20 (Reserva)
        ├── convertItem() → OrderProduct + descuento bodega 1 + WarehouseHistorial (kardex tipo=8)
        └── convertTotals() → orders_total
```

### Estado y bodega
- `orders_status = 20` (Reserva — mismo estado que ventas de bodega)
- `external_order_origin = 'AMAZON'`
- `orders_type = 1` (venta_externa)
- Descuento de stock siempre desde bodega 1 (`id_warehouse=1`)
- Movimiento kardex: `tipoMovimiento=8` (Reserva), `remision="Reserva pedido Amazon: {id}"`
- Stock insuficiente → kardex ON-HOLD, NO descuenta

### Mapeo Amazon → SIIEL `orders`
| Campo SIIEL | Origen Amazon |
|---|---|
| `external_order_id`, `orders_ref_venta`, `mg_increment_id` | `AmazonOrderId` |
| `date_purchased` | `purchase_date` |
| `last_modified` | `last_update_date` |
| `currency` | `order_total.currency_code` |
| `customers_city/state/postcode` | `shipping_address.city/state/postal` (parcial sin RDT) |
| `delivery_method` | `ship_service_level | fulfillment_channel | sales_channel | shipment_service_level` |
| `payment_method` | `payment_method` + `payment_method_details` |
| `pay_information` | JSON con `is_business_order, is_prime, order_type, ship_dates, marketplace_id` |
| `customers_name`, `delivery_name`, etc. | `'Comprador Amazon'` (placeholder) |
| `customers_email` | `'compradoAmazon@hotmail.com'` (placeholder) |

### Tabla auxiliar para órdenes que no validan

```sql
CREATE TABLE `marketplace_amazon_strange_orders` (
    `id` BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    `connection_id` BIGINT UNSIGNED NOT NULL,
    `amazon_order_id` VARCHAR(50) NOT NULL,
    `order_status` VARCHAR(50),
    `purchase_date` DATETIME,
    `marketplace_id` VARCHAR(20),
    `order_total_amount` DECIMAL(12,2),
    `order_total_currency` VARCHAR(5),
    `buyer_email` VARCHAR(255),
    `reason` TEXT COMMENT 'Por qué la orden quedó como extraña',
    `order_data` JSON,
    `order_items` JSON,
    `processed` TINYINT(1) DEFAULT 0,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY `uk_amazon_order_id` (`amazon_order_id`)
) ENGINE=InnoDB;
```

Sin FK a `connections` para evitar el bug que tuvimos con `connection_id=0` en marketplace_amazon_products_tail.

### Bug del SDK manejado
`AmazonHandler::getOrderItems()` usa `catch (\Throwable)` (no `Exception`) porque el SDK v4.3 explota con `Call to a member function getBody() on null` cuando hay timeout/red sin response. Adicionalmente, en `GetOrders.php` se salta `getOrderItems` si la orden viene Canceled (no necesita items).

---

## Flujo de Órdenes — Fase 2 (RDT, esperando aprobación Amazon)

### Estado
- ✅ Código implementado y listo
- ⏳ Pendiente aprobación de rol "Envío directo al consumidor" (Direct-to-Consumer Shipping)
- ⏳ Pendiente aprobación de rol "Facturación de impuestos" (Tax Invoicing)
- 📋 Solicitud enviada vía formulario "Perfil de proveedor de soluciones" (1-may-2026)
- 📋 Caso de soporte con Aditi/Kurugunta — escalado al equipo de roles

### Cómo funciona
SDK jlevers v4.3 maneja el RDT automáticamente:
1. `AmazonHandler::getOrderAddress($orderId)` detecta operación restringida
2. Internamente llama `TokensApi::createRestrictedDataToken` con el path
3. Cachea el RDT por path+method (válido 1 hora)
4. Lo aplica como `x-amz-access-token` reemplazando el LWA token
5. Retorna shipping address completa o null si falla

### Datos PII que se desbloquearán
- `name`, `address_line1`, `address_line2`, `phone`, `postal_code` del shipping_address
- `buyer_email` (anonimizado por Amazon: `xxxx@marketplace.amazon.com`)
- `buyer_name`

Sin RDT, Amazon solo entrega `city`, `state_or_region`, `country_code`. Por diseño.

### Comandos relacionados
```bash
# Importar nuevas órdenes (RDT automático si está aprobado)
php artisan amazon:get_orders --connection=31 --created_at=2026-05-01

# Auditoría side-by-side de una orden Amazon vs SIIEL
php artisan amazon:check_order --connection=31 --order_id=113-2649404-6164202

# Enriquecer órdenes ya importadas con placeholders (cuando se apruebe RDT)
php artisan amazon:enrich_orders --connection=31                          # batch 100
php artisan amazon:enrich_orders --connection=31 --order_id=XXX           # una específica
php artisan amazon:enrich_orders --connection=31 --limit=500              # batch grande
```

---

## Solicitud de rol restringido a Amazon — proceso

**Vía:** Seller Central → Apps & Services → Develop Apps → "Update developer profile" → formulario "Perfil de proveedor de soluciones"

**Roles solicitados:**
- ✅ Envío directo al consumidor (Restringido)
- ✅ Facturación de impuestos (Restringido)
- + 7 roles regulares ya activos

**Justificación clave en el formulario:** integración del ERP propio (SIIEL) con SP-API para automatizar despacho MFN desde Bogotá hacia US, generación de etiquetas de envío internacional, documentación aduanera y factura electrónica DIAN.

**Controles de seguridad respondidos:** todos los SÍ con compromiso de mantener (cifrado AES-256 EBS, MFA, MariaDB no expuesta, backups multi-región, logs 12+ meses, política de contraseñas 12+ chars, etc.)

**IMPOC (Incident Management Point of Contact):** Jaime Iván Hurtado — info@hipertexto.com.co

**Tiempo de aprobación esperado:** 5-15 días hábiles. Posibles preguntas adicionales sobre Plan de Respuesta a Incidentes.

---

## Archivos del flujo de órdenes

| Archivo | Función |
|---|---|
| `app/Integrations/Amazon/AmazonOrder.php` | Importación + validación + persistencia. Equivalente a VtexOrder |
| `app/Entities/Catalog/Integrations/AmazonStrangeOrder.php` | Entity de órdenes no validadas |
| `app/Console/Commands/Marketplace/Amazon/GetOrders.php` | Descarga + persiste (BATCH automático, soporta `--order_id` y `--process=false`) |
| `app/Console/Commands/Marketplace/Amazon/CheckOrder.php` | Auditoría side-by-side Amazon ↔ SIIEL |
| `app/Console/Commands/Marketplace/Amazon/EnrichOrders.php` | Completa órdenes con PII via RDT (Fase 2) |
| `AmazonHandler::getOrderItems` | Items de orden (try-catch \Throwable para bug SDK) |
| `AmazonHandler::getOrderAddress` | Address PII vía RDT automático (Fase 2) |
| `AmazonHandler::getOrderBuyerInfo` | Buyer info PII vía RDT automático (Fase 2) |
