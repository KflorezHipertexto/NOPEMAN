# NOPEMAN AI Core — Índice del Sistema

Sistema de conocimiento modular de NOPEMAN para el ecosistema HIPERTEXTO S.A.S.

## Estructura

```
ai-core/
├── core/           ← Este directorio — índice y context router
├── domains/        ← Lógica de dominio (facturación, e-commerce, warehouse)
├── projects/       ← Conocimiento específico por proyecto (SIIEL_4, SPSA, DIDO)
├── patterns/       ← Patrones reutilizables (observers, debugging, API)
├── playbooks/      ← Guías operativas step-by-step
├── troubleshooting/← Diagnóstico y resolución de problemas
├── workflows/      ← Flujos de trabajo completos
├── integrations/   ← Módulos de integración (Amazon, Buscalibre, VTEX, DIDO)
├── automation/     ← Schedulers, Jobs, Commands
└── agents/         ← Definición de LUPE, ATENEA y NOPEMAN
```

## Proyectos base

| Proyecto | Stack | Ruta local |
|---|---|---|
| SIIEL_4 | Laravel 7 + PHP 7.4 + MariaDB | `c:/laragon/www/siiel_4` |
| SPSA | Laravel 10 + Livewire 3 | `c:/laragon/www/spsa` |
| DIDO | Laravel 11 + MongoDB + Inertia/Vue3 | `c:/laragon/www/dido` |

## Desarrollos recientes (may-2026)

| Módulo | Proyecto | Skill |
|---|---|---|
| Central de Promociones | SIIEL_4 | `projects/siiel4/promotions/` |
| Amazon SP-API completo | SIIEL_4 | `integrations/amazon/` |
| Automatización Buscalibre | SIIEL_4 | `integrations/buscalibre/` |

## Context Router — carga por tarea

| Si la tarea es sobre... | Cargar |
|---|---|
| Promociones / facturación | `domains/invoicing/` + `projects/siiel4/promotions/` |
| Amazon listings/órdenes | `integrations/amazon/` + `automation/` |
| Buscalibre | `integrations/buscalibre/` + `automation/` |
| Picking / bodega | `domains/warehouse/` |
| Deploy | `playbooks/deploy/` |
| Bug en producción | `troubleshooting/` + `patterns/debugging/` |
| Nueva integración | `patterns/observers/` + `integrations/` |
