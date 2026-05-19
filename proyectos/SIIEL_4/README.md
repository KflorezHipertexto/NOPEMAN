# SIIEL_4

**Sistema Integrado de Informacion en Linea — HIPERTEXTO Netizen**

ERP para gestion de inventarios, facturacion, reporteria e integraciones de comercio de libros (editorial, distribucion multicanal).

---

## Stack tecnico
| Componente  | Tecnologia                        |
|------------|-----------------------------------|
| Framework  | Laravel 7.x                       |
| PHP        | 7.4.33                            |
| BD         | MariaDB/MySQL + SQL Server (multi)|
| Cola       | Redis + Laravel Horizon           |
| Storage    | AWS S3 / SFTP (Flysystem)        |
| Permisos   | spatie/laravel-permission         |
| PDF        | dompdf                            |
| Excel      | Maatwebsite\Excel                 |

## Rutas
- **Local:** `C:\laragon\www\siiel_4`
- **Produccion:** `/home/siiel/siiel_4` (138.197.28.162)

## Convenciones de codigo
- Models → `app/Entities/{Dominio}/`
- Controllers → `app/Http/Controllers/{Dominio}/`
- Jobs → `app/Jobs/`
- Imports/Exports → `app/Imports/` y `app/Exports/`
- Locale: `es` (español primero)

## Convenciones de commits
```
fix: descripcion del bug corregido
feat: descripcion de la nueva funcionalidad
perf: mejora de rendimiento
refactor: refactorizacion de codigo
config: cambio de configuracion
```

## Flujo de despliegue
```bash
# 1. Commit y push
git add <archivo>
git commit -m "tipo: descripcion del cambio"
git push origin sebastian_dev

# 2. PR de sebastian_dev → master (requiere aprobacion)

# 3. Desplegar produccion
ssh siiel4 "bash ~/deploy.sh"
```

## Restricciones criticas
- ❌ NUNCA ejecutar migraciones de Laravel
- ❌ NUNCA editar archivos directamente en servidor
- ⚠️ Archivos POS solo en produccion (no estan en Git)
- ⏰ Despliegues fuera de 9am–6pm hora Colombia

## Equipo
| Persona        | Rol                          | Asistente |
|---------------|------------------------------|-----------|
| Sebastian Nope | Ingeniero de desarrollo      | NOPEMAN   |
| Diego Acosta   | Gerente transversal / Lider  | MIA       |

---
_Ver `conexion.md` para datos de acceso completos_
_Ver `logs/` para historial de cambios_

---

## Navegación Obsidian

← [[HOME]]

**Este proyecto:** [[proyectos/SIIEL_4/conexion|conexion]] · [[proyectos/SIIEL_4/metodologia-despliegues|deploy]] · [[proyectos/SIIEL_4/logs/cambios|cambios]]
**Memoria:** [[memory/project_siiel4|project_siiel4]] · [[memory/devops|devops]] · [[memory/feedback_siiel_patterns|patrones SIIEL]]
**Módulos:** [[MOC-modulos]] | **Integraciones:** [[MOC-integraciones]] | **Skills:** [[MOC-skills]]
**Agentes:** [[ai-core/agents/lupe|LUPE (backend)]] · [[ai-core/agents/atenea|ATENEA (frontend)]]
