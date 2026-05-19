---
name: feedback_amazon_spapi_patterns
description: Patrones aprendidos integración Amazon SP-API SIIEL — errores, soluciones, reglas de implementación
type: feedback
originSessionId: cbf61716-a062-4313-a98e-eea2323b74f7
---
## Regla: productType = 'PRODUCT' para patches de oferta

**NUNCA** usar 'BOOK', 'BOOKS' u otras categorías en `patchListingsItem` para precio/stock/imagen.
Usar siempre `'PRODUCT'` — es el tipo genérico que Amazon acepta para operaciones de oferta en ASINs existentes.

**Why:** Amazon retorna `INVALID: The Amazon product type specified is invalid or not supported` con tipos de categoría.
**How to apply:** En todo `patchListingsItem` y en `JSON_LISTINGS_FEED` PATCH messages → productType = 'PRODUCT'.

---

## Regla: ACCEPTED ≠ cambio aplicado — siempre verificar con getListingsItem

Después de recibir `ACCEPTED` en `patchListingsItem`, llamar `getListingsItem` para confirmar:
1. Que el SKU tiene listing activo (si retorna null → no hay oferta para actualizar)
2. El estado del listing (BUYABLE/DISCOVERABLE)
3. Issues activos que puedan bloquear el cambio

**Why:** `ACCEPTED` solo significa validación pasó y entró a la cola. No garantiza que el cambio se aplique.
**Casos donde ACCEPTED no produce cambio:**
- SKU no tiene listing activo en ese marketplace (getListingsItem retorna null)
- Precio por debajo del mínimo configurado → issue "below your minimum price threshold"
- Listing en DISCOVERABLE (precio no visible en Amazon.com hasta que sea BUYABLE)

---

## Regla: Stock se actualiza en DISCOVERABLE, precio requiere BUYABLE para ser visible

El stock se escribe directamente en el sistema de inventario → aparece en Seller Central aunque el listing sea DISCOVERABLE.
El precio en Amazon.com solo es visible cuando el listing está en estado BUYABLE.

**Why:** Amazon procesa inventario y oferta por separados. Stock es logístico, precio es comercial.
**How to apply:** Si stock actualizó pero precio no → verificar estado del listing con getListingsItem.

---

## Regla: Acción 'offer' — siempre enviar precio + stock juntos

Para productos activos, usar `--action=offer` que envía ambos patches en una sola llamada.
Esto activa listados DISCOVERABLE (que necesitan precio + stock para pasar a BUYABLE).

**Why:** Amazon necesita precio válido + stock > 0 para activar una oferta. Enviarlos por separado puede dejar el listing en estado intermedio.
**How to apply:** Scheduler → usar `amazon:manage_products_tail --action=offer` en lugar de price + stock separados.

---

## Regla: "below your minimum price threshold" → no tocar código, ajustar en Amazon

Cuando el issue dice "Your selling price is below your minimum price threshold":
1. El código es correcto, el precio fue enviado
2. El problema es que Amazon tiene un precio mínimo > precio calculado
3. Fix: Seller Central → Pricing → Manage Pricing → bajar el mínimo para ese ASIN

Si el precio calculado parece correcto pero sigue siendo bajo, reducir `decrementUsd` en AmazonProduct de 0.4 a 0.15-0.25.

**Why:** decrementUsd=0.4 aplica 40% de descuento sobre la TRM, lo que puede resultar en precios muy bajos para el mercado US.

---

## Regla: Bug TRM retry — $counter pasado como $provider

En `CurrencyHelper.php::getTRM()`, la línea original `$this->getTRM($from, $to, $counter++)` pasaba el contador como provider → llamaba `callTRM0()` que no existe.

Fix aplicado:
```php
if (!$trm && $counter < 3) {
    sleep(10);
    return $this->getTRM($from, $to, $provider, $counter + 1);
}
```

**Why:** Bug en el código original — argumento positional mal asignado. El provider debe mantenerse en el retry.

---

## Regla: Diagnóstico en capas antes de cambiar código

Cuando algo falla en Amazon, seguir siempre este orden ANTES de tocar código:

1. ¿Funciona `getMarketplaceParticipations`? → si no = credenciales
2. ¿Funciona `CatalogApi::searchCatalogItems` con ISBN? → si no = firma del método
3. ¿Funciona `createFeedDocument`? → si no = LWA scope
4. ¿El 403 en createFeed tiene `x-amzn-ErrorType` ausente y `details:""`? → restricción de cuenta, no de código
5. Verificar en Seller Central si hay mensajes de restricción de cuenta ANTES de cambiar código

**Why:** En esta integración, múltiples 403 que parecían bugs de código eran en realidad:
- Feed types deprecados por Amazon (removidos jul-2025)
- Restricción temporal de cuenta por ASIN masivos
- Precio mínimo no configurado correctamente

---

## Regla: Debug mode NO funciona en Windows/CLI

`$this->config->setDebug(true)` en jlevers SDK + Windows + PHP-CLI = crash con
`curl_setopt_array(): cannot represent a stream of type Output as STDIO FILE*`

Para diagnóstico usar siempre:
```php
} catch (\SellingPartnerApi\ApiException $e) {
    $headers = $e->getResponseHeaders();
    fwrite(STDERR, json_encode($headers));
    throw $e;
}
```

---

## Regla: Listado de señales de 403

| `x-amzn-ErrorType` | `details` | Causa |
|---|---|---|
| Ausente | `""` vacío | Restricción de cuenta o feed type deprecated |
| `Unauthorized` | texto | Rol no aprobado en developer profile |
| Ausente + body `{"message":"Forbidden"}` | — | IAM policy en API Gateway |
| N/A — body `INVALID + productType invalid` | — | productType incorrecto en Listings API |

---

## Regla: Observers Amazon NUNCA deben propagar excepciones a procesos de negocio

Cualquier código Amazon en Observers debe estar en try-catch que capture todo y SOLO loguee.
Amazon es un proceso alterno — NUNCA debe interrumpir facturación, órdenes, ni cualquier flujo crítico.

```php
protected function queueAmazonUpdate(...): void
{
    try {
        // código Amazon
    } catch (\Exception $e) {
        logger()->error("[Amazon Observer] " . $e->getMessage());
        // NO re-lanzar
    }
}
```

**Why:** En 2026-04-24, el Observer causó FK constraint violations en producción durante facturación de bodegas.
La excepción no estaba capturada y rompió el proceso de facturación. Se tuvo que deshabilitar completamente.

---

## Regla: Antes de insertar en marketplace_amazon_products_tail validar connection_id

La tabla `marketplace_amazon_products_tail` tiene FK:
- `product_id → products.products_id`
- `connection_id → connections.id`

Siempre verificar que `connection_id` existe en `connections` antes de insertar.
Registros legacy en `marketplace_amazon_products` pueden tener `connection_id` inválidos.

```sql
-- Diagnosticar:
SELECT product_id, connection_id FROM marketplace_amazon_products
WHERE connection_id IS NOT NULL AND connection_id NOT IN (SELECT id FROM connections);

-- Corregir (asignar connection_id=31 = Amazon US):
UPDATE marketplace_amazon_products SET connection_id = 31
WHERE connection_id IS NOT NULL AND connection_id NOT IN (SELECT id FROM connections);
```

**Why:** Causa directa del FK error en producción. Los observers leen `connection_id` de `marketplace_amazon_products`
y si ese ID no existe en `connections`, el INSERT en el tail falla con FK violation.

---

## Regla: AmazonDocument.feed() relación incorrecta en Entity

`AmazonDocument::feed()` usa `belongsTo` pero debería ser `hasOne` (el documento tiene UN feed, no pertenece a él).
No corregir sin migración — puede romper código existente que lo usa workaround.

**Why:** Relación legacy incorrecta pero funcional. Se crea el feed con `$document->feed()->create($data)` que funciona aunque el tipo de relación esté mal.
