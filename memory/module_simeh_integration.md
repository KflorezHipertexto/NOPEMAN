---
name: Integración SIMEH ↔ SIIEL_4
description: Endpoints SIMEH para sincronizar productos (libros impresos) hacia SIIEL_4 — entrada por POST y consulta inversa por GET, lookup por simeh_id, formato ONIX-like
type: project
originSessionId: dd28205d-7e33-47be-b932-2f4ec8e7fd14
---
# Integración SIMEH → SIIEL_4

SIMEH (admin.simeh.co) es la plataforma editorial origen. SIIEL_4 expone 2 endpoints para sincronizarse con SIMEH. **Direccion: SIMEH push → SIIEL recibe** (no al revés).

## Endpoints

| Método | Ruta | Controller | Propósito |
|---|---|---|---|
| POST | `/api/recibir/siiel/simeh` | `Catalog\ProductsController::recibirDatosSimeh` | SIMEH envía 1 producto JSON; SIIEL crea/actualiza |
| GET | `/api/informacion/producto/siiel/simeh/{sku?}` | `Catalog\ProductsController::informacionProductoSiielSimeh` | SIMEH consulta stock/pvp por SKU |

Definidas en [routes/api.php:26-27](c:/laragon/www/siiel_4/routes/api.php#L26-L27).

## Restricciones de entrada (POST)

- **`format` debe ser `"print"`** — cualquier otro valor → 417. Indica que SIMEH también maneja digital pero no entra por este endpoint.
- **ISBN13 con `type == "15"`** obligatorio (`identifier.isbn13.idvalue`). Sin él → 417.
- **Manufacturer match obligatorio**: lookup `Manufacturer::where('simeh_id', $publisher.role=01).orWhere(simeh_id, $publisher.role=04)`. Sin match → 417. El `simeh_name` se actualiza en cada llamada con el nombre que viene en el JSON.
- **`products_price` no vacío** después de `formatData()` → si falla → 418.

## Lookup y persistencia

```
1. Manufacturer ← simeh_id (publisher.role=01 ó 04)
2. Product ← (manufacturers_id, products_isxn=isbn13)
3. Product::updateOrCreate(['products_id' => $existing?->products_id], $dataInsert)
4. CategoriaProducto::updateOrCreate (vía $thema con fallback a primera letra)
5. WarehouseProducts (id_warehouse=1) update — CD principal
6. Imagen: descarga desde simehbucket.s3.amazonaws.com → disk product_images
```

## Tablas tocadas
- `manufacturers` — campos `simeh_id` (lookup) y `simeh_name` (actualizado en cada call)
- `products` — `products_isxn`, `products_price`, `products_name`, `manufacturers_id`, `products_status` (1 si `status==04`, sino 0)
- `categoria_producto` — relación N:M con `categorias` mediante `thema`
- `warehouse_products` — solo registro de `id_warehouse=1`; campos `pvp`, `precio`, `moneda_origen`, `estado`, `nombre_editorial`

## Métodos privados clave (en `ProductsController`)

| Método | Línea aprox | Función |
|---|---|---|
| `getIsbn($data)` | 1015 | Extrae ISBN13 type=15, sino `false` |
| `formatData($data, $manufacturer)` | 1229 | Mapea ONIX → columnas products |
| `insertCategory($productId, $thema)` | 1320 | Match por `thema` exacto, fallback a `LIKE letra%` |
| `insertWarehouseProduct(...)` | 1365 | Solo CD (`id_warehouse=1`); incluye `validateMessage` para histórico de cambios |
| `getPrices(...)` | 1066 | Filtra `productavailability=='20'` |
| `uploadImageFromUrl($url)` | 1034 | Descarga `cover.full|large|medium` y guarda en disk `product_images` |

## Response shape

**Éxito (200):**
```json
{"error": false, "mssg": "[2026-04-23 17:32:38] producto generado", "id": 429843}
```

**Errores conocidos:**
- `417` "Formato no válido" / "No hay sku generado"
- `418` "Error en algunos productos, revisar precios"
- `500` "Siiel_4 {mensaje} en linea {N}" — try/catch global

⚠ **Nota:** este endpoint no respeta el shape estándar `{success, message, data}` del resto de la API SIIEL_4 (usa `error/mssg/id`). Es legacy compatible con SIMEH; al tocarlo cuidar de no romper su parser.

## Throttle (fix aplicado 2026-04-28)

La ruta hereda `throttle:60,1` del grupo `api` → SIMEH disparaba 429 al pasar de 60 productos/min. Fix vigente:

```php
Route::post('recibir/siiel/simeh', 'Catalog\ProductsController@recibirDatosSimeh')
    ->name('recibirDatosSimeh')
    ->withoutMiddleware('throttle:60,1');
```

Ver [skills_siiel4_api.md](skills_siiel4_api.md) regla 10 para detalle del fix en Laravel 7.

## Pendientes / observaciones

1. **Sin autenticación** — la ruta NO está dentro del grupo `auth.basic.once`. Endpoint público. Reforzar antes de auditoría externa.
2. **1 producto por request** — anti-patrón para lotes; si SIMEH algún día migrara a batch (POST con array) sería más eficiente. No prioridad.
3. **`status==04` → activo (1), todo lo demás → inactivo (0)** — convención ONIX (`04` = "Available"). Otros estados como `08` (Out of stock indefinitely) llegan como inactivos.

## GET de consulta (`informacionProductoSiielSimeh`)

- Recibe `{sku?}` (= `products_id`)
- Devuelve stock por bodega: CD (`id_warehouse=1`) siempre, el resto solo si `cantidad > 0`
- Response shape: `{status, message, product: {titulo, isbn, estado, pvp, editorial, cantidad_total, bodegas:[]}}`
- ⚠ Tiene `dd($th)` en el catch (línea ~1007) — bug latente: si entra al catch en producción, dd() rompe respuesta JSON. Reemplazar por `Log::error` + return 500.
