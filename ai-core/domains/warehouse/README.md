# Domain — Warehouse (Bodegas e Inventario)

Gestión de inventario físico, remisiones, picking, packs y cajas.

## Skills

| Skill | Referencia |
|---|---|
| Lógica completa de bodegas | `→ memory: warehouse_logic.md` |
| Picking físico | `→ memory: picking_flow.md` |
| Flujo end-to-end de packs | `→ memory: pack_flow.md` |

## Reglas críticas

- Bodega 1 (Hipertexto) es la única con posiciones físicas (`products_location_stock`)
- Packs: posiciones son de `sku_secundario`, NUNCA del `sku_principal`
- `inventarioHipertexto` siempre decrementar con `max(0, inv - cant)` — nunca poner en 0 de golpe
- `cantidadPickeada = cantidad - inventarioHipertexto` — fórmula correcta para eliminación
- TRANSITO en eliminación: solo si se pickeó algo (`cantidadPickeada > 0`)
- TRANSITO en anulación: solo si hay factura Y picking hecho

## Tabla `warehause` (typo oficial)

El modelo `Warehouse` tiene `protected $table = 'warehause'`. En queries raw usar `warehause`.

## Módulo Caja del Día

`warehouse_cajas` + `warehouse_caja_movimientos`. Saldo = `base + sum(ventas) + sum(ingresos) - sum(egresos)`.
Integrado con pagos mixtos via `OrderObserver`.
