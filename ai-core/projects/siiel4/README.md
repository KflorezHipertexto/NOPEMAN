# SIIEL_4 — ERP HIPERTEXTO S.A.S

**Stack:** Laravel 7 · PHP 7.4 · MariaDB 10.3 · Redis (Horizon) · AWS S3
**Local:** `c:/laragon/www/siiel_4` | **Prod:** `/home/siiel/siiel_4` @ 138.197.28.162
**Rama:** `sebastian_dev` → merge a `master` → deploy

## Módulos documentados aquí

| Módulo | Directorio |
|---|---|
| Central de Promociones | `promotions/promotions_management.md` |
| Amazon SP-API | `../../integrations/amazon/sp_api_listings.md` |
| Buscalibre | `../../integrations/buscalibre/order_automation.md` |

## Restricciones absolutas

- SIN migraciones Laravel — DDL con SQL raw
- PHP 7.4 — sin features de PHP 8.x
- `route:cache` deshabilitado
- NUNCA commit directo a `master`
- NUNCA `git push --force` a master sin confirmar

## WIP activo (2026-05-11)

- Promociones: `disable()` pendiente → deploy junto con Buscalibre
- Amazon órdenes Fase 2: esperando aprobación rol RDT Amazon
- Pagos mixtos + Caja del día: SQL pendiente de Diego

## Convenciones de commits

`feat:` `fix:` `perf:` `refactor:` `config:` + descripción en español
