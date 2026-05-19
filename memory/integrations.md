---
name: Mapa de integraciones — SIIEL_4 + SPSA + DIDO
description: Todas las integraciones activas: Amazon SP-API, VTEX, Magento/Promolibro, Buscalibre, SIMEH, DIDO, SPSA↔SIIEL. Flujos, estados, restricciones y referencias.
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Mapa de Integraciones

## Visión general

```
SIIEL_4 (ERP central)
  ├── ENTRANTES
  │   ├── SIMEH → POST /api/recibir/siiel/simeh (datos de libros)
  │   ├── Amazon SP-API → amazon:get_orders (órdenes marketplace)
  │   └── Buscalibre → correo → CSV → OneDrive → pedido automático
  ├── SALIENTES
  │   ├── VTEX → vtex:sps (stock/precio/estado)
  │   ├── Amazon SP-API → amazon:manage_products_tail (listings)
  │   ├── Magento/Promolibro → mg2:promolibro (ficha completa)
  │   ├── MercadoLibre → mercadolibre:function_mlb (listings COL/MEX)
  │   └── DIDO → HTTP (asignación y anulación de ebooks)
  └── BIDIRECCIONAL
      ├── SPSA → API REST (/api/orders-ibd) — facturación editorial
      └── Buscalibre → correo de novedades al facturar

DIDO (puente ebooks)
  ├── ENTRANTES: SIIEL_4 (asignaciones, anulaciones)
  └── SALIENTES: BOOWIRE/LIBRANDA (licencias digitales)
```

---

## 1. Amazon SP-API

**Estado:** COMPLETO al 24-abr-2026 (flujo listings). Órdenes Fase 1 operativa.
**SDK:** jlevers/selling-partner-api v4.3.5
**Connection:** 31 (Amazon US, marketplace ATVPDKIKX0DER, seller AHDP0F4CQMFFO)
**Archivo central:** `app/Integrations/Amazon/AmazonHandler.php`

### Flujo automático de listings (activo)
```
Trigger MySQL after_update_warehouse_products
  ↓ (cambios cantidad/pvp)
INSERT products_tail
  ↓
Scheduler products:sync_markets --market=task (c/1-3 min)
  ↓ UpdateMarkets::actualizarAmazon()
INSERT marketplace_amazon_products_tail (connection_id=31)
  ↓
Scheduler amazon:manage_products_tail --action=X (horario)
  ↓ ListingsApi::patchListingsItem (PRODUCT type, individual)
```

### Comandos Amazon
| Comando | Función |
|---|---|
| `amazon:diagnose --connection=31` | Test auth + APIs en cadena |
| `amazon:manage_products_tail --action=create` | Crear oferta en ASIN existente |
| `amazon:manage_products_tail --action=price` | Actualizar precio |
| `amazon:manage_products_tail --action=stock` | Actualizar stock |
| `amazon:manage_products_tail --action=offer` | Precio + stock combinados |
| `amazon:manage_products_tail --action=image` | Actualizar imagen |
| `amazon:manage_products_tail --sku=ID` | Forzar SKU específico |
| `amazon:get_orders --created_at=YYYY-MM-DD` | Importar órdenes |
| `amazon:check_order --order_id=XXX` | Auditoría orden Amazon vs SIIEL |

### Restricciones Amazon
- Feed types XML (POST_PRODUCT_DATA, etc.) → DEPRECADOS jul-2025 → 403 siempre
- Crear ASINs de libros → requiere aprobación Amazon ABIS_BOOK → NO implementado
- PII (nombre, dirección, email real) → requiere rol "Envío directo al consumidor" → pendiente aprobación (sol. enviada 1-may-2026)
- productType en patches/put: siempre `'PRODUCT'` — nunca `'BOOK'`
- ACCEPTED ≠ aplicado → siempre verificar con getListingsItem

---

## 2. VTEX

**Estado:** Operativo. Bugs resueltos (commits 64a091d, aa80a5f).
**Archivos:** `VtexStockPriceStatus.php`, `VtexHandler.php`

### Flujo vtex:sps
```
getProductVtex(id)
  ├── null/"not found" → createProduct()
  ├── Id existe       → usar Id
  └── "same RefId with X" → usar X (extraído con regex)
  ↓
getSkuByRefId(id) → null → crearSkuVtexNew()
  ↓
setInventory + setPrices + updateProduct + updateSKU + setSpecifications + createImage
```

### Regla crítica VTEX
**El LinkId (URL de producto) NUNCA se modifica en updates.** Cambiar LinkId rompe URLs existentes, SEO y campañas activas.

### Gotchas VTEX
- `json_decode` retorna null si la API responde texto plano → siempre verificar null antes de comparar strings
- `executeRequest` vs `executeRequestOtro` tienen comportamientos distintos (ver vtex_integration.md)
- `var_dump($vtex_sku)` en línea ~1002 de VtexHandler — debug preexistente, no es un bug nuevo

---

## 3. Magento / Promolibro

**Estado:** Operativo. `mg2:promolibro --task` activo cada 3 min.
**Connection:** 57. **Manufacturer:** 259. **Bodega:** 1.
Ver `magento2_patterns.md` para detalle completo.

---

## 4. Buscalibre

**Estado:** FUNCIONANDO al 2026-05-08. Listo para deploy.
**Flujo:** correos → OneDrive → pedido automático → Teams → correo novedades al facturar.

### Componentes clave
- `buscalibre:fetch-emails` — lee buzón coordlogistica.ucl, sube CSV a OneDrive
- `buscalibre:process-orders` — detecta CSVs nuevos, crea pedidos, notifica Teams
- Hook en `validateOrder()` línea ~1322 — envía correo de novedades al facturar

### Idempotencia en 2 niveles
1. Por `message_id` en `buscalibre_fetched_emails` — no sube el mismo correo dos veces
2. Por `onedrive_file_id` en `buscalibre_orders_by_email` — no procesa el mismo archivo dos veces

### Gotchas Graph API
- `$filter + $orderby` juntos en `/messages` → `InefficientFilter 400`
- `$select` en `/attachments` excluye `contentBytes` → quitar `$select`
- Teams Incoming Webhook URL ≠ link de Teams (`teams.microsoft.com/l/channel/...`)

---

## 5. SIMEH → SIIEL_4

**Dirección:** SIMEH push → SIIEL recibe.
**Endpoint:** `POST /api/recibir/siiel/simeh` (sin auth — pendiente reforzar).
**Endpoint consulta:** `GET /api/informacion/producto/siiel/simeh/{sku?}`

### Reglas de aceptación
- `format` debe ser `"print"` → otros → 417
- ISBN13 con `type="15"` obligatorio
- Manufacturer lookup por `simeh_id` obligatorio
- `products_price` no vacío obligatorio

### Throttle (fix 2026-04-28)
```php
Route::post('recibir/siiel/simeh', ...)->withoutMiddleware('throttle:60,1');
```
SIMEH supera 60 req/min → 429 sin este fix.

---

## 6. DIDO ↔ SIIEL_4

**Dirección:** SIIEL_4 llama a DIDO (HTTP) para asignar/cancelar ebooks.
**Puente:** `app/Http/Controllers/Integraciones/DidoController.php`
**Tabla de trazabilidad:** `asignaciones_dido` (modelo `AsignacionesDido`)

### Callers de `procesarAnulaciones`
| Caller | Razón |
|---|---|
| `AuthorizationsController` | Anulación total de orden |
| `OrderController::createBonoDevoluicion` | Bono devolución {code} - Pedido {id} - SKU {sku} |
| `OrderController::notaCreditoProductFromOrder` | Nota crédito - Pedido {id} - SKU {sku} |
| Ruta GET `anular/orden/dido/{order?}/{isbn?}` | Manual |

### Patrón de invocación (NO `new DidoController`)
```php
$dido = app(DidoController::class); // ← DI correcto
$dido->procesarAnulaciones($orderId, $isbn, $razon);
```

### Detección de ebooks
```php
// Solo actúa para ebooks con ISBN
OrderProduct.products_model IN ('eBook', 'e-book', 'E-book')
AND isbn IS NOT NULL
```

---

## 7. SPSA ↔ SIIEL_4 (API REST IBD)

**Dirección:** SPSA consume API de SIIEL_4.
**Endpoint central:** `POST /api/orders-ibd/{id}/factura`
**Auth:** `auth.basic.once` — credenciales en `.env` SPSA.

### Estados semánticos
| Estado | Significado |
|---|---|
| 1 | Reset — limpia factura y campos |
| 2 | Facturado — llena campos + sube PDF a S3 |
| 3 | Rechazado |

### Efectos en SIIEL al facturar desde SPSA
- **Impreso ≥ 2023-12:** UPDATE `report_sales` con fecha_recepcion_factura, estado_conciliar=0
- **IBD:** POST al endpoint con estado=2 + PDF multipart

**Regla:** NUNCA hacer `DB::connection('siiel_4')->table('orders_ibd')->update()` desde SPSA — falla en local. Usar el API siempre.

---

## 8. Comparativa de integraciones

| Integración | Dirección | Auth | Trigger | Async |
|---|---|---|---|---|
| Amazon listings | Saliente | OAuth/LWA | Trigger MySQL → tail → scheduler | Sí (tail queue) |
| Amazon órdenes | Entrante | OAuth/LWA | Manual / scheduler | No |
| VTEX | Saliente | API Key | Manual / scheduler | No |
| Magento/Promolibro | Saliente | Basic | Trigger MySQL → tail → scheduler | Sí (task mode) |
| Buscalibre | Entrante+Saliente | Graph + Webhook | Scheduler 30min | Sí (Job sync) |
| MercadoLibre | Saliente | OAuth (access_token en Connection) | Manual artisan | No |
| SIMEH | Entrante | Ninguna | Push SIMEH | No |
| DIDO | Saliente | Token | Eventos negocio (bono, NC) | No |
| SPSA↔SIIEL | Bidireccional | Basic.once | Facturación SPSA | No |

---

## 9. Tablas de integración en BD

| Tabla | Integración | Propósito |
|---|---|---|
| `marketplace_amazon_products` | Amazon | Estado actual del listing por SKU |
| `marketplace_amazon_products_tail` | Amazon | Cola de actualizaciones pendientes |
| `marketplace_amazon_strange_orders` | Amazon | Órdenes que no pasaron validación |
| `marketplace_amazon_feeds` | Amazon | Histórico feeds (inactivo) |
| `marketplace_mercadolibre_products` | MercadoLibre | Estado listings MLB: mercadolibre_id, custom_field=SKU, connection_id, status, price, available_quantity, site_id, category_id |
| `asignaciones_dido` | DIDO | Trazabilidad de asignaciones/cancelaciones |
| `buscalibre_orders_by_email` | Buscalibre | Trazabilidad + novedades_data JSON |
| `buscalibre_fetched_emails` | Buscalibre | Idempotencia de correos |
| `discounts_buscalibre_by_email` | Buscalibre | Descuentos por editorial |
| `products_tail` | VTEX/Amazon/Magento | Cola maestra de cambios (trigger MySQL) |
| `orders_ibd` | IBD/SPSA | Cortes de facturación editorial |

---

## 10. Reglas de seguridad en integraciones

- Observers de integraciones externas → SIEMPRE con try-catch — nunca propagar excepciones que rompan facturación
- FKs antes de INSERT en tablas con constraints → validar existencia primero
- Si la API responde texto plano → json_decode = null → verificar null antes de comparar
- Rate limiting: Amazon 5 req/seg, VTEX variable, Magento variable → respetar con schedulers escalonados
- Credenciales: nunca hardcoded → siempre desde `.env` / `connection_data` en BD
