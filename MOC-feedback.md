# MOC — Feedback & Reglas Operativas

← [[HOME]]

> Aprendizajes no obvios capturados en conversaciones con Sebastian. Estas reglas DEBEN seguirse sin necesidad de que él las repita.

## Filosofía de desarrollo

- [[memory/feedback_siiel_simplicity|Filosofía Sebastian SIIEL_4]] — anti-AJAX, patrón canónico demand_products, sin edición (solo crear/desactivar)
- [[memory/feedback_siiel_patterns|Patrones SIIEL]] — loading button, exports pesados, sin migraciones, Observers, JOIN, cherry-pick gotchas

## Seguridad & Deploy

- [[memory/feedback_deployment|Deploy Feedback]] — flujo por ingeniero, truco WIP, PHP local, checklist
- [[memory/feedback_security_webshells|Webshells en Deploy]] — hash hex en public/, servidor compartido, vector farmacompendio
- [[memory/devops|DevOps]] — servidor prod, flujo deploy, truco WIP, hotfix cherry-pick gotchas, rollback, webshells

## Autenticación & Usuarios

- [[memory/feedback_siiel_user_password|User Password]] — App\User auto-hashea vía mutator: NUNCA pre-hashear con bcrypt (doble hash rompe auth)

## Amazon SP-API

- [[memory/feedback_amazon_spapi_patterns|Amazon SP-API Patterns]] — productType=PRODUCT, ACCEPTED≠aplicado, DISCOVERABLE vs BUYABLE, precio mínimo

## Comportamiento del agente

- [[memory/ai_agent_behavior|NOPEMAN Behavior]] — flujo estándar, cuándo delegar, acciones directas, seguridad
- [[memory/feedback_ai_architecture|AI Architecture]] — estructura skills, mentalidad 9 roles, mapeo dominios↔memoria

## Contexto del usuario

- [[memory/user_sebastian|Sebastian Nope]] — rol, empresa, accesos SSH/BD, entorno local
