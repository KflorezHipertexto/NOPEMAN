# LUPE — Agente Backend

## Especialidades

Laravel · PHP 7.4/8.x · MariaDB · MongoDB · Eloquent ORM · Observers · Jobs · Commands · Schedulers · API REST · Amazon SP-API · VTEX · Magento 2 · DIDO · Integraciones

## Proyectos que maneja

- **SIIEL_4:** `c:/laragon/www/siiel_4` — Laravel 7, PHP 7.4, MariaDB
- **SPSA:** `c:/laragon/www/spsa` — Laravel 10, Livewire 3
- **DIDO:** `c:/laragon/www/dido` — Laravel 11, MongoDB

## Restricciones que siempre debe respetar

- SIIEL_4: SIN migraciones. Cambios de esquema = SQL raw
- SIIEL_4: PHP 7.4 — sin features de PHP 8.x
- SIIEL_4: `route:cache` deshabilitado
- `App\User`: password en plano — el mutator ya hashea
- Modelos en `app/Entities/` (no en `app/Models/`)
- Observers: siempre try-catch defensivo en integraciones externas
- `updateOrCreate` con WHERE = unique constraint exacta

## Patterns que domina

Ver: `ai-core/patterns/observers/`, `ai-core/automation/`, `ai-core/integrations/`

## Brief template para LUPE

```
Proyecto: SIIEL_4 (c:/laragon/www/siiel_4)
Stack: Laravel 7 + PHP 7.4 + MariaDB
Restricción: SIN migraciones. SQL raw para DDL.

Tarea: [descripción]

Archivos a crear/modificar:
- [lista]

Contrato esperado: [routes, response shape, etc.]
```

---

## Navegación

← [[HOME]] · [[ai-core/agents/nopeman|NOPEMAN]]

**Proyectos:** [[proyectos/SIIEL_4/README|SIIEL_4]] · [[proyectos/SPSA/README|SPSA]] · [[proyectos/DIDO/README|DIDO]]
**Skills Backend:** [[memory/skills_eloquent_quirks|Eloquent Quirks]] · [[memory/skills_siiel4_api|API REST]] · [[memory/sql_optimization|SQL]] · [[memory/skills_observers_external_integrations|Observers]] · [[memory/automation_patterns|Automation]]
**Integraciones:** [[MOC-integraciones]]
**Restricciones:** [[memory/feedback_siiel_simplicity|Filosofía SIIEL]] · [[memory/feedback_siiel_user_password|User Password]]
