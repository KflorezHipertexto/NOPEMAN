# Pattern — Debugging de APIs externas

## PURPOSE

Flujo sistemático para diagnosticar fallos en integraciones con APIs externas (Amazon SP-API, VTEX, Graph API, Magento).

## FLOW — Diagnóstico en capas

**Regla:** nunca cambiar código sin completar el diagnóstico. El problema suele ser de permisos/config, no de código.

```
1. ¿Funciona la autenticación?
   → Endpoint más simple (getMarketplaceParticipations, /users/me)
   → Si 401/403 → credenciales o scopes

2. ¿El método tiene la firma correcta?
   → Verificar versión del SDK y parámetros posicionales
   → Caso real: CatalogApi v2020-12-01 tiene firma diferente a v0

3. ¿La API retorna JSON?
   → is_null(json_decode($response)) → API retornó texto plano
   → Siempre verificar null antes de comparar strings

4. ¿El error es de código o de cuenta/permisos?
   → Revisar headers de error (x-amzn-ErrorType, x-ms-error-code)
   → Caso Amazon: 403 sin ErrorType → feed type deprecated o restricción de cuenta
   → Antes de cambiar código → verificar en el panel del marketplace

5. ¿La operación asíncrona se aplicó?
   → Hacer GET de verificación post-write
   → Amazon: getListingsItem post-patchListingsItem
   → No confiar en ACCEPTED como confirmación final
```

## COMMON FAILURES

| Síntoma | Causa típica | Fix |
|---|---|---|
| `json_decode` retorna null | API retornó texto plano, no JSON | `is_null($r) \|\| $r == "expected string"` |
| 429 en integración batch | Throttle de Laravel (60/min por IP) | `withoutMiddleware('throttle:60,1')` |
| ACCEPTED sin efecto | Listing DISCOVERABLE | getListingsItem → usar `--action=offer` |
| `InefficientFilter 400` (Graph) | `$filter + $orderby` juntos | Quitar `$orderby`, filtrar en PHP |
| `contentBytes` vacío (Graph) | `$select` excluye ese campo | Quitar `$select` completo |
| 403 sin body (Amazon) | Feed type deprecated jul-2025 | Migrar a Listings Items API |
| `Call to null->getBody()` | Timeout sin response (SDK bug) | `catch (\Throwable)` en lugar de `\Exception` |

## ANTI-PATTERNS

- Cambiar código antes de diagnosticar el error de autenticación/permisos
- Asumir que `ACCEPTED` = cambio aplicado en sistemas eventually-consistent
- `$filter + $orderby` combinados en Graph `/messages`
- `setDebug(true)` en Windows/CLI con jlevers SDK — crash curl

## CHECKLIST

```
[ ] ¿Funciona el endpoint más simple de la API?
[ ] ¿Es null el json_decode? → texto plano
[ ] ¿Es 403 con detalle vacío? → permisos de cuenta, no de código
[ ] ¿Es 429? → throttle Laravel, no la API externa
[ ] Post-write: hacer GET de verificación
[ ] Log tiene: nombre del servicio + entity_id + mensaje de error
```
