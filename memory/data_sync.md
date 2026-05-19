---
name: Data Sync — Sincronización entre sistemas
description: Patrones y flujos de sincronización de datos entre SIIEL_4, SPSA, DIDO, Amazon, VTEX, Magento, Buscalibre y SIMEH — idempotencia, cola de tareas, resolución de conflictos
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Data Sync — Sincronización entre Sistemas

---

## 1. Pipeline de sincronización legacy (SIIEL → Marketplaces)

### El sistema de "tail" (cola de cambios)

SIIEL_4 tiene un pipeline legacy basado en triggers MySQL y tablas `*_tail`:

```
Cambio en warehouse_products (cantidad/pvp/estado)
  ↓
Trigger MySQL after_update_warehouse_products
  ↓
INSERT siiel_4.products_tail (columnas vtex/amazon/falabella/linio/mlb)
  ↓
Scheduler products:sync_markets --market=task (c/1-3 min)
  → UpdateMarkets.php consume products_tail
  ├─→ actualizarVtex() → VTEX API
  ├─→ actualizarAmazon() → INSERT marketplace_amazon_products_tail
  └─→ actualizarMagento() → Magento API / mg2:promolibro si manufacturer=259
```

### El segundo nivel de cola (Amazon)

```
marketplace_amazon_products_tail
  ↓
Scheduler amazon:manage_products_tail --action=X (horario)
  → ManageProductsTail.php
  → ListingsApi::patchListingsItem / putListingsItem
```

### Idempotencia del pipeline

- `products_tail`: el trigger inserta o actualiza por `products_id` — si ya existe entrada, no duplica
- `marketplace_amazon_products_tail`: `updateOrCreate` por (product_id + connection_id + type) — idempotente
- El batch size = 100 en `ManageProductsTail` — si el scheduler falla a mitad, la siguiente ejecución retoma desde donde quedó

---

## 2. Sincronización Amazon → SIIEL (Órdenes)

### Idempotencia de importación de órdenes
```php
// AmazonOrder::importOrder()
$existingOrder = Order::where('external_order_id', $this->amazonOrderId)
    ->where('external_order_origin', 'AMAZON')
    ->first();
if ($existingOrder) return $existingOrder->id; // idempotente
```

### Órdenes "raras" (no validadas)
Si algún SKU de la orden no existe en `products.products_id` → la orden completa va a `marketplace_amazon_strange_orders` (sin FK a `connections` para evitar problemas legacy).

### Estados de sincronización
| Estado SIIEL | Significado Amazon |
|---|---|
| 20 (Reserva) | Orden importada, stock descontado |
| 6 (Cancelado) | Orden Amazon cancelada |
| Pending | AmazonOrder.status != 'Unshipped' → ignorada hasta que esté lista |

---

## 3. Sincronización SPSA ↔ SIIEL_4 (IBD)

### Fuente de verdad
- **Estado de cortes IBD:** `siiel_4.orders_ibd` (SIIEL es la fuente de verdad)
- **Estado de facturas:** `spsa.invoice_processes` (SPSA es la fuente de verdad)
- **PDF de facturas:** S3 `ucl_reports` (compartido)

### Regla: no escribir en BD de SIIEL desde SPSA directamente
```php
// ❌ MAL — falla en local, mezcla schemas
DB::connection('siiel_4')->table('orders_ibd')->update([...]);

// ✅ CORRECTO — a través del API REST
$client->post("api/orders-ibd/{$id}/factura", ['multipart' => [...]]);
```

### Sincronización de datos al facturar (efectos laterales)
- **Impreso ≥ 2023-12:** `UPDATE siiel_4.report_sales SET fecha_recepcion_factura=..., estado_conciliar=0`
- **IBD:** `POST api/orders-ibd/{id}/factura` con estado=2 + PDF

---

## 4. Sincronización SIIEL_4 → DIDO (Ebooks)

### Trigger de sincronización
No hay scheduler — se dispara en eventos de negocio:
- **Asignación:** al facturar una orden con ebook → `DidoController::procesarAsignaciones()`
- **Cancelación:** al crear Nota Crédito o Bono Devolución → `DidoController::procesarAnulaciones()`

### Consistencia eventual
Si DIDO falla al asignar:
- El bono/nota en SIIEL ya quedó persistido
- DIDO registra el error en `asignaciones_dido.estado_anulacion`
- Try/catch en el caller → no revienta la transacción de SIIEL

### Búsqueda de registros multi-consecutivo
```php
// orders_id puede ser "{orderId}" o "{orderId}_1", "{orderId}_2"...
// LIKE escapado para evitar falsos positivos (123 no matchea 1234)
AsignacionesDido::where('orders_id', $orderId)
    ->orWhere('orders_id', 'LIKE', $orderId . '\_%')
    ->get();
```

---

## 5. Sincronización Buscalibre → SIIEL_4

### Pipeline de sincronización

```
Scheduler 30min (ventanas 6-12 y 15-18 Bogotá)
  ↓
buscalibre:fetch-emails
  → Lee buzón coordlogistica.ucl@hipertexto.com.co via Graph
  → Idempotencia por message_id (buscalibre_fetched_emails)
  → Descarga CSV adjunto → sube a OneDrive
  ↓
buscalibre:process-orders
  → Detecta CSVs nuevos por onedrive_file_id (buscalibre_orders_by_email)
  → CsvParserService → InventoryMatcherService → OrderCreatorService
  → TeamsNotificationService (Incoming Webhook)
  ↓
(Facturación manual)
  → Hook en validateOrder() → NovedadesMailService
```

### Patrón snapshot → lockForUpdate
```php
// Fase 1: snapshot sin lock (InventoryMatcherService)
$contributions = []; $remaining = $totalRequested;
foreach ($warehouseProducts as $wp) { // ordenados DESC por cantidad
    $give = min($wp->cantidad, $remaining);
    $contributions[] = ['warehouse_product_id' => $wp->id, 'quantity' => $give];
    $remaining -= $give;
    if ($remaining <= 0) break;
}

// Fase 2: apply con lock (OrderCreatorService, dentro de DB::transaction)
foreach ($contributions as $item) {
    $wp = WarehouseProducts::where('id', $item['warehouse_product_id'])->lockForUpdate()->first();
    $cantidad = min($item['quantity'], max(0, (int)$wp->cantidad)); // cap real
    if ($cantidad === 0) continue; // stock agotado desde el snapshot
    // descontar + crear orden
}
```

---

## 6. Sincronización SIMEH → SIIEL_4

### Push directo (no poll)
SIMEH envía 1 producto a la vez por POST. SIIEL usa `updateOrCreate`:
```php
Product::updateOrCreate(
    ['products_id' => $existing?->products_id],
    $dataInsert
);
// + WarehouseProducts (bodega 1) update
// + CategoriaProducto updateOrCreate
// + Imagen: descarga URL → S3 product_images
```

### Sin cola de reintentos
Si SIMEH falla al enviar un producto → SIMEH hace retry desde su lado. SIIEL es idempotente (updateOrCreate). El resultado es siempre consistente.

---

## 7. Patrones de idempotencia

### Por campo único en BD
```php
// updateOrCreate con la unique constraint exacta
AmazonProduct::updateOrCreate(
    ['product_id' => $id],    // ← coincide con UNIQUE KEY en tabla
    ['connection_id' => 31, 'last_message' => '...']
);
```

### Por campo de trazabilidad
```php
// Idempotencia por ID externo
BuscalibreEmailFetched::firstOrCreate(['message_id' => $graphMessageId]);
BuscalibreOrderByEmail::where('onedrive_file_id', $fileId)->exists(); // skip si ya procesado
```

### Por origen en pedidos
```php
Order::where('external_order_id', $amazonOrderId)
    ->where('external_order_origin', 'AMAZON')
    ->first(); // null = importar, !null = ya existe → skip
```

---

## 8. Resolución de conflictos de datos

### Amazon: connection_id inválido (FK violation)
```sql
-- Antes de activar Observers en producción:
UPDATE marketplace_amazon_products SET connection_id = 31
WHERE connection_id IS NULL OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);
```

### MongoDB: tipos inconsistentes
```javascript
// Si provider llegó como string en vez de int:
db.report_periods.updateMany(
  {provider: {$type: "string"}},
  [{$set: {provider: {$toInt: "$provider"}}}]
)
```

### VTEX: product ID inconsistente
Si `url_vtex` en local no coincide con VTEX real → correr `vtex:sps --sku=X` para re-sincronizar. El comando hace GET para detectar el estado real antes de crear/actualizar.

---

## 9. Monitoreo de sincronización

### Amazon
```bash
# Ver estado de la cola
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT type, COUNT(*) FROM marketplace_amazon_products_tail GROUP BY type;'"

# Ver último mensaje por SKU
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT product_id, last_message FROM marketplace_amazon_products WHERE last_message NOT LIKE \"Oferta creada\" LIMIT 20;'"
```

### Órdenes Amazon pendientes
```bash
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT COUNT(*) FROM marketplace_amazon_strange_orders WHERE processed=0;'"
```

### Buscalibre
```bash
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT COUNT(*) FROM buscalibre_orders_by_email WHERE novedad_email_sent=0 AND invoice_id IS NOT NULL;'"
```

---

## 10. Anti-patrones de sincronización

- Observer + trigger MySQL haciendo lo mismo → inserts duplicados en la cola
- `create()` en lugar de `updateOrCreate()` en colas → duplicate key en re-ejecuciones
- Verificar existencia antes de insertar (`if (!exists) create`) → race condition + query extra
- Pasar el snapshot sin lockForUpdate al aplicar → stock negativo
- Escribir directamente en BD de otro sistema → falla en local, depende del environment
- Confiar en `ACCEPTED` de Amazon como confirmación → hacer getListingsItem siempre
