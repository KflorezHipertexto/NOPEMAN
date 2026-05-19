---
name: VTEX Integration — Patrones, reglas y bugs conocidos
description: Conocimiento técnico del módulo VTEX de SIIEL_4: flujo de sincronización, reglas críticas de negocio y bugs resueltos
type: project
originSessionId: 5f62a7da-285d-4570-9082-51341459e4c4
---
## Regla crítica de negocio
**El LinkId (URL del producto en VTEX) NUNCA se modifica en una actualización.**
Cambiar el LinkId rompe URLs existentes, afecta SEO y puede impactar ventas activas.
- `updateProduct` solo envía `LinkId` si VTEX ya tiene uno registrado (para preservarlo)
- `createProduct` sí genera y reintenta con LinkId nuevo si hay conflicto

## Comando de sincronización
```bash
# Sincronizar un SKU específico
php artisan vtex:sps --connection=1 --sku={products_id}

# En local con PHP 7.4
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan vtex:sps --connection=1 --sku=429492
```

## Archivos clave del módulo
| Archivo | Responsabilidad |
|---|---|
| `app/Console/Commands/Marketplace/Vtex/VtexStockPriceStatus.php` | Comando artisan — orquesta el flujo completo |
| `app/Integrations/Vtex/VtexHandler.php` | Handler VTEX — todas las llamadas a la API |

## Flujo de sincronización (vtex:sps)
```
getProductVtex(id)
  ├── null o "Product not found..." → createProduct() → $productIdVtex = products_id
  ├── ->Id existe              → $productIdVtex = products_id
  ├── "same RefId with Product Id X" → $productIdVtex = X (extraído con regex)
  └── "Product already created with this id" → $productIdVtex = products_id

getSkuByRefId(id)
  └── null → crearSkuVtexNew($product, $productIdVtex)

setInventory() | setPrices() | updateProduct() | updateSKU() | actualizarProductFormat() | setSpecifications() | createImage()
```

## executeRequest vs executeRequestOtro
| | `executeRequest` | `executeRequestOtro` |
|---|---|---|
| CURLOPT_RETURNTRANSFER | Depende de startConnection | Siempre true |
| Retorno éxito | JSON string crudo | `['id'=>..., 'vtex'=>true]` si tiene Id |
| Retorno error | String o false | Body string o false |
| Headers en respuesta | Solo si $return_headers | Solo si $return_headers |
| Limpia nulls del payload | No | Sí (unset nulls) |
| Debug automático | No | Sí, si error/vacío |

## Patrón json_decode y null — trampa frecuente
`getProductVtex()` y similares hacen `json_decode($this->executeRequest(...))`.
Si VTEX responde con **texto plano** (no JSON), `json_decode` retorna `null`.
**Nunca comparar directamente el resultado con un string sin verificar null primero:**
```php
// ❌ Mal
if ($vtex_product_existe == "Product not found...") { ... }

// ✅ Bien
if (is_null($vtex_product_existe) || $vtex_product_existe == "Product not found...") { ... }
```

## Manejo de LinkId en createProduct
El slug se genera como `$linkidAux = url_slug($linkId)`.
Si VTEX rechaza por conflicto de LinkId, se reintenta con `$linkidAux . "-" . $i`.
Al crear exitosamente, se guarda `url_vtex` en `warehouse_products`.
La validación local de `url_vtex` en BD es previa — pero puede fallar si BD local no está sincronizada con VTEX.

## Campo url_vtex en warehouse_products
- Guarda la URL (LinkId) del producto en VTEX
- Se actualiza en `createProduct` al éxito
- Se lee en `updateProduct` para preservar la URL existente
- Consulta: `SELECT products_id, url_vtex FROM warehouse_products WHERE products_id = X AND id_warehouse = 1`

## Debug útil en producción
```bash
# Ver respuesta real de VTEX para un producto
ssh siiel4 "cd /home/siiel/siiel_4 && php artisan vtex:sps --connection=1 --sku=XXXX"

# Ver errores Laravel en tiempo real
ssh siiel4 "tail -f /home/siiel/siiel_4/storage/logs/laravel.log"

# Verificar url_vtex de un producto en BD
ssh siiel4 "mysql -u sebastian -p'PASS' siiel_4 -e 'SELECT products_id, url_vtex FROM warehouse_products WHERE products_id = XXXX AND id_warehouse = 1;'"
```

## var_dump de debug preexistente
`crearSkuVtexNew` en VtexHandler.php línea ~1002 tiene un `var_dump($vtex_sku)` de debug.
`bool(false)` = createSKU falló (curl error o VTEX rechazó).
No es un bug nuevo — es código de debug que debería limpiarse en algún momento.

## Bugs resueltos (commits)
| Commit | Archivo | Bug |
|---|---|---|
| `64a091d` | VtexStockPriceStatus.php | null comparison en getProductVtex, $errorMessage indefinida, $productIdVtex sin guard |
| `aa80a5f` | VtexHandler.php | createProduct: $linkId→$linkidAux en reintento, url_vtex sin guardar; updateProduct: LinkId nunca se modifica |
