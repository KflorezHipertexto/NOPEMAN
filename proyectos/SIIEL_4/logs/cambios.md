# Log de Cambios — SIIEL_4

Registro de fixes, features e issues trabajados. Actualizar con cada cambio desplegado.

**Formato:**
```
## [TIPO] Titulo corto — YYYY-MM-DD
- **Rama:** fix/nombre o feature/nombre
- **Archivos:** lista de archivos modificados
- **Descripcion:** que se cambio y por que
- **Commit:** hash corto
- **Estado:** Local / Pusheado / Desplegado / Rollback
```

---

## Historial

### [FIX] Packs reportaban al editor del pack (no a editores de secundarios) en facturación y anulación — 2026-04-30
- **Archivos:**
  - `app/Http/Controllers/Invoices/OrderController.php` (`validateOrder`)
  - `app/Http/Controllers/Auth/AuthorizationsController.php` (`processAnulationInvoiceAuthorization`)
- **Causa:** Al facturar un pack (ej. `products_id=429526` "Test de pack" con secundarios 54 y 55), el sistema insertaba en `report_sales_detail` UNA fila con `products_id=PACK`, `id_editorial=editorial del pack`, `precio_unitario=PVP del pack`. Pero el pack es una oferta de Hipertexto: el editor real (PLANETA, etc.) debe recibir regalías por cada libro real (secundarios), no por la oferta agrupada. Mismo problema en anulación: solo se anulaba la fila del pack, no las de los secundarios (post-fix).
- **Fix:**
  - `validateOrder`: antes del `foreach($order_products)`, expandir packs a `$invoice_items` = [pack original con flag `__skipReportSalesDetail` + un item virtual por cada `sku_secundario`]. El cuerpo del loop usa `$op->products_id`, así que al cambiarlo al secundario los lookups (`WarehouseProducts`, `Manufacturer`, PVP) ya operan sobre el secundario. Para el pack original con flag, se mantiene el kardex VENTA tipo 6 (balancea su reserva preexistente) pero se omite la inserción a `report_sales_detail`.
  - `processAnulationInvoiceAuthorization`: expansión condicional. Si existe fila legacy del pack en `report_sales_detail` (factura pre-fix), procesar el pack tal cual. Si NO existe (factura post-fix), expandir a secundarios. Filtro extra `where('products_id', $op->products_id)` en el find por `orders_products_id` para evitar ambigüedad cuando hay N filas con mismo `orders_products_id` (clonado).
- **No tocado:** `InventoryService.php` (reserva/restauración de packs ya correcto), reserva paralela del pack en `OrderController.php:~1842`, prefijos PICON/PCLMX/PTPUAM (sólo PEXTE se usa hoy).
- **Estado:** Local — pendiente prueba con pedido legacy y pedido post-fix antes de pushear

---

### [FIX] updateProduct nunca modifica LinkId + createProduct corrige reintento — 2026-04-13
- **Archivo:** `app/Integrations/Vtex/VtexHandler.php` líneas 796-819
- **Causa:** 3 bugs encadenados:
  1. Loop de reintento usaba `$linkId` crudo (con espacios/tildes) en vez de `$linkidAux` (slug) → VTEX seguía rechazando con el mismo error
  2. Guardado de `url_vtex` en BD estaba comentado → la BD local nunca registraba la URL usada → próximas ejecuciones repetían el conflicto
  3. Si VTEX devuelve "same RefId" el producto ya existe en VTEX pero `getProductVtex` retorna null (bug anterior) → se intenta crear indefinidamente
- **Fix:**
  - `$linkId . "-" . $i` → `$linkidAux . "-" . $i` en el loop de reintento
  - Descomentado y corregido el guardado de `url_vtex` al finalizar creación exitosa
- **Commit:** `aa80a5f`
- **Estado:** Desplegado en producción ✓ — 2026-04-13 17:55

---

### [FIX] Producto VTEX no se crea ni sincroniza en vtex:sps — 2026-04-13
- **Archivo:** `app/Console/Commands/Marketplace/Vtex/VtexStockPriceStatus.php` líneas 181-203
- **Causa:** 3 bugs encadenados:
  1. `getProductVtex()` retorna `null` cuando VTEX devuelve texto plano (no JSON) para producto no encontrado. La comparación `null == "Product not found..."` era `false` → `createProduct()` nunca se llamaba.
  2. Variable `$errorMessage` indefinida en `preg_match()` → debía ser `$vtex_product_existe`.
  3. `$productIdVtex` podía quedar indefinida si ninguna rama del if/else la asignaba → `crearSkuVtexNew()` recibía null.
- **Fix:**
  - Condición cambiada a `is_null($vtex_product_existe) || $vtex_product_existe == $mensajeProduct`
  - `$errorMessage` → `$vtex_product_existe` en `preg_match()`
  - Guard `if (!isset($productIdVtex)) { $productIdVtex = $product->products_id; }` antes de `getSkuByRefId()`
  - `is_string()` check en los `str_contains()` para evitar TypeError si llega objeto
- **Commit:** `64a091d` (sebastian_dev) → `7a337df` (master)
- **Estado:** Desplegado en producción ✓ — 2026-04-13 17:36

---

### [FIX] Remisión entre bodegas no agrega inventario a bodega destino — 2026-04-11
- **Archivo:** `app/Http/Controllers/Warehouse/WarehouseController.php` línea 187
- **Causa:** `actualizarInventario()` retornaba anticipadamente con `empty($libroBodega)` cuando el producto no existía en la bodega destino, impidiendo la creación del registro.
- **Fix:** `if((!isset($libroBodega) || empty($libroBodega)) && $tipoMovimiento != 1) return true;`
- **Commit:** `9989a19`
- **Estado:** Desplegado ✓

---

## WIP (En progreso — sin deployar)

### [WIP] ProductPack en eliminarProductoRemision — 2026-04-13
- **Archivo:** `app/Http/Controllers/Warehouse/WarehouseController.php`
- **Descripción:** Lógica para manejar packs de productos al eliminar un producto de una remisión. La devolución de inventario se realiza sobre cada SKU secundario del pack.
- **Estado:** En prueba local — sin commitear

---
_Agregar nuevas entradas al inicio del Historial (orden cronológico inverso)._
