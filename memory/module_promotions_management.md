---
name: Central de Promociones (SIIEL_4) — módulo COMPLETO
description: Módulo de promociones que descuenta puntos al % del editor al facturar libros impresos. Feature canales agregado 13-may-2026. Pendiente: disable() y DDL en producción.
type: project
originSessionId: a4b8cac5-9fb1-436b-9379-2aba6c7abd79
---

Módulo que descuenta puntos al porcentaje del editor (`manufacturers.percentage`) al facturar libros impresos,
según campañas configuradas por equipo comercial. Iniciado 5-may-2026, test confirmado 11-may-2026. Feature canales implementado 13-may-2026.

## Estado al 13-may-2026

### Feature Canales (13-may-2026)

Nuevo campo `channel` en `promotions`. Canales y constantes en `Promotion`:

| Constante | Valor | Identificador en orders |
|---|---|---|
| CHANNEL_ALL | `'all'` | sin filtro |
| CHANNEL_ALL_EXCEPT_CATALOG | `'all_except_catalog'` | orders_type != 44 |
| CHANNEL_VITEX | `'vitex'` | external_order_origin = 'VTEX' |
| CHANNEL_CATALOG | `'catalog'` | orders_type = 44 |
| CHANNEL_MERCADO_LIBRE | `'mercado_libre'` | external_order_origin IN (...mercadolibre...) |
| CHANNEL_B2B | `'b2b'` | orders_type = 2 |

Nuevos métodos en `Promotion.php`:
- `detectOrderChannel($order)` — devuelve constante canal a partir de un objeto Order
- `applyChannelOrdersFilter($query, $channel)` — agrega WHERE a query de tabla `orders`

`getApplicableFor()` — tercer parámetro `$detectedChannel = 'other'`. Canal 'other' solo coincide con CHANNEL_ALL.

`validateOrder()` en `OrderController.php` ~línea 908: llama `detectOrderChannel($order)` antes del `getApplicableFor()`.

`applyPromotionAdjustments()` — agrega `whereExists` sobre tabla `orders` si `channel != CHANNEL_ALL`.

**DDL pendiente de aplicar en BD:**
```sql
ALTER TABLE `promotions` ADD COLUMN `channel` VARCHAR(50) NOT NULL DEFAULT 'all' AFTER `is_active`;
```
Script en: `scripts/promotions_channel.sql`

Promociones existentes quedan con `channel = 'all'` automáticamente por el DEFAULT.

**Assumption CATALOGO**: se usa `orders_type = 44` (Magento MXN). Si Diego define catálogo de otra manera, ajustar `detectOrderChannel()` en una línea.

## Estado final (11-may-2026)

### ✅ Completo

**Frontend** — server-side render, sin AJAX:
- `resources/views/promotions/index.blade.php` — tabla @foreach, filtros GET, badges en Blade, botón "Detalle" (fa-eye btn-info)
- `resources/views/promotions/_modal_create.blade.php` — 3 botones en footer: Cancelar / Pre-cálculo (formaction=/preview) / Guardar y aplicar
- `resources/views/promotions/_modal_disable.blade.php` — form con data-id → action dinámico
- `resources/views/promotions/audit.blade.php` — vista detalle read-only (editoriales + SKUs incluidos + SKUs excluidos con DataTables)
- `public/js/promotions/promotions.js` — DataTables init, Select2 modal (dropdownParent+width:100%+select2:open fix), toggle secciones por tipo, modal disable, validación same-month en submit

**Modelos** en `App\Entities\Marketing\` (NO Catalog — ver decisiones):
- `Promotion` — relaciones manufacturers/editorials/skus/includedSkus/excludedSkus/creator, scope `vigentes`, método estático `getApplicableFor($productId, $manufacturerId)`
- `PromotionEditorial` — pivot, `$timestamps = false`
- `PromotionSku` — pivot, `$timestamps = false`

**Controller** `App\Http\Controllers\Marketing\PromotionsManagementController`:
- `index(Request)` — filtros GET (estado/tipo/fecha_desde/fecha_hasta) + eager-load manufacturers/creator + `withCount(includedSkus, excludedSkus)`
- `template()` — descarga plantilla Excel (una columna SKU)
- `store(Request)` — validación inline + same-month check, import Excel server-side (`PromotionSkusImport`), valida SKUs en `products.products_id`, dedup, overlap check, `DB::transaction()` wrapping todo + `applyPromotionAdjustments($promo, false)` + `huellas()`
- `preview(Request)` — mismas validaciones que store pero `applyPromotionAdjustments($promo, true)` → devuelve Excel sin persistir nada
- `audit($id)` — vista detalle con LEFT JOIN `products p ON p.products_id = ps.sku`
- `applyPromotionAdjustments(Promotion $promotion, bool $dryRun)` — algoritmo central retroactivo (ver sección propia)
- `huellas(...)` — crea `TrackingManagement` (mismo patrón que OrdersIbdController)

**Pendiente (único):**
- `disable($id)` — `is_active = 0` + `huellas(...)` + redirect flash. ~10 líneas, trivial.

**Exports** en `App\Exports\Marketing\`:
- `PromotionsTemplateExport` — WithHeadings, header `FF00AEDD`, una columna SKU
- `PromotionsPreviewExport` — WithMultipleSheets → `PromotionsPreviewDetailSheet` + `PromotionsPreviewSummarySheet`
  - Detalle: 17 cols (editorial, porcentaje_antes, porcentaje_despues, valor_antes, valor_despues, campaign_name, ...)
  - Resumen: 9 cols por corte (editorial, corte_id, mes, valor_editorial_antes, valor_editorial_despues, delta)

**Import** `App\Imports\Marketing\PromotionSkusImport` — ToCollection + WithStartRow(2) + SkipsEmptyRows, deduplicates

**Excepción** `App\Exceptions\PromotionConcileException` — extiende Exception, lanzada si corte tiene `estado_conciliar != 0`

**Rutas** en `routes/web/admin.php` (orden crítico: literales antes de {id}):
```
GET  /promotions-management          → index
GET  /promotions-management/data     → data (placeholder, sin uso real)
GET  /promotions-management/template → template
POST /promotions-management          → store
POST /promotions-management/preview  → preview        ← LITERAL antes de {id}
GET  /promotions-management/{id}/audit → audit
POST /promotions-management/{id}/disable → disable (sub-grupo role:Super Admin|Administrador|Facturacion)
```

**Aplicación en validateOrder** — `OrderController::validateOrder()` bloque `else` (~línea 868-965, NO PICON):
```php
$promoApplied = \App\Entities\Marketing\Promotion::getApplicableFor(
    $op->products_id,
    $existeProducto->manufacturers_id
);
if ($promoApplied) {
    $porcentaje = max(0, $porcentaje - $promoApplied->percentage);
    $promoCampaign = $promoApplied->campaign_name;
}
// ... luego en insert ReportSalesDetail:
$reportSalesDetail->observacion_edicion = $promoCampaign;
```

**DDL aplicado** (3 tablas: `promotions`, `promotion_editorials`, `promotion_skus`) — ver sección DDL.

---

## Algoritmo applyPromotionAdjustments (retroactivo)

**Objetivo**: Ajustar `report_sales_detail` y `report_sales` para ventas ya facturadas dentro del rango de la promoción.

**Flujo**:
1. Determina editoriales afectadas:
   - `editorial` → directo de `promotion_editorials`
   - `skus` → infiere manufacturerId desde `products.manufacturers_id` para los SKUs incluidos
   - `mixto` → unión de ambos

2. Para cada editorial afectada, para cada mes dentro del rango `[start_date..end_date]`:
   a. Busca corte `report_sales` (editorial + mes calendario). Si no existe → **crea ghost corte** con `fecha_inicio = YYYY-MM-01 00:00:00` y `fecha_fin = YYYY-MM-(28/29/30/31) 23:59:59`
   b. Si `corte.estado_conciliar != 0` → lanza `PromotionConcileException` → rollback total
   c. Query `report_sales_detail` para ese corte:
      - Si type=editorial/mixto: todos los detalles del corte (filtrado por manufacturer upstream)
      - Si type=skus/mixto: filtra `WHERE products_id IN (included_skus)`
      - Excluye SKUs en `excluded_skus`

3. Nivel 1 — por cada `report_sales_detail`:
   ```php
   $porcDespues = max(0.0, $porcAntes - $promotion->percentage);
   $valDespues  = $det->valor_total * $porcDespues / 100;
   if (!$dryRun) {
       $det->porcentaje_editorial  = $porcDespues;
       $det->valor_total_editorial = $valDespues;
       $det->observacion_edicion   = $promotion->campaign_name;
       $det->save();
   }
   ```

4. Nivel 2 — recalcula `report_sales.valor_editorial`:
   ```php
   if ($dryRun) {
       $nuevoValorEditorial = $valorEditorialAntes - $sumValEditorialAntes + $sumValEditorialDespues;
   } else {
       $nuevoValorEditorial = ReportSalesDetail::where('id_report_sales', $corte->id)->sum('valor_total_editorial');
       $corte->valor_editorial = $nuevoValorEditorial;
       $corte->save();
   }
   ```

5. Acumula snapshot para dryRun → retorna array para Excel preview

**Ghost corte** — solo se crea si promotion type = editorial o mixto (porque se necesita manufacturer_id para el corte). Para type=skus puro sin corte existente: error, el corte debe existir.

**Protección conciliación**: `estado_conciliar = 0` (pendiente) = modificable. 1 = aprobado, 2 = pagado → ambos bloquean con excepción.

---

## Modelo Promotion::getApplicableFor

```php
public static function getApplicableFor($productId, $manufacturerId): ?self
{
    // 1) SKUs excluidos de cualquier promo vigente que contenga este producto
    $excludedFromIds = self::vigentes()
        ->whereHas('excludedSkus', fn($q) => $q->where('sku', $productId))
        ->pluck('id');

    // 2) Promos donde el SKU está incluido O el manufacturer está en la promo,
    //    excluyendo las que lo excluyen explícitamente
    return self::vigentes()
        ->whereNotIn('id', $excludedFromIds)
        ->where(function ($q) use ($productId, $manufacturerId) {
            $q->whereHas('includedSkus', fn($s) => $s->where('sku', $productId))
              ->orWhereHas('manufacturers', fn($m) => $m->where('manufacturer_id', $manufacturerId));
        })
        ->orderByDesc('percentage')
        ->first();
}
```

Performance: exactamente 2 queries por producto. En empate: gana mayor `percentage`.

---

## Decisiones clave

| Decisión | Razón |
|---|---|
| Namespace `App\Entities\Marketing\` | `App\Entities\Catalog\Promotion` existe como scaffolding huérfano vacío — NO tocar |
| Sin AJAX | Filosofía Sebastian SIIEL_4: JS solo para init/visual, todo por form submit |
| Sin edición | Solo crear y desactivar. Error de captura → desactivar + recrear |
| `observacion_edicion` reutilizado | Campo existente en `report_sales_detail`, sin ALTER TABLE |
| `porcentaje_editorial` efectivo | Se guarda el % post-descuento (lo que el editor cobra) |
| PICON NO tocado | Sebastian dijo "es para después" |
| `op->__skipReportSalesDetail` | Flag existente (línea ~966) se respeta — promo no aplica si seteado |
| Roles disable | `@hasanyrole('Super Admin|Facturacion|Administrador')` en blade + middleware en ruta |
| Preview via `formaction` | Mismo form del modal, botón alternativo con `formaction=/preview`, no duplica formulario |
| Select2 editoriales | Pre-renderizadas en `<option>` desde controller — sin endpoint AJAX nuevo |
| Promo misma promo en mes | `start_date` y `end_date` deben estar en el mismo mes — validado server y JS |

---

## DDL (3 tablas)

```sql
-- Verificar antes: SHOW CREATE TABLE users; SHOW CREATE TABLE manufacturers;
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
    `id`              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `promotion_id`    INT UNSIGNED NOT NULL,
    `manufacturer_id` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `promotion_editorials_pair_unique` (`promotion_id`,`manufacturer_id`),
    CONSTRAINT `fk_promo_editorials_promotion`   FOREIGN KEY (`promotion_id`)    REFERENCES `promotions`(`id`)     ON DELETE CASCADE,
    CONSTRAINT `fk_promo_editorials_manufacturer` FOREIGN KEY (`manufacturer_id`) REFERENCES `manufacturers`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_unicode_ci;

CREATE TABLE `promotion_skus` (
    `id`           INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `promotion_id` INT UNSIGNED NOT NULL,
    `sku`          VARCHAR(100) NOT NULL,
    `is_excluded`  TINYINT(1) NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    UNIQUE KEY `promotion_skus_unique` (`promotion_id`,`sku`,`is_excluded`),
    KEY `promotion_skus_lookup_idx` (`sku`,`is_excluded`),
    CONSTRAINT `fk_promo_skus_promotion` FOREIGN KEY (`promotion_id`) REFERENCES `promotions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8 COLLATE=utf8_unicode_ci;
```

---

## Reglas de negocio

- Solo aplica a libros impresos (bloque `else` de validateOrder — `products_model` impresos filtrados arriba)
- Resta puntos: ej. manufacturer.percentage=60, promo=10 → editor cobra 50%. Mínimo 0%
- SKU excluido: aunque editorial esté en promo, ese SKU NO descuenta. Si hay otra promo que lo incluye explícitamente, esa otra SÍ aplica
- Campaña con mismo nombre: rechazada (UNIQUE BD + validación store)
- Sin edición — solo crear y desactivar
- Multi-promoción mismo producto: gana la de mayor `percentage`
- Aplica al facturar (validateOrder) Y retroactivamente al crear (applyPromotionAdjustments)
- Campaña dentro de un mismo mes calendario (start y end en mismo YYYY-MM)
- Cortes conciliados (estado_conciliar ≠ 0) → bloquea toda la transacción, rollback total

---

## Archivos completos del módulo

```
app/
  Entities/Marketing/
    Promotion.php
    PromotionEditorial.php
    PromotionSku.php
  Http/Controllers/Marketing/
    PromotionsManagementController.php
  Exports/Marketing/
    PromotionsTemplateExport.php
    PromotionsPreviewExport.php
    PromotionsPreviewDetailSheet.php
    PromotionsPreviewSummarySheet.php
  Imports/Marketing/
    PromotionSkusImport.php
  Exceptions/
    PromotionConcileException.php

resources/views/promotions/
  index.blade.php
  audit.blade.php
  _modal_create.blade.php
  _modal_disable.blade.php

public/js/promotions/
  promotions.js
```

Modificados:
- `app/Http/Controllers/Invoices/OrderController.php` — hook en bloque `else` ~línea 868
- `routes/web/admin.php` — rutas ~líneas 511-518

---

## Advertencia deploy

`OrderController.php` es tocado por **dos módulos** (Buscalibre ~línea 1322 y Promociones ~líneas 868-965).
Verificar que los cambios no se pisen antes de commitear.
