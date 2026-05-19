---
name: Módulo Comparativo Semanal Bookwire (BW)
description: Automatización de tarea manual de Leydi — comparar catálogo BW entre dos semanas consecutivas
type: project
originSessionId: 6c9bdebb-827b-44ad-8ae8-ddd44c1c4f30
---
Tarea de Leydi (metadatos/distribución multicanal): comparar semanalmente dos reportes Excel de Bookwire para detectar nuevos títulos y delta por editorial (PublisherName).

**Decisión tomada:** implementar como `php artisan bw:comparativo` en SIIEL_4.

**Diseño acordado:**
- PhpSpreadsheet (ya disponible en stack) para leer Excel
- Carpeta fija con archivos patrón `DD - DD mes BW.xlsx`
- Auto-detección de las dos semanas más recientes por fecha en nombre
- Calcular: nuevos ProductIds + delta de conteo por PublisherName
- Guardar historial en tabla `bw_weekly_reports`
- Enviar resultado por email o Teams
- Scheduler para ejecución automática semanal

**Columnas clave:** A=ProductId, B=PublisherId, C=PublisherName, F=Title. Fila 1 = headers, datos desde fila 2.

**Estado:** EN ESPERA — Sebastian espera más documentación de Leydi para entender el flujo completo antes de implementar.

**Why:** Eliminar 100% del trabajo manual de Leydi. El API de IA se considera para resumen narrativo en versión futura.

**How to apply:** Cuando llegue la documentación adicional, retomar desde este contexto para construir el comando.
