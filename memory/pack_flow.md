---
name: Pack Flow — Flujo end-to-end de productos pack
description: Ciclo completo de un producto pack: reserva, facturación, anulación, remisiones, duplicación y gotchas críticos
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Pack Flow — Productos Agrupados SIIEL_4

---

## Concepto

Un **pack** es una oferta comercial de Hipertexto (no del editor). Precio especial que agrupa N libros. El descuento lo absorbe Hipertexto; el editor recibe regalías por cada libro secundario a su PVP individual.

- `products.is_pack = 1`
- `products_pack(sku_principal, sku_secundario, estado)` — 1:N
- No hay cantidad por secundario: 1 pack = 1 unidad de cada secundario

---

## Tablas involucradas

| Tabla | Rol |
|---|---|
| `products` | `is_pack=1` marca el producto principal |
| `products_pack` | Relación principal→secundarios |
| `products_location_stock` | Posiciones físicas de los **secundarios** (no del principal) |
| `warehouse_products` | Stock por bodega — existe para principal Y secundarios |
| `warehouse_historial` | Kardex de movimientos |
| `report_sales_detail` | Regalías: filas de **secundarios** (no del principal) |
| `orders_products` | El pedido tiene el SKU del principal |
| `warehouse_transfers_detail` | Remisiones: products_id = sku_principal |

---

## Flujo de reserva

Al guardar pedido con un pack:
```
RUTA 1: InventoryService::reservePack($orderProduct)
  → itera secundarios de products_pack
  → descuenta stock de warehouse_products (bodega 1) por cada secundario
  → crea kardex tipo=8 (Reserva) por cada secundario

RUTA 2: OrderController.php:~1842 (flujo save() del pedido)
  → también descuenta stock del PACK MISMO (porque products_model='Libro')
  → crea kardex tipo=8 para el pack

⚠️ Hay duplicación intencional (legacy). NO eliminar la ruta 2 sin coordinar.
El kardex VENTA del pack en facturación balancea el kardex RESERVA de la ruta 2.
```

---

## Flujo de facturación (validateOrder)

**Patrón "expansión a secundarios"** — antes del foreach principal:

```php
$invoice_items = [];
foreach ($order_products as $op) {
    $productInfo = Product::where('products_id', $op->products_id)->first();
    if ($productInfo && $productInfo->is_pack) {
        $packOp = clone $op;
        $packOp->__skipReportSalesDetail = true; // skip reporte, mantiene kardex VENTA
        $invoice_items[] = $packOp;
        foreach (ProductPack::where('sku_principal', $op->products_id)->where('estado',1)->pluck('sku_secundario') as $sec_id) {
            $secOp = clone $op;
            $secOp->products_id = $sec_id; // mutar PK → lookups posteriores sobre secundario
            $invoice_items[] = $secOp;
        }
    } else {
        $invoice_items[] = $op;
    }
}
```

**Resultado por venta de 1 pack con 2 secundarios:**
- 1 kardex VENTA (tipo 6) sobre el pack (balancea reserva)
- 1 kardex VENTA (tipo 6) sobre secundario 1
- 1 kardex VENTA (tipo 6) sobre secundario 2
- 0 filas en `report_sales_detail` para el pack
- 1 fila en `report_sales_detail` para secundario 1 (con datos del secundario)
- 1 fila en `report_sales_detail` para secundario 2 (con datos del secundario)

---

## Flujo de anulación (processAnulationInvoiceAuthorization)

**Expansión condicional** — legacy vs post-fix:

```php
foreach ($order_products as $op) {
    if ($productInfo->is_pack) {
        // ¿Es legacy (facturado antes del 2026-04-30)?
        $existePackEnReporte = ReportSalesDetail::where('orders_products_id', $op->orders_products_id)
            ->where('products_id', $op->products_id)->first();

        if ($existePackEnReporte) {
            // Legacy: anular la fila del pack directamente
            $report_items[] = $op;
        } else {
            // Post-fix: expandir a secundarios y anular sus filas
            foreach ($secundarios as $sec_id) { ... $report_items[] = $secOp; }
        }
    } else {
        $report_items[] = $op;
    }
}
```

---

## Restauración de stock al anular

`InventoryService::restoreStockFromCancellation()` — ya soporta packs:
- Itera secundarios de `products_pack`
- Suma stock al warehouse_products de cada secundario
- Crea kardex tipo 9 (Anulación) por cada secundario

---

## Packs en remisiones

```
WarehouseDetalleEnvio.products_id = sku_principal (unidad lógica)
ProductLocationStock.products_id  = sku_secundario (posiciones físicas)

Picking (elegirPosicionProductoWarehouse):
  1. El picker selecciona posición de un SECUNDARIO
  2. $packRelacion = ProductPack::where('sku_secundario', $locat->products_id)->first()
  3. $detalleRemision = WarehouseDetalleEnvio WHERE products_id = sku_principal
  4. Decrementar inventarioHipertexto del principal: max(0, inv - $cantidad)
  5. historicoPicking del pack: forzar a 1

Auto-descuento en enviarRemision:
  1. Detectar si products_id es sku_principal (tiene secundarios)
  2. Si tiene → descontar de posiciones de CADA secundario
  3. Si no → flujo normal
```

---

## Packs en fichas (duplicación)

`WarehouseController::duplicarFicha()`:
1. Si `is_pack=1` → itera `pack_skus[]` del request
2. Valida existencia de cada SKU secundario en `products`
3. Verifica que no coincidan con el nuevo SKU principal
4. Inserta filas en `products_pack` con `sku_principal = nuevo_products_id`

La vista `actualizar_duplicar_siiel.blade.php` precarga SKUs del pack original en modo `tipoVista='duplicar'` vía `$packsAsociados`.

---

## Packs en Buscalibre

`expandPack()` existe en `InventoryMatcherService` pero **no se llama** — los pedidos de Buscalibre no incluyen packs. Código preparado para futuro.

---

## Gotchas críticos de packs

### 1. `orders_products_id` ambiguo en post-fix
Los secundarios virtuales clonan el `orders_products_id` del pack. Varias filas en `report_sales_detail` comparten ese ID. **Filtrar SIEMPRE también por `products_id`:**
```php
ReportSalesDetail::where('orders_products_id', $id)->where('products_id', $secId)->first();
```

### 2. Cantidad por secundario = cantidad del pack
`products_pack` no tiene campo cantidad. Si el pedido es de 2 packs, cada secundario factura 2 unidades.

### 3. `$prefix` siempre es `PEXTE` en validateOrder
Líneas 661-662 hardcoded. Las ramas PICON/PCLMX/PCLIB/PTPUAM existen en código pero no se disparan para packs hoy.

### 4. `clone $op` en Eloquent es shallow copy
Atributos dinámicos como `__skipReportSalesDetail` van via `__set` en `$attributes`. `isset()`/`empty()` funcionan correctamente via `__isset`.

### 5. Compatibilidad legacy en anulación
Facturas creadas antes de 2026-04-30 tienen 1 fila pack en `report_sales_detail`. La anulación las detecta por presencia y las procesa directamente (no expande secundarios).

---

## Quick refs

```sql
-- Identificar packs
SELECT products_id, products_name FROM products WHERE is_pack = 1;

-- Secundarios de un pack
SELECT sku_secundario FROM products_pack WHERE sku_principal = X AND estado = 1;

-- Posiciones disponibles de un secundario (para picking)
SELECT * FROM products_location_stock 
WHERE products_id = Y AND loc_cod != 'TRANSITO';

-- Verificar si hay reporte legacy del pack (para lógica de anulación)
SELECT * FROM report_sales_detail 
WHERE orders_products_id = Z AND products_id = X_PRINCIPAL;
```
