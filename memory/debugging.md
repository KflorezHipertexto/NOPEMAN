---
name: Debugging — Guía cross-project
description: Patrones, herramientas y flujos de debugging para SIIEL_4, SPSA y DIDO — diagnóstico en capas, trampas silenciosas, logs
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Debugging — Guía Cross-Project

## Principio fundamental: diagnóstico antes de tocar código

Ante cualquier bug: **leer logs → reproducir → localizar → proponer fix → confirmar**. Nunca modificar código sin saber la causa raíz.

---

## 1. Herramientas por proyecto

### SIIEL_4 (Laravel 7, PHP 7.4)
```bash
# Log en producción (tiempo real)
ssh siiel4 "tail -f /home/siiel/siiel_4/storage/logs/laravel.log"

# Últimas 50 líneas
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"

# Tinker (lectura) — identificar estado en BD
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan tinker

# Ver rutas registradas
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan route:list

# Limpiar cachés
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan config:cache && php artisan view:cache"
```

### Amazon SP-API
```bash
# Diagnóstico en capas
php artisan amazon:diagnose --connection=31

# Orden específica
php artisan amazon:check_order --connection=31 --order_id=XXX

# SKU específico
php artisan amazon:manage_products_tail --connection=31 --action=stock --sku=ID
```

### VTEX
```bash
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan vtex:sps --connection=1 --sku=XXXX"
```

---

## 2. Trampas silenciosas más comunes

### `dd()` antes de `save()` — bug frecuente
```php
// BUG: el dd() mata el script ANTES del save
dd($model);      // ← muestra #attributes correctos
$model->save();  // ← nunca se ejecuta
```
**Síntoma:** dump muestra valores correctos, BD no cambia, sin error.
**Diagnóstico:** revisar `#changes` en el dump — si muestra el save ANTERIOR (no el dirty actual), hay un dd() cortando el flujo.
**Fix:** usar `Log::info($model->getDirty())` en lugar de `dd()` para ver dirty sin matar el script.

### `if (Class::CONSTANT)` siempre es truthy
```php
if (InvoiceProcess::TYPE_IMPRESO) {  // 'impreso' → truthy SIEMPRE
    // ejecuta para todos los tipos
}
// CORRECTO:
if ($invoice->type === InvoiceProcess::TYPE_IMPRESO) { ... }
```

### `json_decode` retorna null silenciosamente
Cuando una API retorna texto plano en lugar de JSON, `json_decode()` retorna `null` sin lanzar excepción. Síntoma: comparaciones contra strings siempre fallan.
```php
// SIEMPRE verificar null antes de comparar
if (is_null($response) || $response == "Product not found...") { ... }
```

### Relación Eloquent cacheada
```php
$invoice->products->count();  // query
// ... código que crea nuevos productos ...
$invoice->products->count();  // usa cache — NO ve los nuevos
// Fix:
$invoice->load('products');   // refresca
```

### `#changes` ≠ dirty actual
- `#changes` = lo que se guardó en el ÚLTIMO save exitoso.
- `getDirty()` = lo que se va a guardar en el PRÓXIMO save.
No confundirlos al depurar.

---

## 3. Flujo de debugging de APIs externas

**Orden correcto (no saltar pasos):**
1. ¿Funciona la autenticación? → testear con endpoint más simple (ej. `getMarketplaceParticipations`)
2. ¿El método tiene la firma correcta? → revisar versión del SDK y parámetros exactos
3. ¿La API retorna JSON? → `is_null(json_decode($response))` como check
4. ¿El error es de código o de cuenta/permisos? → revisar headers de error antes de cambiar código
5. ¿La operación asíncrona realmente se aplicó? → hacer GET de verificación post-write

**Amazon SP-API diagnóstico en capas:**
```
1. SellersApi::getMarketplaceParticipations → falla = credenciales
2. CatalogApi::searchCatalogItems(isbn)    → falla = firma del método o cuenta
3. FeedsApi::createFeedDocument            → falla = LWA scope
4. ListingsApi::patchListingsItem (PRODUCT)→ falla 403 = rol no aprobado
5. getListingsItem post-ACCEPTED            → ver ASIN, URL, estado, issues
```

**VTEX diagnóstico:**
```
vtex:sps --sku=X → ver respuesta cruda
→ null/false en json_decode → API retornó texto plano
→ "same RefId with Product Id X" → usar ese ID
→ "Product already created" → producto existe, usar su ID
```

---

## 4. Debugging de Eloquent Observers

Observers que fallan silenciosamente son los más difíciles. Checklist:
1. ¿Está registrado en `AppServiceProvider::boot()`?
2. ¿El `updated()` recibe el modelo con los cambios en `wasChanged()`?
3. ¿El try-catch dentro del observer está capturando y logueando?
4. ¿La FK que inserta existe en la tabla referenciada?
5. ¿Hay triggers MySQL haciendo lo mismo (duplicación)?

**Log canónico de Observer:**
```php
logger()->error("[Amazon Observer WarehouseProducts] product_id:{$productId} — " . $e->getMessage());
```
El prefijo `[Observer]` permite filtrar con `grep` en el log.

---

## 5. Debugging de queries SQL

### Imprimir la query real
```php
// En local — ver SQL + bindings
DB::enableQueryLog();
// ... código con queries ...
dd(DB::getQueryLog());

// En un modelo específico
Model::query()->toSql();
```

### Diagnosticar timeout
1. Copiar la query del QueryLog
2. Ejecutar en MySQL Workbench o via SSH con `EXPLAIN SELECT ...`
3. Ver si hay `Using filesort` o `full table scan` → candidato a índice
4. Agregar índice compuesto sin migración: `ALTER TABLE t ADD INDEX idx_name (col_a, col_b)`

### JOINs que multiplican filas
Si un reporte tiene valores duplicados tras agregar un JOIN:
- Sin `GROUP BY opm.id` → una fila por join, valores de SUM/COUNT se multiplican
- Con `GROUP BY orders.id, opm.id` → una fila por método de pago por orden
- Usar `COALESCE` para retrocompatibilidad con órdenes sin la tabla relacionada

---

## 6. Debugging de imports CSV

**Si falla con "Invalid Spreadsheet file":**
```bash
file ARCHIVO.csv                     # debe decir "CSV Unicode text", si dice "data" → bytes raros
grep -bao $'\x7f' ARCHIVO.csv       # busca byte DEL (0x7F) de Rappi
```

**Fix:** strip de control bytes antes de pasar a PhpSpreadsheet:
```php
$contents = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', $contents);
file_put_contents($csvPath, $contents); // con extensión .csv para que canRead() funcione
```

---

## 7. Debugging de Carbon/timezone

**Síntoma:** query filtra mes equivocado (octubre → septiembre).
**Causa:** `Carbon::createFromFormat('Y-m', '2025-10')` crea en UTC, luego `startOfMonth()` opera en Bogotá → salta al mes anterior.
**Fix:** `Carbon::parse($dateStr . '-01')` respeta timezone de la app.

---

## 8. Debugging de MongoDB (DIDO)

**El query no encuentra documentos que existen:**
1. Verificar tipos: `db.coleccion.findOne({campo: {$type: "string"}})` — Mongo es type-strict
2. `provider: "1"` ≠ `provider: 1` — si se insertó como string y la query usa int, no matchea
3. Fix masivo: `db.col.updateMany({provider: {$type: "string"}}, [{$set: {provider: {$toInt: "$provider"}}}])`

---

## 9. Debugging de deploy

**Verificar estado del servidor:**
```bash
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"    # commit activo
ssh siiel4 "cat ~/deploy.log"                               # log Sebastian
ssh siiel4 "php artisan config:show app.debug"              # ver si debug ON
```

**Rollback rápido:**
```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

---

## 10. Anti-patrones de debugging

- `dd($th)` en catch de producción — rompe la response JSON/HTML. Usar `Log::error($th->getMessage())`
- `var_dump()` en handlers de API — contamina respuestas (VtexHandler tiene uno en línea ~1002)
- Cambiar código sin reproducir el bug primero
- Asumir que `ACCEPTED` de Amazon = cambio aplicado (siempre hacer getListingsItem)
- Asumir que datos en BD son del tipo correcto (MongoDB: verificar con `$type`)

---

## 11. Checklist de debugging rápido

```
[ ] Revisar logs (laravel.log primero)
[ ] Reproducir localmente con el mismo input
[ ] Usar tinker/dd para inspeccionar estado BD
[ ] Verificar tipo de dato retornado (null, false, string, object)
[ ] Activar QueryLog si el problema parece de SQL
[ ] Verificar que el código que "modifica" no tiene un dd() antes del save()
[ ] Para APIs externas: testear endpoint base antes de endpoint complejo
[ ] Para Observers: verificar registro en AppServiceProvider y try-catch
[ ] Para Carbon: usar parse() en lugar de createFromFormat() con formatos parciales
```
