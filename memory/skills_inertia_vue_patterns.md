---
name: Skills Inertia + Vue 3 (DIDO)
description: Patrones Inertia 1.x + Vue 3 en DIDO. Flash share manual, modal con teleport, spinner por botón, navegación con dropdowns y click-outside, route().current con wildcard
type: feedback
originSessionId: 954abf0b-a18e-4927-b193-6a0f109e3046
---
# Inertia + Vue 3 — Patrones (DIDO)

DIDO usa **Inertia 1.x + Vue 3 + Tailwind + vue-multiselect**. Patrones que funcionan bien en este stack y trampas a evitar.

## Regla 1 — Inertia 1.x NO comparte `flash` por defecto

`HandleInertiaRequests::share()` debe agregarlo explícitamente o `usePage().props.flash` será `undefined`:

```php
// app/Http/Middleware/HandleInertiaRequests.php
return array_merge(parent::share($request), [
    'auth' => fn () => /* ... */,
    'flash' => [
        'success' => fn () => $request->session()->get('success'),
        'error' => fn () => $request->session()->get('error'),
    ],
]);
```

En el controller: `return back()->with('success', 'Mensaje');`

En la vista Vue:
```js
const page = usePage();
const flashSuccess = ref(page.props.flash?.success || null);

watch(() => page.props.flash?.success, (val) => {
    if (val) {
        flashSuccess.value = val;
        setTimeout(() => { flashSuccess.value = null; }, 4000);
    }
});
```

**Why:** Inertia 1.x cambió esto respecto a 0.x. Sin el share, los banners de éxito tras `router.post` no aparecen. Visto en módulo Gestión de Reportes (DIDO).

## Regla 2 — Modal con `<teleport to="body">` para evitar stacking issues

```html
<teleport to="body">
    <div v-if="showDisabledModal"
         class="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
        <div class="bg-white rounded-xl shadow-xl max-w-md w-full mx-4 p-6">
            <!-- contenido -->
        </div>
    </div>
</teleport>
```

**Why:** un `fixed inset-0 z-50` dentro de un contenedor con `transform`, `filter` o `overflow:hidden` queda atrapado en ese contexto y se ve cortado. `<teleport>` lo monta directo en `<body>`.

**How to apply:** SIEMPRE usar `<teleport to="body">` para modales/overlays globales. No improvisar `position: fixed` dentro de la jerarquía del componente padre.

## Regla 3 — Spinner por botón con `onFinish`

Cuando hay varios botones en la misma vista (ej. card por card en Management/Reports), evitar un spinner global. Patrón:

```js
const savingState = reactive({});
props.providers.forEach(p => { savingState[p.id] = false; });

const save = (provider) => {
    savingState[provider.id] = true;
    router.post(route('management.reports.save'),
        { provider: provider.id, year: props.currentYear, months: localState[provider.id] },
        {
            preserveScroll: true,
            onFinish: () => { savingState[provider.id] = false; },
        }
    );
};
```

```html
<button :disabled="savingState[provider.id]" class="...disabled:opacity-60 disabled:cursor-not-allowed">
    <svg v-if="savingState[provider.id]" class="animate-spin h-4 w-4">...</svg>
    {{ savingState[provider.id] ? 'Guardando...' : 'Guardar' }}
</button>
```

**Why:** UX clara — el usuario ve qué botón está procesando y los demás siguen activos.

## Regla 4 — `router.post` con `preserveScroll: true`

Cuando un guardado no debe redirigir ni resetear el scroll:

```js
router.post(route('xxx.save'), data, {
    preserveScroll: true,   // mantiene posición de scroll
    preserveState: true,    // opcional: no recrea el componente
});
```

Para filtros que SÍ recrean el componente (volver al tope):
```js
router.get(route('xxx.index'), filters, {
    preserveState: false,
    preserveScroll: true,
    replace: true,           // no agrega al history (back-button friendly)
});
```

Patrón en `Reports/List.vue::updateFilters`.

## Regla 5 — `route().current('xxx.*')` con wildcard para active links

```html
<NavLink :href="route('management.reports.index')"
         :active="route().current('management.reports.*')">
    Reportes
</NavLink>
```

`route().current()` viene de Ziggy. El `*` matchea cualquier sufijo del nombre — útil cuando el módulo tiene varias rutas y todas deben mostrar el link como activo.

**Trampa:** si usas `:active="route().current('xxx.index')"` (sin wildcard) y entras a `xxx.create`, el link NO aparece activo aunque conceptualmente estés en la misma sección.

## Regla 6 — Submenús con `showSubXxx` + click-outside

Patrón usado en `AuthenticatedLayout.vue` (DIDO):

```js
const showSubReport = ref(false);
const showSubManagement = ref(false);

const toggleReport = (e) => {
    e.stopPropagation();
    showSubReport.value = !showSubReport.value;
    showSubManagement.value = false;  // cerrar otros submenús
};

const toggleManagement = (e) => {
    e.stopPropagation();
    showSubManagement.value = !showSubManagement.value;
    showSubReport.value = false;
};

// Click fuera cierra todos
window.addEventListener('click', () => {
    showSubReport.value = false;
    showSubManagement.value = false;
});
```

**Trampa antigua que arreglamos:** el listener original buscaba `.absolute` y `button` con querySelector — frágil porque encuentra el primer match del DOM. Mejor limpiar refs directamente.

## Regla 7 — `defineProps` con defaults para props opcionales

```js
const props = defineProps({
    monthDisabled: {
        type: Boolean,
        default: false,
    },
    enabledMonths: {
        type: Array,
        default: () => [],   // ⚠️ función, NO `default: []`
    },
});
```

**Why:** Vue requiere que defaults para Object/Array sean función para no compartir referencia entre instancias.

## Regla 8 — `usePage().props` reactivo en watchers

```js
import { usePage } from '@inertiajs/vue3';
const page = usePage();

watch(() => page.props.flash?.success, (val) => { ... });
```

**Trampa:** desestructurar `const { props } = usePage()` rompe la reactividad. Siempre accede como `page.props.xxx` o usa `computed(() => page.props.xxx)`.

## Regla 9 — `<Head :title>` cuando el título es dinámico

```html
<Head :title="pageTitle" />
```

```js
const pageTitle = computed(() => {
    const provider = new URL(window.location.href).searchParams.get('provider');
    return `Reporte${provider == 1 ? ' Bookwire' : provider == 2 ? ' Libranda' : ''}`;
});
```

Para títulos estáticos: `<Head title="Texto" />` (sin colon).

## Regla 10 — Convención de carpetas case-sensitive

DIDO tiene `Pages/Reports/`, `Pages/Users/`, `Pages/Management/` — todas con **PascalCase**. Hay un único caso legacy con `pages/Reports/List.vue` (minúsculas) en algunas referencias antiguas; en producción Linux es case-sensitive y eso falla. **Siempre usar `Pages/` con P mayúscula** en imports y rutas Inertia.
