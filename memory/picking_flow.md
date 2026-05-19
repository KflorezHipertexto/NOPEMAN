---
name: Picking Flow — Flujo detallado de picking en bodegas
description: Proceso completo de picking físico en bodega Hipertexto: selección de posiciones, descuento de stock, manejo de packs, inventarioHipertexto y edge cases
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Picking Flow — SIIEL_4 Bodega Hipertexto

El picking es el proceso de seleccionar físicamente los libros de sus posiciones en el almacén. Solo aplica a **bodega 1** (Hipertexto central) que tiene `products_location_stock`.

---

## Contexto: ¿cuándo se hace picking?

1. **Remisiones entre bodegas** — transferir inventario de Hipertexto a otra bodega
2. **Órdenes web/marketplace** — preparar pedidos para envío a clientes

---

## Flujo de picking en remisiones

### Paso 1: Agregar producto a remisión
```
agregarProdRemisionWarehouse()
  → INSERT warehouse_transfers_detail
    inventarioHipertexto = cantidad   (unidades pendientes de pickear)
    historicoPicking = 1              (requiere picking físico)
    estado = 0                        (creada)
```

### Paso 2: Elegir posición (picking físico)
Método: `elegirPosicionProductoWarehouse()` en `WarehouseController.php` (~línea 2430)

```
1. Picker selecciona posición física (ProductLocationStock row)
2. El sistema verifica: $locat->products_quantity >= $cantidad (validación de cantidad disponible)

3. ¿Es pack?
   YES → $packRelacion = ProductPack::where('sku_secundario', $locat->products_id)->first()
         $detalleRemision = WarehouseDetalleEnvio WHERE products_id = pack.sku_principal
         inventarioHipertexto = max(0, inventarioHipertexto - $cantidad)  ← el principal comparte contador entre secundarios
         historicoPicking = 1 (forzar)
   NO  → $detalleRemision = WarehouseDetalleEnvio WHERE products_id = $locat->products_id
         inventarioHipertexto = max(0, inventarioHipertexto - $cantidad)  ← mismo patrón

4. Descuenta ProductLocationStock (posición física) → products_quantity -= $cantidad
5. Guarda $detalleRemision (con nuevo inventarioHipertexto)
```

### Paso 3: Auto-descuento en enviar (si quedan pendientes)
Si una línea tiene `historicoPicking=1` e `inventarioHipertexto>0` al enviar:
```
enviarRemision() detecta las líneas pendientes
  ¿Es pack? → descontar inventarioHipertexto de posiciones de CADA secundario
  ¿Normal? → descontar de posiciones del propio products_id
  inventarioHipertexto → 0
  No interactivo — automático al enviar
```

---

## Tabla `products_location_stock` — anatomía

Solo bodega 1. Campos clave:
- `products_id` — para packs: siempre el `sku_secundario` (nunca el principal)
- `loc_cod` — código de posición física (`51P1`, `94P3`) o `TRANSITO`
- `products_quantity` — unidades disponibles en esa posición

### `loc_cod` especiales
| loc_cod | Descripción | Para picking |
|---|---|---|
| `TRANSITO` | En tránsito entre bodegas | No disponible para picking |
| `51P1`, etc. | Posición física real | Sí disponible |

### Regla de picking
```php
// Solo pickear de posiciones físicas reales (no TRANSITO)
$posiciones = ProductLocationStock::where('products_id', $secId)
    ->where('loc_cod', '!=', 'TRANSITO')
    ->where('products_quantity', '>', 0)
    ->get();
```

---

## `inventarioHipertexto` — contador de picking

### Semántica
- Inicializa = `cantidad` solicitada en la línea de remisión
- Decrece al pickear: `max(0, inventarioHipertexto - cantidad_pickeada)`
- Llega a 0 cuando la línea está completamente pickeada
- `cantidad - inventarioHipertexto` = unidades ya pickeadas

### Fórmula crítica
```php
// CORRECTO — siempre usar max(0, ...) sin importar normales o packs
$detalleProd->inventarioHipertexto = max(0, (int)$detalleProd->inventarioHipertexto - $cantidad);

// INCORRECTO (bug histórico) — poner en 0 de golpe
$detalleProd->inventarioHipertexto = 0; // ← rompe la fórmula de eliminación
```

### Por qué `max(0, ...)`
Sin el `max(0, ...)`, un valor negativo haría que `cantidad - inventarioHipertexto` en la eliminación fuera mayor a la cantidad real pickeada → TRANSITO exagerado.

---

## Flujo de picking en órdenes web (no remisiones)

Para órdenes de clientes normales (`picked_quantity` en `orders_products`):
- `picked_quantity` se setea al confirmar el picking de cada producto de la orden
- Al facturar una orden con `picked_quantity > 0` → se considera físicamente pickeada
- Al anular con `picked_quantity >= 1` Y con factura → crea TRANSITO en `products_location_stock`
- Al anular sin factura → NUNCA crea TRANSITO (restoreStockFromCancellation maneja el stock)

---

## Flujo de picking de packs — regla de detección

En picking de remisiones, la detección es por el **secundario** (el picker selecciona la posición del secundario):
```php
// El picker selecciona la posición de un libro (secundario)
$locat = ProductLocationStock::find($locationId);

// ¿Este libro es secundario de algún pack?
$packRelacion = ProductPack::where('sku_secundario', $locat->products_id)->first();

if ($packRelacion) {
    // Es secundario de un pack → buscar la línea de remisión por sku_principal
    $detalleRemision = WarehouseDetalleEnvio::where('products_id', $packRelacion->sku_principal)
        ->where('idRemision', $remisionId)
        ->first();
    
    // Actualizar inventarioHipertexto del principal (contador compartido entre todos los secundarios)
    $detalleRemision->inventarioHipertexto = max(0, $detalleRemision->inventarioHipertexto - $cantidad);
    $detalleRemision->historicoPicking = 1; // forzar
    $detalleRemision->save();
}
```

---

## Flujo de eliminación de línea (devolver picking)

```php
// eliminarProductoRemision()
$detalle = WarehouseTransferDetail::find($id);

// ¿Cuánto fue realmente pickeado?
$cantidadPickeada = $detalle->cantidad - $detalle->inventarioHipertexto;

if ($cantidadPickeada > 0) {
    // Devolver lo pickeado a TRANSITO (NO a la posición original)
    if ($esUnPack) {
        foreach ($secundarios as $secId) {
            ProductLocationStock::updateOrCreate(
                ['products_id' => $secId, 'loc_cod' => 'TRANSITO'],
                ['products_quantity' => DB::raw("products_quantity + $cantidadPickeada")]
            );
        }
    } else {
        ProductLocationStock::updateOrCreate(
            ['products_id' => $detalle->products_id, 'loc_cod' => 'TRANSITO'],
            ['products_quantity' => DB::raw("products_quantity + $cantidadPickeada")]
        );
    }
}
```

**Regla TRANSITO en eliminación:**
- Si no se pickeó nada (`cantidadPickeada = 0`) → posición física intacta, NO crear TRANSITO
- Si se pickeó algo → lo pickeado va a TRANSITO (el picker lo ha sacado de la estantería)
- TRANSITO no regresa a la posición original — basta con TRANSITO para que el sistema lo encuentre al recibir

---

## Edge cases de picking

### Pack con múltiples secundarios
El `inventarioHipertexto` es compartido por todos los secundarios. Si un pack tiene 2 secundarios y se pickea el secundario A:
```
inventarioHipertexto = max(0, 3 - 1) = 2  ← decreció 1, no se pone en 0
```
Luego cuando se pickea el secundario B:
```
inventarioHipertexto = max(0, 2 - 1) = 1
```
Y así hasta que llegue a 0. Esto refleja correctamente que quedan packs pendientes.

### Picking excesivo (más de lo solicitado)
La validación `$locat->products_quantity >= $cantidad` en la posición previene tomar más de lo disponible. Pero el sistema no previene pickear más de lo solicitado en `inventarioHipertexto` — el `max(0, ...)` simplemente lo pone en 0.

### Posición sin stock disponible
Si `$locat->products_quantity = 0` → el sistema no permite seleccionar esa posición para picking. El picker debe elegir otra posición con stock.

---

## Checklist de picking

```
[ ] Línea de remisión tiene estado=0 y historicoPicking=1
[ ] Posición seleccionada tiene loc_cod != 'TRANSITO'
[ ] Posición tiene products_quantity suficiente
[ ] Si es pack: detectar por sku_secundario y buscar detalle por sku_principal
[ ] inventarioHipertexto decrementado con max(0, inv - cant)
[ ] ProductLocationStock decrementado en la posición elegida
[ ] Después de picking: cantidadPickeada = cantidad - inventarioHipertexto (fórmula correcta)
```
