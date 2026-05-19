---
name: Skills — Buscalibre Integration Patterns
description: Patrones aprendidos implementando la integración Buscalibre en SIIEL_4: stock multi-SKU, Graph API, Teams, queues, idempotencia
type: feedback
originSessionId: 3b0bd839-36c3-4e00-8869-52b02fe973ed
---
## Regla de stock multi-SKU mismo ISBN

Cuando varios `warehouse_products` comparten ISBN, **siempre iterar todos** ordenados DESC por cantidad:

```php
// InventoryMatcherService — snapshot (sin lock)
$give = ($wp->cantidad <= $remaining) ? $wp->cantidad : $remaining;
$contributions[] = ['warehouse_product_id' => $wp->id, 'quantity' => $give, ...];
$remaining -= $give;

// OrderCreatorService — dentro de DB::transaction con lockForUpdate
$wp = WarehouseProducts::where('id', $item['warehouse_product_id'])->lockForUpdate()->first();
$realStock = max(0, (int) $wp->cantidad);
$cantidad  = min((int) $item['quantity'], $realStock);
if ($cantidad === 0) continue; // stock agotado desde el snapshot
```

**Why:** El snapshot de `InventoryMatcherService` puede quedar desactualizado (re-ejecución del command, otra orden manual). El `min/max` en `OrderCreatorService` es la defensa real — nunca guarda negativo.

**How to apply:** Cualquier flujo que haga snapshot-then-write en inventario necesita este patrón. Snapshot para calcular, lockForUpdate + cap para aplicar.

---

## `warehouse_product_id` debe fluir de Matcher a Creator

`InventoryMatcherService` debe seleccionar `wp.id as warehouse_product_id` y pasarlo en cada contribución. `OrderCreatorService` usa `WHERE id = warehouse_product_id` (NO `WHERE products_id = X AND id_warehouse = Y`).

**Why:** Con múltiples rows por mismo ISBN, la búsqueda por `products_id` podría traer la row equivocada, descontando del producto con más stock en vez del que se calculó.

---

## Microsoft Graph API — gotchas críticos

| Error | Causa | Fix |
|---|---|---|
| `InefficientFilter 400` | `$filter` + `$orderby` juntos en `/messages` | Quitar `$filter`, filtrar en PHP |
| `contentBytes` vacío | `$select=...` en `/attachments` excluye `contentBytes` | Quitar `$select` completo |
| `ErrorInvalidUser 404` | Alias de correo no es UPN | Buscar UPN real via Graph `/users?$filter=proxyAddresses/any(...)` |
| `ErrorAccessDenied 403` en buzón | Permiso `Mail.Read` Application faltante | Agregarlo en Azure AD → Admin consent |
| `Teamwork.Migrate.All` para Teams | `ChannelMessage.Send` requiere permiso muy sensible | Usar **Incoming Webhook** del canal en su lugar |

**El URL del Incoming Webhook NO es el link de Teams** (`teams.microsoft.com/l/channel/...`). Configurar en: Teams → canal → ... → Connectors → Incoming Webhook → copiar URL generado.

---

## Teams — usar Incoming Webhook, no Graph API

```php
// TeamsNotificationService — MessageCard via Incoming Webhook
$this->http->post(config('buscalibre.teams.webhook_url'), [
    'json' => [
        '@type'    => 'MessageCard',
        '@context' => 'http://schema.org/extensions',
        'summary'  => "Nueva orden Buscalibre #{$orderId}",
        'potentialAction' => [['@type' => 'OpenUri', 'name' => "Ver pedido #{$orderId}", ...]],
    ],
]);
```

Falla silenciosamente (log warning) — no puede revertir la transacción.

---

## Idempotencia en dos niveles

1. **Correos:** `BuscalibreEmailFetched` por `message_id` → evita subir el mismo CSV dos veces a OneDrive
2. **Archivos:** `BuscalibreOrderByEmail` por `onedrive_file_id` — `getNewFiles()` excluye los ya registrados → evita procesar el mismo archivo dos veces

Si se necesita re-procesar un archivo, hay que borrar el registro de `buscalibre_orders_by_email`.

---

## QUEUE_CONNECTION=sync en SIIEL_4

`ProcessBuscalibreFileJob` implementa `ShouldQueue` pero en SIIEL_4 `QUEUE_CONNECTION=sync` → se ejecuta inline, **sin workers**, sin paralelismo. No hay race condition entre jobs. El único vector de re-ejecución es correr el command dos veces, cubierto por idempotencia + cap de stock.

---

## Descuentos dinámicos (OrderCreatorService)

Precedencia:
1. `DiscountBuscaLibreByEmail WHERE manufacturer_id IS NULL` → descuento global (aplica a todos)
2. `DiscountBuscaLibreByEmail WHERE manufacturer_id = X` → específico por editorial
3. `config('buscalibre.order.discount_pct', 25)` → fallback

El global tiene **precedencia sobre los específicos** — si existe un registro NULL, ignora los por editorial.

---

## Hook en validateOrder() para correo de novedades

El correo a Buscalibre se envía cuando el usuario factura (no al crear el pedido). El hook vive en `OrderController::validateOrder()` (~línea 1322), **no** en `importExternalOrderCSV` ni otro método.

```php
$buscalibreRecord = BuscalibreOrderByEmail::where('order_id', $order->id)->first();
if ($buscalibreRecord) {
    $novedades = json_decode($buscalibreRecord->novedades_data ?? '[]', true) ?? [];
    app(NovedadesMailService::class)->send($order, $novedades, $buscalibreRecord->file_name ?? '');
    $buscalibreRecord->update(['invoice_id' => $invoice->invoices_id, 'novedad_email_sent' => 1]);
}
```

**Siempre envía el correo** (incluso sin novedades — confirma despacho total). NO envolver en `if (!empty($novedades))`.
