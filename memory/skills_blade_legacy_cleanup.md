---
name: SIIEL_4 — Convenciones de Blade post-migración SIIEL 3
description: Cómo Sebastian quiere ver el Blade en SIIEL_4 después de eliminar la conexión siiel_3 — variables sin sufijos legacy, null-coalescing, y mapeo cuando una vista vieja todavía referencia $products_siiel_3 / $descriptions_siiel_3
type: feedback
originSessionId: 9c41b316-f607-4f91-9bb6-fd45598d624f
---
Validado por Sebastian al homologar `actualizar_duplicar_siiel.blade.php` y `WarehouseController` (2026-05-07).

## Regla 1 — Sin nombres con sufijo `_siiel_3` ni `Siiel4`

**Why:** la conexión `DB::connection('siiel_3')` ya fue eliminada del proyecto. Cualquier variable o comentario que la referencie es código muerto que confunde al próximo lector.

**How to apply:**
- Renombrar al concepto del dominio:
  - `$products_siiel_3` / `$productoSiiel4` → `$producto`
  - `$descriptions_siiel_3` → `$descripcion`
  - `$categoriasSiiel4` → `$categorias` (o eliminar si no se usa)
- Borrar comentarios del estilo `// $x = DB::connection('siiel_3')->table(...)`
- Borrar bloques `/* ... */` legacy de métodos antiguos como `actualizarFicha($sku, $tabla, $campo, $valor)`
- Si la vista compartida espera el nombre legacy, **no parchar con alias** (`$products_siiel_3 = $producto;`) — actualizar la vista al nuevo nombre.

## Regla 2 — Validación con `??` (null-coalescing), no con `isset()? :`

**Why:** cita textual: *"si revisas actualizarFicha() y duplicarFicha() no tenemos nada de siiel3, en caso tal de que algo no exista o esté vacío se valida de manera ternaria `?? ''`."* Más conciso y refleja que el modelo Eloquent puede ser `null` (no existe el registro) sin necesidad de chequear cada propiedad.

**How to apply:**
- En `value="..."` de inputs:
  ```blade
  // ❌
  value="{{ isset($producto->products_name) ? $producto->products_name : '' }}"
  // ✅
  value="{{ $producto->products_name ?? '' }}"
  ```
- En `<option>` precargada:
  ```blade
  // ✅
  <option value="{{ $producto->products_country ?? 'Colombia' }}">
      {{ $producto->products_country ?? 'Colombia' }}
  </option>
  ```
- En textarea descripción:
  ```blade
  <textarea name="products_description">{{ $descripcion->products_description ?? '' }}</textarea>
  ```
- Para defaults numéricos: `{{ $producto->products_weight ?? 0 }}`. Si necesitas formateo, sigue siendo `?? 0` y luego transformas: `{{ ($producto->products_weight ?? 0) * 1000 }}`.

## Regla 3 — Vistas compartidas crear/duplicar/actualizar usan `$tipoVista`

**Why:** Sebastian mantiene una sola vista Blade para los tres modos cuando el form es esencialmente el mismo. La diferenciación es server-side, no JS.

**How to apply:**
- Hidden input siempre: `<input type="hidden" name="tipoVista" value="{{ $tipoVista }}">`
- Footer condicional: `@if($tipoVista=='duplicar') Duplicar @elseif($tipoVista=='actualizar') Actualizar @endif`
- Bloques exclusivos (ej. lista de pack_skus al duplicar) van envueltos en `@if($tipoVista=='duplicar')`.
- POST único con ramificación en el controlador:
  ```php
  if ($request->input('tipoVista') === 'duplicar') {
      return $this->duplicarFicha($request);
  }
  ```
- NO crear endpoints distintos por modo — un solo POST y delegar internamente.

## Regla 4 — Pasar Collections vacías en lugar de `null` cuando una variable es opcional

**Why:** evita `Undefined variable` warnings y ruido de `isset()` en la vista cuando un modo no aplica esa data.

**How to apply:**
- En `actualizarProductoSiiel`: `$packsAsociados = collect();` aunque el bloque de pack sólo lo lea cuando `$tipoVista=='duplicar'`. La vista puede hacer `$packsAsociados->isEmpty()` sin fallar.
- Aplica también para `$editoriales = collect()`, `$categorias = collect()` cuando no se cargan en ese modo.

## Aplicación práctica — checklist al limpiar una vista vieja con `_siiel_3`

1. Grep en la vista por `siiel_3`, `Siiel4`, `siiel4` y reemplazar nombres
2. Grep en el controlador por `DB::connection('siiel_3')` — eliminar líneas comentadas y descomentadas
3. Reemplazar `isset($x->y) ? $x->y : ''` por `$x->y ?? ''`
4. Verificar que el `compact()` del return coincida con las variables que la vista realmente consume (eliminar las huérfanas)
5. Probar los tres modos (crear/duplicar/actualizar) si la vista es compartida
