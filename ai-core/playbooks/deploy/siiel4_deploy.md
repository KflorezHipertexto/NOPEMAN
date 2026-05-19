# Playbook — Deploy SIIEL_4

## Flujo estándar (Sebastian)

```bash
# 1. Actualizar sebastian_dev
git checkout sebastian_dev && git pull origin master

# 2. Verificar sin conflictos con master
git diff master..sebastian_dev

# 3. Push rama
git push origin sebastian_dev

# 4. Notificar a Diego y esperar 5-10 min
# "listo X en sebastian_dev, mergeo en 10 min si no hay objeción"

# 5. Merge a master (NUNCA commit directo a master)
git checkout master && git pull origin master
git merge sebastian_dev
git push origin master

# 6. Deploy
ssh siiel4 "bash ~/deploy.sh"

# 7. Verificar
ssh siiel4 "tail -20 ~/deploy.log"
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"
ssh siiel4 "tail -20 /home/siiel/siiel_4/storage/logs/laravel.log"
```

## Truco WIP — cuando archivos sin commitear bloquean checkout

```bash
# En lugar de checkout + merge:
git push origin sebastian_dev:master
# Sube sebastian_dev como master sin mover el working directory
# Solo cuando sebastian_dev está sincronizado con master
```

## Hotfix urgente con cherry-pick

```bash
# 1. Commitear fix en sebastian_dev
git add <archivos_del_fix>
git commit -m "fix: descripción"
git push origin sebastian_dev

# 2. Verificar hash y archivos
git log --oneline sebastian_dev -10
git show --stat <hash>  # ← CONFIRMAR que son los archivos correctos

# 3. Cambiar a master (verificar con branch --show-current)
git checkout master
git branch --show-current  # debe decir "master"
git pull origin master

# 4. Cherry-pick y push
git cherry-pick <hash>
git push origin master

# 5. Deploy y volver a sebastian_dev
ssh siiel4 "bash ~/deploy.sh"
git checkout sebastian_dev
```

**Gotcha crítico:** "Cherry-pick vacío" = rama equivocada o commit ya está ahí → `--abort` y revisar.

## Rollback

```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

## Checklist pre-deploy

```
[ ] Probado localmente con PHP 7.4: c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan
[ ] Sin dd() ni var_dump() olvidados en el código
[ ] Commit con mensaje descriptivo (tipo: descripción en español)
[ ] Sin WIPs mezclados en los archivos commitados
[ ] SQL pendiente de Diego ya fue aplicado (si el módulo lo requiere)
[ ] Notifiqué a Diego y esperé 5-10 min
[ ] git diff master..sebastian_dev → sin conflictos inesperados
[ ] Archivos solo-en-producción no afectados (Pos/, PosService.php)
```

## Horario

- **Preferido:** fuera de 9am–6pm hora Colombia en días hábiles
- **Hotfix urgente:** deployar de inmediato, notificar después

## Diagnóstico post-deploy

```bash
ssh siiel4 "cat ~/deploy.log | tail -20"
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"
ssh siiel4 "tail -30 /home/siiel/siiel_4/storage/logs/laravel.log"
```
