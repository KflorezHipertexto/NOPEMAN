# Promotions Management — SIIEL_4

**Namespace:** `App\Entities\Marketing\` | **Controller:** `Marketing\PromotionsManagementController`
**Estado al 2026-05-11:** store/audit/apply implementados. `disable()` pendiente ~10 líneas.

---

## PURPOSE

Motor de descuentos que resta puntos del porcentaje del editor (`manufacturers.percentage`) al facturar libros impresos, según campañas comerciales configuradas por el equipo de ventas.

Ej: editor cobra 60% → promo 10% → editor cobra 50% en esa venta. El porcentaje efectivo queda en `report_sales_detail.porcentaje_editorial`.

---

## CONTEXT

- **Proyecto:** SIIEL_4 (`c:/laragon/www/siiel_4`)
- **Stack:** Laravel 7, PHP 7.4, MariaDB, Blade + Bootstrap 4 + jQuery
- **Módulo hermano:** `validateOrder()` en `OrderController` — punto de aplicación real
- **Restricción:** sin AJAX. Sin edición. Solo crear y desactivar.
- **Namespace decisión:** `App\Entities\Marketing\` porque `App\Entities\Catalog\Promotion` ya existe como scaffolding huérfano vacío — no tocar

---

## BUSINESS LOGIC

- Solo aplica a libros **impresos** (rama `else` de validateOrder — NO PICON)
- Resta del porcentaje: `max(0, porcentaje - promo.percentage)` — mínimo 0%
- SKUs excluidos (`is_excluded=1`): no reciben descuento aunque su editorial esté en la promo
- Un mismo SKU puede estar incluido en una promo y excluido de otra — son independientes
- En empate de promos aplicables: gana la de **mayor percentage**
- Campaña con mismo nombre → rechazada (UNIQUE constraint + validación en store)
- `report_sales_detail.observacion_edicion` guarda el `campaign_name` aplicado (campo existente, sin ALTER)
- `porcentaje_editorial` se guarda EFECTIVO (post-descuento), no el original

---

## ARCHITECTURE

```
promotions               ← campaña con fechas, tipo, porcentaje
  ├── promotion_editorials  ← qué manufacturers aplican (type=editorial|mixto)
  └── promotion_skus        ← qué SKUs incluidos o excluidos (type=skus|mixto)

Promotion::getApplicableFor($productId, $manufacturerId)
  → 2 queries fijas (pluck excludedFromIds + whereExists)
  → retorna Promotion|null (la de mayor percentage)

validateOrder() → rama else → sobrescribe $porcentaje → $valorTotalFac usa el efectivo
```

**Tipos de campaña:**
| type | Aplica a |
|---|---|
| `editorial` | Todos los SKUs de los manufacturers vinculados |
| `skus` | Solo los SKUs incluidos explícitamente |
| `mixto` | Manufacturers + SKUs incluidos, con SKUs excluidos |

---

## FLOW

### Crear campaña (store)
```
POST /promotions-management
  1. Validación inline condicional por type
  2. Si type=skus|mixto → import Excel server-side (PromotionSkusImport)
     → ToCollection + WithStartRow(2) + SkipsEmptyRows
  3. Validar existencia de cada SKU en products.products_id
  4. Dedup de SKUs del Excel
  5. Detectar overlap incluidos/excluidos (mismo SKU no puede ser los dos)
  6. DB::transaction() → INSERT promotions → INSERT promotion_editorials[] → INSERT promotion_skus[]
  7. huellas(userId, 'Crear', campaign_name, 'store', 1, 'Promociones')
  8. Redirect con flash success
```

### Aplicar al facturar (validateOrder)
```php
// En OrderController::validateOrder(), rama else, ANTES de $valorTotalFac:
$promo = Promotion::getApplicableFor($op->products_id, $existeProducto->manufacturers_id);
if ($promo) {
    $porcentaje = max(0, $porcentaje - $promo->percentage);
    $promoCampaign = $promo->campaign_name;
}
$valorTotalFac = $op->products_quantity * $pvp;
$totalEditorial = ($valorTotalFac * $porcentaje) / 100;
// ...al insertar report_sales_detail:
$reportDetail->observacion_edicion = $promoCampaign;
```

### Desactivar (disable — pendiente)
```php
Promotion::findOrFail($id)->update(['is_active' => 0]);
huellas(..., 'Desactivar', ..., 'Promociones');
redirect()->route('promotions.management.index')->with('success', '...');
```

---

## DEBUGGING

**Promo no aplica al facturar:**
```php
// Tinker — verificar qué retorna getApplicableFor
Promotion::getApplicableFor($productId, $manufacturerId);
// null → verificar: ¿is_active=1? ¿fechas vigentes? ¿SKU excluido? ¿manufacturer vinculado?
```

**Porcentaje incorrecto en report_sales_detail:**
```sql
SELECT rsd.products_id, rsd.porcentaje_editorial, rsd.observacion_edicion
FROM report_sales_detail rsd
WHERE rsd.orders_id = X;
-- observacion_edicion debería tener el campaign_name
```

**Import Excel falla sin mensaje claro:**
- Verificar que la plantilla tiene columna `SKU` en fila 1 y datos desde fila 2
- Verificar que los valores son enteros (products_id), no strings con espacios

---

## COMMON FAILURES

| Falla | Causa | Fix |
|---|---|---|
| `ACCEPTED` sin descuento aplicado | Promo vencida o manufacturer no vinculado | `getApplicableFor` retorna null → revisar fechas y relaciones |
| SKU no aparece en reporte | `__skipReportSalesDetail` seteado (es pack) | El pack se salta; los secundarios sí tienen el descuento |
| Duplicate entry en campaign_name | Campaña ya existe | Mostrar error al usuario, no exception 500 |
| promo.percentage > manufacturers.percentage | Posible — max(0,...) corrige | Editor cobra 0%, nunca negativo |

---

## ANTI-PATTERNS

- Meter lógica de promociones en el controller en lugar de `Promotion::getApplicableFor()` estático
- Guardar el porcentaje ORIGINAL en el detalle — siempre guardar el EFECTIVO
- Usar AJAX en la UI de gestión — todo form POST tradicional (filosofía Sebastian)
- Crear endpoint `/data` para el DataTable — server-rendered
- Editar promociones — solo crear y desactivar

---

## PERFORMANCE

`getApplicableFor` usa 2 queries fijas sin N+1:
```php
// Query 1: pluck de IDs excluidos
PromotionSku::where('sku', $productId)->where('is_excluded', 1)->pluck('promotion_id');

// Query 2: whereExists correlacionado (no JOIN que pueda multiplicar)
->whereExists(fn($sub) => $sub->from('promotion_editorials as pe')
    ->whereColumn('pe.promotion_id', 'promotions.id')
    ->where('pe.manufacturer_id', $manufacturerId))
->orWhereExists(fn($sub) => $sub->from('promotion_skus as ps')
    ->whereColumn('ps.promotion_id', 'promotions.id')
    ->where('ps.sku', $productId)->where('ps.is_excluded', 0))
->orderByDesc('percentage')->first()
```

Índice clave en `promotion_skus`: `KEY promotion_skus_lookup_idx (sku, is_excluded)`.

---

## EDGE CASES

- **Pack con promo**: el pack tiene `__skipReportSalesDetail=true` → la promo NO aplica al pack. Aplica a los secundarios (que sí tienen su propio `getApplicableFor`).
- **Multi-promo mismo producto**: `orderByDesc('percentage')->first()` → gana la de mayor descuento.
- **SKU en promo A (excluido) y promo B (incluido)**: correcto — el `whereNotIn` excluye A pero no B.
- **Editorial con 0%**: `max(0, 0 - 10) = 0` → editor cobra 0%, la fila de reporte existe pero con 0.

---

## CHECKLIST

```
[ ] DDL aplicado en BD: promotions + promotion_editorials + promotion_skus
[ ] Rutas registradas (GET/POST/template/audit/disable) — template antes de {id}
[ ] store() commit con huellas()
[ ] getApplicableFor() retorna null cuando no aplica (no lanza exception)
[ ] validateOrder() rama else tiene la llamada antes de $valorTotalFac
[ ] observacion_edicion se guarda en report_sales_detail
[ ] No aplica en rama PICON
[ ] disable() implementado (único pendiente al 2026-05-11)
[ ] OrderController.php: Buscalibre (línea ~1322) y Promociones (línea ~868) no se pisan
```

---

## RELATED MODULES

- `OrderController::validateOrder()` — punto de aplicación, rama else ~líneas 868-965
- `report_sales_detail` — donde queda el porcentaje efectivo y campaign_name
- `manufacturers` — fuente del porcentaje base del editor
- `tracking_management` + `huellas()` — auditoría de acciones
- `PromotionsTemplateExport` — descarga plantilla Excel (Maatwebsite, header `FF00AEDD`)
- `feedback_siiel_simplicity.md` — filosofía anti-AJAX que rige la UI
- `skills_select2_bootstrap_modal.md` — Select2 en modal crear con editoriales

---

## REAL EXAMPLES

```sql
-- Campaña editorial vigente
SELECT p.*, COUNT(pe.id) as editorials, COUNT(ps.id) as skus
FROM promotions p
LEFT JOIN promotion_editorials pe ON pe.promotion_id = p.id
LEFT JOIN promotion_skus ps ON ps.promotion_id = p.id
WHERE p.is_active = 1 AND CURDATE() BETWEEN p.start_date AND p.end_date
GROUP BY p.id;

-- Verificar promo aplicada en una factura
SELECT rsd.products_id, rsd.porcentaje_editorial, rsd.observacion_edicion
FROM report_sales_detail rsd
WHERE rsd.orders_id = 456732
AND rsd.observacion_edicion IS NOT NULL;
```

```php
// Test manual en tinker
App\Entities\Marketing\Promotion::getApplicableFor(54, 30);
// Retorna Promotion{id:1, campaign_name:'Promo mayo', percentage:10} o null
```
