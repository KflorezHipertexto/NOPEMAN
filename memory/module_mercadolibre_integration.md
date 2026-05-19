---
name: module_mercadolibre_integration
description: "Integración MercadoLibre SIIEL_4: comando artisan, conexiones Colombia/México, métodos, tienda oficial, bugs JOIN conocidos, tabla y payload de creación."
metadata: 
  node_type: memory
  type: project
  originSessionId: 2992ae7b-e053-45d3-9075-47db7ad48461
---

# MercadoLibre — Integración SIIEL_4

## Archivos clave

- **Comando:** `app/Console/Commands/Marketplace/MercadoLibre/ApiMLBProducts.php`
- **Handler:** `app/Integrations/MercadoLibre/MercadoLibreHandler.php`
- **Tabla BD:** `marketplace_mercadolibre_products`

## Comando artisan

```
php artisan mercadolibre:function_mlb --connection=<id> --metodo=<metodo> [--sku=<ids>]
```

## Conexiones

| connection_id | Mercado | Moneda | Sitio | Bodegas | official_store_id |
|---|---|---|---|---|---|
| 2 | Colombia | COP | MCO | 1 | 1278 (libreriadelaU) |
| 46 | México | MXN | MLM | 19, 31, 106 | null |

**Nota store_id Colombia:** El bloque `if($manufacturers_id == 483)` (Planeta) también asigna 1278. El store 60847 (Planeta oficial) está comentado — ambas ramas terminan en 1278 actualmente.

## Métodos disponibles

| --metodo | Necesita --sku | Qué hace |
|---|---|---|
| `create` | No | Crea en MLB los libros activos sin `products_date_available` que no existan ya |
| `mlbSiiel` | Sí (CSV) | Sincroniza IDs MLB buscando en tienda oficial por SKU |
| `simpleSearch` | Sí | Busca producto en BD local y muestra detalle |
| `searchProduct` | Sí | Busca en API MLB, sincroniza BD, crea si no existe |
| `updateStockPrice` | Sí (CSV) | Actualiza stock + precio de SKUs específicos |
| `updateProduct` | Sí (CSV) | Actualiza ficha completa: precio, stock, fotos, atributos — vía `actualizarProductoCompleto()` |
| `updateCatalog` | No | Llama `MercadoLibreHandler::updateCatalog()` |
| `updateCatalogOne` | No | Llama `MercadoLibreHandler::updateCatalogOne()` |
| `updateSpecial` | No | Itera warehouse_products por bodega, actualiza stock+precio masivo — **tiene BUG para connection=2** |
| `crear-libros` | No | Itera warehouse_products para buscar y crear — **tiene BUG para connection=2** |

## Bugs conocidos

### JOIN roto en `updateSpecial` y `crear-libros` para connection=2 (líneas 159-161)

```php
// INCORRECTO (usa alias inexistentes o y op):
->join('products as p', 'o.products_id', '=', 'op.products_id')

// CORRECTO debería ser:
->join('products as p', 'p.products_id', '=', 'wp.products_id')
```
**Afecta:** Solo `connection_id=2` (Colombia). Mexico (`connection_id=46`) tiene el JOIN correcto.

## Reglas de precio

- **Colombia:** campo `pvp` de bodega 1. Si `products_tax_class_id=1` → precio × 1.19. Mínimo publicable: 2900 COP.
- **México:** campo `precio` de bodegas 19/31/106. Mínimo publicable: 102 MXN (si precio ≤ 101 → forzar 102).

## Editoriales excluidas (Colombia — hardcodeado en `crearProducto()`)

Lista larga de `manufacturers_id` en el array `$noEditoriales` (~90 IDs). Se aplica solo al método `create`. Los demás métodos no filtran por editorial.

## Payload de creación (`crearProducto()`)

Campos clave enviados a la API:
```
family_name, category_id (MCO1196/MLM1196), price, currency_id, 
available_quantity, listing_type_id=gold_special,
shipping (me2, local_pick_up=true, free_shipping=false),
official_store_id, pictures (portada + marcaagua),
attributes: AUTHOR, BOOK_TITLE, FORMAT=Papel, GTIN/ISBN13/EAN,
            BOOK_PUBLISHER, LANGUAGE, BOOK_COVER (Blanda/Dura),
            BOOK_EDITION, PAGES_NUMBER, HEIGHT, WIDTH, WEIGHT,
            SELLER_SKU, BOOK_SUBTITLE, BOOK_SERIE, etc.
```

## Flujo reproceso masivo recomendado

**Colombia (existentes):**
```bash
# BUG en updateSpecial para connection=2 — corregir JOIN primero
php artisan mercadolibre:function_mlb --connection=2 --metodo=updateSpecial
```

**México (existentes):**
```bash
php artisan mercadolibre:function_mlb --connection=46 --metodo=updateSpecial
```

**SKUs específicos (ficha completa):**
```bash
php artisan mercadolibre:function_mlb --connection=2 --metodo=updateProduct --sku=123456,789012
```

## Relaciones con otras memorias

- [[warehouse_logic]] — bodegas 1 (COL), 19/31/106 (MEX), campo pvp vs precio
- [[integrations]] — mapa general de integraciones, tabla comparativa
- [[ecommerce_rules]] — reglas transversales de canales e-commerce
- [[cronjobs]] — verificar si `mercadolibre:function_mlb` está en el scheduler
