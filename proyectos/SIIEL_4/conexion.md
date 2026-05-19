# Conexión — SIIEL_4

## SSH local → servidor
```
Host siiel4
    HostName 138.197.28.162
    User sebastian
    Port 22
    IdentityFile ~/.ssh/id_ed25519
```
Archivo: `C:\Users\User\.ssh\config`

## SSH en servidor (configurado 2026-04-13)
- **Deploy key GitHub:** `/home/sebastian/.ssh/id_github_siiel4`
- **Config:** `/home/sebastian/.ssh/config`
```
Host github.com
    HostName github.com
    User git
    IdentityFile ~/.ssh/id_github_siiel4
    IdentitiesOnly yes
```

## Deploy
```bash
# Desplegar
ssh siiel4 "bash ~/deploy.sh"

# Ver log de Sebastian
ssh siiel4 "cat ~/deploy.log"

# Ver log de Diego
ssh siiel4 "cat /home/siiel/deploy.log"

# Commit activo en producción
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"

# Errores Laravel en producción
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/laravel.log"

# Estado del queue
ssh siiel4 "systemctl status siiel_queue --no-pager | head -10"
```

## Rollback
```bash
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

## Base de datos
| Campo   | Valor                |
|--------|----------------------|
| Motor  | MariaDB 10.3.28      |
| Host   | localhost (en servidor) |
| Puerto | 3306                 |
| BD     | siiel_4              |
| Usuario| sebastian            |

### Consultas via SSH
```bash
ssh siiel4 "mysql -u sebastian -p'PASS' siiel_4 -e 'SELECT ...;'"
```
> Las credenciales no se guardan en archivos — se pasan en tiempo de ejecución.

## PHP local — artisan
```bash
# PHP CLI del sistema es 8.1 (incompatible). Usar el 7.4 de Laragon:
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan [comando]

# Ejemplo:
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan vtex:sps --connection=1 --sku=429492
```

---
_Actualizado: 2026-04-13_
