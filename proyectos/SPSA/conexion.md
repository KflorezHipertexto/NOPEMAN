# Conexiones — SPSA

## Local

**Ruta proyecto:** `C:\laragon\www\spsa`
**URL local típica:** `http://spsa.test` o `http://localhost:8000` (según Laragon)

**`.env` actual (2026-04-22):**
```
DB_CONNECTION=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_DATABASE=spsa
DB_USERNAME=root
DB_PASSWORD=
```

⚠️ **Faltantes en `.env` local para IBD/impreso/ebook:** las variables `DB_SIIEL4_*` y `DB_SIIEL3_*` NO están configuradas. Antes de ejecutar cualquier flujo que consulte SIIEL hay que copiar esas variables desde `C:\laragon\www\siiel_4\.env` (o generar creds dedicadas `spsa`).

Valores de referencia (siiel_4 local apunta a producción siiel_3):
```
DB_SIIEL4_CONNECTION=mysql
DB_SIIEL4_HOST=127.0.0.1
DB_SIIEL4_PORT=3306
DB_SIIEL4_DATABASE=siiel_4
DB_SIIEL4_USERNAME=root
DB_SIIEL4_PASSWORD=

DB_SIIEL3_HOST=159.65.182.163
DB_SIIEL3_PORT=3306
DB_SIIEL3_DATABASE=lalibrer_osCommerce
DB_SIIEL3_USERNAME=siiel_4
DB_SIIEL3_PASSWORD=SIIEL_4.0*2021
```

## BD SPSA local

```sql
-- Puede estar vacía al clonar; revisar si hay dump o seeders
SHOW DATABASES LIKE 'spsa';
```

**Tablas clave (desde migraciones):**
- `providers`
- `invoice_processes` (con cols añadidas: `ebook_type`, `siiel_ids`, `expiration_date`, `paid_date`)
- `invoice_processeds` (con `iva`)
- `invoice_details`
- `digital_sales`
- `detail_digital_sales`

## BD siiel_4 — tablas usadas por SPSA

| Tabla                 | Uso en SPSA                                                  |
|-----------------------|--------------------------------------------------------------|
| `manufacturers`       | Mapeo `providers.code` ↔ `manufacturers.code` / `.id`       |
| `report_sales`        | Cortes impreso ≥ 2023-12 (join `codigo_editorial`)          |
| `report_sales_detail` | Detalle líneas impreso                                       |
| `products_history`    | Cortes impreso < 2023-12 (legado)                           |
| `products_extern`     | Productos externos para corte legado                         |
| `orders_ibd`          | **IBD — corte agregado** (nuevo requerimiento)              |
| `orders_ibd_detaill`  | **IBD — detalle por venta** (ojo typo `detaill` con doble l) |

## BD siiel_3 — tablas usadas por SPSA

| Tabla                            | Uso                                             |
|----------------------------------|-------------------------------------------------|
| `manufacturers`                  | Mapeo editorial (ebook)                         |
| `digital_sales_bookwire`         | Ventas Bookwire agregadas                       |
| `detail_digital_sales_bookwire`  | Detalle ventas Bookwire                         |
| `digital_sales_hipextexto_cloud` | Ventas Cloud agregadas                          |
| `detail_digital_sales_cloud`     | Detalle ventas Cloud                            |
| `digital_sales_multitiendas`     | Ventas Catálogo agregadas                       |

## Producción

- Repo: https://github.com/Hipertexto-SAS/spsa
- Responsable y flujo de deploy: consultar a Diego Acosta — NO está documentado localmente todavía.

## Comandos útiles

```bash
cd /c/laragon/www/spsa
php artisan config:clear && php artisan view:clear && php artisan route:clear
php artisan serve
npm run dev
```
