---
name: Skills Eloquent — quirks de comportamiento
description: Bug truthy-string en if (Constant), #changes vs getDirty(), $fillable solo bloquea mass assignment
type: feedback
originSessionId: 49bee4d7-2320-4710-82ec-7be2e411800d
---
# Eloquent — quirks que muerden silenciosamente

## Regla 1 — `if (Constant::TYPE_X)` es SIEMPRE truthy si la constante es un string no vacío

```php
// BUG: 'impreso' es truthy → este if SIEMPRE entra, sin importar el tipo real
if (InvoiceProcess::TYPE_IMPRESO) {
    // se ejecuta para impreso, ebook, ibd, inventory...
}

// CORRECTO:
if ($this->invoice->type === InvoiceProcess::TYPE_IMPRESO) {
```

Encontrado en `InvoiceEdit::changeStatus()` — la query a `report_sales` corría para todos los tipos (silenciosamente fallaba para los que no aplicaban porque no había match en la tabla).

**Why:** PHP evalúa cualquier string no vacío como `true`. El error pasa desapercibido porque la query interna falla sin throw.

**How to apply:** SIEMPRE comparar contra una propiedad. Cuando veas `if (Class::CONSTANT)`, es bug.

## Regla 2 — `#changes: array:N` NO es el dirty state actual

En el dump de un modelo con `dd($model)`:
- `#attributes`: valores actuales en memoria (post-asignaciones)
- `#original`: snapshot de la última sincronización con BD (post-último-save o post-find)
- `#changes`: lo que cambió en la **última operación save() exitosa** — no lo dirty actual

Si haces:
```php
$model->total_pvp += 5739660;     // dirty
$model->total_provider += 1434910; // dirty
dd($model);                        // ← #changes muestra el save anterior, NO estos cambios
```

Para ver lo dirty antes de un save futuro: `dd($model->getDirty())`.

**Why:** Sebastian llegó a la conclusión "el save no guarda" basado en `#changes: array:1`. La realidad: el save sí iba a guardar todo, pero un `dd()` antes lo impedía.

**How to apply:** distinguir mentalmente "lo que estoy a punto de guardar" (`getDirty()`) de "lo que se guardó la vez pasada" (`#changes`).

## Regla 3 — `$fillable` solo bloquea mass assignment, NO `save()`

```php
// $fillable NO incluye 'siiel_ids'
$model->siiel_ids = json_encode([185]); // funciona — direct assignment
$model->save();                          // se guarda en BD igual
```

`$fillable` solo restringe `Model::create([...])`, `Model::update([...])`, `$model->fill([...])`. La asignación directa de propiedad pasa por encima.

**Why:** confusión común — al ver que un campo no está en `$fillable`, se asume que `save()` no lo persistirá. Falso.

**How to apply:** si quieres bloquear escritura completa, usa `$guarded` o no expongas el setter. `$fillable` es solo defensa contra `request()->all()` directo a `create()`.

## Regla 4 — `Carbon::createFromFormat('Y-m', ...)` ignora la timezone de la app

```php
// App timezone = America/Bogota (-05:00)
$d = Carbon::createFromFormat('Y-m', '2025-10');
// d->date = "2025-09-30 19:00:00 America/Bogota"  ← UTC midnight convertido a Bogotá
$d->startOfMonth();
// → 2025-09-01, NO 2025-10-01
```

`createFromFormat` por default crea el Carbon en UTC. Cuando el sistema lo lee en otra timezone, se desplaza. `startOfMonth()` opera en local timezone, llevándolo al mes anterior.

**Solución:** usar `Carbon::parse('2025-10-01')` que respeta la timezone de la app, o pasar timezone explícita: `Carbon::createFromFormat('Y-m', '2025-10', config('app.timezone'))`.

**Why:** caso real — el query API IBD enviaba `fecha_inicial >= 2025-09-01` cuando el usuario seleccionó octubre, encontrando cortes que NO debían incluirse.

**How to apply:** evitar `createFromFormat` con formatos parciales (`Y-m`, `Y`). Usar `parse()` con string ISO completo (`'2025-10-01'`) o `Carbon::create($year, $month, 1, 0, 0, 0, config('app.timezone'))`.

## Regla 5 — Eager-loaded relationship queda cacheada

```php
$invoice->invoiceProcesseds->sum('processed_value');  // 1ra vez → query
// ... más código que CREA InvoiceProcessed nuevos ...
$invoice->invoiceProcesseds->pluck('processed_invoice'); // ← usa cache, NO ve los nuevos
```

Una vez accedida la relación con `->relacion` (sin paréntesis), el resultado queda cacheado en el modelo. Las creaciones posteriores no aparecen sin reload.

**Solución:** `$invoice->load('invoiceProcesseds')` o `$invoice->invoiceProcesseds()->get()` (con paréntesis = nueva query).

**How to apply:** si la relación se accede pre y post cambios en sus registros, hacer `load()` explícito entre medias.
