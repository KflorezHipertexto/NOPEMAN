---
name: Módulo gestión de usuarios de bodega
description: CRUD de usuarios de bodega (warehouse_user): rutas, controlador, vista, tabla y flujo de datos
type: project
originSessionId: 056d74a9-b51b-418f-ab1b-302343f1809e
---
Módulo para crear y editar usuarios asociados a una bodega. No permite eliminar.

**Why:** Los usuarios de bodega tienen perfiles específicos (roles de Spatie) que determinan qué operaciones pueden hacer dentro del módulo de bodegas.

**How to apply:** Usar como referencia para cualquier CRUD de relaciones usuario-entidad dentro de SIIEL.

## Tabla `warehouse_user`
| Campo | Tipo | Descripción |
|---|---|---|
| `id` | INT PK | |
| `idUser` | INT | FK → `users.id` |
| `idWarehouse` | INT | FK → `warehause.id` (ojo: typo en el nombre de la tabla de bodegas) |
| `perfil` | INT | FK → `roles.id` de Spatie |
| `state` | TINYINT | 1=activo, 0=inactivo |

`WarehouseUser` tiene `public $timestamps = false` — sin created_at/updated_at propios. Para histórico se usa `users.created_at` / `users.updated_at`.

## Perfiles de bodega más usados (roles.id)
- 13: colaborador picking
- 14: colaborador órdenes
- 15: administrador bodega (puede enviar remisiones, administrar)
- 16: colaborador multi-bodega (puede ver varias bodegas en colaborador_bodega)

## Rutas (en admin.php)
```
GET  warehouse/user/management/{id?}          → warehouse.user.management
POST warehouse/user/management/{id}/store     → warehouse.user.store
GET  warehouse/user/management/{id}/edit/{userId} → warehouse.user.edit
POST warehouse/user/management/{id}/update/{userId} → warehouse.user.update
```

## Métodos en WarehouseController
- `warehouseUserManagement($id)` — listado con JOIN a users + roles; pasa `$users`, `$roles`, `$warehouseActual`
- `warehouseUserStore(Request, $id)` — crea `users` + inserta en `model_has_roles` + crea `WarehouseUser`
- `warehouseUserEdit($id, $userId)` — devuelve misma vista con `$warehouseUser` extra para pre-rellenar modal
- `warehouseUserUpdate(Request, $id, $userId)` — actualiza `users` y `model_has_roles` y `warehouse_user`

## Flujo de creación de usuario de bodega
1. Crear registro en `users` (name, email, password hasheado)
2. Insertar en `model_has_roles` (role_id, model_type='App\User', model_id=user.id)
3. Crear `WarehouseUser` (idUser, idWarehouse, perfil, state=1)

## Flujo de edición
- Password es opcional: solo se actualiza si `$request->filled('password')`
- `model_has_roles` se actualiza con `->where('model_id', $wu->idUser)->update(['role_id' => X])`
- El estado (activo/inactivo) solo es editable, no se puede eliminar el registro

## Vista — patrones UI usados
- Modal Crear: static, se abre con `data-toggle="modal"`
- Modal Editar: se puebla vía JS con `data-*` attributes del botón "Editar" en la tabla
- DataTable con Buttons (Excel, CSV) — exporta solo columnas sin "Acciones"
- Select2 con `dropdownParent` apuntando al modal (necesario para que aparezca dentro del modal)
- Validación flash: si hay errores POST, el modal de crear se reabre con `$('#modalCrear').modal('show')`

## SQL para agregar columnas de auditoría a warehouse_user (si se necesita en el futuro)
```sql
ALTER TABLE warehouse_user
  ADD COLUMN created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  ADD COLUMN updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  ADD COLUMN created_by INT NULL;
```
