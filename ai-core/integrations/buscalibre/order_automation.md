# Buscalibre — Automatización de Órdenes (SIIEL_4)

**Estado:** FUNCIONANDO al 2026-05-08. Listo para deploy.
**Flujo:** correo → OneDrive → pedido → Teams → correo novedades al facturar.

---

## PURPOSE

Automatizar el ciclo completo de órdenes de Buscalibre: desde la recepción del CSV por correo hasta la notificación de novedades al facturar, eliminando el proceso manual de importación y reduciendo el tiempo de respuesta al distribuidor.

---

## CONTEXT

- **Proyecto:** SIIEL_4 (`c:/laragon/www/siiel_4`)
- **Canal:** Buscalibre Chile/Colombia (`customers_id=91013`, `orders_type=24`, prefijo `PCLIB`)
- **Correo origen:** `coordlogistica.ucl@hipertexto.com.co` (UPN real de Gregory — NO `glogistica@...`)
- **Queue:** `QUEUE_CONNECTION=sync` → Jobs corren sincrónicamente (sin workers)
- **Remitentes Buscalibre:** `compras@buscalibre.com`, `j.nino@buscalibre.com`, `c.bernal@buscalibre.com`
- **Asunto que filtra:** contiene "Orden De Compra"

---

## BUSINESS LOGIC

**Regla de stock (multi-SKU mismo ISBN):**
- Puede haber varios `warehouse_products` con el mismo ISBN (distintos warehouse_product_id)
- Iterar todos ordenados DESC por cantidad; `give = min(cantidad, remaining)`
- Al aplicar: `lockForUpdate` por `warehouse_product_id` exacto (no por products_id genérico)
- Nunca stock negativo: `min(solicitado, max(0, real_stock))`; si 0 → omitir silenciosamente

**Regla de descuento (precedencia):**
1. `discounts_buscalibre_by_email WHERE manufacturer_id IS NULL` → global (aplica a todos)
2. `discounts_buscalibre_by_email WHERE manufacturer_id = X` → específico editorial
3. Fallback: `config('buscalibre.order.discount_pct', 25)`

**Correo de novedades:** se envía siempre al facturar (incluso sin novedades — confirma despacho total). No filtrar por `!empty($novedades)`.

---

## ARCHITECTURE

```
PIPELINE COMPLETO
━━━━━━━━━━━━━━━━
Scheduler 30min (6:00-12:00 y 15:00-18:00 Bogotá)
  ↓
buscalibre:fetch-emails
  → Graph API: lee últimos 50 correos de coordlogistica.ucl
  → Filtra por remitente + asunto "Orden De Compra"
  → Idempotencia: buscalibre_fetched_emails (por message_id)
  → Descarga CSV adjunto → sube a OneDrive (folder_id: 01NED3AR6LAY7V542UGNEKK53BAIAYM5QC)
  ↓
buscalibre:process-orders
  → Detecta CSVs nuevos por onedrive_file_id
  → Encola ProcessBuscalibreFileJob (corre sync)
  ↓
ProcessBuscalibreFileJob
  → CsvParserService: normaliza UTF-8, parsea semicolon, limpia precio "$ 131.250"
  → InventoryMatcherService: match por ISBN, regla stock multi-SKU
  → OrderCreatorService: DB::transaction + lockForUpdate → Order+OrderProduct+Kardex
  → TeamsNotificationService: Incoming Webhook "Ordenes de Buscalibre"
  → Mueve CSV a /procesados en OneDrive
  ↓
(Manual) Facturación → validateOrder()
  → BuscalibreOrderByEmail WHERE order_id = X → si existe:
  → NovedadesMailService::send() → BCC desarrollo6 + desarrollo3
  → UPDATE buscalibre_orders_by_email SET invoice_id=X, novedad_email_sent=1

SERVICIOS
━━━━━━━━━
BuscalibreGraphAuthService  ← Token client_credentials, cache TTL 50min
EmailFetcherService         ← Lectura buzón Graph
OneDriveService             ← Listar/descargar/mover archivos
CsvParserService            ← Parse + normalización
InventoryMatcherService     ← Match ISBN → snapshot sin lock
OrderCreatorService         ← Transacción con lockForUpdate
TeamsNotificationService    ← Incoming Webhook (NO Graph API)
NovedadesMailService        ← Correo novedades al facturar
```

---

## FLOW

### Paso 1: Fetch emails (buscalibre:fetch-emails)
```
1. GET https://graph.microsoft.com/v1.0/users/{UPN}/messages
   → NO usar $filter + $orderby juntos (InefficientFilter 400)
   → Filtrar en PHP por remitente + asunto
2. Por cada mensaje con adjunto CSV no procesado:
   a. BuscalibreEmailFetched::firstOrCreate(['message_id' => $id]) → si ya existe, skip
   b. GET /messages/{id}/attachments → NO usar $select (excluye contentBytes)
   c. Base64 decode contentBytes → CSV content
   d. OneDriveService::uploadFile($content) → folder_id harcoded
3. Idempotencia garantizada por message_id
```

### Paso 2: Process orders (buscalibre:process-orders)
```
1. OneDriveService::getNewFiles() → lista archivos del folder
2. Filtra por onedrive_file_id NOT IN buscalibre_orders_by_email
3. Por cada archivo nuevo:
   dispatch(new ProcessBuscalibreFileJob($fileId)) → corre sync
```

### Paso 3: Job execution
```
1. CsvParserService::parse($content)
   - Normalizar UTF-8
   - Separador ';'
   - Limpiar precio: "$ 131.250" → 131250 (float)
   - Validar mínimo BUSCALIBRE_MIN_PRODUCTS columnas

2. InventoryMatcherService::match($items)
   foreach $item (ISBN + qty):
     $warehouseProducts = WarehouseProducts::where('isbn', $isbn)
         ->where('id_warehouse', 1)->where('estado', 1)
         ->orderByDesc('cantidad')->get()
     foreach $wp: $give = min($wp->cantidad, $remaining); agregar contribución

3. OrderCreatorService::create($contributions, $fileId)
   DB::transaction() {
     foreach $contribution:
       $wp = WarehouseProducts::where('id', $item['warehouse_product_id'])->lockForUpdate()->first()
       $cantidad = min($item['quantity'], max(0, $wp->cantidad))
       if ($cantidad === 0) continue
       $descuento = getDescuentoForManufacturer($wp->manufacturer_id)
       Order::create + OrderProduct::create + WarehouseHistorial::create (kardex tipo=8)
       $wp->decrement('cantidad', $cantidad)
   }
   INSERT buscalibre_orders_by_email (order_id, onedrive_file_id, ...)

4. TeamsNotificationService::notify($order) → MessageCard via Webhook

5. OneDriveService::moveToProcessed($fileId) → /procesados
```

### Paso 4: Novedades al facturar
```php
// En OrderController::validateOrder() línea ~1322
$buscalibreRecord = BuscalibreOrderByEmail::where('order_id', $order->id)->first();
if ($buscalibreRecord) {
    $novedades = json_decode($buscalibreRecord->novedades_data ?? '[]', true) ?? [];
    app(NovedadesMailService::class)->send($order, $novedades, $buscalibreRecord->file_name ?? '');
    $buscalibreRecord->update(['invoice_id' => $invoice->invoices_id, 'novedad_email_sent' => 1]);
}
```

---

## DEBUGGING

**Correo no se procesa:**
```bash
# Verificar que el message_id no está ya en fetched_emails
mysql -e "SELECT * FROM buscalibre_fetched_emails ORDER BY id DESC LIMIT 10;"

# Revisar log
grep 'buscalibre' storage/logs/laravel.log | tail -20
```

**CSV no se descarga:**
- Error `InefficientFilter 400` → no usar `$filter + $orderby` juntos en `/messages`
- `contentBytes` vacío → quitar `$select` del request de attachments
- UPN mal → usar `coordlogistica.ucl@hipertexto.com.co` (no el alias)

**Orden con stock negativo:**
- Verificar que `OrderCreatorService` tiene el `min/max` y el `continue` por stock 0
- Si falta → agregar `$cantidad = min($item['quantity'], max(0, (int)$wp->cantidad)); if ($cantidad === 0) continue;`

**Teams no notifica:**
- El URL del webhook NO es `teams.microsoft.com/l/channel/...` — configurar en Teams → canal → Connectors → Incoming Webhook

---

## COMMON FAILURES

| Falla | Causa | Fix |
|---|---|---|
| `InefficientFilter 400` | `$filter + $orderby` en `/messages` | Quitar `$orderby`, filtrar en PHP |
| `contentBytes` vacío | `$select` en `/attachments` | Quitar `$select` completamente |
| Token expirado Graph | TTL 50min pasado | `Cache::forget('buscalibre_graph_access_token')` |
| Stock negativo | Sin lockForUpdate o sin cap | `lockForUpdate() + min(qty, max(0, stock))` |
| CSV "Invalid Spreadsheet file" | Bytes de control en el contenido | Aplicar `preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', $content)` |
| Correo procesado dos veces | Race condition en el scheduler | Idempotencia por `message_id` en `buscalibre_fetched_emails` |
| Novedades no se envían | Hook en validateOrder no encuentra registro | Verificar que `buscalibre_orders_by_email.order_id` se guardó correctamente |

---

## ANTI-PATTERNS

- Usar Graph API para Teams (requiere `Teamwork.Migrate.All` muy sensible) — usar Incoming Webhook
- `BuscalibreOrderByEmail WHERE products_id = X` genérico — siempre usar `warehouse_product_id` exacto
- Enviar novedades solo si `!empty($novedades)` — siempre enviar para confirmar despacho
- `Job::create()` en lugar de `Job::dispatch()` — aunque sync, usar dispatch para claridad
- Descuento hardcodeado en lugar de leer de `discounts_buscalibre_by_email` — siempre dinámico

---

## PERFORMANCE

- `QUEUE_CONNECTION=sync` → no hay paralelismo, no hay race conditions entre jobs
- El único vector de re-ejecución: correr el command dos veces → cubierto por idempotencia + cap de stock
- Token Graph cacheado 50 min → máximo 1 request de token por hora
- Idempotencia en dos niveles evita reprocesamiento innecesario

---

## EDGE CASES

- **Packs en CSV de Buscalibre:** `expandPack()` existe en `InventoryMatcherService` pero NO se llama — los pedidos de Buscalibre no tienen packs actualmente. Código preparado para futuro.
- **Mismo ISBN en múltiples bodegas:** `InventoryMatcherService` itera TODOS los `warehouse_products` ordenados por cantidad — el `OrderCreatorService` usa el `warehouse_product_id` exacto para el lock.
- **CSV sin productos mínimos:** configurable con `BUSCALIBRE_MIN_PRODUCTS` (actualmente 1 para pruebas; subir a 30 en producción real).
- **Factura reemplazada:** si se anula y re-factura, `novedad_email_sent` ya es 1 → no se envía doble correo (el hook solo actúa si el registro de buscalibre existe y tiene el `order_id`).

---

## CHECKLIST

```
[ ] buscalibre:fetch-emails → correos capturados + CSV en OneDrive
[ ] buscalibre:process-orders → orden creada + Teams notificado
[ ] Orden en SIIEL con customers_id=91013 y orders_type=24
[ ] Stock descontado correctamente (sin negativos)
[ ] buscalibre_orders_by_email tiene registro con el order_id
[ ] Al facturar → novedad_email_sent=1 + invoice_id guardado
[ ] SQLs aplicados: buscalibre_orders_table.sql + discounts + fetched_emails
[ ] Scheduler activo en Kernel.php (30min, ventanas 6-12 y 15-18 Bogotá)
[ ] .env completo con todas las variables BUSCALIBRE_*
[ ] BUSCALIBRE_MIN_PRODUCTS subir a 30 para producción real
[ ] OneDrive folder migrado al drive real de Gregory
```

---

## RELATED MODULES

- `OrderController::validateOrder()` línea ~1322 — hook de novedades al facturar
- `Graph API` (`BuscalibreGraphAuthService`) — auth para buzón + OneDrive
- `discounts_buscalibre_by_email` — descuentos dinámicos por editorial
- `buscalibre_fetched_emails` — idempotencia de correos por message_id
- `buscalibre_orders_by_email` — trazabilidad + novedades_data JSON
- `skills_csv_imports.md` — patrones para imports CSV con bytes de control
- Kernel.php — scheduler con ventanas horarias y withoutOverlapping

---

## REAL EXAMPLES

```bash
# Comandos de operación
php artisan buscalibre:fetch-emails    # lee buzón → sube CSV → idempotente
php artisan buscalibre:process-orders  # procesa CSVs → pedido → Teams

# Verificar estado
mysql -e "SELECT COUNT(*) FROM buscalibre_fetched_emails;"
mysql -e "SELECT order_id, novedad_email_sent, invoice_id FROM buscalibre_orders_by_email ORDER BY id DESC LIMIT 5;"

# Re-procesar archivo (borrar la barrera de idempotencia)
mysql -e "DELETE FROM buscalibre_orders_by_email WHERE onedrive_file_id = 'FILE_ID';"
```

```env
# Variables clave en .env
BUSCALIBRE_GRAPH_TENANT_ID=1bea6005-b3a9-428d-bcd1-c9862913b96c
BUSCALIBRE_GRAPH_CLIENT_ID=8cf8f731-1012-4890-a3de-df47fb91009b
BUSCALIBRE_ONEDRIVE_USER_UPN=desarrollo3@hipertexto.com.co
BUSCALIBRE_SOURCE_FOLDER_ID=01NED3AR6LAY7V542UGNEKK53BAIAYM5QC
BUSCALIBRE_MAIL_READER_UPN=coordlogistica.ucl@hipertexto.com.co
BUSCALIBRE_CUSTOMER_ID=91013
BUSCALIBRE_ORDER_TYPE=24
BUSCALIBRE_MIN_PRODUCTS=1  # subir a 30 en producción
```
