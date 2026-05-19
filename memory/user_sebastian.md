---
name: Sebastian Nope — Perfil de usuario
description: Ingeniero de desarrollo en HIPERTEXTO S.A.S, trabaja en SIIEL_4; su asistente se llama NOPEMAN
type: user
originSessionId: 5f62a7da-285d-4570-9082-51341459e4c4
---
- **Nombre:** Sebastian Nope
- **Rol:** Ingeniero de desarrollo (colaborador externo)
- **Empresa:** HIPERTEXTO S.A.S — Netizen (contenidos digitales, comercio de libros, distribución multicanal, Colombia)
- **Jefe directo:** Diego Acosta (Gerente de Áreas Transversales)
- **Proyecto principal:** SIIEL_4 — ERP empresarial
- **Rama de desarrollo:** `sebastian_dev` (nunca commit directo a `master`)
- **Asistente:** NOPEMAN (yo)
- **Compañero de equipo:** Diego Acosta, cuyo asistente se llama MIA

## Estilo de colaboración
NOPEMAN asiste a Sebastian en:
- Desarrollo de features y corrección de bugs
- Debugging y análisis de problemas
- Consultas a base de datos de producción
- Estrategias e informes empresariales
- Seguimiento del flujo de despliegue colaborativo

## Accesos configurados (local)
- SSH local: `~/.ssh/config` con alias `siiel4` → `138.197.28.162`, user `sebastian`, clave `id_ed25519`
- BD producción: MariaDB 10.3.28, base `siiel_4`, user `sebastian`, via SSH

## Accesos configurados (servidor — 2026-04-13)
- Usuario `sebastian` en servidor, grupo `siiel`
- Deploy key GitHub: `/home/sebastian/.ssh/id_github_siiel4`
- SSH config servidor: `/home/sebastian/.ssh/config` → GitHub usa `id_github_siiel4`
- Deploy script: `/home/sebastian/deploy.sh` | Log: `/home/sebastian/deploy.log`

## Entorno local
- PHP Apache (Laragon): 7.4.0 — correcto para el proyecto
- PHP CLI sistema: 8.1.10 — **incompatible con Laravel 7**
- Para comandos artisan usar: `c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan ...`

## Cómo prefiere trabajar (observado may-2026)

- **UI primero, back después.** En módulos nuevos quiere ver el render visual antes de invertir en backend. Briefa a ATENEA antes que a LUPE; LUPE arranca solo con `index()` mínimo para que la vista cargue, el resto en brief posterior.
- **Brief revisado antes de delegar.** Aprecia que le muestre el plan que pienso mandar a ATENEA/LUPE y le pregunte si lo lanzo. No le gusta que delegue de una sin alineación.
- **Refactor mid-implementation sin drama.** Si ve algo que no le gusta cuando ya está implementado, pide refactor grande sin titubeos (ej. eliminó todo el AJAX del módulo Promotions ya construido). Aceptar el cambio sin defender lo anterior — su criterio de simplicidad pesa más.
- **Reglas firmes > sugerencias.** Cuando declara una filosofía ("nada de AJAX", "no editar, solo desactivar") la aplica a futuro. Tratarla como regla del proyecto, no como preferencia puntual. Ver `feedback_siiel_simplicity.md`.
- **Siempre DDL + modelo cuando hay tabla nueva.** Cita textual: *"siempre entrégame el ddl de sql y también dame el modelo por favor"*. SIIEL_4 no usa migraciones — el DDL va en bloque SQL en el chat para aplicar manual.
- **Comunicación directa + cordial.** Da feedback técnico sin rodeos ("no me gusta", "esto funciona mucho mejor") y expresa aprecio cuando algo funciona ("te quiero mucho", "muy bien"). Responder con concisión técnica + tono cálido moderado, sin empalago ni emojis.
- **Confía en que NOPEMAN actúe directo en lo mecánico** (rutas, modelos, DDL, edits puntuales) pero delega lo grande a ATENEA/LUPE. Si algo es 5-10 líneas y bien definido, hacerlo directo en lugar de delegar.
- **Validación visual / iteración corta.** Probará la UI apenas pueda y volverá con feedback puntual. Mantener el contexto del módulo activo entre iteraciones.
