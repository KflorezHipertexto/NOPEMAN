---
name: Skills API REST en SIIEL_4
description: Patrones para exponer endpoints API en SIIEL_4 (middleware auth.basic.once, response format, archivos S3 ucl_reports, throttle global 60/min y cómo saltarlo por ruta)
type: feedback
originSessionId: 0792356f-36f3-44e7-8f3d-2e525ded32ae
---
# Patrones para API REST en SIIEL_4

SIIEL_4 tiene infra de API lista en `routes/api.php`. Cuando haya que exponer datos a otro sistema (SPSA, n8n, VTEX), seguir estos patrones.

## Regla 1 — Estructura de archivos
```
app/Http/Controllers/Api/XxxApiController.php
app/Http/Requests/Api/Xxx/ListRequest.php
app/Http/Requests/Api/Xxx/UpdateRequest.php
app/Http/Resources/XxxResource.php
app/Services/XxxService.php       (opcional — extraer lógica compleja)
```

**Referencia viva:** `Api\OrderTrackingController` (tracking) y `Api\VtexInvoiceController` (push). Estudiarlos antes de empezar uno nuevo.

**Why:** consistencia con lo que ya hay; facilita code review.

## Regla 2 — Middleware auth.basic.once
Montar endpoints bajo `Route::group(['middleware' => ['auth.basic.once']], ...)` en `routes/api.php`. La credencial se valida contra `users` de siiel_4.

**Why:** patrón ya establecido (endpoint `/api/test` lo usa). Evita inventar auth custom.

**How to apply:** crear un user tipo "integración" (ej. `spsa`) con password fuerte; pasárselo al otro sistema como env var.

## Regla 3 — Formato de respuesta estándar
```json
{"success": true|false, "message": "texto legible", "data": ...}
```
Códigos: 200 éxito, 404 no encontrado, 422 validación, 500 error interno.

**Why:** todos los controllers API existentes usan este shape. Clientes como SPSA parsean una sola forma.

**How to apply:** usar `response()->json([...], 200)` siempre con estos 3 campos.

## Regla 4 — Subida de archivos → disk ucl_reports (S3)
El disk `ucl_reports` (config/filesystems.php:380) apunta a S3 `siiel_4/ucl_reports/` — es público y ya está en uso para facturas de editorial, contenido digital, etc.

```php
Storage::disk('ucl_reports')->put($nombre, file_get_contents($file));
```

**Why:** compartir archivos entre siiel_4 y otros sistemas. Si el otro sistema escribe en su propio storage, siiel_4 no puede descargar. La API acepta el archivo por multipart y lo centraliza en S3.

**How to apply:** en endpoints tipo `POST /xxx/{id}/factura`, aceptar `archivo` como file upload, guardarlo en `ucl_reports` con `uniqid()`, y guardar solo el nombre en la BD.

## Regla 5 — FormRequest con authorize() = true
Los FormRequest de la API tienen `authorize() { return true; }` porque el middleware `auth.basic.once` ya valida identidad. La autorización granular se hace en controller si hace falta.

**Why:** separar auth (middleware) de validación (FormRequest) evita doble lógica.

## Regla 6 — Resources para mapear BD → JSON
Usar `JsonResource` (no `toArray()` manual en controller). Es donde se aplican transformaciones: `estado_label`, joins de `manufacturers`, casts a `(float)`/`(int)`, y sobre todo `mb_convert_encoding` si los datos vienen de siiel_3 (latin1).

**Why:** el controller queda limpio; cambiar el shape del JSON no toca lógica de negocio.

## Regla 7 — Documentar en el plan de Nopeman antes de codear
Antes de crear endpoints, escribir el contrato en `proyectos/<modulo>/api-xxx.md` con: método, path, query params, body, respuestas de éxito y error. Después codear. Así queda documentación viva + contrato negociable con el cliente del API.

**Why:** evita repetir refactors cuando el cliente descubre que faltaba un campo.

## Regla 8 — Resolver código de editorial desde SPSA
SPSA envía `providers.code` que es idéntico a `manufacturers.code`. La resolución correcta es:

```php
$manufacturer = Manufacturer::where('code', trim($code))->first();
// $manufacturer->id → usar como foreign key en orders_ibd.idEditorial
```

`dian_resolutions.prefix` es un valor DIFERENTE (ej. `'PAND'` para `manufacturers.code = 'UAND'`). No mezclarlo como clave de lookup desde SPSA — causó un 500 en producción el 2026-04-22.

**How to apply:** query directo a `manufacturers.code`, sin joins a `dian_resolutions`.

## Regla 9 — Consumir desde SPSA
SPSA ya tiene Guzzle. Config en `config/services.php`:
```php
'siiel4' => [
    'base_url' => env('SIIEL4_API_URL'),
    'user'     => env('SIIEL4_API_USER'),
    'pass'     => env('SIIEL4_API_PASS'),
],
```
Cliente Guzzle con `'auth' => [user, pass]` y `'base_uri' => config('services.siiel4.base_url')`.

**Why:** un solo lugar de config, no creds hardcoded en Livewire.

**How to apply:** siempre que SPSA consuma siiel_4 vía API, partir de `config('services.siiel4.*')`.

## Regla 10 — Throttle global del grupo `api` y cómo saltarlo por ruta
Toda ruta declarada en `routes/api.php` hereda `throttle:60,1` del middlewareGroup `api` (definido en `app/Http/Kernel.php`). Eso significa **60 req/min por IP**. Integraciones B2B que disparan 1 request por registro (SIMEH, n8n, etc.) revientan en 429 al pasar 60 productos/minuto en la misma ventana.

**Síntoma típico:** el cliente reporta `cURL HTTP_CODE ERROR: 429` y al reintentar el mismo SKU pasa sin tocar nada — confirma que es throttle, no bug funcional.

**Fix por ruta** (Laravel 7 — verificado contra `Router::gatherRouteMiddleware()`):
```php
Route::post('mi/endpoint/integracion', 'XController@x')
    ->withoutMiddleware('throttle:60,1');
```
El string debe coincidir EXACTO con el del middlewareGroup. Funciona porque `gatherRouteMiddleware` resuelve excluidos y activos por el mismo `MiddlewareNameResolver` y compara con `in_array(..., true)`.

**Variante con cap más alto** (cuando no quieres remover por completo):
```php
->withoutMiddleware('throttle:60,1')->middleware('throttle:600,1')
```

**Why:** Laravel no permite "subir" el throttle de un grupo solo para una ruta — hay que primero excluirlo y luego declarar uno nuevo.

**How to apply:** ante un 429 sospechoso en una ruta API de SIIEL_4, lo primero es revisar `Kernel::$middlewareGroups['api']` y aplicar `withoutMiddleware` en la ruta puntual. NO subir el throttle global del grupo (afectaría a todas las rutas).

**Bug fijo 2026-04-28:** endpoint `POST /api/recibir/siiel/simeh` (`Catalog\ProductsController::recibirDatosSimeh`) recibía lotes de SIMEH que pasaban de 60 productos/min → 429 en SIMEH. Fix: `withoutMiddleware('throttle:60,1')` en la ruta. Endpoint sigue **sin auth** (no está en grupo `auth.basic.once`) — pendiente reforzar.
