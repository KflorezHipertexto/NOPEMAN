---
name: skills_amazon_spapi
description: Skill Amazon SP-API SIIEL: APIs activas, Listings Items API patrones, diagnóstico, estados de listing, precio, scheduler
type: feedback
originSessionId: cbf61716-a062-4313-a98e-eea2323b74f7
---
## Feed Types DEPRECADOS — removidos 31-jul-2025

Nunca usar. Retornan 403 siempre:
`POST_PRODUCT_DATA`, `POST_PRODUCT_PRICING_DATA`, `POST_INVENTORY_AVAILABILITY_DATA`,
`POST_PRODUCT_IMAGE_DATA`, `POST_PRODUCT_RELATIONSHIP_DATA`, todos los `POST_FLAT_FILE_*`

**Reemplazo:** Listings Items API v2021-08-01 (individual) o JSON_LISTINGS_FEED (batch).

---

## SDK v4.3 — Tabla de APIs activas

| Clase | API | Método clave | Rol requerido |
|---|---|---|---|
| `CatalogApi` | Catalog v2020-12-01 | `searchCatalogItems($isbn, [$mkp], ['identifiers'])` | Ninguno |
| `ListingsApi` | Listings v2021-08-01 | `patchListingsItem`, `putListingsItem`, `getListingsItem` | Product Listing |
| `FeedsApi` | Feeds v2021-06-30 | `createFeedDocument`, `createFeedWithHttpInfo`, `getFeed` | Product Listing |
| `OrdersApi` | Orders v0 | `getOrders([$mkp], $isoDate)` | Orders |
| `SellersApi` | — | `getMarketplaceParticipations()` | Ninguno |

---

## CatalogApi v2020-12-01 — Firma correcta

```php
// INCORRECTO (firma v0 en clase v2020-12-01 → siempre vacío):
$api->searchCatalogItems($marketplace_id, null, null, null, null, null, $isbn)

// CORRECTO:
$result = $api->searchCatalogItems($isbn, [$marketplace_id], ['identifiers', 'summaries']);
$asin   = $result->getItems()[0]->getAsin();           // string
$title  = $result->getItems()[0]->getSummaries()[0]->getItemName();
```

---

## patchListingsItem — Regla de productType

**SIEMPRE usar `'PRODUCT'` como productType** para operaciones de oferta (precio, stock, imagen).
NO usar 'BOOK', 'BOOKS' ni categorías específicas en patches de oferta.

```php
$body = new ListingsItemPatchRequest(['product_type' => 'PRODUCT', 'patches' => $patches]);
$result = $api->patchListingsItem($sellerId, $sku, [$marketplaceId], $body);
// $result->getStatus() = 'ACCEPTED' | 'INVALID'
```

---

## Patches por tipo de acción

**Precio (`purchasable_offer`):**
```php
['op'=>'replace', 'path'=>'/attributes/purchasable_offer', 'value'=>[[
    'marketplace_id' => 'ATVPDKIKX0DER',
    'currency'       => 'USD',
    'our_price'      => [['schedule'=>[['value_with_tax'=> 25.99]]]],
]]]
```

**Stock (`fulfillment_availability`):**
```php
['op'=>'replace', 'path'=>'/attributes/fulfillment_availability', 'value'=>[[
    'fulfillment_channel_code' => 'DEFAULT',
    'quantity'                 => 10,
]]]
```

**Imagen (`main_product_image_locator`):**
```php
['op'=>'replace', 'path'=>'/attributes/main_product_image_locator', 'value'=>[[
    'marketplace_id' => 'ATVPDKIKX0DER',
    'media_location' => 'https://url-imagen.jpg',
]]]
```

**Oferta combinada (precio + stock en un solo patch):**
```php
// Usar buildOfferJsonPatches() en AmazonProduct — envía los dos patches juntos
// $result = $api->patchListingsItem($sellerId, $sku, [$mkp], $body);
// Un solo ACCEPTED activa precio + stock simultáneamente
```

---

## putListingsItem — Crear listing en ASIN existente

```php
$attributes = [
    'merchant_suggested_asin'  => [['value'=>$asin, 'marketplace_id'=>'ATVPDKIKX0DER']],
    'condition_type'           => [['value'=>'new_new', 'marketplace_id'=>'ATVPDKIKX0DER']],
    'purchasable_offer'        => [['marketplace_id'=>'ATVPDKIKX0DER','currency'=>'USD',
                                    'our_price'=>[['schedule'=>[['value_with_tax'=>25.99]]]]]],
    'fulfillment_availability' => [['fulfillment_channel_code'=>'DEFAULT','quantity'=>10]],
];
$body   = new ListingsItemPutRequest(['product_type'=>'PRODUCT','requirements'=>'LISTING_OFFER_ONLY','attributes'=>$attributes]);
$result = $api->putListingsItem($sellerId, $sku, [$marketplaceId], $body);
```

---

## getListingsItem — Diagnóstico post-ACCEPTED

Llamar SIEMPRE después de ACCEPTED para confirmar estado real del listing:

```php
$result = $api->getListingsItem($sellerId, $sku, [$marketplaceId], null,
    ['summaries', 'attributes', 'issues', 'offers', 'fulfillmentAvailability']);

$asin   = $result->getSummaries()[0]->getAsin();
$status = $result->getSummaries()[0]->getStatus(); // array: ['BUYABLE','DISCOVERABLE']
$issues = $result->getIssues(); // array de issues con getMessage()
// URL: "https://www.amazon.com/dp/{$asin}"
```

Si retorna `null` (404) → SKU no tiene listing activo → usar `action=create` primero.

---

## Estados de listing — Significado

| Estado | Significado | Precio visible | Comprable |
|---|---|---|---|
| `BUYABLE` | Oferta activa | ✅ | ✅ |
| `DISCOVERABLE` | Producto en catálogo, oferta inactiva | Solo ficha | ❌ |
| `BUYABLE + DISCOVERABLE` | Estado normal activo | ✅ | ✅ |
| `null` (404) | Sin listing ni oferta | ❌ | ❌ |

**Regla clave:** Stock se actualiza en Seller Central aunque el listing sea solo DISCOVERABLE.
El precio en Amazon.com solo se ve cuando el listing es BUYABLE.

---

## Issues comunes de listing y cómo resolverlos

| Issue | Causa | Fix |
|---|---|---|
| "below your minimum price threshold" | Precio enviado < mínimo configurado en cuenta | Seller Central → Pricing → bajar mínimo. O aumentar precio (reducir `decrementUsd`) |
| "This product has other listing limitations" | Restricción específica del ASIN/categoría | Seller Central → Manage Inventory → Fix → ver motivo |
| ACCEPTED pero sin cambio visible | Listing en DISCOVERABLE (no BUYABLE) | Enviar precio + stock para activar listing |
| 403 en createFeed con feedType XML | Feed type deprecated desde jul-2025 | Migrar a patchListingsItem o JSON_LISTINGS_FEED |

---

## TRM — Cálculo de precio USD

Tabla `informacion_trm`: `valor` = COP por 1 USD (ej: 4380).
Fórmula: `price_usd = pvp_cop / (trm * (1 - decrementUsd))`

```php
protected $decrementUsd = 0.4;  // 40% de descuento sobre el tipo de cambio
// Con trm=4380 y decrementUsd=0.4: price = pvp / 2628
// Ej: 42000 COP / 2628 = 15.98 USD (puede ser bajo para US market)
// Si da por debajo del mínimo Amazon → reducir decrementUsd a 0.15-0.25
```

Si no hay registro TRM de hoy → el sistema llama API externa. Fix rápido con Tinker:
```php
App\Entities\Accounting\InformacionTrm::create([
    'moneda'=>'Dolar','codigo_moneda'=>'USD','valor'=>4380,'estado'=>1,
    'fecha_actualizacion'=>now()->format('Y-m-d'),
]);
```

---

## JSON_LISTINGS_FEED — Batch hasta 25.000 SKUs

```json
{
  "header": {"sellerId":"AHDP0F4CQMFFO","version":"2.0","issueLocale":"en_US"},
  "messages": [
    {"messageId":1,"sku":"31762","operationType":"PATCH","productType":"PRODUCT",
     "patches":[{"op":"replace","path":"/attributes/purchasable_offer",
       "value":[{"marketplace_id":"ATVPDKIKX0DER","currency":"USD",
                 "our_price":[{"schedule":[{"value_with_tax":25.99}]}]}]}]}
  ]
}
```
`FeedType::JSON_LISTINGS_FEED` en SDK v4.3.5, contentType = JSON.
Usar para batches >500 SKUs; patchListingsItem para operaciones individuales.

---

## Observers — Trigger automático de actualizaciones Amazon

### WarehouseProductsObserver (extendido)
Archivo: `app/Observers/WarehouseProductsObserver.php`
Registrado en: `AppServiceProvider::boot()` — `WarehouseProducts::observe(WarehouseProductsObserver::class)`

```php
public function updated(WarehouseProducts $warehouseProducts)
{
    if ($warehouseProducts->wasChanged('cantidad')) {
        app(StockService::class)->syncPackStock(...); // lógica existente
    }
    // AMAZON: encolar si cambia cantidad o pvp
    if ($warehouseProducts->wasChanged('cantidad') || $warehouseProducts->wasChanged('pvp')) {
        $this->queueAmazonUpdate($id, $changedStock ? 'stock' : null, $changedPrice ? 'price' : null);
    }
}

protected function queueAmazonUpdate(int $productId, ?string $stockAction, ?string $priceAction): void
{
    // Solo actúa si el producto está en marketplace_amazon_products con connection_id
    $amazonRecords = AmazonProductEntity::where('product_id', $productId)->whereNotNull('connection_id')->get();
    foreach ($amazonRecords as $record) {
        if ($stockAction) AmazonProductTail::updateOrCreate([...type='stock'...], [...]);
        if ($priceAction) AmazonProductTail::updateOrCreate([...type='price'...], [...]);
    }
}
```

**Campos monitoreados:** `cantidad` (stock) y `pvp` (precio en WarehouseProducts)

### ProductObserver (nuevo)
Archivo: `app/Observers/ProductObserver.php`
Registrado en: `AppServiceProvider::boot()` — `Product::observe(ProductObserver::class)`

```php
public function updated(Product $product)
{
    if ($product->wasChanged('products_quantity')) → queueAmazonUpdate(..., 'stock', null)
    if ($product->wasChanged('products_price'))    → queueAmazonUpdate(..., null, 'price')
}
```

**Campos monitoreados:** `products_quantity` y `products_price` en tabla `products`

### Regla de los Observers: solo actúan si el producto está en Amazon
El método `queueAmazonUpdate()` verifica `marketplace_amazon_products WHERE connection_id IS NOT NULL` antes de insertar en el tail. Productos no registrados en Amazon son ignorados silenciosamente.

### Multi-cuenta: el Observer es automáticamente multi-cuenta
Itera sobre todos los registros de `marketplace_amazon_products` por `product_id`. Si el producto está en dos cuentas (US + CA), se encola para ambas.

## Diagnóstico en capas — Orden correcto

```
1. Auth:    SellersApi::getMarketplaceParticipations → falla = token/credenciales
2. Catalog: CatalogApi::searchCatalogItems($isbn, [$mkp]) → falla = firma incorrecta o cuenta
3. Feeds:   FeedsApi::createFeedDocument → falla = LWA scope o plan
4. Listings: patchListingsItem (price, PRODUCT type) → falla 403 = rol no aprobado
5. Verify:  getListingsItem post-patch → ver ASIN, URL, estado, issues
```
Comando: `php artisan amazon:diagnose --connection=31`

---

## Decisión arquitectural 2026-04-30: solo Listings Items API (sin feeds)

**Descartado:** flujo `JSON_LISTINGS_FEED` batch (`amazon:process_tail` + `amazon:manage_feeds`).
**Razones:**
- Volumen SIIEL no requiere batch (5 req/seg = 300/min)
- Respuesta inmediata sin polling
- Tablas `marketplace_amazon_feeds` y `marketplace_amazon_document_feed` quedan inertes (históricos, no se eliminan)
- Comandos `CheckTail` y `ManageFeeds` permanecen en código pero sin uso programado

## Scheduler en Kernel.php (comentado, listo para activar tras deploy autorizado)

```php
// $schedule->command('amazon:manage_products_tail --action=create')->everyThreeMinutes();
// $schedule->command('amazon:manage_products_tail --action=price')->everyTwoMinutes();
// $schedule->command('amazon:manage_products_tail --action=stock')->everyTwoMinutes();
// $schedule->command('amazon:manage_products_tail --action=image')->everyFifteenMinutes();
```

---

## Debug mode — NO usar en Windows/CLI

`$this->config->setDebug(true)` crashea con `curl_setopt_array()` en Windows.
En su lugar, capturar `$e->getResponseHeaders()` en el catch del ApiException.

---

## Importar órdenes Amazon — flujo completo

### Comandos

```bash
# Listar (sin persistir) — auditoría
php artisan amazon:get_orders --connection=31 --created_at=2026-05-01 --process=false

# Importar a SIIEL (idempotente, persiste en orders + orders_products + kardex)
php artisan amazon:get_orders --connection=31 --created_at=2026-05-01

# Importar UNA orden específica
php artisan amazon:get_orders --connection=31 --created_at=2026-05-01 --order_id=113-XXX

# Auditoría side-by-side de una orden ya importada
php artisan amazon:check_order --connection=31 --order_id=113-XXX

# Enriquecer órdenes con PII via RDT (Fase 2 — requiere rol aprobado)
php artisan amazon:enrich_orders --connection=31 [--order_id=XXX] [--limit=N]
```

### Patrón de persistencia
- Estado SIIEL inicial: `orders_status = 20` (Reserva)
- `external_order_origin = 'AMAZON'`, `orders_type = 1` (venta_externa)
- Bodega 1 para descuento de stock + WarehouseHistorial tipo=8
- SKU validation: `SellerSKU == products.products_id` → si no, va a `marketplace_amazon_strange_orders`
- Idempotencia por `external_order_id` + origin
- Canceled → `orders_status = 6` o strange order si no existía antes

### RDT (Restricted Data Token) — Fase 2
Sin RDT solo se obtienen city/state/country de la dirección. Para name, address_line1, postal_code, phone, email del comprador → requiere rol restringido aprobado en Amazon: **"Envío directo al consumidor" (Direct-to-Consumer Shipping)**.

El SDK jlevers v4.3 gestiona el RDT automáticamente:
- `OrdersApi::getOrderAddress` y `getOrderBuyerInfo` detectan operación restringida
- Pide RDT a `TokensApi`, lo cachea por path+method (1 hora válido)
- Lo aplica como `x-amz-access-token` automáticamente

Si el rol no está aprobado, las llamadas fallan silenciosamente (return null) y el código cae al fallback con placeholders. Cuando se apruebe → activar es 0 cambios de código, solo correr `enrich_orders`.

### Bug conocido del SDK v4.3 en getOrderItems
`Call to a member function getBody() on null` cuando hay RequestException sin response (timeout/red). Capturar `\Throwable` (no `Exception`).
También: saltar `getOrderItems` si la orden viene Canceled (Amazon a veces no permite descargarlos).

### Tabla auxiliar marketplace_amazon_strange_orders
DDL en `amazon_integration_diagnosis.md`. Sin FK a connections para evitar problemas con connection_id legacy. Almacena snapshot completo de la orden en JSON (`order_data`, `order_items`) + razón del rechazo.

---

## Refresh token — Re-generarlo cuando hay 403 de rol

URL: `https://sellercentral.amazon.com/apps/authorize/consent?application_id=APP_ID&state=x&version=beta`
Intercambiar `spapi_oauth_code` vía POST → `https://api.amazon.com/auth/o2/token`
Actualizar en BD con Tinker:
```php
$conn = App\Entities\Catalog\Connection::find(31);
$data = $conn->connection_data;
foreach ($data as &$item) {
    if ($item['key']==='LWA_REFRESH_TOKEN') { $item['value']='Atzr|...'; break; }
}
$conn->connection_data=$data; $conn->save();
```

---

## Comandos disponibles

| Comando | Descripción |
|---|---|
| `amazon:diagnose --connection=31` | Tests de auth y APIs en cadena |
| `amazon:manage_products_tail --action=create` | Crea listing (putListingsItem) |
| `amazon:manage_products_tail --action=price` | Actualiza precio (patchListingsItem) |
| `amazon:manage_products_tail --action=stock` | Actualiza stock (patchListingsItem) |
| `amazon:manage_products_tail --action=offer` | Precio + stock combinados |
| `amazon:manage_products_tail --action=image` | Actualiza imagen |
| `amazon:manage_products_tail --action=X --sku=ID` | Procesa solo un SKU específico (debug/force) |
| ~~`amazon:process_tail`~~ | ⚠️ Inactivo — código intacto, sin uso programado |
| ~~`amazon:manage_feeds`~~ | ⚠️ Inactivo — código intacto, sin uso programado |
| `amazon:get_orders --connection=31 --created_at=YYYY-MM-DD` | Descarga órdenes |
| `amazon:manage_products --connection=31 --action=search --sku=X` | Lookup ASIN por ISBN |

## ManageProductsTail — batch + single SKU (2026-04-30)

`BATCH_SIZE = 100` registros por ejecución. Soporta `--sku=ID` para procesar uno solo:

```bash
# Batch normal (scheduler horario): hasta 100 productos
php artisan amazon:manage_products_tail --connection=31 --action=stock

# Single SKU (debug/force): procesa solo si está en el tail
php artisan amazon:manage_products_tail --connection=31 --action=stock --sku=326323
```

Si el SKU no está en el tail, muestra el comando para encolarlo:
`php artisan amazon:manage_products --connection=31 --action=stock --sku=326323`
