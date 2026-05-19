---
name: module_promotions_channels
description: "Nodos de conexión del módulo de Promociones con SIIEL_4: tablas, modelos, métodos y campos que se tocan al leer, escribir o extender el feature de canales."
metadata: 
  node_type: memory
  type: project
  originSessionId: 09a05780-ed67-4455-89c5-914f4aa8f04a
---

# Nodos de Conexión — Módulo Promociones ↔ SIIEL_4

Creado 13-may-2026 tras implementar el feature de canales.
Ver estado completo del módulo → [[module_promotions_management]] y [[promotions_engine]].

---

## Mapa de conexiones

```
orders
  ├── external_order_origin  ← detectOrderChannel() lee esto
  ├── orders_type            ← detectOrderChannel() + warehouse_orders_type filter leen esto
  └── id (= report_sales_detail.pedido)

warehause
  ├── name                   ← display en UI
  ├── identificadorPedidos   ← valor que se guarda en promotions.warehouse_orders_type
  └── state                  ← filtrar solo activas (state=1)

promotions
  ├── channel                ← campo nuevo (DEFAULT 'all')
  ├── warehouse_orders_type  ← campo nuevo (NULL = todas las bodegas, INT = orders_type específico)
  ├── is_active / start_date / end_date  ← scope vigentes()
  ├── type (editorial/skus/mixto)
  └── percentage

promotion_editorials (pivot)
  └── manufacturer_id → manufacturers.id

promotion_skus
  ├── sku → products.products_id
  └── is_excluded (0=incluido, 1=excluido)

report_sales_detail
  ├── pedido → orders.id          ← JOIN que usa applyChannelOrdersFilter
  ├── id_report_sales → report_sales.id
  ├── porcentaje_editorial        ← se sobrescribe al aplicar promo
  ├── valor_total_editorial       ← se recalcula
  └── observacion_edicion         ← guarda campaign_name de la promo

report_sales
  └── valor_editorial             ← se recalcula al aplicar retroactivo

tracking_management              ← huellas() al crear promo
```

---

## Archivos que tocan el módulo

| Archivo | Rol | Conexión |
|---|---|---|
| `app/Entities/Marketing/Promotion.php` | Modelo central | Constantes CHANNEL_*, detectOrderChannel, applyChannelOrdersFilter, getApplicableFor |
| `app/Entities/Marketing/PromotionEditorial.php` | Pivot editorial | FK promotion_id ↔ manufacturer_id |
| `app/Entities/Marketing/PromotionSku.php` | Pivot SKU | FK promotion_id, sku=products_id, is_excluded |
| `app/Http/Controllers/Marketing/PromotionsManagementController.php` | CRUD + retroactivo | store, preview, audit, applyPromotionAdjustments, index |
| `app/Http/Controllers/Invoices/OrderController.php` | Punto de aplicación live | validateOrder() ~línea 908 — detecta canal y llama getApplicableFor |
| `app/Exports/Marketing/PromotionsPreviewExport.php` | Dry-run Excel | Usa snapshot de applyPromotionAdjustments con dryRun=true |
| `app/Imports/Marketing/PromotionSkusImport.php` | Import Excel SKUs | ToCollection + WithStartRow(2) |
| `app/Exceptions/PromotionConcileException.php` | Guard | Bloquea si estado_conciliar ≠ 0 |
| `resources/views/promotions/` | UI | index, _modal_create (con selector canal), audit, _modal_disable |
| `public/js/promotions/promotions.js` | Init DataTables + Select2 | |
| `routes/web/admin.php` | Rutas | ~líneas 511-518, literales antes de {id} |
| `scripts/promotions_channel.sql` | DDL columna | ALTER TABLE — pendiente aplicar |

---

## Métodos clave en Promotion.php

### `detectOrderChannel($order): string`
Lee `$order->external_order_origin` y `$order->orders_type`. Devuelve una constante CHANNEL_* o `'other'`.

```
'VTEX'                          → CHANNEL_VITEX
'marketplace-mercadolibre-*'    → CHANNEL_MERCADO_LIBRE
orders_type = 2                 → CHANNEL_B2B
orders_type = 44                → CHANNEL_CATALOG
else                            → 'other'  (solo coincide con CHANNEL_ALL)
```

### `applyChannelOrdersFilter($query, $channel): void`
Agrega WHERE a un query builder de tabla `orders`. Usado en `applyPromotionAdjustments` vía `whereExists`.

### `getApplicableFor($productId, $manufacturerId, $detectedChannel = 'other', $ordersType = null): ?self`
Orden de filtros:
1. vigentes (scope)
2. NOT IN excluidos para este SKU
3. WHERE channel coincide con el pedido:
   - `channel = 'all'` → siempre
   - `channel = 'all_except_catalog'` → si detectedChannel ≠ 'catalog'
   - `channel = $detectedChannel` → si es un canal específico reconocido
4. WHERE (SKU incluido OR manufacturer en editorial)
5. ORDER BY percentage DESC → gana la de mayor descuento

---

## Reglas de canal al facturar (validateOrder)

El canal se detecta UNA vez por orden (no por línea) y se pasa a `getApplicableFor` para cada producto de la orden.

| Canal del pedido | Promos que aplican |
|---|---|
| VTEX | all, all_except_catalog, vitex |
| Mercado Libre | all, all_except_catalog, mercado_libre |
| B2B | all, all_except_catalog, b2b |
| Catálogo (orders_type=44) | all, catalog |
| Otro (Buscalibre, Amazon, manual) | all |

---

## Reglas de canal en retroactivo (applyPromotionAdjustments)

- Si `promotion->channel = 'all'` → no filtra, afecta todos los detalles del corte.
- Si cualquier otro canal → filtra `report_sales_detail` por `pedido IN (orders WHERE <condición canal>)`.
- Si `estado_conciliar ≠ 0` en el corte → lanza `PromotionConcileException` → rollback total.

---

## Punto de extensión para nuevos canales

Para agregar un canal nuevo (ej. Rappi):

1. `Promotion.php` — agregar constante `const CHANNEL_RAPPI = 'rappi'`
2. `detectOrderChannel()` — agregar rama `if ($origin === 'Rappi') return self::CHANNEL_RAPPI`
3. `applyChannelOrdersFilter()` — agregar case `CHANNEL_RAPPI`
4. `getApplicableFor()` — sin cambios (el `orWhere('channel', $detectedChannel)` lo cubre automáticamente)
5. Controller `store()` — agregar `'rappi'` al `in:` de la regla de validación
6. Vista `_modal_create.blade.php` — agregar `<option value="rappi">Rappi</option>`

Total: ~6 líneas en 4 archivos. Los demás no se tocan.

---

## Assumption que confirmar con Sebastian/Diego

- **CATALOGO** está identificado como `orders_type = 44` (Magento MXN). Si "catálogo" en el contexto comercial significa otro tipo de pedido, ajustar `detectOrderChannel()` en una sola línea. Impacta también `applyChannelOrdersFilter()` (case CHANNEL_CATALOG).
