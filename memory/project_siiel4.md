---
name: SIIEL_4 — Proyecto principal
description: ERP editorial Laravel 7 de HIPERTEXTO S.A.S; stack, arquitectura, restricciones, deploy y estado actual
type: project
originSessionId: 5f62a7da-285d-4570-9082-51341459e4c4
---
Sistema empresarial ERP para comercio de libros (editorial, distribución multicanal).

**Why:** Sistema core del negocio — errores impactan inventario, facturación y ventas en tiempo real.

**How to apply:** Priorizar integridad de datos sobre velocidad. Proponer, nunca ejecutar cambios de BD. Usar Jobs para nuevos procesos costosos.

## Stack
- **Framework:** Laravel 7.x | **PHP producción:** 7.4.33 | **PHP local CLI:** 8.1 (incompatible)
- **BD principal:** MariaDB 10.3.28 base `siiel_4` — host localhost en servidor
- **BD adicionales:** GeograficaHR, FleetSupportMultiEmpresa (SQL Server via sqlsrv)
- **Cola:** Redis + Laravel Horizon | **Storage:** AWS S3 / SFTP
- **Permisos:** spatie/laravel-permission

## Rutas del proyecto
- **Local:** `C:\laragon\www\siiel_4`
- **Producción:** `/home/siiel/siiel_4` en `138.197.28.162` (alias SSH: `siiel4`)
- **Usuario local en servidor:** `sebastian` (grupo `siiel`)

## Deploy — Sebastian
```bash
# Comando de deploy (configurado 2026-04-13)
ssh siiel4 "bash ~/deploy.sh"

# Ver log de despliegues de Sebastian
ssh siiel4 "cat ~/deploy.log"

# Ver log de despliegues de Diego
ssh siiel4 "cat /home/siiel/deploy.log"

# Verificar qué commit está en producción
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"

# Ver errores de Laravel en producción
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"
```

## SSH configurado en servidor (2026-04-13)
- Deploy key: `/home/sebastian/.ssh/id_github_siiel4`
- Config: `/home/sebastian/.ssh/config` → GitHub usa `id_github_siiel4`
- Sebastian pertenece al grupo `siiel` — tiene acceso a `/home/siiel/siiel_4`

## Ramas
- **Sebastian:** siempre en `sebastian_dev` → merge a `master` → deploy
- **NUNCA** commit directo a `master`
- **Truco WIP:** si WarehouseController u otros archivos tienen cambios sin commitear al hacer checkout, usar: `git push origin sebastian_dev:master`
- **Deploy:** `ssh siiel4 "bash ~/deploy.sh"`
- **Rollback:** `ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"`

## PHP local — usar binario 7.4 de Laragon para comandos artisan
```bash
# CLI correcto en local (el sistema usa 8.1 que es incompatible con Laravel 7)
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan [comando]
```

## Convenciones clave
- Models en `app/Entities/` (organizados por dominio: Catalog, Inventory, Marketplace...)
- Controllers en `app/Http/Controllers/` (mismos subdominios)
- Commits: `fix:` / `feat:` / `perf:` / `refactor:` / `config:` + descripción en español
- Despliegues preferidos: fuera de 9am–6pm hora Colombia en días hábiles

## Restricciones absolutas
- NUNCA ejecutar migraciones (`migrate`, `migrate:fresh`, `db:wipe`, etc.)
- NUNCA editar archivos directamente en servidor — todo por Git
- NO usar features de Laravel > 7 sin justificar compatibilidad
- route:cache DESHABILITADO (api/test usa Closure no serializable)

## Archivos solo en producción (no en Git — no sobrescribir)
- `app/Http/Controllers/Pos/`, `app/Services/PosService.php`
- `resources/views/pos/`, `routes/web/pos.php`
- Pendiente: incorporar al repositorio (coordinar con Diego)

## WIP activo (modificado local, sin deployar)

> ⚠️ **WarehouseController.php tiene 3 WIPs simultáneos** (gestión usuarios + pagos mixtos/caja + ProductPack).
> Al hacer commit de cualquiera, revisar que no se incluyan cambios de los otros. Hacer commit por método/sección, no del archivo completo.

### Feature: Módulo Gestión Usuarios de Bodega (2026-04-20)
Archivos nuevos/modificados:
- `routes/web/admin.php` — 3 rutas nuevas (store, edit, update) bajo warehouse.user.*
- `app/Http/Controllers/Warehouse/WarehouseController.php` — métodos: warehouseUserManagement (actualizado), warehouseUserStore, warehouseUserEdit, warehouseUserUpdate
- `resources/views/inventory/warehouse/user_management.blade.php` — Vista completa con DataTable+Buttons (Excel/CSV), modal crear, modal editar (data-* attributes)

SQL opcional (si Diego quiere auditoría en warehouse_user — no requerido para que funcione):
```sql
ALTER TABLE warehouse_user
  ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  ADD COLUMN updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  ADD COLUMN created_by INT NULL;
```

### Feature: Módulo Pagos Mixtos — tabla `order_payment_methods`
Archivos modificados sin commitear (esperando SQL de Diego):

**Nuevos:**
- `app/Entities/Invoices/OrderPaymentMethod.php` — Model para tabla `order_payment_methods`
- `app/Observers/OrderObserver.php` — `created()` inserta en opm; `updated()` detecta cancelación → status=0
- `app/Observers/InvoiceObserver.php` — `created()` actualiza invoice_id en opm; `updated()` detecta anulación → status=0

**Modificados:**
- `app/Entities/Invoices/Order.php` — propiedades PHP `$payment_amount = null` y `$second_payment_amount = null` (NO son columnas BD — solo pasan montos al Observer en memoria)
- `app/Providers/AppServiceProvider.php` — registra `Order::observe(OrderObserver)` e `Invoice::observe(InvoiceObserver)`
- `app/Http/Controllers/Warehouse/WarehouseController.php`:
  - `generarOrdenWarehouse()` — asigna `$order->payment_amount` y `$order->second_payment_amount` ANTES del save (el Observer los lee)
  - `informeVentasBodega()` — `$ordenes` y `$ordenesIncompletas` usan LEFT JOIN a opm con GROUP BY opm.id → una fila por método; `$metodosPago` usa FROM opm JOIN orders JOIN invoices
  - `formatOrders()` — usa `metodo_pago_actual` y `monto_pago`
- `resources/views/inventory/warehouse/create_orders.blade.php` — UI dual: dos selects + montos + calculadora
- `resources/views/inventory/warehouse/create_orders_global.blade.php` — misma UI de pagos mixtos replicada (mismo route `order.create.warehouse`)
- `resources/views/inventory/warehouse/ordenesBodegaInformacion.blade.php` — columnas actualizadas: `metodo_pago_actual` y `monto_pago`
- `resources/views/inventory/warehouse/ver_orden_warehouse.blade.php` — muestra observaciones de pago 1 y 2 si existen en opm; "Observaciones" → "Observación"
- `app/Entities/Inventory/WarehouseCaja.php` — Nuevo modelo (tabla warehouse_cajas)
- `app/Entities/Inventory/WarehouseCajaMovimiento.php` — Nuevo modelo; `created_at` en `$fillable` para timezone Bogotá explícito
- `resources/views/inventory/warehouse/caja_dia.blade.php` — Vista lista/crear cajas del día
- `resources/views/inventory/warehouse/caja_detalle.blade.php` — Vista detalle con movimientos
- `app/Http/Controllers/Warehouse/WarehouseController.php` — Caja del día: 5 métodos (cajaDia, storeCaja, showCaja, addMovimientoCaja, closeCaja); timestamps con `Carbon::now('America/Bogota')`; movimientos con `status=1`
- `app/Http/Controllers/Accounting/ReportsController.php`:
  - `newSalesReport()` — LEFT JOIN a opm + 3 nuevas columnas: `second_payment_method`, `opm_amount_primary`, `opm_amount_secondary`
  - `excelSalesReport()` — mismo LEFT JOIN + columnas
- `app/Exports/Accounting/ExcelReportInvoice.php` — 3 nuevos headings + map entries; `rowRango` extendido AL→AO

**Otros WIP de Sebastian (pre-existentes, no tocar):**
- `app/Http/Controllers/Invoices/OrderController.php`
- `resources/views/invoices/orders/print_remission_pos.blade.php`

### Módulo Amazon SP-API — Flujo de órdenes implementado (2026-05-01)

**Fase 1 funcionando** — descarga e importación de órdenes con datos parciales:
- Comandos: `amazon:get_orders`, `amazon:check_order`
- Tabla auxiliar nueva: `marketplace_amazon_strange_orders` (sin FK a connections)
- Estado SIIEL: 20 (Reserva), bodega 1 para descuento, kardex tipo=8
- Idempotente por `external_order_id` + `external_order_origin='AMAZON'`

**Fase 2 implementada — esperando aprobación rol Amazon:**
- Comando: `amazon:enrich_orders` (completa PII con RDT)
- SDK jlevers v4.3 gestiona Restricted Data Token automáticamente
- Solicitud enviada vía formulario "Perfil de proveedor de soluciones" (1-may-2026)
- Roles solicitados: "Envío directo al consumidor", "Facturación de impuestos"
- IMPOC: Jaime Iván Hurtado <info@hipertexto.com.co>
- Tiempo aprobación esperado: 5-15 días hábiles

**Archivos nuevos:**
- `app/Integrations/Amazon/AmazonOrder.php`
- `app/Entities/Catalog/Integrations/AmazonStrangeOrder.php`
- `app/Console/Commands/Marketplace/Amazon/CheckOrder.php`
- `app/Console/Commands/Marketplace/Amazon/EnrichOrders.php`
- `AmazonHandler::getOrderItems`, `getOrderAddress`, `getOrderBuyerInfo`

### Módulo Amazon SP-API — Arquitectura final (2026-04-30)

**Decisión final:** SOLO Listings Items API v2021-08-01. Mecanismo automático = **legacy** (triggers MySQL + `products:sync_markets`). Observers PHP **comentados** porque duplicaban trabajo.

**Connection única:** 31 (Amazon US, libreria de la U).

**Flujo automático activo en producción:**
1. Trigger MySQL `after_update_warehouse_products` (cantidad/pvp) → INSERT `siiel_4.products_tail`
2. Scheduler `products:sync_markets --market=task` (c/1-3 min) → `UpdateMarkets::actualizarAmazon()`
3. INSERT en `marketplace_amazon_products_tail` (connection_id=31 hardcoded)
4. Scheduler `amazon:manage_products_tail --action=X` (horario) → procesa hasta 100 SKUs via Listings API

**ManageProductsTail (consumer):** BATCH_SIZE=100, soporta `--sku=ID` para single SKU.

**Comandos inactivos (código intacto):**
- `amazon:process_tail` (CheckTail) — batch JSON_LISTINGS_FEED
- `amazon:manage_feeds` (ManageFeeds) — polling de feeds

**Observers PHP Amazon — bloque de update comentado:**
- `WarehouseProductsObserver::updated` — la llamada a queueAmazonUpdate está comentada
- `ProductObserver::updated` — la llamada a queueAmazonUpdate está comentada
- StockService::syncPackStock sigue funcionando normal

Ver `amazon_integration_diagnosis.md` para flujo completo y `skills_observers_external_integrations.md` para patrones de convivencia con legacy.

Integración completa con Amazon US (connection_id=31) via Listings Items API v2021-08-01.
Feed types XML removidos por Amazon jul-2025 — migración completada.

**Observers activos:**
- `WarehouseProductsObserver` — ya existía, extendido para Amazon: `cantidad` → stock tail, `pvp` → price tail
- `ProductObserver` — nuevo, registrado en AppServiceProvider: `products_price` → price tail, `products_quantity` → stock tail

**Frentes cubiertos:** create (manual/schedule), price automático (observer), stock automático (observer), image (schedule), batch hasta 500 (JSON_LISTINGS_FEED)

**Restricción:** No se pueden crear nuevos ASINs de libros (requiere aprobación Amazon ABIS_BOOK).
Solo se pueden agregar ofertas a ASINs existentes (putListingsItem LISTING_OFFER_ONLY).

Ver `amazon_integration_diagnosis.md` para flujo completo y `skills_amazon_spapi.md` para patrones.

### Fix: Anulación sin factura creaba entrada TRANSITO incorrecta (2026-04-23)
- `app/Http/Controllers/Auth/AuthorizationsController.php` — `processAnulationInvoiceAuthorization()`
- **Bug:** La condición `empty($order->invoice) || (picked_quantity >= 1)` evaluaba a `true` cuando NO había factura (ya que `empty()` retorna true), creando un registro TRANSITO fantasma en `products_location_stock` para órdenes aún sin facturar.
- **Fix:** condición correcta → `!empty($order->invoice) && !is_null($order_product->picked_quantity) && $order_product->picked_quantity >= 1`
  - Sin factura → **nunca** toca `products_location_stock` (el stock ya fue revertido por `restoreStockFromCancellation`)
  - Con factura + picking hecho → crea entrada TRANSITO ✅
  - Con factura pero sin picking → no crea TRANSITO ✅
- **Nota AppServiceProvider:** observers de Order e Invoice movidos al inicio del `boot()`, antes de los otros observers.

**SQL pendiente — debe correr Diego antes de deployar:**
```sql
-- 0. Tablas del módulo Caja del Día
CREATE TABLE `warehouse_cajas` (id INT UNSIGNED NOT NULL AUTO_INCREMENT, warehouse_id INT NOT NULL, fecha DATE NOT NULL, monto_base DECIMAL(15,2) NOT NULL DEFAULT 0.00, user_id INT NOT NULL, status TINYINT(1) NOT NULL DEFAULT 1, created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, PRIMARY KEY (id), INDEX idx_warehouse_fecha (warehouse_id, fecha)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE `warehouse_caja_movimientos` (id INT UNSIGNED NOT NULL AUTO_INCREMENT, caja_id INT UNSIGNED NOT NULL, tipo VARCHAR(20) NOT NULL, order_id INT NULL, amount DECIMAL(15,2) NOT NULL DEFAULT 0.00, descripcion VARCHAR(255) NULL, user_id INT NOT NULL, status TINYINT(1) NOT NULL DEFAULT 1, created_at TIMESTAMP NULL, updated_at TIMESTAMP NULL, PRIMARY KEY (id), INDEX idx_caja_id (caja_id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 1. Campo second_payment_method en orders
ALTER TABLE orders ADD COLUMN second_payment_method VARCHAR(100) NULL AFTER payment_method;

-- 2. Nueva tabla para pagos mixtos
CREATE TABLE `order_payment_methods` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `order_id` INT NOT NULL,
  `invoice_id` INT NULL DEFAULT NULL,
  `payment_method` VARCHAR(100) NOT NULL,
  `amount` DECIMAL(15,2) NOT NULL DEFAULT 0.00,
  `is_secondary` TINYINT(1) NOT NULL DEFAULT 0,
  `status` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NULL DEFAULT NULL,
  `updated_at` TIMESTAMP NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  INDEX `idx_order_id` (`order_id`),
  INDEX `idx_invoice_id` (`invoice_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**Flujo de datos (vía Observers, no manual en controller):**
1. `$order->payment_amount = X` → `$order->save()` → `OrderObserver::created()` → insert opm
2. `new Invoice()` → `$invoice->save()` → `InvoiceObserver::created()` → update opm.invoice_id
3. Cancelación → `$order->save()` → `OrderObserver::updated()` → update opm.status=0
4. Anulación factura → `$invoice->save()` → `InvoiceObserver::updated()` → update opm.status=0

**Nota retrocompatibilidad:** Órdenes históricas sin opm → COALESCE usa `orders.payment_method` + `i.invoice_total` en queries.

### WIP anterior (aún sin commitear)
- `app/Http/Controllers/Warehouse/WarehouseController.php` — lógica de ProductPack en `eliminarProductoRemision` (en prueba local)

### Feature: Anulación DIDO desde Nota Crédito y Bono Devolución (2026-04-28)
Ver detalle completo en `project_dido.md` y `proyectos/DIDO/integracion-siiel.md`.

**Modificados (sin commitear):**
- `app/Http/Controllers/Integraciones/DidoController.php` — `procesarAnulaciones` reescrito: limpia `var_dump`, búsqueda con `LIKE` escapado para tolerar consecutivos (`{idOrden}_n`), itera todas las filas, persiste por fila (`$data->save()` en vez de `update()` masivo), suma cantidad real anulada, agrega `Log::info|warning|error`.
- `app/Http/Controllers/Invoices/OrderController.php` — agrega `use Log` y `use Integraciones\DidoController`. Inserta llamado a DIDO en `notaCreditoProductFromOrder` (razón "Nota crédito - Pedido X - SKU Y") y en `createBonoDevoluicion` (razón "Bono devolución {code} - Pedido X - SKU Y"). Solo se invoca si `OrderProduct.products_model ∈ {eBook, e-book, E-book}` y `isbn IS NOT NULL`. Try/catch + Log; si DIDO falla, el bono/nota en SIIEL ya quedaron persistidos.

Mantiene contrato de retorno de `procesarAnulaciones` para no romper `AuthorizationsController` ni la ruta GET `anular/orden/dido/...`.

### Feature: Creación automática de usuarios editores por editorial (2026-04-28)
Ver detalle completo en `module_manufacturer_editor_users.md`.

Archivos nuevos/modificados:
- **Nuevos:** `app/Mail/Manufacturers/EditorUserCreatedMail.php`, `resources/views/emails/manufacturers/editorUserCreated.blade.php`
- **Modificados:** `app/Http/Controllers/Catalog/ManufacturerController.php`, `resources/views/catalog/manufacturers/fields.blade.php`, `resources/views/catalog/manufacturers/show.blade.php`, `routes/web/admin.php`

Estado: probado en local — funciona el alta automática, login y reenvío de credenciales. **Pendiente commit + deploy.**

Notas operativas:
- Usuarios 935 (Sebastian Nope) y 936 (Fabian Combita) en producción quedaron con doble hash durante las pruebas iniciales — usar el botón "Reenviar credenciales" en `show` para regenerarles password.
- En `store()` quedó comentada la llamada a `storeS3()` — verificar si es intencional o se debe restaurar antes de deployar.

## Pendiente de deploy (commitado en sebastian_dev, no mergeado a master)
- Commit `6520d7c` (2026-04-15, **5 días sin deployar — verificar si ya fue mergeado**): `feat: actualiza vistas de corte de ventas impreso y aprovisionamiento`
  - `resources/views/editor/corte_ventas_impreso.blade.php`
  - `resources/views/invoices/aprovisionamiento.blade.php`

## Equipo y asistentes
- **Sebastian Nope** (yo) — dev externo, implementación y bugs | asistente: NOPEMAN
- **Diego Acosta** — gerente transversal, acceso BD producción via `mia_siiel_db.py` | asistente: MIA
- Notificar a Diego antes de deployar, esperar 5-10 min

## Historial de fixes deployados
| Commit | Fecha | Descripción |
|---|---|---|
| `9989a19` | 2026-04-11 | Fix remisión entre bodegas no agrega inventario a bodega destino |
| `64a091d` | 2026-04-13 | Fix sincronización producto nuevo en VTEX (vtex:sps) |
| `8adaed4` | 2026-04-15 | Fix eliminar productos de remisiones al devolver |
| `6520d7c` | 2026-04-15 | Actualiza vistas corte_ventas_impreso y aprovisionamiento *(pendiente merge+deploy)* |
| `4a6530b` | 2026-04-15 | Fix rango inválido en export Excel A1:J1 → 1:1 (cherry-pick de `2e725b5` desde sebastian_dev) |
| `d7434b9` / `8bb2bd6` | 2026-04-17 | feat: Export CSV descatalogados en bodegas (StreamedResponse + chunk) |
| *(sin commit aún)* | 2026-04-17 | fix: picking remisión — inventarioHipertexto=0 al pickear + auto-descuento en enviarRemision |
| *(sin commit aún)* | 2026-04-20 | feat: Módulo gestión usuarios de bodega (warehouse_user CRUD) |
| *(sin commit aún)* | 2026-04-23 | fix: anulación sin factura creaba entrada TRANSITO falsa en products_location_stock |

### Feature: Integración Automatizada Buscalibre (2026-05-08) — PROBADO Y FUNCIONANDO

Flujo completo operativo: correos → OneDrive → pedido → Teams → correo al facturar.
Ver detalle completo en `module_buscalibre_integration.md`.

**Estado:** probado y FUNCIONANDO (incluye fix bug stock negativo multi-ISBN). Listo para deploy. SQLs ya ejecutados en BD local.

**Comandos:**
- `buscalibre:fetch-emails` — lee buzón de coordlogistica.ucl@hipertexto.com.co, sube CSV a OneDrive
- `buscalibre:process-orders` — procesa CSVs, crea pedidos, notifica Teams

**Scheduler:** ambos cada 30 min en ventanas 6:00-12:00 y 15:00-18:00 (America/Bogota)

**Hook en `OrderController::validateOrder()` línea ~1322:** envía correo de novedades al facturar órdenes Buscalibre.

**SQLs ejecutados:**
- `scripts/buscalibre_orders_table.sql` (incluye ALTER para `novedades_data`)
- `scripts/discounts_buscalibre_table.sql`
- `scripts/buscalibre_fetched_emails_table.sql`

**Fase 2 pendiente:** dashboard con gráficas + mover carpeta OneDrive a drive de Gregory para producción.

## SQL pendiente de aplicar en BD (sin migraciones)
```sql
-- Índice para export de productos descatalogados por bodega (evita timeout + filesort)
ALTER TABLE warehouse_products
  ADD INDEX idx_warehouse_estado_product (id_warehouse, estado, products_id);

-- Integración Buscalibre (2026-05-07) — ejecutar scripts/buscalibre_orders_table.sql y scripts/discounts_buscalibre_table.sql
```

---

## Navegación Obsidian

← [[HOME]] | [[proyectos/SIIEL_4/README|README SIIEL_4]]

**Módulos:** [[module_warehouse_remisions]] · [[module_siiel4_packs]] · [[module_promotions_management]] · [[module_order_payment_methods]] · [[module_buscalibre_integration]] · [[module_manufacturer_editor_users]]
**Integraciones:** [[amazon_integration_diagnosis]] · [[vtex_integration]] · [[module_promolibro_integration]] · [[module_mercadolibre_integration]]
**Skills:** [[skills_siiel_invoice_flow]] · [[skills_siiel_crud]] · [[skills_siiel_excel_exports]] · [[sql_optimization]]
**DevOps:** [[devops]] · [[feedback_deployment]] · [[cronjobs]]
