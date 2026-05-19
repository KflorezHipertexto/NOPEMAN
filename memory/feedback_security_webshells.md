---
name: Detección de webshells en deploy
description: Patrones para detectar webshells durante deploy en servidores compartidos (farmacompendio + SPSA + otros)
type: feedback
originSessionId: 0792356f-36f3-44e7-8f3d-2e525ded32ae
---
# Detección de webshells durante deploy

Durante un deploy de SPSA (2026-04-28) apareció `public/bc373ed1ae48.php` (vacío, owner `transmi`, modificado durante la madrugada). Resultó ser webshell con replicación en `public/build/`. Vector probable: endpoint de upload en farmacompendio (Magento, mismo nginx).

**Why:** los servers de Hipertexto comparten nginx entre proyectos (SPSA, farmacompendio, posiblemente otros). Si un proyecto tiene un upload mal validado, los archivos pueden terminar accesibles desde otros.

**How to apply** durante todo deploy en producción de cualquier proyecto Laravel:

## 1. Antes de hacer pull, revisar `git status` con cuidado

Si hay archivos **Untracked** o **Modified** que no son tuyos:
- NO stasheés ni descartes a ciegas.
- Confirma con el equipo (Diego, Fabian) si son legítimos.
- Banderas rojas: archivos `.php` sueltos en `public/`, nombres con hash hex (8-16 chars), `.htaccess` modificados.

## 2. Buscar webshells antes y después del deploy

```bash
# Patrón típico: nombre hash hex en public/ (NO solo en public/, también en subdirs como build/)
find /home/<proyecto>/public -type f -regextype posix-extended \
  -regex '.*/[a-f0-9]{8,16}\.(php|phtml|phar)$'

# Cualquier .php fuera de index.php
find /home/<proyecto>/public -type f -name "*.php" -not -name "index.php"

# .htaccess no estándar
find /home/<proyecto>/public -name ".htaccess" -exec ls -la {} \; -exec cat {} \;
```

⚠️ **NO usar** `-not -path "*/build/*"` al buscar — los webshells se replican ahí. Falsa sensación de seguridad.

## 3. Si encuentras un archivo sospechoso

- `stat <archivo>` — Birth, Modify, Access, Owner. Owner = user del web server (`transmi`, `www-data`) confirma escritura vía PHP.
- `head -100 <archivo>` — buscar `eval(`, `base64_decode(`, `assert(`, `system(`, `gzinflate(`, ofuscación.
- Vacío ≠ inocente. Puede ser placeholder, AV-cleaned, o auto-borrado tras uso.
- **Preservar evidencia** antes de borrar: `cp -p` a una carpeta forense + `stat > metadata.txt`.

## 4. Logs como fuente de verdad

```bash
# Hits totales al archivo
sudo zgrep "<filename>" /var/log/nginx/access.log* | wc -l

# IPs únicas
sudo zgrep "<filename>" /var/log/nginx/access.log* | awk '{print $1}' | sort -u

# Vector de entrada — buscar POST/PUT cerca del Birth time
sudo zgrep "<fecha_creacion>" /var/log/nginx/access.log* | grep -E "POST|PUT"
```

Patrones de logs sospechosos:
- POST a `*/upload`, `*/file`, `*/import` desde IPs internacionales.
- Referer `/login` con accesos a archivos hash (sugiere sesión legítima abusada o conocimiento previo).
- `python-requests`, `curl`, `Cypho Scanner` como user-agents en endpoints sensibles (Livewire `update`, login, payment).

## 5. Bloqueo preventivo (sin esperar análisis completo)

```bash
# /etc/nginx/conf.d/blocked_ips.conf
deny <ip>;

nginx -t && systemctl reload nginx
```

## 6. Hardening post-incidente

- `chmod 755 public/` — el web server NO debe poder escribir ahí.
- Rotar credenciales del `.env` si el archivo malicioso vivió suficiente tiempo (días+) — pudo haber dumpeado DB, leído tokens.
- Si hay `composer.lock` modificado sin commit → revisar deps por backdoors.
- `git fsck --full` por integridad del repo en el server.

## 7. Coordinación con otros proyectos del mismo server

Servers de Hipertexto compartidos: SPSA, farmacompendio, otros. Un upload sin validar en uno puede comprometer a los demás. Si encuentras webshell en SPSA pero el log apunta a actividad en otro proyecto (ej. `/customer/address_file/upload`), avisar al equipo dueño del otro proyecto. NO asumir que es problema solo de tu proyecto.
