---
name: Skills Livewire — patrones reutilizables
description: addError vs redirect, wire:model.live + updated*, WithFileUploads, dd() trap, redirect a sí mismo
type: feedback
originSessionId: 49bee4d7-2320-4710-82ec-7be2e411800d
---
# Livewire — patrones que se aplican en SPSA y cualquier componente Livewire 3

## Regla 1 — `addError()` vs `redirect()`: NO son equivalentes

`$this->addError('campo', 'mensaje')` + `return` re-renderiza el componente con el error inline (`@error('campo')`). El usuario **conserva todos los datos del formulario**.

`return redirect()->route('...')` provoca navegación vía JS — el componente se destruye y los datos del form se pierden. Hacer `redirect()` a la misma ruta efectivamente es un "F5 disfrazado".

**Why:** patrones tipo `if (empty($x)) { return redirect(...); }` borran lo que el usuario llenó. Sebastian explícitamente cuestionó esto al ver el flow de IBD.

**How to apply:**
- Validación de negocio que el usuario debe corregir → `addError()` + `return`
- Operación finalizada con éxito → `redirect()->route('vista.show', $id)`
- Errores fatales sin recovery → `redirect()` con `session()->flash('error', ...)`

## Regla 2 — `wire:model.live` + hooks `updatedXxx()` para reactividad por campo

Cuando una operación deba dispararse al cambiar un input específico (no en submit), agregar `.live` al `wire:model` y un hook con el nombre del campo en camelCase:

```html
<input wire:model.live="range_start_date" type="month">
```

```php
public function updatedRangeStartDate()
{
    if ($this->type === TYPE_IBD && $this->provider_id && $this->range_end_date) {
        $this->fetchIbdCortes();
    }
}
```

**Why:** `wire:model.live` por sí solo solo dispara re-render. Los hooks `updated*` son el lugar correcto para side-effects condicionales (consultas API, validaciones cross-field).

**How to apply:** SIEMPRE chequear las precondiciones DENTRO del hook (otro campo lleno, tipo correcto). Limpiar estado dependiente si no se cumplen — ej. `$this->ibdCortes = []` cuando una de las dos fechas está vacía.

## Regla 3 — `WithFileUploads`: el archivo se sube ANTES del submit

`use WithFileUploads;` + `wire:model="pdf"` provoca que apenas el usuario seleccione un archivo, Livewire JS lo POSTea a `/livewire/upload-file` y lo guarda en `storage/app/livewire-tmp/`. `$this->pdf` se vuelve un `TemporaryUploadedFile`.

**Cuando llegas al método de submit, `$this->pdf->getRealPath()` ya apunta al archivo en disco.** No hay otro upload.

```php
'archivo' => fopen($this->pdf->getRealPath(), 'r')   // Guzzle multipart
// O para guardar en S3:
Storage::disk('ucl_reports')->put($path, file_get_contents($this->pdf->getRealPath()));
```

**Riesgo:** si el flow tarda > `session.gc_maxlifetime` (default 1440s), PHP GC puede borrar el tmp. `getRealPath()` devuelve `false`. Cubrir con try/catch.

## Regla 4 — `dd()` antes de `save()` es el bug más fácil de cometer

```php
// ← BUG: dd() mata el script ANTES del save
dd($model);
$model->save();
```

Síntomas: el dump muestra `#attributes` con valores correctos pero la BD queda con valores anteriores. **No hay error, solo silencio.** Sebastian cayó en este trampa con InvoiceProcess IBD.

**Tip de diagnóstico:** si `dd($model)` muestra `#changes: array:1` y crees que cambiaste 5 campos, recuerda que `#changes` refleja el ÚLTIMO save que sí corrió, no el estado dirty actual. Para ver lo dirty antes de save: `dd($model->getDirty())`.

**How to apply:** mover el `dd()` DESPUÉS del save, o usar `Log::info()` que no mata el script.

## Regla 5 — Redirect a la misma ruta destruye Livewire state

`return redirect()->route('invoices.create')` desde `InvoiceCreate` (que está en `/invoices/create`) NO es no-op: navega a la misma URL, recrea el componente desde cero. Todos los `public $x` se pierden.

**Why:** Livewire 3 hidrata el componente de cero en cada navegación. No hay "estado de página".

**How to apply:** para validación post-validate(), preferir `addError()` o `session()->flash()` + `return` (sin redirect). El redirect solo cuando el flow legítimamente termina y debe ir a otra ruta.

## Regla 6 — Hooks PHP corren con el `$type` actual, no el del último submit

Los hooks `updated*` corren con el estado actual del componente. Significa que cuando el usuario cambia el `type` con `wire:model.live`, el siguiente `updatedRangeStartDate()` ya verá el nuevo `$type`. No requiere refresh manual.

**Side note:** si tienes un método `tipoCambiado()` (custom action por click/change), úsalo para resetear estado dependiente: `$this->ibdCortes = []`, `$this->invoices = []`, etc. — no asumas que cambiar el tipo limpia automáticamente.
