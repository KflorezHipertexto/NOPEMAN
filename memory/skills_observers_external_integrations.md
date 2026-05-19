---
name: skills_observers_external_integrations
description: Patrones para Observers que integran con servicios externos (Amazon, VTEX, ML) — protección de procesos críticos, FK validation, updateOrCreate
type: feedback
originSessionId: cbf61716-a062-4313-a98e-eea2323b74f7
---
## Regla de oro: Observers de integraciones externas NUNCA propagan excepciones

Cuando un Observer dispara código que toca una integración externa (Amazon, VTEX, ML, marketplaces), ese código debe estar aislado en try-catch. Las integraciones son **procesos alternos** y NUNCA deben interrumpir flujos críticos del negocio (facturación, órdenes, inventario).

```php
protected function queueExternalUpdate($id, ...): void
{
    try {
        // código de integración
    } catch (\Exception $e) {
        logger()->error("[Marketplace Observer] " . $e->getMessage());
        // NO re-lanzar — el negocio sigue
    }
}
```

**Why:** En 2026-04-24, un Observer Amazon causó FK violation durante facturación de bodegas. La excepción rompió el INSERT del tail Amazon → rompió la transacción de facturación → la orden no se generó. Hubo que deshabilitar el observer en producción.

**How to apply:** Cualquier Observer que llame jobs, APIs externas, o inserte en tablas con FKs debe estar wrapped. La regla es: **lo que se rompe es el sync externo, NO el flujo del usuario**.

---

## Regla: Validar FKs antes de insertar en tablas con constraints

Si la tabla destino tiene FOREIGN KEY a otra tabla, validar que el valor referenciado existe ANTES de hacer el INSERT.

```php
// Patrón: cargar IDs válidos en una sola query, luego filtrar en PHP
$validIds = Connection::whereIn('id', $candidateIds)->pluck('id')->toArray();

foreach ($records as $record) {
    if (!in_array($record->connection_id, $validIds)) {
        logger()->warning("[FK invalid] connection_id:{$record->connection_id}");
        continue;
    }
    // INSERT seguro
}
```

**Why:** Defensa contra data legacy. La BD puede tener registros con FKs colgantes (ej: `connection_id = 0` o IDs de tablas borradas). El INSERT explota con `SQLSTATE[23000]: foreign key constraint fails`.

**Caso real:** `marketplace_amazon_products.connection_id` tenía valores `0` y `NULL` de cuando el campo no estaba en `$fillable` y MySQL le ponía el default. Al usar esos valores para insertar en `marketplace_amazon_products_tail` (que tiene FK a `connections.id`), la BD rechazaba.

---

## Regla: `updateOrCreate` — el WHERE debe coincidir con la unique constraint

```php
// MAL — busca por (product_id + connection_id) pero la unique constraint es solo (product_id)
AmazonProduct::updateOrCreate(
    ['product_id' => 100, 'connection_id' => 31],  // WHERE no encuentra
    [...]
);
// → No encuentra → trata de INSERT → falla con duplicate key (product_id=100 ya existe)

// CORRECTO — el WHERE coincide con la unique constraint
AmazonProduct::updateOrCreate(
    ['product_id' => 100],   // WHERE matches unique key
    ['connection_id' => 31, ...]   // estos son los datos a actualizar
);
```

**Why:** `updateOrCreate(WHERE, DATA)` hace `SELECT ... WHERE` con la primera array, si no encuentra hace INSERT con merge de los dos. Si la WHERE no coincide con la unique constraint, encuentra cero filas y trata de INSERT, que viola el unique.

**How to apply:** Antes de escribir un `updateOrCreate`, mirar `SHOW CREATE TABLE` para ver la unique constraint exacta. La primera array del `updateOrCreate` debe ser exactamente esos campos.

---

## Regla: Observer dispara solo si la entidad target ya está registrada

Para evitar disparar updates de productos que NO están en el marketplace:

```php
protected function queueAmazonUpdate(int $productId, ...): void
{
    // Verificar registro existe ANTES de encolar
    $records = MarketplaceProduct::where('product_id', $productId)
        ->whereNotNull('connection_id')
        ->where('connection_id', '>', 0)  // excluir 0 además de NULL
        ->get();

    if ($records->isEmpty()) return;  // producto no está en el marketplace, salir
    ...
}
```

**Why:** Si un producto NO está registrado en Amazon, no hay nada que actualizar. Encolarlo solo genera ruido y pueden ocurrir FK errors si la data está sucia.

**Filtros importantes:** `IS NULL` no excluye `0`. Para columnas `BIGINT UNSIGNED NOT NULL`, MySQL pone 0 como default → siempre filtrar `> 0` además de `whereNotNull`.

---

## Regla: Observers usan UPSERT (`updateOrCreate`) NO `create`

```php
// MAL — falla si ya existe en el tail
AmazonProductTail::create([...]);  // duplicate key error

// CORRECTO — idempotente
AmazonProductTail::updateOrCreate(
    ['product_id' => $id, 'connection_id' => $cid, 'type' => 'stock'],  // identity
    ['product_id' => $id, 'connection_id' => $cid, 'type' => 'stock']
);
```

**Why:** Un Observer puede dispararse múltiples veces para el mismo producto (varios cambios en pocos segundos). El upsert garantiza que no hay duplicados en la cola — si ya está, no pasa nada.

---

## Regla: Diagnóstico post-acción — getListingsItem (Amazon) o equivalente

Después de mandar un cambio a Amazon (patchListingsItem), llamar `getListingsItem` para verificar el estado real:

```php
$result = $api->patchListingsItem(...);
if ($result['status'] === 'ACCEPTED') {
    // No es suficiente — verificar que el listing realmente cambió
    $listing = $this->handler->getListingsItem($sku);
    if ($listing === null) {
        // No hay oferta activa — el patch no tendrá efecto
        // Re-encolar como type='create'
    } elseif (in_array('BUYABLE', $listing['status'])) {
        // OK
    } else {
        // DISCOVERABLE solamente — el cambio no será visible hasta activarlo
    }
}
```

**Why:** `ACCEPTED` solo significa "Amazon recibió la petición y pasó validación inicial". NO significa "el cambio se aplicó". El `getListingsItem` post-patch es la única forma de saber qué pasó realmente.

**Aplica a:** Cualquier API asíncrona o eventually-consistent (Amazon SP-API, MercadoLibre, VTEX en algunos casos). Después de un write, hacer un read de verificación.

---

## Regla: Decisión arquitectural batch vs individual — escoger uno

Cuando una API ofrece tanto individual (síncrono) como batch (asíncrono via feeds), escoger SOLO UNO según volumen:

| Volumen estimado | Mecanismo | Razón |
|---|---|---|
| < 1.000 cambios/día | Individual síncrono | Simple, respuesta inmediata, sin polling |
| > 5.000 cambios/día | Batch via feed | Eficiencia API, dentro de rate limits |
| 1.000-5.000 cambios/día | Depende del rate limit del API | Hacer cuentas |

**Why:** Tener ambos mecanismos en paralelo causa duplicación. Si el scheduler corre `manage_products_tail --action=price` Y `process_tail --action=price` al mismo tiempo, ambos leen la misma cola — el primero gana y el otro encuentra vacío. Es código muerto.

**SIIEL eligió:** SOLO Listings Items API individual (5 req/seg = 300/min sobra para el volumen actual de la librería). El código batch (`CheckTail`, `ManageFeeds`) queda como dead code por si crece el volumen.

---

## Regla: Multi-cuenta automático — leer connection_id de la tabla del producto

Para soportar múltiples cuentas del mismo marketplace (ej: Amazon US + Amazon CA), el Observer NO debe hardcodear el `connection_id`. Debe leerlo de la tabla del producto:

```php
$amazonRecords = AmazonProductEntity::where('product_id', $productId)->get();
foreach ($amazonRecords as $record) {
    // Si el producto está en US (id=31) y CA (id=32), itera sobre ambos
    AmazonProductTail::updateOrCreate(
        ['product_id' => $productId, 'connection_id' => $record->connection_id, 'type' => 'stock'],
        [...]
    );
}
```

**Why:** Hace al sistema multi-cuenta sin código adicional. Un producto solo se actualiza en las cuentas donde realmente fue listado.

---

## Anti-pattern: Verificación de existencia ANTES del UPSERT

```php
// MAL — race condition + query extra inútil
if (!Tail::where('product_id', $id)->exists()) {
    Tail::create([...]);
}

// CORRECTO — un solo statement, idempotente
Tail::updateOrCreate(['product_id' => $id], [...]);
```

**Why:** El `if (!exists)` introduce race condition (otro proceso puede insertar entre el SELECT y el INSERT). Y es una query extra. `updateOrCreate` lo resuelve atómicamente con el unique index.

---

## Regla: Antes de implementar Observers PHP, verificar mecanismos legacy en BD

**Buscar en este orden:**
1. Triggers MySQL: `SHOW TRIGGERS FROM siiel_4 WHERE Event_object_table = 'X'`
2. Comandos artisan que consumen tablas intermedias (ej: `products_tail`, `*_tail`)
3. Otros Observers, Listeners, Jobs que tocan la misma tabla destino

**Why:** SIIEL tiene un sistema legacy donde:
- Triggers MySQL pueblan `siiel_4.products_tail` (tabla maestra con columnas vtex/amazon/falabella/linio/mlb)
- `products:sync_markets` (`UpdateMarkets.php`) la consume cada 1-3 min y dispatch a cada marketplace
- Para Amazon, llama `actualizarAmazon()` que inserta en `marketplace_amazon_products_tail`

Si implementás un Observer PHP que también inserta en la misma tabla destino → duplicación funcional.
Caso real (2026-04-30): Observers Amazon causaban inserts duplicados en `marketplace_amazon_products_tail` además de los del legacy → tuvieron que comentarse.

**How to apply:**
- Si el legacy ya hace lo que necesitás → NO duplicar con Observer PHP
- Si el legacy tiene bugs/limitaciones → reemplazar completamente, no convivir
- Si necesitás algo que el legacy no hace (ej: trigger en tabla diferente) → Observer PHP solo para esa parte

---

## Patrón de log para debugging de observers

Siempre incluir en el log:
- Nombre del Observer + acción
- ID de la entidad afectada
- ID de las entidades relacionadas (connection_id, etc.)
- Mensaje del error

```php
logger()->error("[Amazon Observer WarehouseProducts] product_id:{$productId} connection_id:{$connId} — " . $e->getMessage());
```

**Why:** Cuando algo falla en producción, el log es la única pista. Sin contexto (qué producto, qué cuenta), no se puede reproducir ni diagnosticar.

**Aplica:** A cualquier Observer/Job/Listener que toque integraciones. El prefijo `[X Observer]` permite filtrar fácilmente con `grep`.
