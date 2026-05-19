---
name: Skills SIIEL — patrones CRUD y UI recurrentes
description: Patrones concretos y reutilizables para construir CRUDs en SIIEL_4 — modales, DataTables, relaciones usuario-entidad
type: feedback
originSessionId: 056d74a9-b51b-418f-ab1b-302343f1809e
---
## CRUD de relación usuario-entidad — patrón estándar SIIEL

**Regla:** Cuando se necesita asociar usuarios a una entidad (bodega, editorial, etc.) con un perfil/rol, el patrón es:
1. Tabla pivote con `idUser`, `idEntidad`, `perfil` (→ roles.id), `state`
2. `WarehouseUser` (y similares) usan `$timestamps = false` y `$guarded = []`
3. Al crear usuario: crear `users` → insertar `model_has_roles` → crear pivote
4. Al editar: actualizar `users` + `model_has_roles` + pivote por separado (sin Eloquent relationships)
5. Nunca permitir eliminar — solo cambiar `state = 0`

**Why:** Los modelos de entidades SIIEL no usan Eloquent relationships declaradas. Todo se maneja con `DB::table()` directo o queries crudas.

**How to apply:**
```php
// Crear usuario de entidad
$user = new \App\User();
$user->name = $request->name;
$user->email = $request->email;
$user->password = Hash::make($request->password);
$user->save();

\DB::table('model_has_roles')->insert([
    'role_id'    => $request->perfil,
    'model_type' => 'App\User',
    'model_id'   => $user->id,
]);

EntidadUser::create([
    'idUser'    => $user->id,
    'idEntidad' => $id,
    'perfil'    => $request->perfil,
    'state'     => 1,
]);
```

---

## Modal editable con data-* attributes — patrón sin AJAX

**Regla:** Para un modal de edición que muestra datos de una fila de tabla, NO usar AJAX si todos los datos ya están en la vista. Usar `data-*` attributes en el botón y JS para poblar el modal.

**Why:** Evita un request extra al servidor. Con DataTables los datos ya están cargados en el DOM.

**How to apply:**
```html
<!-- Botón en la tabla -->
<button class="btn-editar"
    data-wu-id="{{ $u->wu_id }}"
    data-name="{{ $u->name }}"
    data-email="{{ $u->email }}"
    data-perfil="{{ $u->perfil }}"
    data-state="{{ $u->state }}"
    data-toggle="modal" data-target="#modalEditar">
    Editar
</button>

<!-- JS — poblar modal al clic -->
$(document).on('click', '.btn-editar', function () {
    var wuId = $(this).data('wu-id');
    $('#formEditar').attr('action', '{{ url("entidad/update") }}/' + wuId);
    $('#edit_name').val($(this).data('name'));
    $('#edit_email').val($(this).data('email'));
    $('#edit_perfil').val($(this).data('perfil')).trigger('change'); // trigger para Select2
    $('#edit_state').val($(this).data('state'));
});
```

---

## DataTable con exportación Excel/CSV — patrón SIIEL

**Regla:** Para tablas exportables, usar DataTables + Buttons + JSZip CDN. Excluir la columna "Acciones" de la exportación con `exportOptions.columns`.

**Why:** La columna de acciones tiene HTML (botones) que no tiene sentido en Excel.

**How to apply:**
```html
<!-- CSS en @section('head') -->
<link rel="stylesheet" href="https://cdn.datatables.net/1.13.4/css/jquery.dataTables.min.css">
<link rel="stylesheet" href="https://cdn.datatables.net/buttons/2.3.6/css/buttons.dataTables.min.css">

<!-- JS en @section('scripts') -->
<script src="https://cdn.datatables.net/1.13.4/js/jquery.dataTables.min.js"></script>
<script src="https://cdn.datatables.net/buttons/2.3.6/js/dataTables.buttons.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js"></script>
<script src="https://cdn.datatables.net/buttons/2.3.6/js/buttons.html5.min.js"></script>

<!-- Inicialización -->
$('#miTabla').DataTable({
    dom: 'Bfrtip',
    buttons: [
        {
            extend: 'excelHtml5',
            text: 'Excel',
            className: 'btn btn-success btn-sm',
            exportOptions: { columns: [0, 1, 2, 3, 4] } // excluye la última (Acciones)
        },
        {
            extend: 'csvHtml5',
            text: 'CSV',
            className: 'btn btn-info btn-sm',
            exportOptions: { columns: [0, 1, 2, 3, 4] }
        }
    ],
    language: { url: 'https://cdn.datatables.net/plug-ins/1.13.4/i18n/es-ES.json' },
    pageLength: 15,
    order: [[0, 'desc']]
});
```

---

## DataTable Buttons — exportar columnas numéricas como número real (patrón `data-export`)

**Regla:** Cuando una celda muestra un valor formateado (con moneda, HTML, separadores), pero el Excel debe recibir el número puro para poder sumar, usar atributo `data-export` + `format.body` personalizado.

**Why:** Al sobreescribir `format.body`, el auto-strip de HTML de DataTable Buttons se desactiva. Sin el strip manual, columnas con `<span>`, `<code>`, `<strong>` exportan el HTML crudo como texto.

**Trampa crítica:** Si `format.body` retorna `data` sin strip, columnas como Título o Código exportan `"<span class=""title-text"" ...>Título</span>"` en vez del texto.

**How to apply:**

Blade — agregar `data-export` con el float crudo:
```html
{{-- Guardar raw en el controller antes de formatear: $element->total_sales_raw = (float)$element->total_sales --}}
<td class="col-num" data-export="{{ $detail->total_sales_raw }}">
    <strong>{{ $detail->total_sales }}</strong>
</td>
```

JS — botón Excel con `format.body` que hace dos cosas:
```javascript
{
    extend: 'excelHtml5',
    exportOptions: {
        columns: ':visible',
        format: {
            body: function (data, row, column, node) {
                var exp = node.getAttribute ? node.getAttribute('data-export') : null;
                if (exp !== null) return parseFloat(exp);           // columna numérica → número real
                return data ? String(data).replace(/<[^>]+>/g, '').trim() : data; // resto → strip HTML
            }
        }
    }
}
```

Controller — siempre guardar el raw ANTES de mutar el campo de display:
```php
$element->total_sales_raw = (float) $element->total_sales;
$element->total_sales = $row->type_of_currency . ' ' . number_format($element->total_sales, 2, ".", ",");
```

Ejemplo real: [[module_bw_sales_detail]] — columna "Total Venta" en reporte BookWire.

---

## Select2 dentro de modales Bootstrap — requiere dropdownParent

**Regla:** Siempre pasar `dropdownParent` al inicializar Select2 dentro de un modal Bootstrap. Sin esto, el dropdown aparece detrás del modal (z-index issue).

**Why:** Bootstrap eleva el z-index del modal overlay, tapando el dropdown de Select2 que se renderiza en el body.

**How to apply:**
```js
$('.select2-crear').select2({ dropdownParent: $('#modalCrear'), placeholder: '— Selecciona —' });
$('.select2-editar').select2({ dropdownParent: $('#modalEditar') });

// Al poblar programáticamente, siempre usar .trigger('change') para que Select2 actualice
$('#edit_perfil').val(perfilId).trigger('change');
```

---

## Re-abrir modal de creación después de error de validación

**Regla:** Si el POST de creación falla validación, Laravel redirige de vuelta con errores. El modal estará cerrado por defecto. Para reabrirlo automáticamente:

```blade
@if ($errors->any() && !isset($warehouseUser))
    $('#modalCrear').modal('show');
@endif
```

`!isset($warehouseUser)` distingue si es error de creación (sin $warehouseUser) vs error de edición (con $warehouseUser).

---

## Consulta JOIN con historico via users.timestamps

**Regla:** Cuando la tabla pivote no tiene timestamps (ej. `warehouse_user`), usar `users.created_at` / `users.updated_at` como proxy de "fecha de registro" y "última actualización".

**Why:** Evita alterar el esquema (no hay migraciones en SIIEL). Los timestamps de users son suficientemente informativos para histórico de configuración.

**How to apply:**
```php
$users = \DB::table('warehouse_user as wu')
    ->join('users as u', 'u.id', '=', 'wu.idUser')
    ->leftJoin('roles as r', 'r.id', '=', 'wu.perfil')
    ->where('wu.idWarehouse', $id)
    ->select('wu.id as wu_id', 'wu.idUser', 'wu.perfil', 'wu.state',
             'u.name', 'u.email', 'u.created_at', 'u.updated_at',
             'r.name as role_name')
    ->get();
```

---

## Validación de password opcional en edición — patrón SIIEL

**Regla:** En formularios de edición donde el password es opcional (se omite para no cambiar), usar `$request->filled('password')` antes de hash y antes de agregar la regla de validación.

```php
$rules = ['name' => 'required', 'email' => 'required|email'];
if ($request->filled('password')) {
    $rules['password'] = 'min:8|confirmed';
}
$request->validate($rules);

$data = ['name' => $request->name, 'email' => $request->email];
if ($request->filled('password')) {
    $data['password'] = Hash::make($request->password);
}
DB::table('users')->where('id', $userId)->update($data);
```

**Why:** `$request->filled()` verifica que el campo no sea null NI string vacío — más robusto que `isset()` o `!empty()` para inputs de formulario.

---

## Tabla warehause — typo en nombre de tabla de bodegas

**Regla:** La tabla de bodegas se llama `warehause` (con typo, falta la 'h'). El modelo `Warehouse.php` tiene `protected $table = 'warehause'`. Al hacer JOINs o queries raw, usar `warehause`, no `warehouse`.

**Why:** Error histórico en el esquema que no se puede corregir sin migración. El Model compensa con el atributo `$table`.

**How to apply:** En cualquier `DB::table()` o SQL raw que referencie bodegas: `DB::table('warehause')`, no `DB::table('warehouse')`.
