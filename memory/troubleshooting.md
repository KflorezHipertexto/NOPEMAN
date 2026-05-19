---
name: Troubleshooting — Guía de resolución de problemas
description: Guía rápida de diagnóstico y resolución para los problemas más comunes en SIIEL_4, SPSA y DIDO — con causas raíz, síntomas y fixes verificados
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Troubleshooting — Guía de Resolución

---

## 1. Problemas de inventario / stock

### Stock no descuenta al enviar remisión
**Síntoma:** `enviarRemision` marca estado=1 pero el inventario no cambia.
**Causa:** `historicoPicking=1` e `inventarioHipertexto>0` pero el auto-descuento no encontró posiciones.
**Diagnóstico:**
```sql
SELECT * FROM warehouse_transfers_detail WHERE idRemision = X;
SELECT * FROM products_location_stock WHERE products_id = Y AND loc_cod != 'TRANSITO';
```
**Fix:** verificar si el producto es un pack. Si `products_id = sku_principal`, buscar secundarios primero:
```php
ProductPack::where('sku_principal', $detalle->products_id)->pluck('sku_secundario');
```

### TRANSITO creado con cantidad incorrecta al eliminar línea
**Síntoma:** al eliminar una línea, `products_location_stock` loc_cod=TRANSITO tiene cantidad mayor a lo pickeado.
**Causa:** `inventarioHipertexto` no se decrementó correctamente en `elegirPosicionProductoWarehouse`.
**Fix correcto:** `max(0, inventarioHipertexto - $cantidad)` — nunca poner en 0 de golpe.
**Fórmula correcta en eliminación:** `cantidadPickeada = cantidad - inventarioHipertexto`

### TRANSITO fantasma en órdenes sin factura
**Síntoma:** anulación de orden SIN factura crea entrada TRANSITO en `products_location_stock`.
**Causa:** condición `empty($order->invoice) || (picked_quantity >= 1)` — lógica invertida.
**Fix:** `!empty($order->invoice) && !is_null($op->picked_quantity) && $op->picked_quantity >= 1`

---

## 2. Problemas de facturación

### validateOrder no crea report_sales_detail para un producto
**Síntoma:** el libro no aparece en el corte del editor después de facturar.
**Causas posibles:**
1. `$op->__skipReportSalesDetail` está seteado → revisar si el producto es un pack
2. `try/catch` capturó error silenciosamente → revisar `laravel.log` por `validateOrder report_sales_detail:`
3. El producto es un pack: el pack se salta, se esperan las filas de los secundarios

### Promoción no aplica al facturar
**Síntoma:** el porcentaje del editor no cambia aunque haya promoción activa.
**Diagnóstico:**
```php
Promotion::getApplicableFor($productId, $manufacturerId); // ¿retorna null?
```
**Causas:** SKU excluido explícitamente; promo vencida (`is_active=0` o fuera de fechas); no hay promo para ese manufacturer y tampoco SKU específico.

---

## 3. Problemas de APIs externas

### Amazon 429 en commands
**Síntoma:** `amazon:manage_products_tail` falla con HTTP 429.
**Causa:** se están procesando más de 5 req/seg.
**Fix:** reducir BATCH_SIZE o aumentar delay entre requests en `ManageProductsTail`.

### Amazon `ACCEPTED` pero cambio no visible
**Síntoma:** `patchListingsItem` retorna ACCEPTED pero el precio/stock no cambia en Amazon.
**Diagnóstico:** llamar `getListingsItem` post-ACCEPTED:
- Si retorna null → SKU no tiene listing → usar `--action=create` primero
- Si retorna DISCOVERABLE (sin BUYABLE) → enviar precio+stock juntos con `--action=offer`
- Si hay issue "below minimum price" → ajustar en Seller Central o reducir `decrementUsd`

### Amazon FK violation en Observer
**Síntoma:** error `SQLSTATE[23000]: Integrity constraint violation: 1452` en Observer.
**Causa:** `marketplace_amazon_products.connection_id` = 0 o NULL → FK falla en tail.
**Fix:**
```sql
UPDATE marketplace_amazon_products SET connection_id = 31
WHERE connection_id IS NULL OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);
```

### VTEX: json_decode retorna null
**Síntoma:** `getProductVtex()` retorna null aunque el producto exista.
**Causa:** VTEX respondió texto plano, no JSON.
**Fix:** verificar null antes de comparar:
```php
if (is_null($vtex_product) || $vtex_product == "Product not found...") { ... }
```

### SIMEH 429
**Síntoma:** SIMEH reporta `cURL HTTP_CODE ERROR: 429` al enviar lotes.
**Causa:** throttle global del grupo `api` (60 req/min por IP).
**Fix:** `->withoutMiddleware('throttle:60,1')` en la ruta.

---

## 4. Problemas de importación CSV

### "Invalid Spreadsheet file" al importar
**Síntoma:** `PhpOffice\PhpSpreadsheet\Reader\Exception: ... is an Invalid Spreadsheet file`
**Causa más común:** archivo tiene bytes de control (0x7F de Rappi) → mime detection lo ve como `data` no como `text/csv`.
**Diagnóstico:**
```bash
file ARCHIVO.csv         # si dice "data" en lugar de "CSV Unicode text" → bytes raros
grep -bao $'\x7f' ARCHIVO.csv  # localiza offsets del byte DEL
```
**Fix:** strip de control bytes + extensión .csv:
```php
$contents = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', file_get_contents($path));
file_put_contents($newPath . '.csv', $contents);
Excel::toCollection(new Importer(), $newPath . '.csv', null, \Maatwebsite\Excel\Excel::CSV);
```

### CSV con tildes/ñ corruptos en Excel
**Causa:** separador `,` en lugar de `;`, o falta BOM UTF-8.
**Fix:**
```php
fputs($handle, "\xEF\xBB\xBF");          // BOM UTF-8
fputcsv($handle, $row, ';');              // separador ;
```

---

## 5. Problemas de Eloquent / ORM

### Model no guarda datos (save() silencioso)
**Causa más probable:** hay un `dd()` antes del `save()`.
**Diagnóstico:** buscar `dd(` en el método → mover después del `save()`.
**Segunda causa:** `freshTimestamp()` sobreescrito → rompe inserts en Laravel 7 (silencioso).

### `updateOrCreate` falla con duplicate key
**Causa:** el WHERE de `updateOrCreate` no coincide con la unique constraint.
**Diagnóstico:** `SHOW CREATE TABLE tabla_destino` → ver la unique constraint real → ajustar el WHERE.

### Relación no actualizada después de nuevos registros
**Síntoma:** `$model->relacion->count()` retorna el valor anterior.
**Causa:** la relación queda cacheada en memoria.
**Fix:** `$model->load('relacion')` o `$model->relacion()->get()` (con paréntesis = nueva query).

---

## 6. Problemas de MongoDB (DIDO)

### Query no encuentra documento que visualmente existe
**Causa:** type mismatch — `provider: "1"` (string) ≠ `provider: 1` (int) en Mongo.
**Diagnóstico:**
```javascript
db.report_periods.findOne({provider: {$type: "string"}})
```
**Fix:**
```javascript
db.report_periods.updateMany(
  {provider: {$type: "string"}},
  [{$set: {provider: {$toInt: "$provider"}}}]
)
```

### Flash message no aparece en Inertia
**Causa:** Inertia 1.x no comparte `flash` por defecto.
**Fix:** agregar en `HandleInertiaRequests::share()`:
```php
'flash' => [
    'success' => fn () => $request->session()->get('success'),
    'error'   => fn () => $request->session()->get('error'),
],
```

---

## 7. Problemas de deploy

### Deploy falla con error de sintaxis PHP
**Causa más probable:** código escrito para PHP 8.x con sintaxis incompatible con PHP 7.4.
**Diagnóstico:** verificar en local con el PHP correcto:
```bash
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe -l app/Http/Controllers/Archivo.php
```
**Operadores incompatibles en PHP 7.4:** `??=`, `match()`, `str_contains()`, `str_starts_with()`, named arguments.

### Cherry-pick vacío ("empty, possibly due to conflict resolution")
**Causa:** o estás en la rama equivocada, o el commit ya está en el destino.
**Diagnóstico:**
```bash
git branch --show-current            # verificar rama actual
git log --oneline -5                 # ver si el commit ya está
git cherry-pick --abort              # limpiar el estado
```

### Rollback necesario urgente
```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

---

## 8. Problemas de Carbon / timezone

### Filtro de mes equivocado (octubre → septiembre)
**Causa:** `Carbon::createFromFormat('Y-m', '2025-10')` crea en UTC, `startOfMonth()` opera en Bogotá.
**Fix:**
```php
Carbon::parse($dateStr . '-01') // ← respeta timezone de la app
```

---

## 9. Problemas de password / autenticación

### Usuario no puede loguearse después de cambio de contraseña
**Causa probable en SIIEL_4:** doble hash — se pasó `bcrypt($pwd)` al modelo que ya tiene `setPasswordAttribute`.
**Diagnóstico:** intentar `Hash::check('password_plano', $user->password)` con tinker.
**Fix:** regenerar password pasando el valor en plano:
```php
$user->password = 'nueva_contraseña_en_plano';
$user->save();
```

---

## 10. Problemas de Select2 dentro de modales

### Select2 no muestra el dropdown
**Causa:** falta `dropdownParent: $('#mi-modal')`.

### Select2 se ve cortado o de ancho 0
**Causa:** falta `width: '100%'`.

### Select2 dropdown abre pero no se puede escribir
**Causa:** Bootstrap modal roba el focus. Agregar:
```js
$(document).on('select2:open', function () {
    var input = document.querySelector('.select2-container--open .select2-search__field');
    if (input) { input.focus(); }
});
```

---

## Quick reference — comandos de diagnóstico

```bash
# SIIEL_4 producción
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan amazon:diagnose --connection=31"
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan vtex:sps --connection=1 --sku=XXX"

# Local artisan
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan tinker
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan route:list

# BD producción (via SSH)
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT...'"
```
