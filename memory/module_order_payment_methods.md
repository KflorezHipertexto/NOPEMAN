---
name: Módulo order_payment_methods — Pagos Mixtos
description: Arquitectura, archivos, flujo de datos y SQL del módulo de pagos mixtos en SIIEL_4
type: project
originSessionId: 4d9315e6-5a82-4621-ae02-4736693a96e0
---
## Propósito
Registrar y reportar correctamente órdenes con dos métodos de pago (ej. Efectivo + Voucher), incluyendo el monto real de cada método.

## Tabla `order_payment_methods`
```sql
CREATE TABLE `order_payment_methods` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `order_id` INT NOT NULL,
  `invoice_id` INT NULL DEFAULT NULL,
  `payment_method` VARCHAR(100) NOT NULL,
  `amount` DECIMAL(15,2) NOT NULL DEFAULT 0.00,
  `is_secondary` TINYINT(1) NOT NULL DEFAULT 0,   -- 0=primario, 1=secundario
  `status` TINYINT(1) NOT NULL DEFAULT 1,          -- 1=activo, 0=anulado
  `created_at` TIMESTAMP NULL DEFAULT NULL,
  `updated_at` TIMESTAMP NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  INDEX `idx_order_id` (`order_id`),
  INDEX `idx_invoice_id` (`invoice_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```
**Estado:** pendiente de que Diego la cree en producción.

## Archivos del módulo

| Archivo | Rol |
|---------|-----|
| `app/Entities/Invoices/OrderPaymentMethod.php` | Model Eloquent |
| `app/Observers/OrderObserver.php` | Insert al crear orden; status=0 al cancelar |
| `app/Observers/InvoiceObserver.php` | Asocia invoice_id al facturar; status=0 al anular |
| `app/Providers/AppServiceProvider.php` | Registra ambos observers |
| `app/Entities/Invoices/Order.php` | Propiedades PHP `$payment_amount`, `$second_payment_amount` |

## Cómo pasan los montos al Observer
El controller setea propiedades PHP (no columnas BD) ANTES del save:
```php
$order->payment_amount = (float) $request->input('payment_amount_1');
$order->second_payment_amount = (float) $request->input('payment_amount_2');
$order->save(); // → dispara OrderObserver::created()
```
El Observer actúa solo si `$order->payment_amount !== null` (guard que evita insertar para otras creaciones de Order).

## Flujo completo
```
1. generarOrdenWarehouse() → payment_amount seteado → OrderObserver::created() → INSERT opm
2. createInvoice()         → Invoice saved          → InvoiceObserver::created() → UPDATE opm.invoice_id
3. cancelOrder()           → orders_status=6        → OrderObserver::updated()   → UPDATE opm.status=0
4. Anulación factura       → annulation_approved_by → InvoiceObserver::updated() → UPDATE opm.status=0
```

## Reporte — informeVentasBodega()
- `$metodosPago` (resumen por método): FROM opm JOIN orders JOIN invoices WHERE opm.status=1, GROUP BY opm.payment_method
- `$ordenes` (detalle): LEFT JOIN opm, GROUP BY (orders.id, i.status, opm.id) → una fila por método por orden
- `$ordenesIncompletas`: igual, sin filtro opm.status
- COALESCE retrocompatible: `COALESCE(opm.payment_method, orders.payment_method)` y `COALESCE(opm.amount, i.invoice_total)`

## Formularios con UI de pagos mixtos
Ambos formularios de creación de órdenes en bodega usan la misma UI y el mismo route `order.create.warehouse`:

| Formulario | Bodega |
|-----------|--------|
| `resources/views/inventory/warehouse/create_orders.blade.php` | Bodega estándar |
| `resources/views/inventory/warehouse/create_orders_global.blade.php` | Bodega global (usa datos de `$warehouseActual`) |

Ambos tienen:
- `id="formOrdenWarehouse"` en el `<form>`
- Doble select `payment_method` + `second_payment_method` con inputs de monto
- Widget `#calculadora-pagos` (faltante/cambio en tiempo real)
- JS: `actualizarSelectPago2()`, `actualizarMonto2()`, `calcularPagos()`, `formatCOP()`
- Validación en submit (métodos distintos, monto suficiente)

## Reporte de Facturación — newSalesReport() y excelSalesReport()
**Archivo:** `app/Http/Controllers/Accounting/ReportsController.php`
**Ruta:** `reporte-de-venta-siiel`

Ambos métodos tienen LEFT JOIN a opm y 3 nuevas columnas:
```php
->leftJoin('order_payment_methods as opm', function($join) {
    $join->on('opm.order_id', '=', 'o.id')
         ->where('opm.status', 1);
})
// En SELECT:
'o.second_payment_method',
DB::raw('CASE WHEN opm.is_secondary = 0 THEN opm.amount ELSE NULL END as opm_amount_primary'),
DB::raw('CASE WHEN opm.is_secondary = 1 THEN opm.amount ELSE NULL END as opm_amount_secondary'),
```

**Comportamiento:** El LEFT JOIN SIN filtro por is_secondary multiplica filas para órdenes con 2 métodos de pago → 2 filas por producto (una con primary, otra con secondary). Para órdenes sin opm → 1 fila con NULLs.

**No tocar:** `excelSalesReportMx()` es una función separada para facturas MX — NO agregar el mismo JOIN ahí.

## ExcelReportInvoice — columnas extendidas
**Archivo:** `app/Exports/Accounting/ExcelReportInvoice.php`

Columnas nuevas (posiciones 39–41, letras AM–AO):
- `Segundo Método Pago` → `second_payment_method`
- `Total Método Pago 1` → `opm_amount_primary` (is_secondary=0)
- `Total Método Pago 2` → `opm_amount_secondary` (is_secondary=1)

`rowRango` actualizado: `'AL'` → `'AO'`. Header style range: `A1:AL1` → `A1:AO1`.

## Módulo Caja del Día

**Tablas:** `warehouse_cajas` + `warehouse_caja_movimientos`
**Modelos:** `app/Entities/Inventory/WarehouseCaja.php`, `app/Entities/Inventory/WarehouseCajaMovimiento.php`
**Controller:** 5 métodos en WarehouseController: `cajaDia`, `storeCaja`, `showCaja`, `addMovimientoCaja`, `closeCaja`
**Rutas** (admin.php):
```
GET  warehouse/caja              → warehouse.caja.dia
POST warehouse/caja              → warehouse.caja.store
GET  warehouse/caja/{id}         → warehouse.caja.detalle
POST warehouse/caja/{id}/movimiento → warehouse.caja.movimiento
PATCH warehouse/caja/{id}/close  → warehouse.caja.close
```
**Integración con órdenes:** `generarOrdenWarehouse()` lee `caja_id` del request. Si el método de pago es "Efectivo" → crea movimiento `venta`. Si hay `payment_change` → crea movimiento `egreso` (cambio dado).

**SQL pendiente (Diego):** — ver DDL completo en `project_siiel4.md`. Nota: `warehouse_caja_movimientos` requiere columna `status TINYINT(1) NOT NULL DEFAULT 1`.

---

## Vista ver_orden_warehouse — observaciones de pago
**Archivo:** `resources/views/inventory/warehouse/ver_orden_warehouse.blade.php`
**Controller:** `WarehouseController::verOrderWarehouse()`

El controller ahora carga `$orderPayments` (Collection indexada por `is_secondary`):
```php
$orderPayments = OrderPaymentMethod::where('order_id', $ordenSiiel->id)
    ->where('status', 1)
    ->orderBy('is_secondary')
    ->get()
    ->keyBy('is_secondary');
```

La vista muestra:
- `Obs. pago 1` → `$orderPayments->get(0)->observation` — solo si existe y no está vacía
- `Obs. pago 2` → `$orderPayments->get(1)->observation` — solo si existe y no está vacía
- `pay_information` renombrado de "Observaciones" a "Observación" (general de la orden)
- Retrocompatible: órdenes sin opm no muestran las filas adicionales

## También pendiente: columna orders.second_payment_method
```sql
ALTER TABLE orders ADD COLUMN second_payment_method VARCHAR(100) NULL AFTER payment_method;
```
Sin esta columna, Eloquent intenta guardarla y puede fallar (columna en `$fillable` pero no en BD).
