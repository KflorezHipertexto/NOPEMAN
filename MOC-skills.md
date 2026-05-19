# MOC — Skills & Patrones Técnicos

← [[HOME]]

## Laravel / PHP

- [[memory/skills_eloquent_quirks|Eloquent Quirks]] — bug if(Constant), #changes vs getDirty, Carbon timezone, relación cacheada
- [[memory/skills_livewire_patterns|Livewire Patterns]] — addError vs redirect, wire:model.live, WithFileUploads, dd() trap
- [[memory/skills_siiel_crud|CRUD SIIEL]] — modales data-*, DataTables+Buttons, Select2, JOIN timestamps, typo warehause
- [[memory/skills_siiel_invoice_flow|Invoice Flow]] — validateOrder(), PICON vs else, ajuste % editor
- [[memory/skills_csv_imports|CSV Imports]] — Maatwebsite/PhpSpreadsheet, temp sin extensión, bytes 0x7F Rappi
- [[memory/skills_siiel_excel_exports|Excel Exports]] — namespace App\Exports, WithHeadings+AfterSheet, header FF00AEDD
- [[memory/laravel_architecture|Laravel Architecture]] — SIIEL_4 (L7/Entities), SPSA (L10/Livewire3), DIDO (L11/Mongo/Inertia)

## SQL & Base de datos

- [[memory/sql_optimization|SQL Optimization]] — índices, JOINs, exports pesados, DDL sin migraciones, typos
- [[memory/skills_siiel4_api|API REST SIIEL_4]] — routes/api.php, auth.basic.once, response shape, S3, throttle

## MongoDB

- [[memory/skills_mongo_patterns|MongoDB Patterns]] — type-strict, UTCDateTime ms, regex números, $or, sin migraciones

## Frontend

- [[memory/skills_blade_legacy_cleanup|Blade Legacy Cleanup]] — variables sin sufijo legacy, ?? '', vistas compartidas, Collections
- [[memory/skills_inertia_vue_patterns|Inertia + Vue 3]] — flash share manual, modal teleport, spinner, route().current, defineProps
- [[memory/skills_select2_bootstrap_modal|Select2 en Modal]] — dropdownParent, width:100%, handler select2:open, tabindex=-1

## Observers & Automatización

- [[memory/skills_observers_external_integrations|Observers Externos]] — try-catch, FK validation, updateOrCreate, batch vs individual
- [[memory/automation_patterns|Automation Patterns]] — Observers, Commands, Jobs, Scheduler, pipeline legacy triggers
- [[memory/cronjobs|Cron Jobs SIIEL_4]] — comandos activos/comentados/inactivos, frecuencias, ventanas Buscalibre

## Debugging

- [[memory/debugging|Debugging Cross-Project]] — trampas silenciosas, herramientas por proyecto, APIs externas, Mongo types
- [[memory/troubleshooting|Troubleshooting]] — inventario, facturación, APIs externas, MongoDB tipos, deploy PHP7.4
- [[ai-core/patterns/debugging/api_debugging|API Debugging (ai-core)]]

## AI / Agentes

- [[memory/ai_agent_behavior|NOPEMAN Behavior]] — flujo estándar, preferencias Sebastian, cuándo delegar
- [[memory/feedback_ai_architecture|AI Architecture Feedback]] — Context Router, skills 13 secciones, 10 preguntas operativas
