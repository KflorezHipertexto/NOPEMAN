# Metodología de Trabajo Colaborativo en Servidor de Producción
### Área de Tecnología — Hipertexto-Netizen
**Elaborado por:** Diego Andrés Acosta Piragauta  
**Actualizado:** 2026-04-13 — Sebastian Nope agregado como ingeniero con autonomía de despliegue  
**Aplica a:** Servidor siiel_4 (138.197.28.162) — Sistema SIIEL 4.0

---

## 1. Principios fundamentales

> **El servidor de producción no se toca directamente.**  
> Todo cambio de código pasa por Git. Lo que no está en Git, no existe oficialmente.

> **Ambos ingenieros tienen autonomía de despliegue.**  
> Diego Acosta y Sebastian Nope pueden desplegar a producción sin requerir autorización del otro. Solo se requiere notificación previa y respetar los tiempos de cortesía definidos en la sección 4.

---

## 2. Flujo de trabajo estándar

**Diego Acosta** puede trabajar directamente en `master` o en ramas propias.

**Sebastian Nope** trabaja siempre en `sebastian_dev`. Nunca commitea directo a `master`.

```
--- Flujo de Sebastian ---

1. Actualizar sebastian_dev con los últimos cambios de master
   git checkout sebastian_dev
   git pull origin master

2. Hacer los cambios en local y commitear en sebastian_dev
   git add archivo-modificado.php
   git commit -m "fix: descripción clara de qué se corrigió"

3. Verificar que no hay conflictos con master
   git diff master..sebastian_dev

4. Subir la rama a GitHub
   git push origin sebastian_dev

5. Notificar a Diego:
   "Tengo listo el fix de X en sebastian_dev, voy a mergear a master en 10 min si no hay objeción"

6. Esperar 5-10 minutos. Si no hay respuesta, proceder.

7. Hacer merge a master
   git checkout master
   git pull origin master
   git merge sebastian_dev
   git push origin master

8. Desplegar en producción
   ssh siiel4 "bash ~/deploy.sh"

9. Verificar que el cambio funciona en producción.

10. Notificar: "Desplegado OK ✓"
```

```
--- Flujo de Diego ---

1. Actualizar local
   git pull origin master

2. Hacer cambios en master (o rama propia) y commitear
   git add archivo-modificado.php
   git commit -m "fix: descripción clara de qué se corrigió"
   git push origin master

3. Notificar a Sebastian antes de desplegar
   "Voy a desplegar en 5 min"

4. Desplegar en producción
   ssh siiel4 "bash ~/deploy.sh"

5. Verificar y notificar: "Desplegado OK ✓"
```

---

## 3. Convención de nombres de commits

Usar siempre el formato: `tipo: descripción en español`

| Tipo | Cuándo usarlo | Ejemplo |
|---|---|---|
| `fix:` | Corrección de bug | `fix: corrige descuento de inventario en remisión` |
| `feat:` | Nueva funcionalidad | `feat: agrega módulo de reportes POS` |
| `perf:` | Mejora de rendimiento | `perf: optimiza query de consulta de stock` |
| `refactor:` | Reestructuración sin cambio de comportamiento | `refactor: extrae lógica de kardex a servicio` |
| `config:` | Cambio de configuración | `config: actualiza variables de conexión a BD` |

---

## 4. Reglas de coordinación

| Situación | Qué hacer |
|---|---|
| Cambio pequeño (1-2 archivos) | Notificar antes de desplegar, esperar 5 min y proceder |
| Cambio grande (varios archivos o módulos) | Notificar y esperar confirmación o 10 min antes de desplegar |
| Hotfix urgente en producción | Desplegar de inmediato, notificar después |
| Cambio en `.env` o configuración de servidor | Notificar a Diego antes — no requiere su presencia pero sí su conocimiento |
| Cambio en base de datos (migraciones) | Acordar horario con Diego fuera de horario laboral |

**Horario preferido de despliegues:** fuera de 9am–6pm hora Colombia en días hábiles, salvo urgencias.

---

## 5. Rastreabilidad — dónde ver qué pasó

### Historial de código (GitHub)
```bash
# Ver últimos commits con autor y fecha
git log --oneline --author="nombre" -20

# Ver qué cambió en un archivo específico
git log --follow -p app/Http/Controllers/Warehouse/WarehouseController.php

# Ver quién hizo cada línea de un archivo
git blame app/Http/Controllers/Warehouse/WarehouseController.php
```

### Historial de despliegues (servidor)
```bash
# Ver todos los despliegues realizados
ssh siiel4 "cat ~/deploy.log"

# Ver el último despliegue
ssh siiel4 "tail -20 ~/deploy.log"
```

El `deploy.log` registra automáticamente: fecha, hora y resultado de cada despliegue.

---

## 6. Archivos que NO están en Git (solo en el servidor)

Estos archivos existen únicamente en producción. **No sobrescribir ni borrar:**

| Archivo / Carpeta | Descripción |
|---|---|
| `app/Http/Controllers/Pos/` | Controladores del módulo POS |
| `app/Services/PosService.php` | Servicio del módulo POS |
| `resources/views/pos/` | Vistas del módulo POS |
| `routes/web/pos.php` | Rutas del módulo POS |

> **Acción pendiente:** estos archivos deben subirse al repositorio para quedar bajo control de versiones. Coordinar con Diego.

---

## 7. Qué hacer si algo sale mal

### El despliegue rompió algo
```bash
# Ver el commit anterior
git log --oneline -5

# Revertir al commit anterior en el servidor
ssh siiel4 "cd /home/siiel/siiel_4 && git reset --hard HEAD~1 && php artisan config:cache && php artisan view:cache && php artisan queue:restart"
```

### No sé qué cambió entre mi versión y producción
```bash
# Ver diferencia entre local y remoto
git diff origin/master

# Ver el último commit desplegado
ssh siiel4 "cd /home/siiel/siiel_4 && git log --oneline -3"
```

---

## 8. Checklist antes de cada despliegue

- [ ] Probé el cambio en local
- [ ] El commit tiene mensaje descriptivo
- [ ] Notifiqué al otro ingeniero
- [ ] Esperé confirmación o los 5 minutos de cortesía
- [ ] Verifiqué en producción después de desplegar
- [ ] Notifiqué el resultado

---

## 9. Referencia rápida — comandos del día a día

```bash
# Actualizar local antes de empezar
git pull origin master

# Ver estado de mis cambios
git status

# Ver historial reciente
git log --oneline -10

# Desplegar a producción
ssh siiel4 "bash ~/deploy.sh"

# Ver log del último despliegue
ssh siiel4 "tail -20 ~/deploy.log"

# Conectarse al servidor
ssh siiel4
```

---

*Documento vivo — actualizar cuando cambie el flujo de trabajo.*
