---
name: Módulo Remisiones Bodega — flujo, tabla y bugs resueltos
description: Flujo completo de remisiones entre bodegas: tabla warehouse_transfers_detail, picking, envío, recepción, packs y patrones críticos
type: project
originSessionId: 58505613-b8b3-4b75-9c80-d6397e3b27d0
---
## Tabla `warehouse_transfers_detail`

```sql
CREATE TABLE `warehouse_transfers_detail` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT,
  `products_id` bigint(20) DEFAULT NULL,
  `cantidad` varchar(100) DEFAULT NULL,        -- unidades a enviar en esta remisión
  `observacion` varchar(500) DEFAULT NULL,
  `idRemision` bigint(20) DEFAULT NULL,        -- FK a warehouse_transfers_products
  `estado` tinyint(4) DEFAULT NULL,            -- 0=creada, 1=enviada, 2=recibida, 3=devuelta, 4=parcial
  `observacionRecibido` varchar(500) DEFAULT NULL,
  `idProductWarehouse` bigint(20) DEFAULT NULL, -- FK a warehouse_products
  `inventarioHipertexto` int(11) DEFAULT 0,    -- unidades PENDIENTES de pickear desde posiciones físicas
  `historicoPicking` tinyint(4) DEFAULT 0      -- 1=requiere picking físico, 0=no requiere
) ENGINE=InnoDB;
```

**Semántica de `inventarioHipertexto`:**
- Se inicializa igual a `cantidad` cuando se agrega el producto con `afectarInventario = 1`
- Al hacer picking físico desde una posición: **decrementa por la cantidad pickeada** con `max(0, inv - cantidad)` — comportamiento unificado para normales y packs desde 2026-04-28
- Al enviar la remisión: si sigue en >0, el sistema lo descuenta automáticamente de posiciones
- `inventarioHipertexto = 0` = línea completamente pickeada / lista para enviar
- `cantidad - inventarioHipertexto` = unidades realmente pickeadas (usado en eliminación para devolver a TRANSITO)

**Semántica de `historicoPicking`:**
- `1` = el producto vino de Hipertexto central (tiene posiciones en `products_location_stock`) → requiere picking y descuento de posiciones
- `0` = no requiere picking físico (producto de otra bodega o sin stock en posiciones)

---

## Flujo completo de una remisión

```
1. CREAR línea (agregarProdRemisionWarehouse)
   - inventarioHipertexto = cantidad  (si afectarInventario=1)
   - historicoPicking = 1
   - estado = 0

2. PICKING físico (elegirPosicionProductoWarehouse)
   - Descuenta de ProductLocationStock (posición física)
   - inventarioHipertexto = max(0, inventarioHipertexto - cantidad_pickeada)  ← unificado normales+packs (2026-04-28)
   - La línea queda completa solo cuando inventarioHipertexto = 0
   - historicoPicking = 1 se setea solo para packs (en normales ya viene en 1 desde la creación)

3. ENVIAR (enviarRemision)
   - Si hay líneas con historicoPicking=1 e inventarioHipertexto>0:
     → descuenta automáticamente de ProductLocationStock (posiciones, excluyendo TRANSITO)
     → inventarioHipertexto = 0
   - Marca remisión y detalles a estado=1

4. RECIBIR en destino (aceptarRemisionCompleta)
   - Si bodega destino == 1 (Hipertexto): suma a ProductLocationStock loc_cod=TRANSITO
   - Llama actualizarInventario() → suma a warehouse_products (WarehouseProducts.cantidad)
   - Crea ProductHistory (kardex)
   - Estado → 2

5. ELIMINAR línea (eliminarProductoRemision)
   - cantidadPickeada = cantidad - inventarioHipertexto
   - Si cantidadPickeada > 0: devuelve a TRANSITO en ProductLocationStock
   - Revierte products_quantity en product Hipertexto
   - Para packs: devuelve stock de cada secundario a TRANSITO
```

---

## Tabla `products_location_stock` — ubicaciones físicas

Solo existe para la **bodega Hipertexto (id=1)**. Las otras bodegas no tienen posiciones.

Campos clave: `products_id`, `loc_cod`, `products_quantity`

**loc_cod especiales:**
- `TRANSITO` = unidades en tránsito entre bodegas (no disponibles para picking de otros pedidos)
- Cualquier otro código (ej. `51P1`) = posición física en el almacén Hipertexto

**Regla de uso:**
- Picking: descuenta de posiciones físicas (no TRANSITO)
- Recepción: suma a TRANSITO
- Eliminación de línea: devuelve lo pickeado a TRANSITO

---

## `actualizarInventario()` — método central de movimientos

**Ubicación:** `WarehouseController.php` línea ~199

Tipos de movimiento usados en remisiones:
| Tipo | Descripción |
|------|-------------|
| `1`  | Ingreso general |
| `10` | Salida por envío a otra bodega |
| `12` | Salida por envío a cliente |

Para packs: delega a `procesarRemisionPack()` que itera sobre cada `sku_secundario`.

---

## Packs en remisiones

- Un pack tiene `sku_principal` y múltiples `sku_secundario` en tabla `product_packs`
- `WarehouseDetalleEnvio.products_id` = **`sku_principal`** (el pack como unidad)
- `ProductLocationStock.products_id` = **`sku_secundario`** (posiciones físicas son por componente)
- **NUNCA buscar posiciones de un pack por `sku_principal`** — no existen. Siempre primero obtener secundarios con `ProductPack::where('sku_principal', ...)->pluck('sku_secundario')`, luego buscar posiciones de cada uno.

**En picking (`elegirPosicionProductoWarehouse`):**
- El picker selecciona la posición de un SECUNDARIO
- `$packRelacion` se detecta con `ProductPack::where('sku_secundario', $locat->products_id)`
- `WarehouseDetalleEnvio` se busca por `sku_principal`
- Validación: `$locat->products_quantity >= $cantidad` (no `inventarioHipertexto`)
- `inventarioHipertexto` del principal: `max(0, inventarioHipertexto - $cantidad)` — múltiples secundarios comparten el mismo contador, por eso NO se pone en 0 de golpe
- `historicoPicking` del pack: se fuerza a 1 en cada picking

**En `enviarRemision` auto-descuento:**
- Detecta si `detalle->products_id` es `sku_principal` con `ProductPack::where('sku_principal', ...)->pluck('sku_secundario')`
- Si hay secundarios → descuenta `inventarioHipertexto` de las posiciones de **cada secundario** por separado
- Si no hay secundarios → flujo normal (producto simple)

---

## Métodos clave en WarehouseController.php

| Método | Función |
|--------|---------|
| `agregarProdRemisionWarehouse` | Crea línea en warehouse_transfers_detail |
| `elegirPosicionProductoWarehouse` | Picking: descuenta posición + pone inventarioHipertexto=0 |
| `enviarRemision` | Envía remisión + auto-descuenta pendientes de posiciones |
| `aceptarRemisionCompleta` | Recepción completa en bodega destino |
| `aceptarRemisionProducto` | Recepción parcial por producto |
| `eliminarProductoRemision` | Elimina línea y revierte picking |
| `eliminarTodoProductoRemision` | Elimina todas las líneas y revierte |
| `actualizarInventario` | Movimiento central de inventario bodega |
| `procesarRemisionPack` | Descuenta de cada secundario del pack |

---

## Bugs resueltos (2026-04-17)

### Bug 1: picking solo restaba 1 aunque la línea tuviera 20 unidades
**Causa:** `inventarioHipertexto = inventarioHipertexto - $cantidad` sin `max(0,...)` y la UI enviaba `$cantidad=1`
**Fix:** Productos normales: `inventarioHipertexto = 0` al confirmar cualquier picking. Packs: `max(0, inventarioHipertexto - $cantidad)` sin cambio.
**Archivo:** `WarehouseController.php` → `elegirPosicionProductoWarehouse` línea ~2430

### Bug 2: enviarRemision no descontaba posiciones con inventarioHipertexto>0
**Causa:** `enviarRemision` solo cambiaba estados, no tocaba `ProductLocationStock`
**Fix:** Antes de marcar estado=1, busca líneas `historicoPicking=1 AND inventarioHipertexto>0`. Para cada una:
- Si es pack (tiene secundarios en `product_packs`): descuenta de posiciones de **cada secundario**
- Si es normal: descuenta de posiciones del propio `products_id`
**Archivo:** `WarehouseController.php` → `enviarRemision` línea ~3239

### Bug 3 (detectado durante revisión): enviarRemision buscaba posiciones de pack por sku_principal
**Causa:** La primera versión del fix buscaba `ProductLocationStock::where('products_id', $detalle->products_id)` donde `products_id = sku_principal`. Las posiciones físicas son de los secundarios, no del principal → descuento silencioso fallaba.
**Fix:** Detectar pack con `ProductPack::where('sku_principal', ...)->pluck('sku_secundario')` y descontar posición de cada secundario individualmente.
**Lección:** Siempre verificar si `products_id` en el contexto es `sku_principal` o `sku_secundario` antes de buscar en `products_location_stock`.

---

## Bug resuelto (2026-04-28) — invierte regla del 2026-04-17

### Bug 4: eliminar línea creaba TRANSITO con la cantidad TOTAL solicitada en vez de solo lo pickeado
**Síntoma reportado por Sebastian:** caso real cantidad=5, inventarioHipertexto=5 con 1 unidad ya pickeada → al eliminar se creaba TRANSITO=5 cuando debió ser TRANSITO=1. Las posiciones físicas (94P3, 55P5) ya estaban descontadas correctamente, pero TRANSITO tenía 5.

**Causa raíz:** el bug 1 del 2026-04-17 había puesto `inventarioHipertexto = 0` de golpe para normales (sin importar la cantidad pickeada). En la eliminación, el cálculo `cantidadKardexTransito = cantidad - inventarioHipertexto` daba el total solicitado, no lo realmente pickeado.

**Conclusión:** Bug 4 era consecuencia directa de Bug 1. La fórmula `cantidad - inventarioHipertexto` en eliminación SIEMPRE fue correcta — el problema era el contador.

**Fix:** unificar productos normales con packs en `elegirPosicionProductoWarehouse` línea 2672:
```php
$detalleProd->inventarioHipertexto = max(0, (int)$detalleProd->inventarioHipertexto - $cantidad);
if ($packRelacion) {
    $detalleProd->historicoPicking = 1;
}
$detalleProd->save();
```

**Regla validada con Sebastian:**
- Si NO se pickea → posición física intacta, NO se crea TRANSITO al eliminar (porque cantidad=inventarioHipertexto, el `if` de transito no entra)
- Si se pickea parcial → solo lo pickeado va a TRANSITO al eliminar; el remanente físico queda en su posición original sin tocar
- TRANSITO **NUNCA** intenta restaurar a la posición de origen — ese era un malentendido inicial; basta con TRANSITO

**No se tocaron:** `eliminarProductoRemision`, `eliminarProductoRemisionUno`, `enviarRemision`, ni la lógica de packs (ya estaban correctos).

**Lección crítica:** antes de proponer arquitectura nueva (tabla de tracking, etc.), verificar si el bug visible es solo síntoma de otro bug previo. La regla previa del 2026-04-17 (poner `inventarioHipertexto=0` de golpe) era incorrecta: rompía el cálculo de eliminación.
