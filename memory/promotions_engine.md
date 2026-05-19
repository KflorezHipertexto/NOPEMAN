---
name: Promotions Engine — Central de Promociones SIIEL_4
description: Motor de promociones con canales: arquitectura, tablas, lógica de aplicación al facturar, reglas de negocio. Estado 13-may-2026.
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Central de Promociones SIIEL_4

---

## Estado al 13-may-2026

| Componente | Estado |
|---|---|
| Frontend (lista, modales, filtros, canal) | ✅ Completo |
| Backend store() con validación e import Excel | ✅ Completo |
| Backend audit($id) — vista detalle | ✅ Completo |
| Aplicación al facturar (validateOrder) con canal | ✅ Completo |
| Feature canales (VTEX/ML/B2B/Catálogo/Todos) | ✅ Completo |
| `disable($id)` | ⏳ Pendiente (~10 líneas) |
| DDL tablas + columna channel | ⏳ Pendiente aplicar en BD (Diego) |
| Deploy | Pendiente — junto con Buscalibre |

**DDL pendiente (2 scripts):**
- `scripts/promotions_tables.sql` — tablas base (promotions, promotion_editorials, promotion_skus)
- `scripts/promotions_channel.sql` — `ALTER TABLE promotions ADD COLUMN channel VARCHAR(50) NOT NULL DEFAULT 'all'`

---

## Propósito

Descuenta puntos del porcentaje del editor (`manufacturers.percentage`) al facturar libros impresos, según campañas configuradas por equipo comercial. Ej: manufacturer con 60% + promoción 10% → editor cobra 50% en esa venta.

---

## Tablas

```sql
CREATE TABLE `promotions` (
    `id`            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `campaign_name` VARCHAR(255) NOT NULL,
    `type`          ENUM('editorial','skus','mixto') NOT NULL,
    `percentage`    TINYINT UNSIGNED NOT NULL,
    `start_date`    DATE NOT NULL,
    `end_date`      DATE NOT NULL,
    `is_active`     TINYINT(1) NOT NULL DEFAULT 1,
    `created_by`    INT UNSIGNED NOT NULL,
    `created_at`    TIMESTAMP NULL,
    `updated_at`    TIMESTAMP NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `promotions_campaign_name_unique` (`campaign_name`),
    KEY `promotions_vigencia_idx` (`is_active`, `start_date`, `end_date`),
    CONSTRAINT `fk_promotions_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_unicode_ci;

CREATE TABLE `promotion_editorials` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `promotion_id` INT UNSIGNED NOT NULL,
    `manufacturer_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `promotion_editorials_pair_unique` (`promotion_id`,`manufacturer_id`),
    CONSTRAINT `fk_promo_editorials_promotion` FOREIGN KEY (`promotion_id`) REFERENCES `promotions`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_promo_editorials_manufacturer` FOREIGN KEY (`manufacturer_id`) REFERENCES `manufacturers`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_unicode_ci;

CREATE TABLE `promotion_skus` (
    `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `promotion_id` INT UNSIGNED NOT NULL,
    `sku` VARCHAR(100) NOT NULL,
    `is_excluded` TINYINT(1) NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    UNIQUE KEY `promotion_skus_unique` (`promotion_id`,`sku`,`is_excluded`),
    KEY `promotion_skus_lookup_idx` (`sku`,`is_excluded`),
    CONSTRAINT `fk_promo_skus_promotion` FOREIGN KEY (`promotion_id`) REFERENCES `promotions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_unicode_ci;
```

---

## Namespace de archivos

**Namespace `App\Entities\Marketing\`** (NO en Catalog — `App\Entities\Catalog\Promotion` ya existe como scaffolding huérfano):
- `app/Entities/Marketing/Promotion.php`
- `app/Entities/Marketing/PromotionEditorial.php`
- `app/Entities/Marketing/PromotionSku.php`
- `app/Http/Controllers/Marketing/PromotionsManagementController.php`
- `app/Exports/Marketing/PromotionsTemplateExport.php`

---

## Rutas (admin.php)

```php
// En grupo auth + can:view_admin:
GET  /promotions-management              → index
GET  /promotions-management/data         → data (placeholder — no usado tras refactor)
GET  /promotions-management/template     → template (descarga Excel)
POST /promotions-management              → store
GET  /promotions-management/{id}/audit  → audit (vista detalle)
POST /promotions-management/{id}/disable → disable (sub-grupo role:Super Admin|Administrador|Facturacion)
```

**IMPORTANTE:** `/template` debe estar registrada ANTES de `/{id}/audit` — de lo contrario Laravel interpreta `template` como un ID.

---

## Reglas de negocio

- Solo aplica a libros impresos (flujo `else` de validateOrder — NO PICON)
- Resta del porcentaje: `max(0, porcentaje - promo.percentage)` — mínimo 0%
- SKUs excluidos (`is_excluded=1`): no reciben descuento aunque el manufacturer esté en la promo
- Campaña guardada en `report_sales_detail.observacion_edicion` (campo existente, sin ALTER TABLE)
- Sin edición — solo crear y desactivar
- En empate de promos: gana la de **mayor `percentage`**
- Campaña con mismo nombre → rechazada (UNIQUE constraint + validación en store)

---

## `Promotion::getApplicableFor($productId, $manufacturerId)` — Lógica central

```php
public static function getApplicableFor(int $productId, int $manufacturerId): ?self
{
    // 1. Obtener SKUs excluidos de todas las promos vigentes
    $excludedFromIds = PromotionSku::where('sku', $productId)
        ->where('is_excluded', 1)
        ->pluck('promotion_id');

    // 2. Buscar promo aplicable (mayor descuento)
    return static::vigentes()
        ->whereNotIn('id', $excludedFromIds)
        ->where(function ($q) use ($productId, $manufacturerId) {
            $q->whereExists(function ($sub) use ($manufacturerId) {
                $sub->from('promotion_editorials as pe')
                    ->whereColumn('pe.promotion_id', 'promotions.id')
                    ->where('pe.manufacturer_id', $manufacturerId);
            })->orWhereExists(function ($sub) use ($productId) {
                $sub->from('promotion_skus as ps')
                    ->whereColumn('ps.promotion_id', 'promotions.id')
                    ->where('ps.sku', $productId)
                    ->where('ps.is_excluded', 0);
            });
        })
        ->orderByDesc('percentage')
        ->first();
}
```

**Scope `vigentes`:** `is_active=1 AND start_date <= TODAY AND end_date >= TODAY`.

---

## Aplicación al facturar (validateOrder)

```php
// En OrderController::validateOrder(), rama ELSE, ANTES de calcular $valorTotalFac:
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
$totalEditorial = ($valorTotalFac * $porcentaje) / 100;

// Más adelante, al insertar en report_sales_detail:
$reportDetail->observacion_edicion = $promoCampaign; // null si no aplica promo
```

---

## store() — Validaciones y lógica

1. Validación inline por type: `required_if:type,editorial`, etc.
2. Si `type=skus` o `mixto`: import Excel server-side (`PromotionSkusImport` con `ToCollection + WithStartRow(2) + SkipsEmptyRows`)
3. Validar existencia de cada SKU en `products.products_id`
4. Dedup de SKUs del Excel
5. Detectar overlap incluidos/excluidos (mismo SKU no puede ser los dos)
6. Todo en `DB::transaction()`
7. Al final: `$promotion->huellas(...)` — auditoría en `tracking_management` proceso='Promociones'

---

## disable($id) — Implementación pendiente

```php
public function disable($id)
{
    $promotion = Promotion::findOrFail($id);
    $promotion->update(['is_active' => 0]);
    
    // Auditoría
    $this->huellas(
        auth()->id(),
        'Desactivar',
        "Campaña: {$promotion->campaign_name}",
        'disable',
        0,
        'Promociones'
    );
    
    return redirect()->route('promotions.management.index')
        ->with('success', 'Promoción desactivada correctamente.');
}
```

---

## Advertencia de deploy

`OrderController.php` es tocado por **dos módulos** al mismo tiempo:
- **Buscalibre** en `validateOrder()` línea ~1322
- **Promociones** en `validateOrder()` rama else ~líneas 868-965

Verificar que los cambios no se pisen antes de hacer el commit conjunto.

---

## UI (filosofía anti-AJAX)

- Filtros: form GET con query params
- Tabla: server-rendered @foreach + DataTables client-side
- Modal Crear: static, con Select2 editoriales (pre-renderizadas, sin AJAX search)
- Modal Desactivar: data-* attributes + form POST tradicional
- Sin endpoint `/data`, sin AJAX, sin SheetJS cliente

### Select2 en modal crear (patrón obligatorio)
```js
$('#select-editoriales').select2({
    dropdownParent: $('#modalCrear'),
    width: '100%'
});

$(document).on('select2:open', function () {
    var input = document.querySelector('.select2-container--open .select2-search__field');
    if (input) { input.focus(); }
});
```
