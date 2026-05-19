# Workflow — Amazon Listings (SIIEL_4)

## Flujo 1: Crear oferta de un nuevo libro

```
Prerequisito: el libro tiene ISBN en SIIEL
                ↓
1. Buscar ASIN por ISBN
   php artisan amazon:manage_products --connection=31 --action=search --sku=ID
                ↓
   ¿Tiene ASIN?
   NO → "ISBN no encontrado en catálogo Amazon US" → el libro no existe en Amazon, no se puede listar
   SÍ → INSERT marketplace_amazon_products_tail (type='create')
                ↓
2. Procesar la cola
   php artisan amazon:manage_products_tail --connection=31 --action=create --sku=ID
                ↓
3. Verificar
   getListingsItem → ¿BUYABLE?
   SÍ → OK
   DISCOVERABLE → php artisan ... --action=offer --sku=ID (precio+stock activan el listing)
```

## Flujo 2: Actualizar precio/stock automáticamente

```
Cambio en warehouse_products (pvp o cantidad)
  → Trigger MySQL → products_tail
  → products:sync_markets (cada 2min) → marketplace_amazon_products_tail
  → amazon:manage_products_tail --action=price|stock (cuando se active el scheduler)
```

## Flujo 3: Importar orden de Amazon

```
1. php artisan amazon:get_orders --connection=31 --created_at=YYYY-MM-DD
2. Verificar import:
   mysql -e "SELECT * FROM orders WHERE external_order_origin='AMAZON' ORDER BY id DESC LIMIT 5;"
3. Si hay órdenes en strange_orders:
   mysql -e "SELECT amazon_order_id, reason FROM marketplace_amazon_strange_orders WHERE processed=0;"
   → Identificar SKUs que no existen en products → corregir SellerSKU en Seller Central
4. Cuando se apruebe rol RDT:
   php artisan amazon:enrich_orders --connection=31
```

## Flujo 4: Diagnóstico completo

```
php artisan amazon:diagnose --connection=31
  → Test 1: auth (SellersApi)
  → Test 2: catalog (searchCatalogItems)
  → Test 3: feeds (createFeedDocument) — solo verificación
  → Test 4: listings (patchListingsItem) — requiere rol Product Listing
  → Test 5: getListingsItem — verificación estado
```
