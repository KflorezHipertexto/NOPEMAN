# Domain — E-commerce & Marketplaces

Canales de venta externos: Amazon, VTEX, Promolibro, Buscalibre, SIMEH.

## Integraciones activas

| Canal | Tipo | Skill |
|---|---|---|
| Amazon US | Marketplace | `../../integrations/amazon/sp_api_listings.md` |
| Buscalibre | Distribuidor online | `../../integrations/buscalibre/order_automation.md` |
| VTEX | E-commerce propio | `→ memory: vtex_integration.md` |
| Promolibro (Magento) | E-commerce propio | `→ memory: magento2_patterns.md` |
| SIMEH | Plataforma editorial | `→ memory: module_simeh_integration.md` |

## Reglas transversales

- SKU en todos los canales = `products.products_id` (int) — el ISBN es catalográfico, no identificador
- ACCEPTED ≠ aplicado (Amazon, Magento) — siempre verificar con GET post-write
- Stock: `warehouse_products.cantidad` bodega 1 es la fuente de verdad
- Idempotencia obligatoria en toda sincronización
- Observers de integración → try-catch defensivo, nunca propagan excepciones

## Pipeline automático de SIIEL → Marketplaces

```
warehouse_products (cantidad/pvp cambia)
  ↓ Trigger MySQL after_update_warehouse_products
  ↓ products_tail
  ↓ products:sync_markets --market=task (c/1-3 min)
  ├── VTEX → API directa
  ├── Amazon → marketplace_amazon_products_tail → manage_products_tail
  └── Magento → mg2:promolibro --task (si manufacturer=259)
```
