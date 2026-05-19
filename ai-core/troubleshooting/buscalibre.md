# Troubleshooting — Buscalibre

## Correo no se procesa

**Verificar idempotencia:**
```sql
SELECT * FROM buscalibre_fetched_emails ORDER BY id DESC LIMIT 10;
-- Si message_id ya existe → correo ya procesado, no se re-sube
```

**Verificar que el Graph token funciona:**
```php
// Tinker
$service = app(App\Services\Buscalibre\BuscalibreGraphAuthService::class);
$token = $service->getAccessToken(); // debe retornar string no vacío
// Si falla: Cache::forget('buscalibre_graph_access_token') y reintentar
```

---

## CSV no se descarga de Graph

**`InefficientFilter 400`:**
- Causa: `$filter + $orderby` juntos en `/messages`
- Fix: quitar `$orderby`, filtrar en PHP por remitente

**`contentBytes` vacío:**
- Causa: `$select` en `/attachments` excluye ese campo
- Fix: quitar `$select` completamente del request de attachments

**`ErrorInvalidUser 404`:**
- Causa: alias de correo no es el UPN real
- UPN real: `coordlogistica.ucl@hipertexto.com.co` (NO `glogistica@...`)

---

## Orden creada con stock negativo

**Verificar OrderCreatorService:**
```php
// Debe tener esta defensa:
$realStock = max(0, (int) $wp->cantidad);
$cantidad  = min((int) $item['quantity'], $realStock);
if ($cantidad === 0) continue;
```

Si no está → agregar antes del `OrderProduct::create()`.

---

## Teams no notifica

**Error frecuente:** URL del webhook incorrecto.
- El URL de Teams del tipo `teams.microsoft.com/l/channel/...` NO es el webhook
- Configurar en: Teams → canal → `...` → Connectors → Incoming Webhook → copiar URL generado
- Verificar en `.env`: `BUSCALIBRE_TEAMS_WEBHOOK_URL`

---

## Correo de novedades no se envía al facturar

**Diagnóstico:**
```sql
SELECT order_id, novedad_email_sent, invoice_id
FROM buscalibre_orders_by_email
WHERE order_id = X;
-- Si no hay registro → la orden no fue creada por Buscalibre o el order_id es diferente
-- Si novedad_email_sent = 1 → ya fue enviado (no se duplica)
```

**Verificar que el hook existe en validateOrder:**
```bash
grep -n 'BuscalibreOrderByEmail' app/Http/Controllers/Invoices/OrderController.php
# Debe estar en línea ~1322
```

---

## Re-procesar un archivo ya procesado

```sql
-- Borrar la barrera de idempotencia del archivo
DELETE FROM buscalibre_orders_by_email WHERE onedrive_file_id = 'ITEM_ID';
-- Luego volver a correr:
php artisan buscalibre:process-orders
```

---

## CSV "Invalid Spreadsheet file"

Causa: bytes de control en el CSV (Buscalibre a veces exporta con 0x7F u otros).

**Fix en `CsvParserService`:**
```php
$contents = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', $csvContent);
// Guardar con extensión .csv para que PhpSpreadsheet canRead() pase
```
