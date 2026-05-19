---
name: SIIEL_4 — Módulo de Packs (productos agrupados)
description: Flujo end-to-end de productos pack en SIIEL_4: reserva, facturación, anulación, restauración stock, contrato con report_sales_detail y patrón de "expansión a secundarios"
type: project
originSessionId: 61b3dc85-cc32-4abc-94c1-a212b1f35053
---
## Concepto de pack en SIIEL_4

Un **pack** es una oferta comercial creada por Hipertexto (no por el proveedor/editor). El descuento del pack lo absorbe Hipertexto; el editor real (PLANETA, etc.) debe recibir regalías por cada **libro secundario** que compone el pack a su PVP individual, NO por el pack como entidad.

- Producto pack: `products.is_pack = 1`
- Tabla relación: `products_pack(id, sku_principal, sku_secundario, estado)` — 1:N implícito sin cantidad por secundario (cada secundario = 1 unidad por unidad de pack)
- Modelo: `App\Entities\Catalog\ProductPack` (tabla `products_pack`, sin timestamps)

## Flujo end-to-end (post-fix 2026-04-30)

### 1. Reserva (al guardar pedido)
Dos rutas concurrentes:
- `App\Services\InventoryService::reservePack($orderProduct)` — descuenta stock y crea kardex tipo 8 sobre **cada secundario** (correcto, lo mantenido).
- `OrderController.php:~1842` (flujo `save()` del pedido) — además, descuenta stock y crea kardex tipo 8 sobre el **pack mismo** porque su `products_model='Libro'` matchea. Esto es legacy/duplicación; **NO eliminar** sin coordinar (el kardex VENTA del pack lo balancea).

### 2. Facturación (`OrderController::validateOrder`)
Patrón **expansión a secundarios** antes del foreach:
```php
$invoice_items = [];
foreach ($order_products as $op) {
    $productInfo = Product::where('products_id', $op->products_id)->first();
    if ($productInfo && $productInfo->is_pack) {
        $packOp = clone $op;
        $packOp->__skipReportSalesDetail = true;     // skip report_sales_detail, mantiene kardex VENTA
        $invoice_items[] = $packOp;
        foreach (ProductPack::where('sku_principal', $op->products_id)->where('estado',1)->pluck('sku_secundario') as $sec_id) {
            $secOp = clone $op;
            $secOp->products_id = $sec_id;            // mutar PK; lookups posteriores operan sobre secundario
            $invoice_items[] = $secOp;
        }
    } else {
        $invoice_items[] = $op;
    }
}
```
Loop principal usa `$invoice_items`. Inserción a `report_sales_detail` envuelta en `if (empty($op->__skipReportSalesDetail))`. Kardex VENTA tipo 6 queda fuera de la guarda (siempre se ejecuta).

**Resultado por venta de 1 pack:**
- 1 fila kardex VENTA sobre el pack (tipo 6) — preserva balance con su reserva
- 1 fila kardex VENTA sobre cada secundario (tipo 6)
- 0 filas en `report_sales_detail` para el pack
- 1 fila por secundario en `report_sales_detail` con `id_editorial`/`precio_unitario`/`valor_total` del SECUNDARIO

### 3. Anulación (`AuthorizationsController::processAnulationInvoiceAuthorization`)
**Expansión CONDICIONAL** según si la factura es legacy o post-fix:
```php
foreach ($order_products as $op) {
    if ($productInfo->is_pack) {
        $existePackEnReporte = ReportSalesDetail::where('orders_products_id', $op->orders_products_id)
            ->where('products_id', $op->products_id)->first();
        if ($existePackEnReporte) {
            $report_items[] = $op;                   // legacy: anular fila del pack
        } else {
            // post-fix: expandir a secundarios y anular sus filas
            foreach (secundarios as $sec_id) { ... $report_items[] = $secOp; }
        }
    } else { $report_items[] = $op; }
}
```
**Filtro adicional crítico** en el find: `ReportSalesDetail::where('orders_products_id', $op->orders_products_id)->where('products_id', $op->products_id)->first()` — porque los secundarios virtuales clonan el `orders_products_id` del pack y comparten ese ID en N filas.

### 4. Restauración de stock al anular
`App\Services\InventoryService::restoreStockFromCancellation()` — ya soporta packs nativamente (itera secundarios, suma stock y crea kardex tipo 9). Llamado desde `processAnulationInvoiceAuthorization` segundo foreach (línea ~396).

## Archivos clave

| Archivo | Responsabilidad |
|---|---|
| `app/Services/InventoryService.php` | reservePack / restorePack — kardex tipo 8/9 sobre secundarios |
| `app/Http/Controllers/Invoices/OrderController.php` `validateOrder()` | Facturación: expansión a secundarios para report_sales_detail + kardex VENTA tipo 6 |
| `app/Http/Controllers/Invoices/OrderController.php:~1842` | Reserva paralela del pack (legacy, no tocar) |
| `app/Http/Controllers/Auth/AuthorizationsController.php` `processAnulationInvoiceAuthorization()` | Anulación con expansión condicional legacy/post-fix |
| `app/Entities/Catalog/ProductPack.php` | Modelo ligero (`products_pack`, sin timestamps) |

## Tablas afectadas
- `warehouse_historial` (kardex): tipos 6=VENTA factura, 8=Reserva, 9=Anulación
- `report_sales_detail` (regalía editor): `id_editorial`, `precio_unitario`, `valor_total`, `orders_products_id`, `products_id`. Anulación marca `estado=0` o `estado_anulacion=1` + `id_report_sales_resta` apuntando al `report_sales` del mes actual.
- `report_sales` (acumulado mensual editor): `valor_total` y `valor_editorial` se decrementan al anular vía `actualizarReporteVentas()`

## Trampas / gotchas

- **`$prefix` siempre es `PEXTE`** en `validateOrder` (línea 661-662 hardcoded). Las ramas PICON/PCLMX/PCLIB/PTPUAM existen en código pero no se disparan hoy.
- **`orders_products_id` es ambiguo en post-fix**: secundarios virtuales lo clonan del pack → varias filas en `report_sales_detail` comparten ese ID. Filtrar SIEMPRE también por `products_id` en queries.
- **Reserva paralela del pack**: el flujo `save()` del pedido reserva el pack además de los secundarios (porque su products_model='Libro'). Se preserva el kardex VENTA del pack en facturación para no desbalancear.
- **Compatibilidad legacy**: facturas creadas antes del 2026-04-30 tienen 1 fila pack en `report_sales_detail`. La anulación las detecta por presencia y las procesa por separado (no expande secundarios).
- **`clone $op` en Eloquent**: shallow copy. Atributos dinámicos como `__skipReportSalesDetail` se almacenan vía `__set` en `$attributes`. `isset()`/`empty()` funcionan correctamente vía `__isset`.
- **Cantidad por secundario = cantidad del pack**: tabla `products_pack` no tiene cantidad. Si el pedido es de 2 packs, cada secundario factura 2 unidades.

## Quick refs
- Ejemplo real: pack 429526 "Test de pack" con secundarios 54 y 55 (factura PEXTE-11180, pedido 456732, 2026-04-30)
- Para identificar packs en SQL: `SELECT * FROM products WHERE is_pack=1`
- Para listar secundarios de un pack: `SELECT sku_secundario FROM products_pack WHERE sku_principal=<id> AND estado=1`

## Duplicación de packs (cross-ref)

`WarehouseController::duplicarFicha()` replica los `products_pack` cuando recibe `is_pack=1` + `pack_skus[]`. La vista `actualizar_duplicar_siiel.blade.php` precarga los SKUs secundarios del pack original cuando `tipoVista=='duplicar'`, vía `$packsAsociados` que carga `vistaDuplicarActualizarFicha`. Detalle completo en `module_warehouse_product_sheets.md`.
