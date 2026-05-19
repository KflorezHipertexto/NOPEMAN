# Integración SIIEL_4 ↔ DIDO

DIDO no se autoabastece de órdenes — recibe instrucciones desde SIIEL_4 vía HTTP (API REST). Este documento describe cómo viven los flujos del lado SIIEL.

---

## Capa de integración en SIIEL_4

**Controlador puente:** [app/Http/Controllers/Integraciones/DidoController.php](C:/laragon/www/siiel_4/app/Http/Controllers/Integraciones/DidoController.php)

**Servicio auxiliar:** `App\Services\DidoAssignmentService` (`assignarPedidosDido` lo usa cuando hay un solo correo destinatario en una orden multi-ebook).

**Tabla local de bitácora:** `asignaciones_dido` (modelo `App\Entities\Integraciones\AsignacionesDido`).

### Patrón de invocación

Para ejecutar acciones DIDO desde otro controlador SIIEL, usar el container:

```php
use App\Http\Controllers\Integraciones\DidoController;

$dido = app(DidoController::class);
$dido->procesarAnulaciones($orderId, $isbn, $razon);
```

> ❌ NO hacer `new DidoController()` — el constructor recibe `DidoAssignmentService` por inyección.

---

## Tabla `asignaciones_dido`

Cada fila representa **una llamada DIDO** sobre un pedido. Si una orden tiene varios correos destinatarios, hay **múltiples filas** con `orders_id` consecutivado: `{idOrden}_1`, `{idOrden}_2`, etc.

| Campo                          | Significado |
|--------------------------------|-------------|
| `orders_id`                    | ID del pedido SIIEL, posiblemente con `_n` |
| `email`                        | Correo del destinatario en DIDO |
| `id_tienda`                    | `_id` del SalesChannel en Mongo (tienda fija `66105d05155529b8cb0e10a4`) |
| `moneda`                       | `COP` |
| `productos`                    | JSON con `[{isbn, price}, ...]` enviado a DIDO |
| `total_productos`              | Cuántos ebooks se intentaron asignar |
| `total_productos_asignados`    | Cuántos efectivamente recibieron licencia |
| `total_productos_anulados`     | Cuántos productos se anularon (suma incrementalmente por ISBN) |
| `respuesta_dido`               | Mensaje de la respuesta de creación |
| `respuesta_array`              | JSON de `order.products[]` retornado por DIDO en creación |
| `respuesta_anulacion`          | JSON de la última respuesta a una anulación |
| `estado_asignacion`            | 1 = asignada |
| `estado_anulacion`             | 1 = al menos un producto se anuló exitosamente |
| `estado_correo`                | 1 = correo de accesos enviado |
| `fecha_creacion_usuario`, `fecha_orden`, `fecha_asignacion`, `fecha_correo` | timestamps |
| `password_inicial`             | Hardcodeado: `libreriadelaU` |
| `respuesta_creacion_user_dido` | Mensaje del intento de crear el cliente en DIDO |

---

## Flujo 1 — Creación de orden DIDO

**Disparadores:**
- `crearOrdenDido($numeroPedidoSiiel)` — invocado manualmente o desde el cron `procesarOrdenesPendientesDidoVtex` (busca pedidos VTEX con e-books desde 2025-02-25 sin asignación previa).
- `asignarPedidosDido(Request)` — desde la vista de asignación manual `dido.asignarOrdenDidoView`.

**Pasos:**
1. Resuelve `email` (recortando sufijo VTEX `-xxx`).
2. Llama `crearUsuario` (que internamente: `validateuser` → si no existe, `createuser` con password `libreriadelaU`).
3. Construye payload `products[]` desde `OrderProduct` filtrando `products_model ∈ {eBook, e-book, E-book}` y `isbn IS NOT NULL`.
4. POST `/api/order/create`.
5. Persiste fila en `asignaciones_dido`.
6. Por cada `responseData.order.products[].status === true`:
   - Incrementa `OrderProduct.picked_quantity` para reflejar que ese ISBN ya tiene licencia.
   - Suma 1 a `total_productos_asignados`.
7. Envía correo de accesos al cliente (`enviarCorreoAccesosDido`).

---

## Flujo 2 — Anulación de productos en DIDO

**Método:** `procesarAnulaciones($orderId, $isbn, $razon = null)` ([DidoController.php:779](C:/laragon/www/siiel_4/app/Http/Controllers/Integraciones/DidoController.php#L779))

**Comportamiento (post-refactor 2026-04-28):**
1. Busca filas en `asignaciones_dido` con: `orders_id = $orderId  OR  orders_id LIKE '{orderId}\_%'` (escape del `_` para evitar falsos positivos como `123` → `1234`).
2. Para cada fila con `total_productos_asignados > 0`, busca el `$isbn` dentro de su JSON `productos`.
3. Si lo encuentra, hace POST `/api/order/cancel-product` con:
   ```
   email          = fila.email
   channel        = fila.id_tienda
   store_order_id = fila.orders_id  (con sufijo si lo tiene)
   products       = [{ isbn: int, reason: string }]
   ```
4. Persiste por fila: `estado_anulacion=1`, suma a `total_productos_anulados`, guarda `respuesta_anulacion`.

**Logs:**
- `Log::info` — anulación exitosa (incluye `razon`).
- `Log::warning` — orden no encontrada / ISBN no presente / DIDO responde no-200.
- `Log::error` — excepción HTTP.

**Callers:**

| Origen                                                                 | Razón enviada                                            |
|------------------------------------------------------------------------|----------------------------------------------------------|
| `Auth\AuthorizationsController` (anulación total de orden)             | Default `"Anulado por sistema"`                          |
| `Invoices\OrderController::createBonoDevoluicion`                      | `"Bono devolución {bono_code} - Pedido {idOrden} - SKU {sku}"` |
| `Invoices\OrderController::notaCreditoProductFromOrder`                | `"Nota crédito - Pedido {idOrden} - SKU {sku}"`          |
| Ruta GET `anular/orden/dido/{order?}/{isbn?}` (manual/script)          | Default `"Anulado por sistema"`                          |

### Diferenciación contable Nota Crédito vs Bono Devolución

| Caso              | Cuándo                                                                                                  | Efecto en SIIEL                                                                                  | Efecto en DIDO                                |
|-------------------|---------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------|----------------------------------------------|
| **Nota Crédito**  | Producto anulado en mes ≠ mes de venta                                                                  | Crea `NotaCredito`, marca anulación contable en `ReportSaleCatalog` con valores negativos       | `Order.products[].cancelled=true` con razón "Nota crédito ..." |
| **Bono Devolución** | Producto anulado en el **mismo mes** de la venta                                                        | Inserta fila en `bonos_ordenes`, agrega producto SKU `1000001` (Bono devolución) al pedido       | `Order.products[].cancelled=true` con razón "Bono devolución ..." |

DIDO no distingue contablemente — solo recibe el `reason` como texto libre. La diferenciación es responsabilidad de SIIEL_4.

---

## Endpoints DIDO consumidos

| Método SIIEL                   | Endpoint DIDO                       | Método HTTP |
|--------------------------------|-------------------------------------|-------------|
| `getToken / authenticate`      | `/api/generate-token`               | POST        |
| `crearUsuario`                 | `/api/order/create-platform-client` | POST        |
| `validarExistenciaUsuarioDido` | `/api/order/validate-user`          | POST        |
| `crearOrdenDido` / `asignarPedidosDido` | `/api/order/create`        | POST        |
| `procesarAnulaciones`          | `/api/order/cancel-product`         | POST        |
| `validarLicencias`             | `/api/order/all-by-channel`         | POST        |

---

## Vista relacionada

- `resources/views/dido/asignarOrdenDidoView.blade.php` — UI manual de asignación.
- `resources/views/dido/validarLicenciasView.blade.php` — UI de consulta por correo+canal.
- `resources/views/invoices/orders/agregar_cambios.blade.php` — modales `nota_product` y `create_product_bono_order_modal` que disparan los flujos 2 (anulación).

## Rutas web

```
GET  anular/orden/dido/{order?}/{isbn?}     → DidoController@procesarAnulaciones (manual)
POST orden/agregar/nota/credito/producto    → Invoices\OrderController@notaCreditoProductFromOrder
POST orden/agregar/cambio/crear/bono/devolucion → Invoices\OrderController@createBonoDevoluicion
```

---

## Gotchas conocidas

- `productos.*.isbn` en DIDO valida `integer`. Al armar payload desde JSON guardado en `asignaciones_dido.productos`, hacer cast `(int) $item->isbn`.
- `errorAnulacionDido($orderId, $response)` (helper privado en `DidoController` SIIEL) hace `update()` masivo por `orders_id` — para fallos puntuales por fila usar `$data->save()` directamente sobre la asignación iterada (lo que hace el método refactor).
- Si una orden tiene asignación en consecutivos, `procesarAnulaciones` **debe** recibir el `orderId` plano (sin `_n`) — el método ya hace el LIKE adentro.
- El correo de accesos usa la config `mail.from`: `sac@hipertexto.com.co` / "Libreria de la U" (override hecho en `enviarCorreoAccesosDido`).
