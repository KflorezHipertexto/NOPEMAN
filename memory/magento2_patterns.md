---
name: Magento 2 — Patrones y flujos (SIIEL_4)
description: Integración SIIEL_4 con Magento 2. Promolibro (connection 57), mg2:sps, UpdateMarkets, mapeos, API REST V1, y gotchas de sincronización
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Magento 2 — Patrones SIIEL_4

SIIEL_4 integra con Magento 2 en dos modalidades: **mg2:sps** (stock/precio/estado, todos los canales) y **mg2:promolibro** (ficha completa, solo connection 57).

---

## Conexiones Magento activas

| Connection | Canal | Uso |
|---|---|---|
| 57 | Promolibro | Ficha completa (mg2:promolibro) + stock/precio/estado (mg2:sps) |
| Otras | Varios | Solo stock/precio/estado (mg2:sps estándar) |

**Manufacturer Promolibro:** 259 (HIPERTEXTO S.A.S como editorial).
**Bodega Promolibro:** 1 (Hipertexto central, NO la 31 de MXN).

---

## Comando `mg2:sps` — sincronización estándar

```bash
# Sincroniza stock, precio, estado a un canal Magento
php artisan mg2:sps --connection=N [--sku=ID]

# En local con PHP 7.4
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan mg2:sps --connection=57 --sku=429492
```

**Endpoint:** `rest/all/V1/products/{sku}` (multi-store).
**Solo actualiza:** qty, price, status. No metadata/SEO.

---

## Comando `mg2:promolibro` — ficha completa

```bash
# Por SKU(s)
php artisan mg2:promolibro --sku=ID,ID2,...

# Por editorial
php artisan mg2:promolibro --manufacturer=259

# Bulk (manual — no en scheduler activo)
php artisan mg2:promolibro --all

# Incremental desde products_tail (activo en scheduler cada 3 min)
php artisan mg2:promolibro --task [--limit=50]
```

**Endpoint:** `rest/V1/products` (NO `/all/V1/...` como sps).
**Categoría Magento fija:** 3 (raíz "Libros") — sin mapeo dinámico.

---

## Lógica GET → POST/PUT (mg2:promolibro)

```
1. GET rest/V1/products/{sku}
   ├── 200 → producto existe → PUT (actualización) — preservar url_key vigente
   └── 404 → no existe → POST (creación)

2. Si responde 200/201 con id → persistir products.magento_id
3. Si 503 → sleep(5) + retry automático
```

**Regla crítica:** en PUT, siempre reenviar el `url_key` vigente (leído del GET) para no romper SEO/indexación. Nunca generarlo de nuevo al actualizar.

---

## Payload completo (mg2:promolibro)

**Campos estándar:**
- `sku`, `name`, `attribute_set_id` (4 default), `price` (redondeado a decena), `status`, `visibility=4`, `type_id=simple`, `weight`
- `stockItem`: qty + is_in_stock desde bodega 1

**Custom attributes críticos:**
- `url_key` — preservar en updates
- `description`, `short_description`, `meta_title`, `meta_keyword`, `meta_description`
- `products_isbn`, `products_subtitle`, `products_pages`, `products_size`
- `products_language` (option_id mapeado), `products_format` (option_id), `products_edition` (option_id desde año)
- `products_keywords`, `products_contributor`, `products_distributor`, `products_coedition`, `products_toc`
- `products_url_image`

Atributos vacíos/nulos se OMITEN del payload.

---

## Mapeos selectores críticos

### Language (products_language → option_id)
| SIIEL | option_id |
|---|---|
| Español | 5 |
| Inglés | 6 |
| Francés | 231 |
| default | 5 |

### Format (products_model → option_id)
| products_model | option_id |
|---|---|
| "libro impreso" | 4 |
| "libro" | 9 |
| "revista" | 81 |
| "gran formato" | 96 |
| "lámina" | 69 |
| "cd" | 127 |
| default | 4 |

### Edition (año → option_id)
Mapa 1970–2027. Valores recientes: 2024=65, 2025=66, 2026=67.

---

## Modelos excluidos de Promolibro

`EXCLUDED_MODELS` por `products.products_model`:
- e-book, Audiolibro, Calendario, e-reader, e-learning, Lámina, Mapa, Pdf, Película, Publicación electrónica
- Variantes con encoding roto: `Publicaciï¿½n electronica`

---

## Integración con UpdateMarkets (orquestador)

`products:sync_markets --market=task` (Kernel, cada 1-3 min) → `UpdateMarkets::actualizarMagento()`.

**Flujo cuando connection=57 (Promolibro) y SIN magento_id:**
1. Artisan call `mg2:promolibro --sku=X` → crea ficha completa
2. Refresca producto → verifica `magento_id` persitido
3. Si falla → marca `products_tail.magento=1` → OMITE mg2:sps (return)
4. Si OK → corre `mg2:sps --connection=57 --sku=X` → marca `magento=2`

**Por qué:** `mg2:sps` falla con 404 si el producto no existe en Magento aún.

---

## Scheduler de Promolibro (Kernel.php)

```php
// ACTIVO — incremental (products_tail, estado=0, tipo=1, manufacturer=259)
$schedule->command('mg2:promolibro --task')->everyThreeMinutes();
// ~1.000 productos/hora, log: storage/logs/mg2/promolibro_sync.log

// COMENTADO — bulk (deshabilitado 2026-05-05 por sobrecarga sobre Magento)
// $schedule->command('mg2:promolibro --all')->hourly();
```

**Regla:** reactivar `--all` solo si hay drift masivo detectado. Usar puntualmente, no como cron permanente.

---

## Archivos clave

| Archivo | Función |
|---|---|
| `app/Console/Commands/Magento2/MGPromolibroFullProduct.php` | Comando `mg2:promolibro` completo |
| `app/Jobs/Magento/SyncPromolibroProductJob.php` | Job wrapper (tries=3, timeout=120, backoff=[30,60,120]) |
| `app/Integrations/Magento/MagentoTwoHandler.php` | Cliente Magento API — `setPromolibroFullProduct`, `getPromolibroProduct`, `postPromolibroProduct`, `putProduct` |
| `app/Console/Commands/Catalog/UpdateMarkets.php` | Orquestador `products:sync_markets` — incluye lógica Promolibro |

---

## Diferencias mg2:sps vs mg2:promolibro

| Aspecto | mg2:sps | mg2:promolibro |
|---|---|---|
| Campos | stock / precio / estado | ficha completa (metadata) |
| Detección existencia | siempre POST | GET → POST/PUT |
| url_key | n/a | preserva en update |
| Bodega especial | 31 (MXN) | 1 |
| Endpoint | rest/all/V1/products | rest/V1/products |
| Categoría | dinámico | fija en 3 |

---

## Gotchas / trampas

- **`--all` no tiene filtro `whereNull('p.magento_id')`** → reprocesa TODOS los activos, no solo nuevos. Por eso el cron usa `--task`.
- **Bodega hardcodeada en código** → si Promolibro migra a otra bodega, buscar `id_warehouse=1` en `MGPromolibroFullProduct`.
- **Categoría fija en 3** → no hay mapeo SIIEL→Magento todavía. Extender `setPromolibroFullProduct` si se necesita árbol específico.
- **Job solo encapsula el comando** — toda la lógica de error vive en el comando, no en el job.
- **`--task` no modifica `products_tail`** → el flag `estado` lo sigue marcando `actualizarTodos`. Decisión consciente para no agregar columna nueva ni tocar otros flujos legacy.
- **Promolibro hook en `actualizarFicha`** → solo cuando `manufacturers_id == 259`. Al DUPLICAR a manufacturer 259 NO se dispara el sync — el producto se sincroniza vía el flujo `mg2:promolibro` aparte.

---

## Debug Magento

```bash
# Ver respuesta real de Magento
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan mg2:promolibro --sku=429492"

# Verificar magento_id de un producto
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT products_id, magento_id FROM products WHERE products_id = XXXX;'"

# Log canal Promolibro
ssh siiel4 "tail -50 /home/siiel/siiel_4/storage/logs/mg2/promolibro_sync.log"
```
