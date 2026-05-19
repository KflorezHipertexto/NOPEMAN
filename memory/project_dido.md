---
name: Proyecto DIDO
description: Puente B2B Laravel+MongoDB que registra órdenes de ebooks provenientes de BOOWIRE y LIBRANDA; integrado con SIIEL_4
type: project
originSessionId: 505da7ab-47d4-4c23-a04c-b40d1ca217a6
---
# Proyecto DIDO

Tercer proyecto del entorno (junto a SIIEL_4 y SPSA). Ubicado en `C:\laragon\www\dido`.

## Qué es
Puente B2B donde se guardan registros de órdenes de **ebooks** provenientes de proveedores externos: **BOOWIRE** y **LIBRANDA**. SIIEL_4 consume sus APIs para crear órdenes, asignar licencias y procesar anulaciones.

## Stack y arquitectura
- Laravel 11 + PHP 8.2+ + **MongoDB** + Inertia 1.x + Vue 3 + Tailwind + vue-multiselect.
- Modelos clave: `Order`, `OrderSummary`, `Client`, `Product`, `SalesChannel`, `ReportPeriod` (Mongo, sin migraciones — los models con `$collection` crean la colección al primer save).
- Auth con relación usuario↔`SalesChannel` (cada usuario API tiene canales asignados; se valida con `Auth::user()->SalesChannel->contains($request->channel)`).
- API base externa: `https://didows.azurewebsites.net` (createuser, validateuser, getlicence) y `https://p3test.ebooks7-24.com/yoleows` para `ProductFormDetail` ∈ {A103, A104}.
- Base URL del propio DIDO (consumida desde SIIEL_4): `https://bookstore.spiralreader.com` (env `DIDO_API_BASE_URL`).

## Roles de usuario (`User.type`)

| Constante | Valor | Acceso típico |
|---|---|---|
| `TYPE_IT` | `ADMIN` | Catálogos, Órdenes, Reportes (admin), Gestión |
| `TYPE_SUPER_ADMIN` | `SUPER_ADMIN` | Todo (incluye Canales, Unidades, Usuarios) |
| `TYPE_PROV` | `PROVEEDOR` | Solo Reportes (su provider asignado) |
| `TYPE_SELL` | `CANAL_DE_VENTA` | Clientes, Órdenes, ReportChannel |

`PROVEEDOR` tiene `provider_id` asignado en el user; ADMIN/SUPER_ADMIN reciben el provider vía `?provider=N` en la URL.

## Providers de reporte

| ID | Nombre |
|---|---|
| `1` | Bookwire |
| `2` | Libranda |
| `3` | HN-DC (Digital Content / dido) |
| `4` | Digital Content (alterno, mismo flujo que 3) |

## Middleware aliases (en `app/Http/Kernel.php`)

| Alias | Permite | Notas |
|---|---|---|
| `isadmin.super` | SUPER_ADMIN | ⚠️ El nombre engaña — solo SUPER_ADMIN, NO ADMIN |
| `isadmin` | ADMIN + SUPER_ADMIN | Creado en módulo Gestión de Reportes |
| `isprovider` | PROVEEDOR + ADMIN + SUPER_ADMIN | Para vistas de reportes |
| `ischannel` | CANAL_DE_VENTA + ADMIN + SUPER_ADMIN | Para clients/orders |
| `roleid` | Validación por `role_id` (Spatie) | Para catálogos/products |

## Endpoints API conocidos (`/api/...`)
- `POST /api/generate-token` → autenticación, devuelve `accessToken`.
- `POST /api/order/create-platform-client` → crea usuario en plataforma digital.
- `POST /api/order/validate-user` → valida existencia de usuario.
- `POST /api/order/create` → crea orden con productos y asigna licencias.
- `POST /api/order/all-by-channel` → lista órdenes por email + canal.
- `POST /api/order/cancel-product` → cancela productos por ISBN dentro de una orden (`cancelProductToOrder`).
- `assignLicense` / `assignLicenseMasive` / `assignLicenseOne` (rutas a verificar al ampliar contexto).

## Modelo Order (Mongo)
- Campos: `customer_id`, `email`, `channel`, `name`, `lastname`, `products[]`, `store_order_id` (único), `license`.
- `products[]` es array embebido con: `id`, `isbn`, `title`, `image`, `licence`, `price`, `price_channel`, `currency`, `message`, `status`. Al cancelar se agregan: `cancelled`, `reason`, `date_cancelled` (`UTCDateTime`).

## Modelo OrderSummary
Colección "espejo" plana de productos por orden. Al cancelar un ISBN se crea un **nuevo documento** con `cancelled=true` y `date_cancelled` (no se actualiza el original — se mantiene historial).

## Integración con SIIEL_4
Controlador puente: `siiel_4/app/Http/Controllers/Integraciones/DidoController.php`.
- Tabla `asignaciones_dido` (modelo `AsignacionesDido`) registra cada llamada con: `orders_id`, `email`, `id_tienda`, `productos` (json), `total_productos`, `total_productos_asignados`, `total_productos_anulados`, `estado_anulacion`, `respuesta_dido`, `respuesta_array`, `respuesta_anulacion`, `estado_correo`, etc.
- Cuando una orden tiene varios correos destinatarios, `orders_id` se guarda con consecutivo: `{idOrden}_1`, `{idOrden}_2`, …
- Tienda fija usada: `66105d05155529b8cb0e10a4`. Moneda: `COP`.
- Detecta ebooks por `OrderProduct.products_model IN ('eBook','e-book','E-book')` y `isbn NOT NULL`.
- Para origen VTEX, recorta el sufijo `-xxx` que VTEX agrega después del `@` en el email.

## Patrón de invocación desde otros controllers SIIEL
```php
use App\Http\Controllers\Integraciones\DidoController;
$dido = app(DidoController::class);
$dido->procesarAnulaciones($orderId, $isbn, $razon);
```
NO instanciar con `new` — el constructor recibe `DidoAssignmentService` por DI.

## procesarAnulaciones (post-2026-04-28)
- Búsqueda con `LIKE` escapado: `where('orders_id',$id)->orWhere('orders_id','LIKE',$id.'\_%')` para tolerar consecutivos sin falsos positivos (`123` no matchea `1234`).
- Itera todas las filas que coinciden, persiste por fila (`$data->save()`), suma a `total_productos_anulados` la cantidad real cancelada (no +1 fijo).
- Logs: `Log::info` éxito, `Log::warning` no-200/no-encontrado, `Log::error` excepción HTTP.
- Sigue retornando contrato anterior (string en errores tempranos, `response()->json` en demás) para compatibilidad con `AuthorizationsController` y la ruta GET pública.

## Casos de uso de anulación (callers de procesarAnulaciones)
| Caller | Razón pasada |
|--------|--------------|
| `AuthorizationsController` (anulación total) | default `"Anulado por sistema"` |
| `Invoices\OrderController::createBonoDevoluicion` | `"Bono devolución {code} - Pedido {id} - SKU {sku}"` (mismo mes de venta) |
| `Invoices\OrderController::notaCreditoProductFromOrder` | `"Nota crédito - Pedido {id} - SKU {sku}"` (mes ≠ mes de venta) |
| Ruta GET `anular/orden/dido/{order?}/{isbn?}` | default |

DIDO no distingue contablemente nota crédito vs bono — solo recibe `reason` como texto libre. Diferenciación contable vive en SIIEL.

## Why
Sebastian trabaja sobre los tres proyectos y hay flujos de negocio que cruzan SIIEL_4 → DIDO (asignación y anulación de ebooks).

## How to apply
- Al editar/diseñar features que toquen anulaciones, asignaciones o creación de órdenes de ebooks, considerar el lado DIDO (Mongo) y el lado SIIEL_4 (MySQL `asignaciones_dido`) — son sistemas con dos fuentes de verdad que deben quedar consistentes.
- Recordar el formato `{orderId}_{n}` en `AsignacionesDido.orders_id` cuando se busque por orden.
- Una orden DIDO no puede tener el mismo ISBN dos veces (los ebooks se asignan 1-a-1 por correo).
- El API valida `products.*.isbn` como `integer` — castear `(int)` al armar payload desde JSON.

---

## Navegación Obsidian

← [[HOME]] | [[proyectos/DIDO/README|README DIDO]]

**Skills:** [[skills_mongo_patterns]] · [[skills_inertia_vue_patterns]]
**Módulos:** [[module_dido_management_reports]]
**Docs:** [[proyectos/DIDO/integracion-siiel|integracion-siiel]] · [[proyectos/DIDO/conexion|conexion]]
