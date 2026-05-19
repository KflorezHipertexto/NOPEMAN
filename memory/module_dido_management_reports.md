---
name: DIDO — Módulo Gestión de Reportes
description: Módulo en DIDO que permite a ADMIN/SUPER_ADMIN habilitar meses del año actual por proveedor. Reglas, contratos y archivos clave.
type: project
originSessionId: 954abf0b-a18e-4927-b193-6a0f109e3046
---
# Módulo Gestión de Reportes — DIDO (29-abr-2026, VALIDADO en uso real)

Permite a usuarios ADMIN/SUPER_ADMIN controlar qué meses del año actual están visibles en los reportes de Bookwire (provider 1) y Libranda (provider 2). HN-DC (provider 3/4) NO se controla.

**Estado:** ✅ Funcionando en producción local desde 29-abr-2026. Sebastian validó el flujo completo (toggle meses, persistencia, modal de bloqueo, dropdown filtrado).

## Reglas de negocio

- Solo se controlan meses del **año en curso**. Años anteriores: todos los meses habilitados implícitamente (sin documento en BD).
- Sin documento en `report_periods` para el año actual + provider 1|2 → **todos los meses están deshabilitados**.
- Provider 3/4 → siempre todos habilitados.
- El dropdown de años en `Reports/Filtrator.vue` va dinámico desde 2024 hasta `currentYear`.
- El dropdown de meses oculta los no habilitados cuando el año seleccionado es el actual.
- Si fuerzan `?month=XX` por URL, backend valida y devuelve `monthDisabled=true` con dataReport vacío + modal de alerta en frontend.

## Archivos clave

**Backend:**
- `app/Models/ReportPeriod.php` — Mongo collection `report_periods`. Campos: `provider` (int), `year` (string '2026'), `months` (array '01'..'12'), `updated_by`.
- `app/Http/Middleware/CheckAdmin.php` — alias `isadmin` en `Kernel.php`. Permite ADMIN + SUPER_ADMIN.
- `app/Http/Controllers/ManagementController.php` — `index()`, `save()`, helper `getMonths()`.
- `app/Http/Controllers/ProviderController.php` — métodos privados `isMonthEnabled()` y `getEnabledMonths()` (única fuente de verdad para la lógica de habilitación). Las dos respuestas Inertia (`Reports/List` y `Reports/AdminReport`) reciben las props `monthDisabled` y `enabledMonths`.
- `app/Http/Middleware/HandleInertiaRequests.php` — agregado `flash.success` / `flash.error` (Inertia 1.x NO los comparte por defecto; sin esto, banner de éxito en Management/Reports no aparece).
- `routes/web.php` — grupo `Route::middleware(['auth', 'isadmin'])->prefix('management')->name('management.')` con `reports.index` y `reports.save`.

**Frontend:**
- `resources/js/Layouts/AuthenticatedLayout.vue` — nuevo dropdown "Gestión" para ADMIN/SUPER_ADMIN con submenú "Reportes". Cierre de submenús unificado por click fuera.
- `resources/js/Pages/Management/Reports.vue` — vista nueva: card por proveedor (Bookwire, Libranda) con grid de 12 checkboxes, save independiente por card, banner de flash success.
- `resources/js/Pages/Reports/Filtrator.vue` — `yearOptions` dinámico (currentYear..2024), prop `enabledMonths`, computed `displayMonthOptions` que filtra meses solo cuando year seleccionado === currentYear.
- `resources/js/Pages/Reports/List.vue` — props `monthDisabled` y `enabledMonths`. Banner azul informativo encima del Filtrator. Modal `<teleport to="body">` que se abre cuando `monthDisabled === true`.
- `resources/js/Pages/Reports/AdminReport.vue` — solo banner informativo (sin modal: provider 3/4 nunca queda deshabilitado).

## Contrato de props

**`GET /management/reports` → Inertia `Management/Reports`:**
```
{ currentYear: '2026', providers: [{ id: 1, name: 'Bookwire', enabledMonths: ['01',...] }, { id: 2, name: 'Libranda', enabledMonths: [...] }] }
```

**`POST /management/reports/save`:**
```
{ provider: 1|2, year: '2026', months: ['01',...] }
```

**`GET /reports?provider=X` → Inertia `Reports/List`:**
- Agregadas las props `monthDisabled: bool` y `enabledMonths: string[]`.

## Trampas a evitar

- **Filtrator: NO condicionar el filtro a `enabledMonths.length > 0`**. Si está vacío y el year es el actual, hay que devolver `[]` (no los 12). De lo contrario el dropdown muestra meses no habilitados.
- **Inertia 1.x no comparte `flash` por defecto** — explícitamente añadir en `HandleInertiaRequests::share()` o el banner de éxito en Management/Reports no aparece.
- **`isadmin.super` ≠ `isadmin`**: el alias `isadmin.super` (existente) solo permite SUPER_ADMIN. Para ADMIN+SUPER_ADMIN se creó alias `isadmin` nuevo apuntando a `CheckAdmin`. No reutilizar `isprovider` (incluye PROVEEDOR).
- **Provider en `ProviderController@index`**: para usuarios `PROVEEDOR` el provider viene de `$user->provider_id`, no del request. Para ADMIN/SUPER_ADMIN viene de `$request->provider`. La validación `isMonthEnabled` usa la lógica correcta: `$user->type === 'PROVEEDOR' ? (int) $user->provider_id : (int) $request->provider`.
- **Export con mes deshabilitado**: NO se valida (caso borde, lo ven los admin). Si el bug aparece, agregar validación en `exportData()`.
- **TIPO de `provider` en el documento Mongo**: debe ser `int`, NO string. Si se inserta manualmente desde Compass como `"provider": "1"`, el `where('provider', $provider)` con `$provider` int del controller NO matchea. Mongo es type-strict en filtros (ver `skills_mongo_patterns.md`).

## Insert manual de referencia (Mongo Compass)

```json
{
  "provider": 1,                    // INT — sin comillas
  "year": "2026",                   // STRING — con comillas
  "months": ["01", "02", "03"],     // ARRAY de strings zero-padded
  "updated_by": "<user_id_string>",
  "created_at": { "$date": "2026-04-29T18:00:00.000Z" },
  "updated_at": { "$date": "2026-04-29T18:00:00.000Z" }
}
```

Lo ideal es **no insertar a mano**: usar la vista `/management/reports` que castea correctamente vía `(int) $request->provider`.
