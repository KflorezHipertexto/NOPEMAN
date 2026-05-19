# Architecture — Referencia técnica por proyecto

| Proyecto | Stack | Referencia completa |
|---|---|---|
| SIIEL_4 | Laravel 7 + PHP 7.4 + MariaDB | `→ memory: laravel_architecture.md` |
| SPSA | Laravel 10 + Livewire 3 + Tailwind | `→ memory: laravel_architecture.md` |
| DIDO | Laravel 11 + MongoDB + Inertia/Vue3 | `→ memory: laravel_architecture.md` |

## Estructura de directorios SIIEL_4

```
app/Entities/         ← Modelos (por dominio: Catalog, Inventory, Invoices, Marketing...)
app/Http/Controllers/ ← Controllers (mismos subdominios)
app/Integrations/     ← Clientes externos (Amazon, Magento, Vtex)
app/Services/         ← Services de negocio (Buscalibre, InventoryService)
app/Observers/        ← Observers Eloquent
app/Console/Commands/ ← Artisan commands
app/Jobs/             ← Jobs (Queue=sync)
app/Exports/          ← Excel exports (namespace por categoría)
routes/web/           ← Rutas web (admin.php, editors.php, etc.)
routes/api.php        ← Endpoints REST (auth.basic.once)
```

## Pipeline de sincronización (SIIEL → Marketplaces)

```
Trigger MySQL (warehouse_products) → products_tail
  → products:sync_markets (c/1-3min) → UpdateMarkets
      ├── VTEX
      ├── Amazon → marketplace_amazon_products_tail → manage_products_tail
      └── Magento → mg2:promolibro --task (si manufacturer=259)
```
