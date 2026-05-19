---
name: DevOps — Deploy, SSH, servidores SIIEL_4
description: Metodología de despliegues, flujo Git, rollback, SSH, configuración de servidor, seguridad y checklist pre/post deploy
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# DevOps — SIIEL_4

---

## Servidor de producción

| Dato | Valor |
|---|---|
| IP | `138.197.28.162` |
| Alias SSH local | `siiel4` |
| Usuario | `sebastian` (grupo `siiel`) |
| Ruta del proyecto | `/home/siiel/siiel_4` |
| PHP producción | 7.4.33 |
| BD | MariaDB 10.3.28, base `siiel_4`, host localhost |
| Deploy script | `/home/sebastian/deploy.sh` |
| Deploy log Sebastian | `/home/sebastian/deploy.log` |
| Deploy log Diego | `/home/siiel/deploy.log` |

### Configuración SSH local
```
# ~/.ssh/config
Host siiel4
  HostName 138.197.28.162
  User sebastian
  IdentityFile ~/.ssh/id_ed25519
```

### Configuración SSH en servidor (2026-04-13)
```
# /home/sebastian/.ssh/config en servidor
Host github.com
  IdentityFile /home/sebastian/.ssh/id_github_siiel4
```

---

## Flujo de deploy (Sebastian)

```bash
# 1. Asegurarse de estar en sebastian_dev actualizado
git checkout sebastian_dev
git pull origin master

# 2. Implementar cambios + commit
git add <archivos específicos>
git commit -m "feat: descripción en español"

# 3. Verificar sin conflictos
git diff master..sebastian_dev

# 4. Push de la rama de feature
git push origin sebastian_dev

# 5. Notificar a Diego y esperar 5-10 min
# "listo X en sebastian_dev, mergeo en 10 min si no hay objeción"

# 6. Merge a master
git checkout master
git pull origin master
git merge sebastian_dev
git push origin master

# 7. Deploy en producción
ssh siiel4 "bash ~/deploy.sh"

# 8. Verificar
ssh siiel4 "tail -20 ~/deploy.log"
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"

# 9. Notificar
# "Desplegado OK ✓ — commit XXXXXXX"
```

### Regla: NUNCA commit directo a master

---

## Truco WIP — cuando archivos sin commitear bloquean el checkout

Si hay archivos modificados sin commitear (WIP en prueba) que impiden `git checkout master`:
```bash
# En lugar de checkout + merge, hacer push directo de la rama:
git push origin sebastian_dev:master
```
Esto sube `sebastian_dev` como `master` sin mover el working directory. Usar solo cuando `sebastian_dev` está sincronizado con master (verificar con `git diff master..sebastian_dev`).

---

## Hotfix con cherry-pick (cuando hay WIP)

Cuando `sebastian_dev` tiene WIP sin deployar pero hay un fix crítico listo:

```bash
# 1. Commitear el fix en sebastian_dev y pushear
git add <archivos_del_fix>
git commit -m "fix: descripción del hotfix"
git push origin sebastian_dev

# 2. Encontrar el hash exacto y verificar archivos
git log --oneline sebastian_dev -10
git show --stat <hash>   # ← VERIFICAR que son los archivos correctos

# 3. Cambiar a master y verificar rama (el prompt puede mentir)
git checkout master
git branch --show-current   # debe decir "master"
git pull origin master

# 4. Cherry-pick y push
git cherry-pick <hash>
git push origin master

# 5. Volver a sebastian_dev
git checkout sebastian_dev
```

**Gotchas del cherry-pick:**
- Verificar rama con `git branch --show-current` — el prompt puede mentir
- `git show --stat <hash>` para confirmar que los archivos son los correctos
- "Cherry-pick empty/vacío" = o estás en la rama equivocada o el commit ya está ahí → `--abort` y revisar

---

## Rollback

```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

---

## PHP local para artisan

```bash
# El CLI del sistema tiene PHP 8.1 (incompatible con Laravel 7)
# Usar siempre el binario de Laragon:
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan [comando]
```

---

## Comandos de diagnóstico en producción

```bash
# Commit activo en producción
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"

# Log de errores Laravel
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"
ssh siiel4 "tail -f /home/siiel/siiel_4/storage/logs/laravel.log"  # tiempo real

# Logs de deploy
ssh siiel4 "cat ~/deploy.log"
ssh siiel4 "cat /home/siiel/deploy.log"

# Queue workers
ssh siiel4 "php artisan queue:work --once"  # correr un job manualmente
ssh siiel4 "php artisan queue:restart"       # reiniciar workers

# Cachés
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan config:cache"
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan view:cache"
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan cache:clear"

# Artisan en producción
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan route:list | grep api"
```

---

## Archivos solo en producción (NO en Git)

Estos archivos SOLO existen en el servidor — nunca sobrescribir ni eliminar accidentalmente:
- `app/Http/Controllers/Pos/`
- `app/Services/PosService.php`
- `resources/views/pos/`
- `routes/web/pos.php`

**Pendiente:** incorporarlos al repositorio coordinando con Diego.

---

## Coordinación de deploy según tamaño de cambio

| Situación | Acción |
|---|---|
| 1-2 archivos | Notificar, esperar 5 min y proceder |
| Varios archivos/módulos | Notificar, esperar confirmación o 10 min |
| Hotfix urgente | Deployar de inmediato, notificar DESPUÉS |
| Cambio en `.env` o servidor | Notificar a Diego (no requiere presencia, sí conocimiento) |
| Cambio en BD | Acordar horario con Diego fuera del horario laboral |

**Horario preferido:** fuera de 9am–6pm hora Colombia en días hábiles.

---

## Checklist pre-deploy

```
[ ] Probado en local con PHP 7.4 (c:/laragon/bin/php/.../php.exe artisan)
[ ] Commit con mensaje descriptivo (tipo: descripción en español)
[ ] Notifiqué a Diego y esperé 5-10 min
[ ] Verifiqué git diff master..sebastian_dev (sin conflictos inesperados)
[ ] No hay WIPs mezclados en los archivos a commitear
[ ] SQL pendiente de Diego ya fue aplicado en BD (si el módulo lo requiere)
[ ] Los archivos solo-en-producción no están afectados
```

---

## Checklist post-deploy

```
[ ] tail ~/deploy.log — sin errores
[ ] git log --oneline -3 — commit correcto activo
[ ] Funcionalidad probada en producción (golden path)
[ ] Log de errores limpio (tail -20 storage/logs/laravel.log)
[ ] Notifiqué a Diego con el commit hash
```

---

## Seguridad en producción

### Webshells — detectar en deploy
```bash
# Archivos PHP sospechosos en public/ (nombres hash hex)
find /home/siiel/public -type f -regextype posix-extended \
  -regex '.*/[a-f0-9]{8,16}\.(php|phtml|phar)$'

# Cualquier .php en public/ que no sea index.php
find /home/siiel/public -type f -name "*.php" -not -name "index.php"
```

**Banderas rojas:** nombre hash hex en `public/`, `public/build/`; `.htaccess` modificados; owner `transmi` o `www-data`.

### Si encuentras archivo sospechoso
1. `stat <archivo>` — ver owner y tiempos
2. `head -100 <archivo>` — buscar `eval(`, `base64_decode(`, `system(`
3. Preservar evidencia antes de borrar
4. Revisar logs: `grep "<filename>" /var/log/nginx/access.log`

### Hardening post-incidente
```bash
chmod 755 public/    # el web server NO debe poder escribir
# Rotar credenciales del .env si el webshell vivió días
# git fsck --full — integridad del repo
```

---

## Variables de entorno críticas (.env en producción)

```env
# BD producción
DB_CONNECTION=mysql
DB_HOST=localhost
DB_DATABASE=siiel_4
DB_USERNAME=...
DB_PASSWORD=...

# Redis/Queue
QUEUE_CONNECTION=sync

# AWS S3
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...

# Amazon SP-API (connection_data en BD, NO en .env directo)
# Buscalibre
BUSCALIBRE_GRAPH_CLIENT_ID=...
BUSCALIBRE_GRAPH_CLIENT_SECRET=...

# DIDO
DIDO_API_BASE_URL=https://bookstore.spiralreader.com
```

**NUNCA** commitear archivos `.env` o credenciales al repositorio.
