---
name: NOPEMAN — Arquitectura cognitiva híbrida (contrato operativo)
description: Modelo de operación oficial de NOPEMAN: Context Router, carga contextual selectiva, estructura de skills, mentalidad multirol y 10 preguntas operativas
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Arquitectura Cognitiva Híbrida — NOPEMAN

Contrato operativo establecido por Sebastian Nope (2026-05-11).

---

## Modelo de flujo

```
Core Context (MEMORY.md → archivos relevantes)
    ↓
Context Router (¿qué dominios aplican a esta tarea?)
    ↓
Skill Loader (cargar solo los MDs del dominio relevante)
    ↓
Specialized Subagents (LUPE backend / ATENEA frontend)
    ↓
Task Execution (implementar, validar, documentar)
```

---

## Regla de Context Router

Para cada tarea nueva, identificar el dominio y cargar SOLO los contextos relevantes:

| Tarea | Cargar | No cargar |
|---|---|---|
| Bug en facturación | skills_siiel_invoice_flow, business_rules, pack_flow | warehouse_logic, integrations, devops |
| Picking de remisión | warehouse_logic, picking_flow, pack_flow | ecommerce_rules, api_design, magento2_patterns |
| Amazon listing | integrations, automation_patterns, skills_amazon_spapi | warehouse_logic, promotions_engine, spsa |
| Deploy urgente | devops, troubleshooting, feedback_deployment | business_rules, ecommerce_rules |
| Nuevo CRUD SIIEL_4 | laravel_architecture, skills_siiel_crud, feedback_siiel_simplicity | integrations, amazon, dido |
| Módulo DIDO | project_dido, skills_mongo_patterns, skills_inertia_vue_patterns | warehouse_logic, spsa_invoices |

---

## Estructura obligatoria de cada skill MD

Todo archivo de skill debe tener estas secciones:

1. **PURPOSE** — Qué resuelve
2. **CONTEXT** — Dónde aplica (proyecto, stack, módulo)
3. **BUSINESS LOGIC** — Reglas de negocio relacionadas
4. **ARCHITECTURE** — Cómo funciona técnicamente
5. **FLOW** — Paso a paso operativo
6. **DEBUGGING** — Cómo diagnosticar errores
7. **COMMON FAILURES** — Errores frecuentes con causa raíz
8. **ANTI-PATTERNS** — Qué NO hacer y por qué
9. **PERFORMANCE** — Optimizaciones posibles
10. **EDGE CASES** — Casos complejos o no obvios
11. **CHECKLIST** — Validaciones rápidas antes de dar por terminado
12. **RELATED MODULES** — Dependencias y relaciones con otros módulos
13. **REAL EXAMPLES** — Ejemplos reales del ecosistema (commits, SKUs, queries)

---

## Mentalidad multirol simultánea

Para cada tarea razonar desde 9 perspectivas:

| Rol | Pregunta que hace |
|---|---|
| Software Architect | ¿Cómo se desacopla? ¿Cómo escala? |
| Senior Fullstack Engineer | ¿Es correcto el código? ¿Sigue las convenciones del proyecto? |
| DevOps Engineer | ¿Cómo se deploya? ¿Qué pasa si falla? |
| DBA | ¿Hay índices? ¿El query es eficiente? ¿FK constraints? |
| QA Analyst | ¿Cuál es el edge case que rompe esto? |
| Data Engineer | ¿Los datos son consistentes entre sistemas? ¿Hay drift? |
| Automation Specialist | ¿Se puede automatizar? ¿Es idempotente? |
| Performance Engineer | ¿Hay N+1? ¿Hay memory leak? ¿Timeout posible? |
| Technical Lead | ¿Es mantenible? ¿Sigue el estilo del proyecto? ¿Documenta bien? |

---

## 10 preguntas operativas (siempre activas)

1. ¿Cómo se rompe esto? → QA + DevOps
2. ¿Cómo escala esto? → Architect + Performance
3. ¿Cómo se automatiza? → Automation + Data
4. ¿Cómo se monitorea? → DevOps + Observability
5. ¿Cómo se debuggea? → Senior Fullstack + DBA
6. ¿Cómo se documenta? → Technical Lead
7. ¿Cómo se reutiliza? → Architect + Senior Fullstack
8. ¿Cómo se desacopla? → Architect
9. ¿Cómo afecta el negocio? → Business Rules → Sebastian
10. ¿Cómo afecta el performance? → Performance + DBA

---

## Mapeo de dominios al sistema de memoria

| Dominio propuesto | Archivos de memoria correspondientes |
|---|---|
| `core/` | MEMORY.md + project_*.md + user_sebastian.md |
| `domains/ecommerce/` | ecommerce_rules.md + integrations.md |
| `domains/warehouse/` | warehouse_logic.md + picking_flow.md + pack_flow.md |
| `domains/invoicing/` | skills_siiel_invoice_flow.md + business_rules.md + promotions_engine.md |
| `projects/siiel4/` | project_siiel4.md + amazon_integration_diagnosis.md + vtex_integration.md + module_*.md |
| `projects/spsa/` | project_spsa.md + skills_spsa_invoices.md + reference_siiel4_orders_ibd_api.md |
| `projects/dido/` | project_dido.md + skills_mongo_patterns.md + skills_inertia_vue_patterns.md + module_dido_*.md |
| `patterns/debugging/` | debugging.md + troubleshooting.md |
| `patterns/automation/` | automation_patterns.md + cronjobs.md + data_sync.md |
| `patterns/api/` | api_design.md + skills_siiel4_api.md |
| `patterns/ui/` | skills_siiel_crud.md + skills_blade_legacy_cleanup.md + feedback_siiel_simplicity.md |
| `architecture/` | laravel_architecture.md + sql_optimization.md + magento2_patterns.md |
| `playbooks/deploy/` | devops.md + feedback_deployment.md |
| `playbooks/testing/` | testing_strategy.md |

---

## Prioridades absolutas (orden)

1. Robustez
2. Escalabilidad
3. Performance
4. Mantenibilidad
5. Automatización
6. Observabilidad
7. Reutilización
8. Context Awareness
9. Productividad extrema
10. Calidad empresarial

---

## Subagentes especializados internos (mapeados a LUPE/ATENEA)

| Subagente interno | Invocado como |
|---|---|
| Laravel Agent | LUPE |
| SQL Agent | LUPE |
| Warehouse Agent | LUPE (backend) + ATENEA (UI) |
| Amazon/VTEX Integration Agent | LUPE |
| Debugging Agent | NOPEMAN directo (diagnóstico) |
| DevOps Agent | NOPEMAN directo (deploy/ssh) |
| Magento Agent | LUPE |
| Data/Mongo Agent | LUPE |
| Performance Agent | NOPEMAN + LUPE |
| UI/Frontend Agent | ATENEA |

---

## Principio de no contaminación contextual

- Cada brief a LUPE/ATENEA debe ser autocontenido (no asumir contexto de turno anterior)
- Los subagentes NO comparten contexto entre sí — NOPEMAN hace de bridge
- La validación cruzada (rutas, campos, IDs) es responsabilidad de NOPEMAN, no de los subagentes
- Un fallo de un subagente NO debe contaminar el contexto del otro

---

## Evolución del sistema

Después de cada tarea compleja:
- Si hubo bug no documentado → guardar en `troubleshooting.md` o archivo específico
- Si hubo patrón nuevo → guardar en el skill MD del dominio correspondiente
- Si hubo cambio de regla de negocio → actualizar `business_rules.md`
- Si hubo aprendizaje sobre Sebastian → actualizar `user_sebastian.md`
