# Pattern — Observers con Integraciones Externas

## PURPOSE

Encapsular side effects de integraciones externas (Amazon, VTEX, DIDO) en Observers Eloquent sin romper flujos críticos de negocio.

## CONTEXT

SIIEL_4 — Laravel 7. Observers registrados en `AppServiceProvider::boot()`. `QUEUE_CONNECTION=sync`.

## ARCHITECTURE

```
Model::save() → Observer::created()|updated()
  → try { integración externa } catch { log solo, NO re-lanzar }
```

## FLOW

```php
// Patrón canónico de Observer con integración externa
public function updated(WarehouseProducts $model): void
{
    // Guard: solo actuar si cambió el campo relevante
    if (!$model->wasChanged(['cantidad', 'pvp'])) return;

    try {
        // Verificar que el producto está registrado en el marketplace
        $records = AmazonProduct::where('product_id', $model->products_id)
            ->whereNotNull('connection_id')->where('connection_id', '>', 0)->get();
        if ($records->isEmpty()) return;

        // UPSERT en la cola (idempotente)
        foreach ($records as $record) {
            AmazonProductTail::updateOrCreate(
                ['product_id' => $model->products_id, 'connection_id' => $record->connection_id, 'type' => 'stock'],
                ['product_id' => $model->products_id, 'connection_id' => $record->connection_id, 'type' => 'stock']
            );
        }
    } catch (\Exception $e) {
        logger()->error("[WarehouseProductsObserver] product_id:{$model->products_id} — " . $e->getMessage());
        // NO re-lanzar — facturación y órdenes NO se interrumpen por integración
    }
}
```

## COMMON FAILURES

- FK violation por `connection_id=0` → filtrar `where('connection_id', '>', 0)`
- `create()` en cola → duplicate key → usar `updateOrCreate`
- Trigger MySQL + Observer → inserts duplicados → elegir UNO solo
- Sin try-catch → excepción rompe facturación (caso real Amazon 2026-04-24)

## ANTI-PATTERNS

- Observer sin try-catch en integraciones externas
- `Tail::create()` en lugar de `updateOrCreate`
- `if (!exists()) create()` — race condition + query extra
- Observer haciendo lo mismo que un trigger MySQL existente

## CHECKLIST

```
[ ] try-catch completo (no solo Exception — también Throwable para FK errors)
[ ] wasChanged() guard para no actuar en saves sin cambios relevantes
[ ] updateOrCreate con WHERE = unique constraint exacta
[ ] Verificación de FK antes de INSERT (whereNotNull + where > 0)
[ ] Log con contexto: Observer + entity_id + message
[ ] Verificar triggers MySQL existentes antes de implementar Observer
```

## RELATED MODULES

- `AppServiceProvider::boot()` — registro de observers (siempre al inicio)
- `marketplace_amazon_products_tail` — cola destino
- `skills_observers_external_integrations.md` (memoria) — reglas completas
