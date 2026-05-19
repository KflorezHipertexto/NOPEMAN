---
name: Flujo de facturación SIIEL_4 — dónde insertar descuentos/ajustes en validateOrder
description: Estructura del método validateOrder() en OrderController, ramas (PICON vs impresos), generación de ReportSalesDetail/ReportSales, y dónde meter lógica nueva (promociones, descuentos especiales, observaciones)
type: feedback
originSessionId: a4b8cac5-9fb1-436b-9379-2aba6c7abd79
---
`OrderController::validateOrder()` es el punto canónico donde SIIEL_4 genera los reportes de ventas que se le facturan al editor. Es el único lugar donde se materializa el porcentaje cobrado por libro vendido. Cualquier ajuste de tipo "descuento sobre el % editor", "campañas comerciales", "comisiones especiales", etc. debe insertarse acá.

## Estructura del método (al 6-may-2026, archivo en `app/Http/Controllers/Invoices/OrderController.php`)

Itera sobre `$op` (cada `orders_products` de la orden) y por cada producto que NO esté excluido (`empty($op->__skipReportSalesDetail)`) entra a un bloque grande con dos ramas:

- **Rama A (`if($prefix == 'PICON')`)**: catálogos virtuales / cursos. Líneas ~750-867. Lógica propia con `idEdit` hardcodeado y manejo de cursos virtuales. **NO mezclar lógica de impresos con esta rama.**
- **Rama B (`else`)**: libros impresos y catálogos por `prefix` distinto a PICON. Líneas ~868-965. **Aquí entra todo lo que es libro físico** (la validación de tipo está en la línea ~776, antes del bloque entero).

Dentro de cada rama:
1. Carga `Manufacturer` y calcula `$porcentaje`, `$pvp`, `$moneda`
2. Calcula `$valorTotalFac = $op->products_quantity * $pvp`
3. Calcula `$totalEditorial = ($valorTotalFac * $porcentaje) / 100` (o 0)
4. Inserta/actualiza `ReportSales` (corte mensual del editor — `valor_total` y `valor_editorial` se acumulan)
5. Inserta `ReportSalesDetail` (línea por producto facturado, FK al `ReportSales`)
6. Inserta `WarehouseHistorial` (kardex tipoMovimiento=6 = facturación)

Todo dentro de un `try/catch (\Throwable $th)` que loguea con `\Log::error('validateOrder report_sales_detail: ...')` y hace `continue` — un fallo en un producto NO rompe la factura, solo lo salta.

## Dónde meter ajustes al porcentaje del editor

**Regla:** Si el ajuste se aplica a TODO el cálculo (corte mensual + detalle + total), sobrescribir `$porcentaje` ANTES de calcular `$valorTotalFac`. Todo lo demás se deriva automáticamente sin tocar más código.

**Ejemplo (Promociones — implementado may-2026):**
```php
// Después de calcular $porcentaje, $pvp y antes de $valorTotalFac
$promoCampaign = null;
$promoApplied = \App\Entities\Marketing\Promotion::getApplicableFor(
    $op->products_id,
    $existeProducto->manufacturers_id
);
if ($promoApplied) {
    $porcentaje = max(0, $porcentaje - $promoApplied->percentage);
    $promoCampaign = $promoApplied->campaign_name;
}

$valorTotalFac = $op->products_quantity * $pvp;
// ...resto sin cambios
```

**Patrón:** **EFECTIVO sobre ORIGINAL**. No guardar ambos en columnas distintas — el corte mensual y el detalle quedan consistentes con el efectivo. El "qué se ajustó" va a un campo de texto (`observacion_edicion`).

## Campo `observacion_edicion` — uso reutilizable

`report_sales_detail.observacion_edicion` (VARCHAR existente) es el campo canónico para anotar cualquier razón de ajuste sobre el porcentaje del editor en una venta:
- Promociones → guardar `campaign_name`
- Descuentos negociados (futuro) → guardar identificador del acuerdo
- Comisiones especiales → guardar tipo

No requiere ALTER TABLE. Si en una línea no aplica nada, queda `null`.

## Trampa importante: SKU = `products_id`, NO `products_isxn`

En SIIEL_4, la "PK lógica" de un producto es `products.products_id` (entero, no auto-increment). El `products_isxn` (ISBN) es información catalográfica que se muestra al usuario pero no se usa como join key. Cuando una tabla nueva guarda "el SKU del producto" en una columna VARCHAR (ej: `promotion_skus.sku`), guarda **`products_id`**, no ISBN. JOINs con `products` deben ser sobre `products_id`.

## Patrón "método estático en modelo para regla cross-cutting"

Cuando una regla de negocio se aplica desde varios flujos (validateOrder, otros controllers, comandos, jobs), encapsularla como método estático del modelo del dominio — NO en el controller, NO en un service nuevo.

**Ejemplo:** `Promotion::getApplicableFor($productId, $manufacturerId)` retorna `Promotion|null`.

Ventajas:
- Llamable desde cualquier flujo sin DI
- Lógica vive en el dominio (Marketing\Promotion sabe cuándo aplica)
- Performance: usar `whereExists` con subqueries correlacionados → 1-2 queries fijos (NO N+1)
- Testeable como estático

Anti-patrón a evitar: meter la regla en el controller con un private method y replicarla en cada lugar que la use.

## Excluir items del flujo

- `op->__skipReportSalesDetail` (flag custom en runtime) — si está seteado, el `op` NO entra al bloque entero. Útil para items que ya tienen su detalle (re-facturación, ajustes, etc.). Cualquier descuento/promo/regla NO se aplica a esos items.
