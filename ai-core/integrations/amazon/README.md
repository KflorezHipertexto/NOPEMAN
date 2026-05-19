# Integración Amazon SP-API

| Archivo | Contenido |
|---|---|
| `sp_api_listings.md` | Skill completo: listings, órdenes, debugging, anti-patterns |
| `../../troubleshooting/amazon.md` | Diagnóstico de problemas frecuentes |
| `../../workflows/amazon_listings_workflow.md` | Flujos operativos step-by-step |

## Quick reference

```bash
php artisan amazon:diagnose --connection=31           # diagnóstico completo
php artisan amazon:manage_products_tail --action=offer --sku=ID  # forzar sync
php artisan amazon:get_orders --connection=31 --created_at=YYYY-MM-DD
php artisan amazon:check_order --connection=31 --order_id=XXX
```

## Estado (2026-05-11)

- Listings: operativo (scheduler comentado, listo para activar)
- Órdenes Fase 1: operativo (descarga e importación)
- Órdenes Fase 2 (RDT/PII): pendiente aprobación Amazon rol restringido
