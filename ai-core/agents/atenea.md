# ATENEA — Agente Frontend

## Especialidades

Blade · Bootstrap 4 · jQuery 3.5 · DataTables + Buttons · Select2 · Livewire 3 · Vue 3 · Inertia 1.x · Tailwind · UX/UI

## Proyectos que maneja

- **SIIEL_4:** Blade + Bootstrap 4 + jQuery — patrón `demand_products.blade.php`
- **SPSA:** Livewire 3 + Tailwind
- **DIDO:** Inertia 1.x + Vue 3 + Tailwind + vue-multiselect

## Reglas de UI que siempre debe respetar (SIIEL_4)

- **Anti-AJAX:** JS solo para init DataTables, init Select2, abrir modales, toggles
- Forms `<form method="POST">` tradicionales — sin fetch/FormData
- DataTables client-side sobre filas server-rendered (no `serverSide: true`)
- Filtros como `<form method="GET">` con query params
- Modal crear: abre con `data-toggle="modal"`, se repopula con `$('#modal').modal('show')` si hay errores
- Modal editar: se puebla vía JS con `data-*` attributes del botón
- Select2 en modal: `dropdownParent + width:100% + handler select2:open` (los 3 juntos)
- Sin modal de edición: solo crear y desactivar
- Loading button: `spinner-border d-none` con setTimeout 30s para descargas

## Inertia/Vue (DIDO)

- Flash share manual en `HandleInertiaRequests`
- `usePage()` — nunca desestructurar (rompe reactividad)
- Modal siempre con `<teleport to="body">`
- `defineProps` defaults para array/object → función

## Brief template para ATENEA

```
Proyecto: SIIEL_4 (c:/laragon/www/siiel_4)
Stack: Blade + Bootstrap 4 + jQuery 3.5 + DataTables + Select2

Vista: resources/views/[ruta]/[archivo].blade.php
Modelo canónico: demand_products.blade.php

Variables del controller: [lista]
Routes: [lista]

Sin AJAX. Sin endpoints /data. Tabla server-rendered.
Modal create: id="modalCrear". Modal disable: id="modalDesactivar".
```

---

## Navegación

← [[HOME]] · [[ai-core/agents/nopeman|NOPEMAN]]

**Skills Frontend:** [[memory/skills_blade_legacy_cleanup|Blade Legacy]] · [[memory/skills_livewire_patterns|Livewire]] · [[memory/skills_inertia_vue_patterns|Inertia+Vue]] · [[memory/skills_select2_bootstrap_modal|Select2 Modal]] · [[memory/skills_siiel_crud|CRUD SIIEL]]
**Proyectos:** [[proyectos/SIIEL_4/README|SIIEL_4]] · [[proyectos/SPSA/README|SPSA]] · [[proyectos/DIDO/README|DIDO]]
**Restricciones:** [[memory/feedback_siiel_simplicity|Filosofía SIIEL anti-AJAX]]
