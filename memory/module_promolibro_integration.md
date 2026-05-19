---
name: Promolibro Integration (SIIEL_4 → Magento 2)
description: Módulo Promolibro en SIIEL_4 — 4° canal Magento que sincroniza ficha completa (metadata) a diferencia de mg2:sps. Connection 57, manufacturer 259, command mg2:promolibro, job SyncPromolibroProductJob, integración con UpdateMarkets.
type: project
originSessionId: fad0095e-4222-4e35-8c9e-f28ff3b782b2
---
# Promolibro — Sincronización SIIEL_4 → Magento 2 (ficha completa)

Promolibro es un **canal Magento adicional** al flujo estándar `mg2:sps`. La diferencia clave: `mg2:sps` solo actualiza stock/precio/estado; **`mg2:promolibro` envía la ficha completa del libro** (metadata, ISBN, idioma, formato, edición, descripción, imágenes, SEO).

## Identificadores fijos
- **Connection ID:** 57 (constante `MGPromolibroFullProduct::PROMOLIBRO_CONNECTION_ID`)
- **Manufacturer ID:** 259
- **Bodega:** 1 (no la 31 de MXN)
- **Categoría Magento:** 3 (raíz "Libros") — fija, sin mapeo SIIEL→Magento todavía
- **Endpoint:** `rest/V1/products` (no `/all/V1/...` como sps)
- **Log channel masivo:** `mg2_promolibro`

## Archivos clave
- `app/Console/Commands/Magento2/MGPromolibroFullProduct.php` — comando `mg2:promolibro`
- `app/Jobs/Magento/SyncPromolibroProductJob.php` — job que envuelve `Artisan::call('mg2:promolibro --sku=...')` (tries=3, timeout=120, backoff=[30,60,120])
- `app/Integrations/Magento/MagentoTwoHandler.php` — métodos `setPromolibroFullProduct`, `getPromolibroProduct`, `postPromolibroProduct`, `putProduct`, helpers `mapPromolibroLanguage/Edition/Format`, `buildPromolibroUrlKey`
- `app/Console/Commands/Catalog/UpdateMarkets.php` — orquestador `products:sync_markets`; método `actualizarMagento` integra Promolibro
- `docs/magento2/promolibro-full-product.md` — doc oficial

## Comando `mg2:promolibro`
```
php artisan mg2:promolibro [--sku=ID,ID,...] [--manufacturer=ID] [--all] [--task] [--limit=50]
```
- Sin opciones → recorre todas las editoriales asociadas a connection 57
- `--sku=` → IDs separados por coma
- `--manufacturer=` → restringe a una editorial
- `--all` → bulk sync de `manufacturers_id=259 + wp.estado=1`, chunk 100, log a channel `mg2_promolibro`. **Deshabilitado en scheduler** desde 2026-05-05 por sobrecarga; sigue disponible para uso manual.
- `--task` → modo incremental: INNER JOIN `products_tail`+`products` con `manufacturers_id=259`, `pt.estado=0`, `pt.tipo=1`, ORDER BY `pt.id` DESC LIMIT 50. Reusa `syncProducts()`. **NO modifica `products_tail`** (lo sigue marcando el pipeline legacy `actualizarTodos`).
- `--limit=` → tope de registros en modo `--task` (default 50).

### Lógica create vs update
1. GET `rest/V1/products/{sku}` para detectar si existe
2. Si existe → PUT (actualización) **y reenvía el `url_key` vigente** para no romper SEO/indexación
3. Si no existe → POST (creación)
4. Si responde 200/201 y trae `id` → persiste `products.magento_id`
5. Reintento automático en **503** con `sleep(5)`

### Filtros previos
- `EXCLUDED_MODELS` por `products.products_model`: e-book, Audiolibro, Calendario, e-reader, e-learning, Lámina, Mapa, Pdf, Película, Publicación electrónica (más variantes con encoding roto "Publicaciï¿½n electronica")
- `excluded_products` del pivot `connection_manufacturer` (CSV de IDs por editorial)

## Payload enviado
- **Estándar:** sku, name, attribute_set_id (4 default desde `connection_data`), price (redondeado a decena), status, visibility=4, type_id=simple, weight, stockItem (qty/is_in_stock desde bodega 1)
- **Custom attributes:** url_key, description, short_description, meta_title/keyword/description, products_isbn, products_subtitle, products_pages, products_size, products_language (option_id mapeado), products_format (option_id desde `products_model`), products_edition (option_id desde año), products_keywords, products_contributor (main_writer), products_distributor, products_coedition, products_toc, products_url_image
- Atributos vacíos/nulos se omiten del payload

### Mapeos select críticos
- **Language** (`products_language` SIIEL → option_id): Español=5, Inglés=6, Francés=231, default=5
- **Format** (`products_model` SIIEL → option_id): "libro impreso"=4, "libro"=9, "revista"=81, "gran formato"=96, "lámina"=69, "cd"=127, default=4
- **Edition** (año → option_id): mapa 1970–2027. 2024=65, 2025=66, 2026=67

## Integración con `UpdateMarkets::actualizarMagento` (orquestador)
**Comportamiento crítico:** cuando la conexión Magento del producto es la 57 (Promolibro) y el producto **NO tiene `magento_id`**:
1. Ejecuta `Artisan::call("mg2:promolibro --sku=...")` para **crear la ficha completa**
2. Refresca el producto y verifica que se persistió `magento_id`
3. Si falla la creación → marca `products_tail.magento=1` y **omite el sps** (return)
4. Si OK → continúa con `mg2:sps --connection=57 --sku=...` para stock/precio/estado y marca `magento=2`

Esto evita que `mg2:sps` falle 404 por intentar actualizar un producto que aún no existe en Promolibro.

## Diferencias vs `mg2:sps` (resumen)
| Aspecto | mg2:sps | mg2:promolibro |
|---|---|---|
| Campos | stock/precio/estado | ficha completa |
| Detección | siempre POST | GET → POST/PUT |
| url_key | n/a | preserva en update |
| Bodega especial | 31 (MXN) | 1 |
| Endpoint | rest/all/V1/products | rest/V1/products |

## Programación en scheduler (estado actual)
- `mg2:promolibro --all` hourly → **comentado** en `app/Console/Kernel.php` (2026-05-05) por sobrecarga sobre Magento.
- `mg2:promolibro --task` → activo `everyThreeMinutes`, ~1.000 productos/hora, log `storage/logs/mg2/promolibro_sync.log`.
- Reactivar `--all` solo si se detecta drift; usar puntualmente, no como cron.

## Trampas / consideraciones
- `mg2:promolibro --all` tiene comentado el filtro `whereNull('p.magento_id')` → reprocesa **todos** los productos activos, no solo los nuevos. Por eso se mueve a `--task` para el cron.
- Llamada GET adicional por producto en updates → para sync masivos usar horario de baja carga.
- Categoría fija en 3 → si se necesita árbol específico, hay que extender `setPromolibroFullProduct` o crear tabla de mapeo.
- Bodega cableada en código (`id_warehouse=1`) → cambiar ahí si Promolibro pasa a otra bodega.
- Job `SyncPromolibroProductJob` solo encapsula el comando; toda la lógica de error vive en el comando, no en el job.
- **`--task` no toca `products_tail`** (decisión consciente — Sebastian pidió no agregar columna ni modificar la tabla por riesgo a otros flujos legacy). Como el flag `estado` lo sigue marcando `actualizarTodos`, el task de Promolibro y el `task` general comparten la misma cola pero ninguno depende del otro para "limpiar".
