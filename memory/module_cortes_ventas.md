---
name: module_cortes_ventas
description: "validateCortes() en SIIEL_4 — flujo de cortes de ventas mensuales para editoriales MXN, lógica de bodegas, bug null-pvp y query INSERT para warehouse_products MXN"
metadata: 
  node_type: memory
  type: project
  originSessionId: af778e2d-4e98-4adb-8607-80bfc6765f87
---

## Función `validateCortes()` — `OrderController.php` ~línea 3450

Función distinta a `validateOrder()`. Se ejecuta manualmente (HTTP call) para generar los registros de `ReportSales` + `ReportSalesDetail` de un rango de fechas dado (actualmente hardcodeado dentro de la función). No afecta la factura al cliente — afecta el corte que se le reporta al editor.

**Por:** Sebastian lo corre cuando necesita procesar cortes de ventas mensuales de editoriales con moneda MXN.

---

## Flujo interno

```
foreach ordersProducts (facturas status=1, rango fecha) {
    $existeProducto = warehouse_products WHERE products_id AND id_warehouse=1
    $editorialInfo  = Manufacturer::find($existeProducto->manufacturers_id)
    $moneda         = $editorialInfo->moneda_corte  // 'COP' o 'MXN'

    if ($moneda == 'COP') → $pvp = $existeProducto->pvp (bodega 1)

    if ($moneda == 'MXN') {
        if (moneda_corte=='MXN' && isset(porcentage_catalogo)) → $idBodega = 31
        if (moneda_corte=='MXN' && !isset(porcentage_catalogo)) → $idBodega = 106
        else → $idBodega = 1

        $existeProductoMX = warehouse_products WHERE products_id AND id_warehouse=$idBodega
        $pvp = $existeProductoMX->pvp   ← PUEDE SER NULL si no existe el registro
    }

    $valorTotalFac = $op->products_quantity * $pvp
    // ... inserta/actualiza ReportSales + ReportSalesDetail
}
```

---

## Bug conocido: null-pvp en MXN

**Síntoma:** `Trying to get property 'pvp' of non-object` en línea ~3514.

**Causa:** `WarehouseProducts::where()->first()` retorna `null` cuando no existe un registro en `warehouse_products` para el `$idBodega` calculado. El acceso `->pvp` explota.

**Fix mínimo** (a aplicar si Sebastian lo aprueba):
```php
$existeProductoMX = WarehouseProducts::where('products_id', $op->products_id)
    ->where('id_warehouse', $idBodega)->first();

if (!$existeProductoMX) {
    continue; // saltar producto sin registro MXN
}

$pvp = $existeProductoMX->pvp;
```

Alternativa: fallback a `$existeProducto->pvp` (usar COP si no existe MXN) — decidir según regla de negocio.

---

## Bodegas MXN en warehouse_products

| id_warehouse | Uso |
|---|---|
| 1 | Bodega principal COP (siempre existe) |
| 106 | MXN sin porcentage_catalogo |
| 31 | MXN con porcentage_catalogo |

**Regla:** Para editoriales con `moneda_corte='MXN'`, el PVP que se usa en el corte viene del registro de `warehouse_products` con `id_warehouse=31` o `106`, NO del de `id_warehouse=1`.

El campo `moneda_origen` en `warehouse_products` guarda el precio en moneda extranjera (ej. MXN). `pvp` y `precio` del registro MXN deben ser iguales a `moneda_origen`.

---

## Query INSERT para crear registros MXN en warehouse_products

Cuando falta el registro MXN para un producto, crearlo a partir del registro id_warehouse=1:

```sql
INSERT INTO warehouse_products (
  id_warehouse, products_id, cantidad, precio, estado, fecha_ingreso, user_created,
  manufacturers_id, pvp, titulo, isbn, nombre_editorial, precio_mx, pais,
  precio_anterior, fecha_actualizacion_precio, fecha_stock_cero, fecha_stock,
  url_vtex, solicitud_manual, moneda_origen
)
SELECT
  106,            -- cambiar a 31 si editorial tiene porcentage_catalogo
  products_id,
  cantidad,
  moneda_origen,  -- precio = moneda_origen
  estado,
  NOW(),
  user_created,
  manufacturers_id,
  moneda_origen,  -- pvp = moneda_origen
  titulo, isbn, nombre_editorial, precio_mx, pais,
  precio_anterior, fecha_actualizacion_precio,
  fecha_stock_cero, fecha_stock, url_vtex, solicitud_manual, moneda_origen
FROM warehouse_products
WHERE products_id IN (429696, 429609)  -- ajustar lista
  AND id_warehouse = 1;
```

Para evitar duplicados agregar:
```sql
AND NOT EXISTS (
    SELECT 1 FROM warehouse_products
    WHERE products_id = wp.products_id AND id_warehouse = 106
)
```

---

## Caso no manejado: COP con bodega ≠ 1

`validateCortes()` no contempla este caso. Cuando `moneda_corte == 'COP'` el código siempre busca `id_warehouse=1`. Si un producto tiene registros solo en otra bodega COP, `$existeProducto` devuelve `null` → crash (mismo patrón que el null-pvp MXN).

**Por qué no ocurre en la práctica:** `validateOrder()` (facturación al cliente) siempre opera sobre bodega 1. Todo libro que se vende debe tener registro en bodega 1. Las otras bodegas COP son auxiliares (consignación, depósitos regionales) y su `pvp` debería ser idéntico al de bodega 1.

**Si algún día se necesita soportar:** agregar rama `elseif ($moneda == 'COP' && $idBodega != 1)` con el mismo null-check que se aplica para MXN, y fallback a bodega 1 si no existe el registro en la bodega alternativa.

Ver la regla completa de precios por bodega → [[warehouse_logic]].

---

## Notas operativas

- La función no tiene parámetros HTTP — las fechas están hardcodeadas dentro del método. Sebastian las cambia manualmente antes de correrla.
- Relacionado con [[skills_siiel_invoice_flow]] (validateOrder es distinto — factura cliente; validateCortes procesa cortes editoriales post-factura).
- El `echo $op->products_id` en línea 3473 es el número que aparece pegado al inicio del error — sirve para identificar qué producto falló.
