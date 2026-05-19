---
name: SQL — Optimización y patrones (SIIEL_4 / MariaDB)
description: Optimización de queries, índices, JOINs, patrones de reporte y reglas de esquema para SIIEL_4 (MariaDB 10.3)
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# SQL — Optimización y Patrones

MariaDB 10.3.28, base `siiel_4`. Sin migraciones Laravel — todos los cambios de esquema con SQL raw.

---

## 1. Índices — cuándo y cómo

### Cuándo agregar un índice
- Query con timeout en producción → `EXPLAIN SELECT ...` → buscar `Using filesort` o `type: ALL`
- Export pesado que excede 60s → índice compuesto + `set_time_limit(0)`
- WHERE con múltiples columnas y ORDER BY → índice cubriente

### Índice compuesto óptimo
```sql
-- Para WHERE col_a=X AND col_b=Y ORDER BY col_c
ALTER TABLE t ADD INDEX idx_name (col_a, col_b, col_c);

-- Caso real: export productos descatalogados por bodega
ALTER TABLE warehouse_products
  ADD INDEX idx_warehouse_estado_product (id_warehouse, estado, products_id);
```

### Regla: nunca tocar índices sin EXPLAIN primero
```sql
EXPLAIN SELECT wp.* FROM warehouse_products wp
WHERE wp.id_warehouse = 1 AND wp.estado = 0
ORDER BY wp.products_id;
-- key: NULL → full scan → agregar índice
-- key: idx_warehouse_estado_product → OK
```

---

## 2. JOINs en reportes — patrones aprendidos

### LEFT JOIN que multiplica filas (intencional vs accidental)

**Una fila por método de pago** (GROUP BY incluye opm.id):
```sql
SELECT o.id, COALESCE(opm.payment_method, o.payment_method) AS metodo,
       COALESCE(opm.amount, i.invoice_total) AS monto
FROM orders o
JOIN invoices i ON i.orders_id = o.id
LEFT JOIN order_payment_methods opm 
    ON opm.order_id = o.id AND opm.status = 1
GROUP BY o.id, i.status, opm.id   -- ← opm.id aquí da UNA fila por método
```

**Una fila por orden** (subquery correlacionado):
```sql
SELECT o.id,
    (SELECT GROUP_CONCAT(payment_method SEPARATOR ', ') 
     FROM order_payment_methods WHERE order_id = o.id AND status=1) AS metodos
FROM orders o
```

### COALESCE para retrocompatibilidad
Cuando una tabla nueva (`order_payment_methods`) no tiene datos históricos, usar COALESCE para no romper órdenes viejas:
```sql
COALESCE(opm.payment_method, o.payment_method) AS metodo_pago_actual
COALESCE(opm.amount, i.invoice_total) AS monto_pago
```

### JOIN con condición en el ON, no en WHERE
```sql
-- CORRECTO — LEFT JOIN real (filas sin opm se mantienen)
LEFT JOIN order_payment_methods opm 
    ON opm.order_id = o.id AND opm.status = 1

-- MAL — se convierte en INNER JOIN implícito
LEFT JOIN order_payment_methods opm ON opm.order_id = o.id
WHERE opm.status = 1  -- elimina filas sin opm
```

---

## 3. Exports pesados — dos tipos de problema

### Tipo 1: Timeout (>60s)
**Causa:** full scan sin índice.
**Solución:**
```php
set_time_limit(0); // en el controller
// + índice compuesto en WHERE + ORDER BY
```

### Tipo 2: Memory exhausted (>512MB) — solo con XLSX
**Causa:** PhpSpreadsheet acumula todas las filas en memoria. Con >100k filas → OOM.
**Solución:** CSV StreamedResponse + chunk:
```php
public function exportHeavy(Request $request) {
    set_time_limit(0);
    $headers = [
        'Content-Type'        => 'text/csv; charset=UTF-8',
        'Content-Disposition' => 'attachment; filename="export.csv"',
        'Pragma'              => 'no-cache',
    ];
    return response()->stream(function () {
        $handle = fopen('php://output', 'w');
        fputs($handle, "\xEF\xBB\xBF"); // BOM UTF-8 para Excel
        fputcsv($handle, ['COL1', 'COL2', 'COL3'], ';');
        Model::where('x', $id)->chunk(500, function ($rows) use ($handle) {
            foreach ($rows as $row) {
                fputcsv($handle, [$row->col1, $row->col2, $row->col3], ';');
            }
        });
        fclose($handle);
    }, 200, $headers);
}
```
El separador `;` y el BOM hacen que Excel lo abra correctamente con tildes/ñ.

---

## 4. Sin migraciones — DDL raw

**Regla de oro SIIEL_4:** NUNCA crear archivos en `database/migrations/`. Entregar SQL raw.

### Plantilla DDL de tabla nueva
```sql
CREATE TABLE `nombre_tabla` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `fk_campo` INT NOT NULL,                          -- FK a otra tabla
  `campo_estado` TINYINT(1) NOT NULL DEFAULT 1,     -- 1=activo, 0=inactivo
  `descripcion` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NULL DEFAULT NULL,
  `updated_at` TIMESTAMP NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  INDEX `idx_fk_campo` (`fk_campo`),
  CONSTRAINT `fk_nombre` FOREIGN KEY (`fk_campo`) REFERENCES `otra_tabla`(`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### Agregar columna sin migración
```sql
ALTER TABLE orders ADD COLUMN second_payment_method VARCHAR(100) NULL AFTER payment_method;
```

### Agregar índice sin migración
```sql
ALTER TABLE warehouse_products
  ADD INDEX idx_warehouse_estado_product (id_warehouse, estado, products_id);
```

---

## 5. Typos de tabla que son "oficiales"

| Nombre en código | Tabla real en BD | Notas |
|---|---|---|
| `Warehouse` | `warehause` | Typo histórico, Modelo tiene `$table = 'warehause'` |
| `orders_ibd_detaill` | `orders_ibd_detaill` | Doble `l`, es oficial |
| `warehause_user_warehouse` | — | Typo en nombre de tabla relacionada |

**Nunca "corregir" estos nombres** — están en producción, renombrar rompe todo.

---

## 6. Queries útiles de diagnóstico

### Estado de productos en Amazon
```sql
-- Productos con connection_id inválido (FK constraint candidates)
SELECT product_id, connection_id 
FROM marketplace_amazon_products
WHERE connection_id IS NULL 
   OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);

-- Corregir (asignar a Amazon US = 31)
UPDATE marketplace_amazon_products 
SET connection_id = 31
WHERE connection_id IS NULL OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);
```

### Packs y sus secundarios
```sql
-- Ver packs
SELECT * FROM products WHERE is_pack = 1;

-- Secundarios de un pack
SELECT sku_secundario FROM products_pack WHERE sku_principal = X AND estado = 1;

-- Posiciones de un secundario
SELECT * FROM products_location_stock WHERE products_id = X AND loc_cod != 'TRANSITO';
```

### Órdenes mixtas con pagos
```sql
SELECT o.id, o.payment_method, opm.payment_method, opm.amount, opm.is_secondary
FROM orders o
LEFT JOIN order_payment_methods opm ON opm.order_id = o.id AND opm.status = 1
WHERE o.id = X;
```

### TRM del día
```sql
SELECT * FROM informacion_trm WHERE fecha_actualizacion = CURDATE() ORDER BY id DESC LIMIT 1;
-- Si no hay → insertar manualmente o el sistema llama API externa
```

### Verificar estado de remisión
```sql
SELECT wtd.*, wt.estado as remision_estado
FROM warehouse_transfers_detail wtd
JOIN warehouse_transfers_products wt ON wt.id = wtd.idRemision
WHERE wt.id = X;
```

---

## 7. Patterns de SQL peligroso — requieren confirmación

### UPDATE masivo en producción
```sql
-- Patrón: mostrar la query a Sebastian → BEGIN + ver afectados → ROLLBACK o COMMIT
BEGIN;
UPDATE marketplace_amazon_products SET connection_id = 31 WHERE connection_id = 0;
-- verificar: SELECT COUNT(*) FROM marketplace_amazon_products WHERE connection_id = 0;
ROLLBACK; -- o COMMIT si está correcto
```

### DELETE en producción
```sql
-- Siempre con BEGIN/ROLLBACK primero
BEGIN;
DELETE FROM buscalibre_orders_by_email WHERE id = X;
ROLLBACK; -- confirmar antes de COMMIT
```

---

## 8. GROUP BY y aggregate gotchas

**MariaDB 10.3 tiene `ONLY_FULL_GROUP_BY` activo por default.** Si un SELECT tiene columnas que no están en GROUP BY ni en función de aggregate → error.

**Solución:** incluir TODAS las columnas del SELECT en GROUP BY, o usar `ANY_VALUE(col)` para columnas que no importa qué valor toman:
```sql
SELECT o.id, ANY_VALUE(o.customers_name), SUM(op.products_quantity)
FROM orders o
JOIN orders_products op ON op.orders_id = o.id
GROUP BY o.id;
```

---

## 9. Foreign Keys — estrategia en SIIEL_4

SIIEL_4 tiene FKs en tablas nuevas pero no en todas las legacy. Reglas:
1. Al crear tabla nueva → definir FK con `ON DELETE CASCADE` solo cuando tenga sentido lógico
2. Si la FK puede apuntar a datos legacy inválidos → NO definir FK (ej. `marketplace_amazon_strange_orders` no tiene FK a `connections` para evitar el bug de `connection_id=0`)
3. Antes de INSERT en tabla con FK → validar que la referencia existe: `whereIn('id', $candidates)->pluck('id')`

---

## 10. Timestamps con timezone Colombia

```php
// EN modelo — agregar 'created_at' a $fillable
protected $fillable = ['caja_id', 'tipo', ..., 'created_at'];

// EN controller — pasar explícitamente
$nowBogota = Carbon::now('America/Bogota');
Modelo::create(['campo' => $valor, 'created_at' => $nowBogota]);
```

**NUNCA** sobreescribir `freshTimestamp()` en un Model — rompe los inserts silenciosamente en Laravel 7.
