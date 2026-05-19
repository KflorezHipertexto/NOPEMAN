# Amazon SP-API — Listings & Orders (SIIEL_4)

**SDK:** jlevers/selling-partner-api v4.3.5 | **Connection:** 31 | **Seller:** AHDP0F4CQMFFO
**Estado:** COMPLETO al 2026-04-30 (listings). Órdenes Fase 1 operativa. RDT pendiente aprobación.

---

## PURPOSE

Integración bidireccional entre SIIEL_4 y Amazon US:
- **Saliente:** sincronizar listings de libros (precio, stock, oferta, imagen)
- **Entrante:** importar órdenes de Amazon como reservas en SIIEL

---

## CONTEXT

- **Proyecto:** SIIEL_4 (`c:/laragon/www/siiel_4`)
- **Marketplace:** Amazon US (`ATVPDKIKX0DER`)
- **App Amazon:** "Hipertexto SIIEL" — Borrador privado permanente
- **API elegida:** Solo Listings Items API v2021-08-01 (descartado batch JSON_LISTINGS_FEED)
- **Mecanismo automático:** triggers MySQL → products_tail → scheduler → tail → Listings API
- **Observers PHP:** COMENTADOS en producción (duplican el legacy)

---

## BUSINESS LOGIC

- Solo se agregan **ofertas a ASINs existentes** — no se crean ASINs nuevos de libros (requiere ABIS_BOOK)
- `SellerSKU` = `products.products_id` de SIIEL (entero)
- Precio en USD: `pvp_cop / (trm * (1 - decrementUsd))` donde `decrementUsd = 0.4`
- `productType` siempre `'PRODUCT'` — nunca 'BOOK' ni categorías específicas
- `ACCEPTED` ≠ cambio aplicado → siempre verificar con `getListingsItem` post-patch
- Libros excluidos por modelo: e-book, Audiolibro, digital
- Órdenes con `orders_status = 20` (Reserva), bodega 1, `external_order_origin = 'AMAZON'`

---

## ARCHITECTURE

```
FLUJO AUTOMÁTICO DE LISTINGS (activo)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
warehouse_products cambia (cantidad/pvp)
    ↓
Trigger MySQL after_update_warehouse_products
    ↓ INSERT products_tail (columnas vtex/amazon/falabella...)
Scheduler products:sync_markets --market=task (c/1-3min)
    ↓ UpdateMarkets::actualizarAmazon()
INSERT marketplace_amazon_products_tail (type=price|stock, connection_id=31)
    ↓
Scheduler amazon:manage_products_tail --action=X (comentado, listo para activar)
    ↓ ManageProductsTail → ListingsApi::patchListingsItem

TABLAS CENTRALES
━━━━━━━━━━━━━━━
marketplace_amazon_products      ← estado actual del listing (last_message, connection_id)
marketplace_amazon_products_tail ← cola de actualizaciones (type: create|price|stock|image)
marketplace_amazon_strange_orders← órdenes que no pasaron validación (sin FK a connections)
```

**Archivos clave:**

| Archivo | Función |
|---|---|
| `app/Integrations/Amazon/AmazonHandler.php` | Cliente SP-API completo |
| `app/Integrations/Amazon/AmazonProduct.php` | Builders de patches/atributos |
| `app/Integrations/Amazon/AmazonOrder.php` | Importación y validación de órdenes |
| `app/Console/Commands/Marketplace/Amazon/ManageProductsTail.php` | Processor listings (BATCH_SIZE=100) |
| `app/Console/Commands/Marketplace/Amazon/GetOrders.php` | Descarga e importa órdenes |
| `app/Console/Commands/Marketplace/Amazon/DiagnoseConnection.php` | Diagnóstico auth+APIs |
| `app/Observers/WarehouseProductsObserver.php` | Trigger automático (comentado en prod) |
| `app/Observers/ProductObserver.php` | Trigger automático (comentado en prod) |

---

## FLOW

### Listings — crear oferta en ASIN existente
```
1. CatalogApi::searchCatalogItems($isbn, [$marketplaceId], ['identifiers'])
   → retorna $asin o null (sin ASIN = no se puede listar)

2. INSERT marketplace_amazon_products_tail (type='create')

3. Scheduler: ManageProductsTail::handleCreate()
   → ListingsApi::putListingsItem(
       sellerId, sku, [marketplaceId],
       {product_type:'PRODUCT', requirements:'LISTING_OFFER_ONLY', attributes:{
           merchant_suggested_asin, condition_type:'new_new',
           purchasable_offer, fulfillment_availability
       }}
     )
   → ACCEPTED → getListingsItem → verificar BUYABLE
   → INVALID  → loguear issues
   → Siempre: eliminar del tail
```

### Listings — actualizar precio/stock
```
Patch precio:  /attributes/purchasable_offer  → [{marketplace_id, currency:'USD', our_price:[...]}]
Patch stock:   /attributes/fulfillment_availability → [{fulfillment_channel_code:'DEFAULT', quantity:N}]
Patch imagen:  /attributes/main_product_image_locator → [{marketplace_id, media_location:'url'}]
Patch offer:   precio + stock combinados en un solo patchListingsItem
```

### Órdenes — importar de Amazon a SIIEL
```
amazon:get_orders --connection=31 --created_at=YYYY-MM-DD
  ↓
AmazonHandler::getOrders($fecha)
  ↓ por cada orden:
AmazonHandler::getOrderItems($orderId)  [skip si Canceled]
  ↓
AmazonOrder::importOrder()
  ├── Idempotente: si ya existe en orders → skip
  ├── Si Canceled → handleCanceledFromAmazon()
  ├── validateItems() — SellerSKU debe = products.products_id
  │   └── Si SKU inválido → marketplace_amazon_strange_orders
  └── Si todos válidos:
      ├── Order::create (status=20, external_order_origin='AMAZON')
      ├── OrderProduct + descuento bodega 1 + kardex tipo=8
      └── orders_total
```

---

## DEBUGGING

### Diagnóstico en capas (orden obligatorio)
```
1. auth:    SellersApi::getMarketplaceParticipations → falla = token/credenciales
2. catalog: CatalogApi::searchCatalogItems($isbn, [$mkp]) → falla = firma incorrecta
3. feeds:   FeedsApi::createFeedDocument → falla = LWA scope (solo verificación)
4. listings: patchListingsItem price (PRODUCT type) → falla 403 = rol no aprobado
5. verify:  getListingsItem post-patch → ASIN, URL, estado BUYABLE/DISCOVERABLE, issues
```

```bash
# Diagnóstico completo
php artisan amazon:diagnose --connection=31

# Auditoría de una orden
php artisan amazon:check_order --connection=31 --order_id=113-XXXX

# Forzar sincronización de un SKU
php artisan amazon:manage_products_tail --connection=31 --action=stock --sku=326323
```

### Bug SDK v4.3 en getOrderItems
```php
// MUST usar \Throwable (no \Exception) — el SDK explota con null response en timeouts
try {
    $items = $handler->getOrderItems($orderId);
} catch (\Throwable $e) {
    logger()->error("[Amazon] getOrderItems {$orderId} — " . $e->getMessage());
    return null;
}
```

---

## COMMON FAILURES

| Falla | Causa | Fix |
|---|---|---|
| `SQLSTATE[23000] FK constraint` | `marketplace_amazon_products.connection_id = 0` | `UPDATE ... SET connection_id=31 WHERE connection_id=0 OR connection_id IS NULL` |
| `ACCEPTED` sin cambio visible | Listing DISCOVERABLE sin precio+stock | `--action=offer` (envía ambos juntos) |
| "below minimum price threshold" | Precio USD < mínimo Amazon | Seller Central → Pricing → bajar mínimo; o reducir `decrementUsd` |
| TRM no encontrada → error | No hay registro de hoy en `informacion_trm` | Tinker: `InformacionTrm::create([...])` con fecha hoy |
| 403 en FeedsApi | Feed types XML deprecados jul-2025 | No usar — ya migrado a Listings API |
| Cherry-pick vacío al deployar | Estás en la rama equivocada | `git branch --show-current` antes del pick |

---

## ANTI-PATTERNS

- Usar `productType='BOOK'` en patches — siempre `'PRODUCT'`
- Confiar en `ACCEPTED` como confirmación final — siempre `getListingsItem`
- Crear Observer PHP cuando el trigger MySQL ya hace lo mismo (duplicación funcional)
- `AmazonProductTail::create([...])` en lugar de `updateOrCreate` (duplicate key)
- `$this->config->setDebug(true)` en Windows/CLI — crash con curl_setopt_array
- Propagar excepciones desde Observer — rompe facturación (caso real 2026-04-24)

---

## PERFORMANCE

- **BATCH_SIZE = 100** en ManageProductsTail — ~40 seg por ejecución, dentro del margen de 2-3 min del scheduler
- Listings Items API individual: 5 req/seg = 300/min — sobra para el volumen de SIIEL
- Batch JSON_LISTINGS_FEED (descartado): solo si volumen > 5.000 cambios/día

---

## EDGE CASES

- **Observers comentados en producción**: el trigger MySQL ya alimenta el tail. Los observers son para entornos donde el trigger no existe.
- **Bug de precedencia en trigger MySQL**: `OR cantidad_cambió OR (pvp_cambió AND id_warehouse=1)` → inserta para CUALQUIER cambio de estado/cantidad sin importar bodega. No tocar — opera estable.
- **connection_id legacy = 0**: registros históricos con connection_id inválido. Limpiar antes de activar observers.
- **PII sin RDT**: sin el rol "Envío directo al consumidor" aprobado, Amazon solo entrega city/state/country. El código maneja esto con placeholders y el comando `enrich_orders` enriquece cuando el rol sea aprobado.
- **Orden Canceled antes de descargar items**: Amazon a veces no permite descargar items de órdenes canceladas → skip `getOrderItems` si status=Canceled.

---

## CHECKLIST pre-activar scheduler Amazon

```
[ ] Limpiar marketplace_amazon_products con connection_id=0/NULL/inválido
[ ] amazon:diagnose --connection=31 → todas las APIs verdes
[ ] Descomentar las 4 líneas en Kernel.php
[ ] Verificar que trigger MySQL sigue activo (SHOW TRIGGERS FROM siiel_4 WHERE Event_object_table='warehouse_products')
[ ] Monitorear storage/logs/amazon/ primeras 24 horas post-activación
[ ] Confirmar que no hay orders en marketplace_amazon_strange_orders sin procesar
```

---

## RELATED MODULES

- `products_tail` — cola intermedia del trigger MySQL (compartida con VTEX/Magento)
- `UpdateMarkets::actualizarAmazon()` — primer consumidor del tail (inserta en amazon_tail)
- `warehouse_products` — fuente de stock y pvp (bodega 1)
- `informacion_trm` — fuente de tipo de cambio para precio USD
- `connections` — tabla de conexiones marketplace (connection_id=31)
- `feedback_amazon_spapi_patterns.md` — reglas aprendidas de la integración

---

## REAL EXAMPLES

```bash
# Flujo completo de diagnóstico
php artisan amazon:diagnose --connection=31

# Importar órdenes del día
php artisan amazon:get_orders --connection=31 --created_at=2026-05-01

# Sincronizar precio de un SKU específico
php artisan amazon:manage_products_tail --connection=31 --action=price --sku=326323

# Ver estado del tail
mysql -u sebastian -p siiel_4 -e "SELECT type, COUNT(*) FROM marketplace_amazon_products_tail GROUP BY type;"
```

```php
// Actualizar refresh token cuando hay 403 de rol
$conn = App\Entities\Catalog\Connection::find(31);
$data = $conn->connection_data;
foreach ($data as &$item) {
    if ($item['key']==='LWA_REFRESH_TOKEN') { $item['value']='Atzr|...nuevo...'; break; }
}
$conn->connection_data = $data; $conn->save();
```
