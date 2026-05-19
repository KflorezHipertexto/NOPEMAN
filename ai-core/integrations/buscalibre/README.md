# Integración Buscalibre

| Archivo | Contenido |
|---|---|
| `order_automation.md` | Skill completo: flujo, servicios, debugging, anti-patterns |
| `../../troubleshooting/buscalibre.md` | Diagnóstico de problemas frecuentes |
| `../../workflows/buscalibre_order_workflow.md` | Flujos operativos step-by-step |

## Quick reference

```bash
php artisan buscalibre:fetch-emails     # leer buzón → subir CSV a OneDrive
php artisan buscalibre:process-orders   # procesar CSVs → crear pedidos → Teams
```

## Estado (2026-05-11)

- Funcionando y probado localmente
- Listo para deploy (junto con Promociones el 2026-05-11)
- Fase 2 pendiente: mover OneDrive al drive real de Gregory + dashboard de gráficas
- `BUSCALIBRE_MIN_PRODUCTS` subir a 30 para producción real
