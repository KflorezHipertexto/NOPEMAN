---
name: SIIEL_4 — Fichas de producto warehouse (crear/duplicar/actualizar)
description: Flujo completo de fichas en /inventory/warehouse — vista compartida, ramificación tipoVista, duplicación con editorial distinta, caso pack y mapeo de variables canónicas post-limpieza SIIEL 3
type: project
originSessionId: 9c41b316-f607-4f91-9bb6-fd45598d624f
---
Cierre y limpieza realizada 2026-05-07 sobre `WarehouseController` y `actualizar_duplicar_siiel.blade.php`. Reemplaza el modelo legacy donde la misma vista mezclaba `siiel_3` (DB externa que ya no existe) con `siiel_4`.

## Concepto

Una "ficha" en este módulo es un **producto/libro** (`products` + `products_description` + `products_pack` + `warehouse_products`). El módulo expone tres operaciones desde una **única vista Blade**: crear, duplicar y actualizar. La diferenciación se hace por la variable hidden `tipoVista` que viaja en el form.

## Use case "Duplicar"
- Mismo ISBN, mismo título, **diferente editorial** (`manufacturers_id`).
- Nuevo `products_id` (auto-incremento).
- Si el producto original es **pack**, se replican filas de `products_pack` con el nuevo `sku_principal` y los mismos `sku_secundario`.
- Caso de uso típico HIPERTEXTO: distintos sellos/editoriales que comparten ISBN.

## Archivos clave

| Archivo | Responsabilidad |
|---|---|
| `app/Http/Controllers/Warehouse/WarehouseController.php` | Métodos GET de vista + métodos POST de acción |
| `resources/views/inventory/warehouse/actualizar_duplicar_siiel.blade.php` | Vista compartida (crear/duplicar/actualizar) |
| `routes/web/admin.php` (líneas ~388-394) | Definición de las 4 rutas |
| `app/Entities/Catalog/ProductPack.php` | Modelo `products_pack` (sin timestamps) |

## Métodos del controlador

### GET — vistas
| Método | Ruta | `$tipoVista` | Notas |
|---|---|---|---|
| `vistaDuplicarActualizarFicha($sku)` | `vista.duplicar.actualizar.ficha.libro` | `'duplicar'` | Carga `$packsAsociados` desde `ProductPack::where('sku_principal',$sku)->get()` con el título del secundario via `Product::where('products_id',...)` |
| `actualizarProductoSiiel($sku)` | `vista.actualizar.ficha.libro` | `'actualizar'` | `$packsAsociados = collect()` (no se muestra el bloque de pack en este modo) |
| `vistaCrearFicha($sku)` | **sin ruta** | `'crear'` (en teoría) | Código muerto. No tocar/borrar sin coordinar. |

### POST — acción
| Método | Ruta | Comportamiento |
|---|---|---|
| `actualizarFicha(Request $request)` | `actualizar.ficha.libro` | **Punto de entrada único del form**. Al inicio ramifica: si `tipoVista === 'duplicar'` → `return $this->duplicarFicha($request);`. En otro caso ejecuta el flujo normal de update sobre `Product::findOrFail($products_id)`. |
| `duplicarFicha(Request $request)` | `duplicar.ficha.libro` | Soporta `tipoVista in ['duplicar','crearp']`. Crea nuevo `Product` + `ProductDescription` (lang=3) + `CategoriaProducto` + `WarehouseProducts(id_warehouse=1)`, y si `is_pack=1` itera `pack_skus[]` validando existencia y diferencia con el SKU recién creado. La ruta POST `duplicar.ficha.libro` existe pero el form NO la usa — el flujo entra siempre por `actualizarFicha` y se delega internamente. |

## Variables canónicas que la vista espera (post-limpieza)

| Variable | Tipo | Reemplaza a (legacy) |
|---|---|---|
| `$producto` | `App\Entities\Catalog\Product` | `$products_siiel_3`, `$productoSiiel4` |
| `$descripcion` | `App\Entities\Catalog\ProductDescription` (lang=3) | `$descriptions_siiel_3` |
| `$productoBodega` | `App\Entities\Inventory\WarehouseProducts` (id_warehouse=1) | (igual) |
| `$categories_product` | `Collection<ProductCategory>` | (igual) |
| `$editoriales` | `Collection<Manufacturer>` (status=1) | (igual) |
| `$nuevasCategorias` | `Collection<Categoria>` | (igual) |
| `$packsAsociados` | `Collection<['sku_secundario','titulo']>` | nueva — colección vacía en modo actualizar |
| `$tipoVista` | string `'duplicar' \| 'actualizar'` | (igual) |

Variables eliminadas: `$products_siiel_3`, `$productoSiiel4`, `$descriptions_siiel_3`, `$categoriasSiiel4` (esta última nunca se usaba en la vista). Cualquier referencia restante en otros archivos es legacy a limpiar.

## Patrón Blade del form

- `<form action="{{ route('actualizar.ficha.libro') }}" method="post" enctype="multipart/form-data">`
- Hidden inputs siempre presentes: `products_id`, `products_image`, `tipoVista`
- Bloque "Es pack" condicional: `@if($tipoVista == 'duplicar')` con checkbox `name="is_pack" value="1"` y filas dinámicas `name="pack_skus[]"` precargadas desde `$packsAsociados`. JS (jQuery vanilla) maneja toggle del wrapper, add/remove de filas — sin AJAX (filosofía Sebastian, ver `feedback_siiel_simplicity.md`).
- Validación de campos opcionales con null-coalescing: `{{ $producto->products_name ?? '' }}` (NO `isset(...) ? ... : ''`).

## Manejo de packs en duplicación

`duplicarFicha()` (líneas ~6209-6257) ya implementa:
1. Recorre `$request->input('pack_skus', [])` haciendo `trim()` y saltando vacíos con `continue;`
2. Valida cada SKU secundario: existencia en `products` y diferencia con el nuevo SKU principal
3. Si todos válidos, inserta filas en `products_pack` con `sku_principal = $product->products_id` y `sku_secundario = $secSku`
4. Marca el nuevo producto con `is_pack = 1`

Si el form trae `pack_skus => [null]` (vacío), el bloque entero se ignora y el producto duplicado queda sin pack — comportamiento correcto para libros simples.

## Trampas / gotchas

- **`vistaCrearFicha` es código muerto**: no tiene ruta. Si se quiere reactivar el flujo de creación desde cero, hay que registrar ruta + decidir `$tipoVista = 'crear'` y agregar la rama en la vista (`@if($tipoVista=='crear') <button>Crear</button>`).
- **El POST siempre cae en `actualizarFicha`**: aunque exista `Route::post('duplicar/ficha/libro', ...)->name('duplicar.ficha.libro')`, el form de la vista NO apunta ahí. La ruta `duplicar.ficha.libro` queda como hookpoint pero está dormida.
- **`ProductDescription` siempre filtra `language_id = 3`**: convención de la BD (3 = español Colombia). El POST `actualizarFicha` también filtra así.
- **`WarehouseProducts` se filtra `id_warehouse = 1`**: bodega Hipertexto principal. El producto puede tener filas en otras bodegas; la ficha siempre opera sobre la 1.
- **Promolibro hook**: `actualizarFicha` (no `duplicarFicha`) llama a `$this->updateOnMagentoPromolibro($product, $hasMetadataChanges)` cuando `manufacturers_id == 259`. Al duplicar a manufacturer 259 NO se dispara el sync — es por diseño (el producto recién creado se sincroniza vía el flujo `mg2:promolibro` aparte). Ver `module_promolibro_integration.md`.
- **Imagen al duplicar**: si no se sube archivo nuevo, `duplicarFicha` toma `basename($request->input('products_image'))` — la URL completa se reduce al filename y se asume que el archivo ya está en el bucket S3 `product_images`.

## Quick refs

- Form de prueba (Sebastian, 2026-05-07): SKU 428569 "Violencia y territorio" duplicado con `manufacturers_id=30`
- Rutas: `/actualizar/duplicar/ficha/libro/{sku}` (GET duplicar), `/actualizar/ficha/libro/{sku}` (GET update), `/actualizar/ficha/libro` (POST único)
- Ver también: `module_siiel4_packs.md` (flujo de venta/factura/anulación de packs), `feedback_siiel_simplicity.md` (filosofía anti-AJAX que rige esta vista)
