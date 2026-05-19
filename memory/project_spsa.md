---
name: Proyecto SPSA
description: Stack, arquitectura, DB, mapeos provider↔manufacturer, flujo facturas y WIP IBD
type: project
originSessionId: 0792356f-36f3-44e7-8f3d-2e525ded32ae
---
# SPSA — Sistema de Pago Simplificado Automático

Proyecto complementario a SIIEL para gestionar cortes de venta y facturación a editoriales. Responsable del área: **Diego Acosta** (contraparte de MIA).

**Why:** SPSA lee datos directamente de las BDs siiel_4 y siiel_3 — al tocarlo, cualquier cambio toca los dos sistemas. Además, al crear factura SPSA escribe efectos laterales en `siiel_4.report_sales` (y ahora en `orders_ibd`), así que NO es puramente read-only.

**How to apply:** Cuando el usuario mencione SPSA, facturas, cortes o "Impreso/Ebook/IBD", partir de `app/Livewire/Invoices/InvoiceCreate.php`. Para detalles, ver [proyectos/SPSA/](c:/laragon/www/Nopeman/proyectos/SPSA/).

## Stack
- Laravel 10 + PHP 8.1 + Livewire 3 + Tailwind 3
- Auth: Breeze + spatie/laravel-permission
- Exports: Maatwebsite/Excel
- Ruta local: `C:\laragon\www\spsa` — repo: https://github.com/Hipertexto-SAS/spsa

## 3 conexiones DB
| Conexión  | Prefijo `.env`  | Uso                                    |
|-----------|-----------------|----------------------------------------|
| mysql     | `DB_`           | Datos propios SPSA                     |
| siiel_4   | `DB_SIIEL4_`    | report_sales, products_history, orders_ibd |
| siiel_3   | `DB_SIIEL3_`    | digital_sales_* (charset latin1)       |

⚠️ El `.env` local por defecto NO trae `DB_SIIEL4_*` / `DB_SIIEL3_*` — copiar de `siiel_4/.env` antes de correr flujos que consulten SIIEL.

## Entidad central: `InvoiceProcess`
- Constantes tipo: `TYPE_IMPRESO`, `TYPE_EBOOK`, `TYPE_INVENTORY` (+ `TYPE_IBD` pendiente).
- Constantes ebook: `EBOOK_CLOUD`, `EBOOK_CATALOG`, `EBOOK_BOOKWIRE`.
- Status: `pendiente` → `aprobado` → `pagado`.
- `siiel_ids` = JSON array con IDs del corte siiel_4 linkeado.
- `process_observations` = JSON array `[{user,date,observation}]`.

## Mapeo editorial (CRÍTICO — verificado 2026-04-22)
`SPSA providers.code` == `siiel_4 manufacturers.code`. Son el mismo valor. Ejemplo verificado: Universidad de los Andes → `providers.code = 'UAND'` = `manufacturers.code = 'UAND'`.

**Mapeo real:** `SPSA providers.code → siiel_4.manufacturers.code → manufacturers.id`

```php
Manufacturer::where('code', trim($code))->first();
```

`dian_resolutions.prefix` es un código diferente para el mismo manufacturer (ej. `'PAND'` para `manufacturers.code = 'UAND'`). No usarlo como key de búsqueda desde SPSA.

**Por tipo de corte:**
- `report_sales.codigo_editorial` → coincide con `manufacturers.code` = `providers.code`.
- `orders_ibd.idEditorial` → `manufacturers.id` (int numérico, obtenido vía `manufacturers.code`).
- Bookwire: mapeos hardcodeados proveedor→editorial dentro de `InvoiceCreate::createInvoice()`.

## IBD — feature COMPLETA (28-abr-2026)
**Estado:** Mergeado en branch `sebastian_dev`, listo para PR a master. Ver `skills_spsa_invoices.md` (Regla 10) y `reference_siiel4_orders_ibd_api.md` para el contrato del endpoint.

**Why:** el WIP de finales de abril cerró el ciclo completo create + edit + delete + preview reactivo. SPSA ya no toca `orders_ibd` por DB directa — todo va por API.

**How to apply:** al tocar IBD, partir de `app/Livewire/Invoices/InvoiceCreate.php::createInvoice()` (rama TYPE_IBD) y `InvoiceEdit::uploadFile/deleteInvoice/siiel4Client`. Cada operación SIIEL pasa por `POST api/orders-ibd/{id}/factura` con estado 1, 2 o 3.

**Decisiones confirmadas con Sebastian (2026-04-22 → 2026-04-28):**
1. `orders_ibd_detaill.pvp` = total por línea (NO unitario).
2. Un InvoiceProcess IBD agrupa N cortes (trimestres). Una factura cubre varios cortes.
3. Formulario IBD: provider + tipo + fechas factura + rango `Y-m`/`Y-m`.
4. PDF anexo viaja por multipart al API; SIIEL_4 lo pone en S3 disk `ucl_reports`. SPSA también guarda copia en `ucl_reports` con prefix `ibd/factura-{uniqid}.pdf`.
5. Columna `currency` en `invoice_processes` (default `'COP'`).
6. **API REST en SIIEL_4** (`/api/orders-ibd`) para consultar + actualizar. SPSA consume por Guzzle. Desacopla schemas y evita compartir creds AWS.
7. Al crear factura en SPSA → POST factura con `estado=2`. Al eliminar → POST con `estado=1` (reset). Al reemplazar PDF → POST con `estado=2` + nuevo archivo.

## Regla — Direct DB::connection a siiel_4 NO siempre funciona en local
`forge@localhost` (default Laravel) no tiene credenciales válidas. `DB::connection('siiel_4')->table('orders_ibd')->update(...)` falla con `Access denied for user 'forge'@'localhost'`.

En producción funciona porque las creds del `.env` apuntan al MySQL de SIIEL real. **Pero la regla práctica:** preferir API call vía Guzzle siempre que exista el endpoint — funciona en cualquier ambiente y mantiene la lógica de negocio en SIIEL.

`DB::connection('siiel_4')` queda solo para queries READ (que sí funcionan en local porque MySQL local ya replica algunos datos) o cuando NO existe endpoint API.

## Efectos laterales a SIIEL
- **impreso ≥ 2023-12**: UPDATE `siiel_4.report_sales` con `fecha_recepcion_factura`, `estado_conciliar=0`, `valor_aprobado=0`, `numero_factura_proveedor`.
- **IBD**: POST `api/orders-ibd/{id}/factura` con multipart (`estado=2` al facturar, `estado=1` al resetear).

---

## Navegación Obsidian

← [[HOME]] | [[proyectos/SPSA/README|README SPSA]]

**Skills:** [[skills_spsa_invoices]] · [[skills_livewire_patterns]] · [[reference_siiel4_orders_ibd_api]]
**Docs:** [[proyectos/SPSA/modulo-facturas|modulo-facturas]] · [[proyectos/SPSA/api-ibd-siiel4|api-ibd]] · [[proyectos/SPSA/integracion-ibd|integracion-ibd]]
