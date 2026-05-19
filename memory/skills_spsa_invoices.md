---
name: Skills SPSA facturas
description: Patrones al tocar InvoiceCreate de SPSA — rangos vs meses, efectos laterales en SIIEL, mapeos, totales, typos de tablas
type: feedback
originSessionId: 0792356f-36f3-44e7-8f3d-2e525ded32ae
---
# Skills / patrones al tocar facturación en SPSA

## Regla 1 — UI: rango vs mes/año
`impreso` usa `months[] + years[]` (puede abarcar varios meses). `ebook` e `IBD` usan `range_start_date + range_end_date`. El bloque condicional de la vista Livewire ya distingue por `$type` — reusar el bloque de rango al añadir tipos tipo IBD.

**Why:** meter IBD en el camino de mes/año implicaría forzar alineación con mes calendario, pero `orders_ibd.fecha_inicial/fecha_final` pueden ser arbitrarias (trimestrales típicamente).

**How to apply:** al añadir un tipo nuevo con fechas libres, extender el `@elseif ($type == TYPE_EBOOK)` a `in_array($type, [TYPE_EBOOK, TYPE_NUEVO])`.

## Regla 2 — Efectos laterales a SIIEL son parte del contrato
Al crear factura SPSA actualiza tablas de siiel_4 (`report_sales` para impreso; `orders_ibd` para IBD). No son opcionales: marcan el corte como "ya facturado" para el otro sistema.

**Why:** si olvidas el UPDATE, el corte aparece como pendiente en SIIEL aunque ya esté en SPSA → doble facturación.

**How to apply:** cada rama de tipo dentro de `createInvoice()` debe terminar con un `DB::connection('siiel_4')->table(X)->where(...)->update([...])` que marque el corte como facturado con los datos del `InvoiceProcess` recién creado.

## Regla 3 — Mapeo provider→editorial
`SPSA providers.code` == `siiel_4 manufacturers.code`. Son el mismo valor (verificado 2026-04-22: Andes = `'UAND'` en ambas tablas).

- `report_sales.codigo_editorial` → coincide con `providers.code`.
- `orders_ibd.idEditorial` → `manufacturers.id` (int — resolver vía `Manufacturer::where('code', trim($code))->first()`).
- `dian_resolutions.prefix` es un código DIAN distinto (ej. `'PAND'` para `'UAND'`). **No usar como clave de búsqueda desde SPSA.**
- Bookwire: overrides hardcodeados en `InvoiceCreate::createInvoice()`.

**Why:** confundir `dian_resolutions.prefix` con `providers.code` generó un 500 en producción. El query directo `Manufacturer::where('code', $code)` es el correcto y más simple.

**How to apply:** para resolver `manufacturers.id` desde SPSA, siempre `Manufacturer::where('code', trim($provider->code))->first()`.

## Regla 4 — Typo `orders_ibd_detaill` (doble l) es oficial
La tabla y el modelo `OrdersIbdDetail` apuntan a `orders_ibd_detaill`. No "corregir" el nombre. (Mismo patrón que `warehause_user_warehouse` en SIIEL_4.)

**Why:** renombrar rompe producción y los datos ya viven ahí.

**How to apply:** respetar el string literal al escribir queries.

## Regla 5 — `orders_ibd_detaill` NO existe en DB local
En `siiel_4` local solo existe `orders_ibd`. El detalle solo está en producción.

**Why:** esquema drift histórico; no se ha dumpeado localmente.

**How to apply:** para probar IBD completo, conectarse a producción (si hay permiso) o pedir dump. Para desarrollo inicial se puede trabajar solo con `orders_ibd` agregado.

## Regla 6 — Totales de InvoiceProcess
- `total_invoices` = suma de `invoice_processeds.processed_value` (las facturas del proveedor cargadas por el usuario).
- `total_pvp`, `total_provider`, `total_lu`:
  - impreso ≥ 2023-12: desde `report_sales` (`valor_total`, `valor_editorial`).
  - impreso legado: acumulado al insertar cada `InvoiceDetail`.
  - ebook: desde `DigitalSale` (`total_sales`, `total_charged`).
  - IBD (planeado): desde `orders_ibd` (`total`, `total_editorial`).

**How to apply:** respetar la convención — `total_provider` es lo que se le paga a la editorial, `total_lu` es lo que se queda la Librería de la U, `total_pvp` es la venta total.

## Regla 7 — `siiel_3` es `latin1`
Aplicar `mb_convert_encoding($str, 'UTF-8', 'ISO-8859-1')` al leer strings (títulos, tiendas). NO aplicar a siiel_4 (es UTF-8).

**Why:** charset legacy, filas se guardan como ISO-8859-1; sin conversión aparecen caracteres raros.

**How to apply:** solo en queries sobre tablas `digital_sales_*`, `manufacturers` siiel_3, y similares.

## Regla 8 — No tocar lógica de otros tipos al añadir uno nuevo
Cuando se añada un `TYPE_*` nuevo a `InvoiceProcess`, los cambios deben ser **aditivos**: nuevos `if`/`elseif`/`@if` independientes, nueva validación `required_if:type,X`, nueva rama al final del chain de `createInvoice()`. **No** convertir `if ($type == A)` a `if (in_array($type, [A, B]))` aunque la lógica sea la misma.

**Why:** Sebastian rechazó un cambio que unificaba la validación de rango de ebook+IBD con `in_array` aunque no cambiaba comportamiento. Prefiere diffs quirúrgicos que toquen solo el tipo nuevo — facilita code review y evita regresiones accidentales.

**How to apply:** cada vez que una condición ya existente podría "reusarse" para el tipo nuevo, duplicar la línea con el nuevo tipo en vez de consolidar. Ejemplo: dejar `if (type==EBOOK && ...)` intacto y añadir `if (type==IBD && ...)` idéntica debajo.

## Regla 9 — Revisar InvoiceEdit/InvoicesExport al añadir tipos
Al añadir un nuevo `TYPE_*` a InvoiceProcess, revisar también `app/Livewire/Invoices/InvoiceEdit.php`, `InvoiceDetail.php`, `InvoicesExport.php` — pueden tener switches por tipo.

**Why:** el create sin el edit/export rompe el ciclo completo del corte.

**How to apply:** grep de `TYPE_IMPRESO\|TYPE_EBOOK` en `app/` antes de considerar la tarea terminada.

## Regla 10 — Flujo IBD completo (implementado abr-2026)

**Branch:** `sebastian_dev` con feat completo de IBD. Migraciones agregadas: `add_currency_to_invoice_processes_table`, `add_siiel_ids_to_invoice_processes_table`.

**InvoiceCreate — IBD:**
1. Pre-check: GET `api/orders-ibd` con `estado=1` ANTES de `InvoiceProcess::create()`. Si vacío → `addError('range_start_date', ...)` + `return`. Evita registros huérfanos.
2. Crear `InvoiceProcess` + `InvoiceProcessed[]` desde `$this->invoices`.
3. Loop por cada corte: GET detalle → crear `InvoiceDetail[]` + acumular totales en el `InvoiceProcess`.
4. POST `api/orders-ibd/{id}/factura` por corte con `estado=2` + PDF (multipart). El PDF viaja desde `livewire-tmp` a S3 vía SIIEL_4 (no SPSA).

**InvoiceEdit — IBD:**
- `uploadFile()`: guarda nuevo PDF en `ucl_reports` con prefix `ibd/factura-{uniqid}.pdf`, luego POST al API con `estado=2` + nuevo archivo. **NUNCA** `DB::connection('siiel_4')->table('orders_ibd')->update()` — falla en local.
- `deleteInvoice()`: si IBD → POST al API con `estado=1` (campos vacíos) para liberar los cortes en SIIEL antes de borrar el `InvoiceProcess`.

**Vista:**
- En `invoice-create.blade.php`: `wire:model.live` en los inputs `type="month"` + hooks `updatedRangeStartDate/EndDate` que llaman `fetchIbdCortes()` para preview reactivo.
- En `invoice-edit.blade.php`: ocultar botón "Sincronizar" para IBD (`@if ($invoice->type != TYPE_IBD && ...)`).

**How to apply:** ver `reference_siiel4_orders_ibd_api.md` para el contrato del endpoint. Los siguientes archivos cubren el ciclo IBD completo:
- `app/Livewire/Invoices/InvoiceCreate.php` (create + fetchIbdCortes preview)
- `app/Livewire/Invoices/InvoiceEdit.php` (uploadFile + deleteInvoice + siiel4Client)
- `resources/views/livewire/invoices/invoice-create.blade.php` (preview tabla cortes)
- `resources/views/livewire/invoices/invoice-edit.blade.php` (botón sync hidden para IBD)

## Regla 11 — Cuidado con timezone en `Carbon::createFromFormat('Y-m', ...)`

El input `type="month"` envía formato `YYYY-MM`. `Carbon::createFromFormat('Y-m', '2025-10')` crea en UTC, no en `America/Bogota` → `startOfMonth()` da septiembre 1 en lugar de octubre 1.

**Solución:** `Carbon::parse($this->range_start_date . '-01')->startOfMonth()` respeta la timezone de la app.

**How to apply:** en cualquier flow IBD que parsee el `range_start_date`/`range_end_date` venidos de un input `type="month"`, usar `parse()` no `createFromFormat()`.
