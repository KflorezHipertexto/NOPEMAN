---
name: Metodología de despliegues colaborativos SIIEL_4
description: Flujo por ingeniero, autonomía de deploy, coordinación, truco WIP y PHP local; actualizado 2026-04-13
type: feedback
originSessionId: 5f62a7da-285d-4570-9082-51341459e4c4
---
Ambos ingenieros tienen autonomía de despliegue — no se requiere autorización del otro, solo notificación previa y respetar tiempos de cortesía.

**Why:** Flujo oficial elaborado por Diego Acosta y ajustado en sesión del 2026-04-13 al configurar el acceso de Sebastian al servidor.

**How to apply:** Ante cualquier cambio sugerir el flujo de Sebastian completo. Recordar el truco WIP cuando hay archivos sin commitear que bloquean el checkout.

## Flujo de Sebastian (siempre)
1. `git checkout sebastian_dev && git pull origin master`
2. Cambios + `git commit -m "tipo: descripción en español"`
3. `git diff master..sebastian_dev` — verificar conflictos
4. `git push origin sebastian_dev`
5. Notificar a Diego: "listo X en sebastian_dev, mergeo en 10 min si no hay objeción"
6. Esperar 5-10 min (sin respuesta = proceder)
7. `git checkout master && git pull origin master && git merge sebastian_dev && git push origin master`
8. `ssh siiel4 "bash ~/deploy.sh"`
9. Verificar: `ssh siiel4 "tail -20 ~/deploy.log"`
10. Notificar: "Desplegado OK ✓ — commit XXXXXXX"

**Sebastian NUNCA commitea directo a master.**

## Truco cuando hay WIP que bloquea el checkout a master
Si hay archivos modificados sin commitear (ej. WarehouseController WIP en prueba) que impiden hacer `git checkout master`:
```bash
# En lugar de checkout + merge, hacer push directo de la rama:
git push origin sebastian_dev:master
```
Esto sube sebastian_dev como master sin necesidad de hacer checkout local.

## Comandos de deploy y trazabilidad
```bash
ssh siiel4 "bash ~/deploy.sh"                  # deploy
ssh siiel4 "cat ~/deploy.log"                  # log Sebastian
ssh siiel4 "cat /home/siiel/deploy.log"        # log Diego
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"   # commit activo
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"  # errores Laravel
```

## PHP local — siempre usar 7.4 de Laragon
```bash
# El sistema tiene PHP 8.1 (incompatible con Laravel 7) — usar el binario correcto:
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan [comando]
```

## Reglas de coordinación según tamaño del cambio
| Situación | Acción |
|---|---|
| 1-2 archivos | Notificar, esperar 5 min y proceder |
| Varios archivos/módulos | Notificar, esperar confirmación o 10 min |
| Hotfix urgente | Deployar de inmediato, notificar DESPUÉS |
| Cambio en .env o servidor | Notificar a Diego (no requiere presencia, sí conocimiento) |
| Cambio en BD | Acordar horario con Diego fuera de horario laboral |

## Horario de despliegues
- Preferido: fuera de 9am–6pm hora Colombia en días hábiles
- Urgencias: deployar y notificar inmediatamente

## Checklist pre-deploy
- Probado en local con PHP 7.4 (`c:/laragon/bin/php/php-7.4.0.../php.exe artisan ...`)
- Commit con mensaje descriptivo (`tipo: descripción en español`)
- Notifiqué a Diego y esperé 5-10 min
- Verifiqué `git diff master..sebastian_dev` sin conflictos
- Verifiqué producción post-deploy (`tail ~/deploy.log`)
- Notifiqué resultado con commit hash

## Rollback
```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

## Archivos solo en producción (NO en Git — no sobrescribir)
- `app/Http/Controllers/Pos/`, `app/Services/PosService.php`
- `resources/views/pos/`, `routes/web/pos.php`
- Pendiente: incorporar al repositorio (coordinar con Diego)
