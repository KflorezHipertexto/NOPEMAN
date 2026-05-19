---
name: Warehouse — Lógica completa de bodegas SIIEL_4
description: Módulo de bodegas: stock, remisiones, picking, packs, fichas, cajas, usuarios, reportes y reglas críticas de inventario
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Warehouse — Lógica Completa

## Concepto de bodega en SIIEL_4

- Tabla `warehause` (typo oficial). Modelo `Warehouse` tiene `$table = 'warehause'`.
- Bodega principal: **ID 1** (Hipertexto central) — tiene posiciones físicas en `products_location_stock`.
- Otras bodegas: no tienen posiciones físicas. Solo `warehouse_products.cantidad`.
- Bodega 1 es la única donde se puede hacer picking físico (tiene `loc_cod` como `51P1`, `94P3`, etc.).

---

## Tablas clave del módulo

| Tabla | Propósito |
|---|---|
| `warehause` | Definición de bodegas |
| `warehouse_products` | Stock por bodega (id_warehouse + products_id = PK lógica) |
| `products_location_stock` | Posiciones físicas (solo bodega 1). Campo: products_id, loc_cod, products_quantity |
| `warehouse_historial` | Kardex — movimientos de inventario por tipo |
| `warehouse_transfers_products` | Cabecera de remisiones |
| `warehouse_transfers_detail` | Detalle de remisiones (líneas por producto) |
| `warehouse_user` | Relación usuario↔bodega con perfil/rol |
| `warehouse_cajas` | Cajas del día (efectivo) |
| `warehouse_caja_movimientos` | Movimientos de caja (venta, ingreso, egreso) |
| `products_pack` | Relación pack principal → secundarios |

---

## Estados de remisión (`warehouse_transfers_detail.estado`)

| Estado | Significado |
|---|---|
| 0 | Creada — lista para picking |
| 1 | Enviada |
| 2 | Recibida en destino |
| 3 | Devuelta |
| 4 | Parcial |

---

## Flujo completo de remisión

```
1. CREAR LÍNEA (agregarProdRemisionWarehouse)
   inventarioHipertexto = cantidad (si afectarInventario=1)
   historicoPicking = 1
   estado = 0

2. PICKING FÍSICO (elegirPosicionProductoWarehouse)
   - Descuenta de ProductLocationStock (posición física, no TRANSITO)
   - inventarioHipertexto = max(0, inventarioHipertexto - cantidad_pickeada)
   - Cuando inventarioHipertexto = 0 → línea completamente pickeada

3. ENVIAR (enviarRemision)
   - Si hay líneas con historicoPicking=1 e inventarioHipertexto>0:
     → auto-descuenta de ProductLocationStock
     → inventarioHipertexto = 0
   - Marca remisión y detalles a estado=1

4. RECIBIR EN DESTINO (aceptarRemisionCompleta)
   - Si bodega destino == 1: suma a ProductLocationStock loc_cod=TRANSITO
   - Llama actualizarInventario() → suma a warehouse_products.cantidad
   - Crea ProductHistory (kardex tipo=1)
   - estado → 2

5. ELIMINAR LÍNEA (eliminarProductoRemision)
   - cantidadPickeada = cantidad - inventarioHipertexto
   - Si cantidadPickeada > 0: devuelve a TRANSITO en ProductLocationStock
   - Revierte products_quantity en producto Hipertexto
   - Para packs: devuelve stock de cada secundario a TRANSITO
```

---

## Regla crítica: `inventarioHipertexto`

- **Semántica:** unidades PENDIENTES de pickear desde posiciones físicas.
- Inicializa = `cantidad` al crear la línea.
- Al pickear: `max(0, inventarioHipertexto - cantidad_pickeada)` — NUNCA poner en 0 de golpe.
- `inventarioHipertexto = 0` → línea completamente pickeada.
- `cantidad - inventarioHipertexto` = unidades ya pickeadas (se usan en eliminación para calcular TRANSITO).

**Bug histórico (2026-04-17):** poner `inventarioHipertexto = 0` de golpe al confirmar cualquier picking rompía la fórmula de eliminación. Fix: usar `max(0, inv - cantidad)` siempre.

---

## Regla crítica: posiciones de PACKS

**Los packs NO tienen posiciones físicas propias.** Las posiciones son de los `sku_secundario`.

```php
// NUNCA buscar posiciones por sku_principal:
ProductLocationStock::where('products_id', $detalle->products_id); // ← FALLA para packs

// SIEMPRE resolver secundarios primero:
$secundarios = ProductPack::where('sku_principal', $detalle->products_id)
    ->where('estado', 1)
    ->pluck('sku_secundario');

if ($secundarios->isNotEmpty()) {
    // Pack: operar sobre posiciones de CADA secundario
    foreach ($secundarios as $secId) {
        $posiciones = ProductLocationStock::where('products_id', $secId)
            ->where('loc_cod', '!=', 'TRANSITO')
            ->get();
    }
} else {
    // Producto normal: usar su propio products_id
}
```

---

## `loc_cod` especiales en `products_location_stock`

| loc_cod | Significado |
|---|---|
| `TRANSITO` | Unidades en tránsito entre bodegas (no disponibles para picking de otros pedidos) |
| `51P1`, `94P3`, etc. | Posición física real en el almacén Hipertexto |

**Regla:**
- Picking: descuenta de posiciones físicas (excluye TRANSITO)
- Recepción de remisión en bodega 1: suma a TRANSITO
- Eliminación de línea pickeada: devuelve lo pickeado a TRANSITO (no a la posición original)

---

## Tipos de movimiento en `warehouse_historial` (kardex)

| Tipo | Descripción |
|---|---|
| 1 | Ingreso general |
| 6 | VENTA — facturación |
| 8 | Reserva — pedido |
| 9 | Anulación |
| 10 | Salida por envío a otra bodega |
| 12 | Salida por envío a cliente |

---

## Métodos clave en WarehouseController.php

| Método | Función |
|---|---|
| `agregarProdRemisionWarehouse` | Crea línea en warehouse_transfers_detail |
| `elegirPosicionProductoWarehouse` | Picking: descuenta posición + actualiza inventarioHipertexto |
| `enviarRemision` | Envía remisión + auto-descuenta pendientes |
| `aceptarRemisionCompleta` | Recepción completa en bodega destino |
| `aceptarRemisionProducto` | Recepción parcial por producto |
| `eliminarProductoRemision` | Elimina línea y revierte picking |
| `eliminarTodoProductoRemision` | Elimina todas las líneas y revierte |
| `actualizarInventario` | Movimiento central de inventario bodega |
| `procesarRemisionPack` | Descuenta de cada secundario del pack |
| `generarOrdenWarehouse` | Crea orden desde bodega con pagos mixtos |
| `informeVentasBodega` | Reporte de ventas con métodos de pago |
| `cajaDia` | Vista caja del día |
| `storeCaja`, `showCaja`, `addMovimientoCaja`, `closeCaja` | CRUD de caja |
| `warehouseUserManagement` | CRUD usuarios de bodega |
| `vistaDuplicarActualizarFicha` | Vista ficha producto (duplicar/actualizar) |
| `duplicarFicha` | Duplicar producto con nueva editorial |

---

## Módulo Pagos Mixtos (order_payment_methods)

Permite registrar dos métodos de pago por orden. Integrado mediante Observers:

```
generarOrdenWarehouse()
  $order->payment_amount = monto1;
  $order->second_payment_amount = monto2;
  $order->save()
    → OrderObserver::created() → INSERT order_payment_methods

createInvoice()
  $invoice->save()
    → InvoiceObserver::created() → UPDATE opm.invoice_id

cancelOrder()
  $order->save() [status=6]
    → OrderObserver::updated() → UPDATE opm.status=0

Anulación factura
  $invoice->save() [annulation_approved_by]
    → InvoiceObserver::updated() → UPDATE opm.status=0
```

**Caja del día integración:** si pago es "Efectivo" → crear movimiento `venta`. Si hay `payment_change` → crear movimiento `egreso`.

---

## Módulo Caja del Día

```
warehouse_cajas:          id, warehouse_id, fecha, monto_base, user_id, status
warehouse_caja_movimientos: id, caja_id, tipo, order_id, amount, descripcion, user_id, status, created_at
```

**Tipos de movimiento:** `venta`, `ingreso`, `egreso`.
**Saldo:** `monto_base + sum(ventas) + sum(ingresos) - sum(egresos)`.
**Regla status:** todos los movimientos nuevos con `status=1`. Status=0 = anulado.

---

## Módulo Usuarios de Bodega (warehouse_user)

| Campo | Tipo | Descripción |
|---|---|---|
| `idUser` | INT | FK → users.id |
| `idWarehouse` | INT | FK → warehause.id |
| `perfil` | INT | FK → roles.id (Spatie) |
| `state` | TINYINT | 1=activo, 0=inactivo |

**Perfiles más usados:**
- 13: colaborador picking
- 14: colaborador órdenes
- 15: administrador bodega
- 16: colaborador multi-bodega

**Flujo creación:** crear `users` → insertar `model_has_roles` → crear `WarehouseUser`.

---

## Módulo Fichas de Producto (crear/duplicar/actualizar)

Vista única `actualizar_duplicar_siiel.blade.php` con `$tipoVista` para ramificar.

**Variables canónicas:**
```php
$producto        → App\Entities\Catalog\Product
$descripcion     → ProductDescription (language_id=3 = español Colombia)
$productoBodega  → WarehouseProducts (id_warehouse=1)
$categories_product → Collection<ProductCategory>
$editoriales    → Collection<Manufacturer>
$packsAsociados → Collection con ['sku_secundario', 'titulo'] (solo en modo duplicar)
$tipoVista      → 'duplicar' | 'actualizar'
```

**Duplicación con cambio de editorial:**
1. Nuevo `products_id` (auto-increment).
2. Si `is_pack=1` → replicar filas en `products_pack` con nuevo `sku_principal`.
3. Mismo ISBN, mismo título, diferente `manufacturers_id`.

---

## Precios en `warehouse_products`

Cada registro (products_id + id_warehouse) tiene estos campos de precio:

| Campo | Semántica |
|---|---|
| `pvp` | Precio de Venta al Público — en la moneda de la bodega |
| `precio` | Precio base/costo — puede diferir de pvp según margen |
| `moneda_origen` | Precio en la divisa extranjera original del editor (EUR, USD, MXN…) |
| `precio_mx` | Campo específico MXN — alias de moneda_origen para México |

### Regla por tipo de bodega

| Bodega | Moneda | pvp | moneda_origen |
|---|---|---|---|
| 1 (principal) | COP | Precio retail Colombia | Divisa del editor (EUR/USD/MXN) — diferente a pvp si editor es extranjero |
| 31 (MXN con porcentage_catalogo) | MXN | = moneda_origen | = moneda_origen |
| 106 (MXN sin porcentage_catalogo) | MXN | = moneda_origen | = moneda_origen |
| Otras COP (≠ 1) | COP | Debe igualar pvp de bodega 1 | Igual que bodega 1 |

### ¿PVP debe ser igual a moneda_origen?

- **Bodega 1 COP con editor extranjero:** No — pvp está en COP, moneda_origen en la divisa del editor.
- **Bodega 1 COP con editor colombiano:** Sí — ambos en COP.
- **Bodegas MXN (31/106):** Sí por diseño — el INSERT canónico copia `moneda_origen` tanto a `pvp` como a `precio`.
- **Bodega COP ≠ 1:** pvp debe ser igual al de bodega 1 — es el mismo libro, el mismo precio de venta. Solo cambia la `cantidad` (stock) entre bodegas.

### Regla de oro sobre pvp

`pvp` es una propiedad del **producto**, no de la bodega. Si el pvp cambia, debe actualizarse en todos los registros del mismo `products_id` en todas sus bodegas. Bodegas distintas del mismo producto COP deben tener siempre el mismo pvp.

### Gap conocido: COP non-bodega-1 en validateCortes()

`validateCortes()` asume que COP = bodega 1 siempre. Si un producto solo existe en bodega COP ≠ 1, `$existeProducto` (buscado con `id_warehouse=1`) retorna `null` → crash null-pvp.

En la práctica no ocurre porque `validateOrder()` siempre descuenta stock de bodega 1 → todo libro vendido tiene registro en bodega 1. Las otras bodegas COP son auxiliares (consignación, depósitos regionales).

Ver detalles del flujo → [[module_cortes_ventas]].

---

## Regla TRANSITO en anulaciones

```php
// Solo crear TRANSITO si hay factura Y hay picking hecho
$debeGuardar = !empty($order->invoice)
            && !is_null($order_product->picked_quantity)
            && $order_product->picked_quantity >= 1;

// Sin factura → restoreStockFromCancellation() maneja el stock; NO crear TRANSITO
// Con factura + picking → crear TRANSITO (libros físicamente sacados deben regresar por recepción)
```
