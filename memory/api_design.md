---
name: API REST — Diseño y contratos (SIIEL_4)
description: Patrones de diseño de endpoints REST en SIIEL_4: estructura, auth, response format, S3, throttle, FormRequests, Resources y contratos documentados
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# API REST — Patrones SIIEL_4

---

## Estructura de archivos para un nuevo endpoint

```
app/Http/Controllers/Api/XxxApiController.php
app/Http/Requests/Api/Xxx/ListRequest.php
app/Http/Requests/Api/Xxx/UpdateRequest.php
app/Http/Resources/XxxResource.php
app/Services/XxxService.php       (opcional — lógica compleja)
```

**Referencias vivas:** `Api\OrderTrackingController` (tracking) y `Api\VtexInvoiceController` (push). Estudiar antes de crear uno nuevo.

---

## Middleware y autenticación

```php
// En routes/api.php
Route::group(['middleware' => ['auth.basic.once']], function () {
    Route::get('xxx/list', 'Api\XxxApiController@index');
    Route::post('xxx/{id}/update', 'Api\XxxApiController@update');
});
```

**`auth.basic.once`** valida credenciales contra `users` de siiel_4. Es el patrón establecido — no inventar auth custom.

**Usuario de integración:** crear un user tipo "integración" (ej. `spsa`) con password fuerte en BD. Las credenciales se pasan al sistema consumidor como env vars.

---

## Formato de respuesta estándar

```json
{
    "success": true,
    "message": "Texto legible para el cliente",
    "data": { ... }
}
```

```php
// Éxito
return response()->json(['success' => true, 'message' => 'OK', 'data' => $data], 200);

// No encontrado
return response()->json(['success' => false, 'message' => 'No encontrado', 'data' => null], 404);

// Error de validación
return response()->json(['success' => false, 'message' => 'Datos inválidos', 'data' => $errors], 422);

// Error interno
return response()->json(['success' => false, 'message' => 'Error interno', 'data' => null], 500);
```

**Excepción legacy:** SIMEH usa shape distinto (`error/mssg/id`). No "arreglar" ese endpoint — SIMEH tiene su parser hardcodeado.

---

## Subida de archivos → S3 `ucl_reports`

```php
// Disk ucl_reports en config/filesystems.php
// Apunta a S3 siiel_4/ucl_reports/ — público, ya en uso

// En el endpoint
$archivo = $request->file('archivo');
$nombre = 'facturas-' . uniqid() . '.' . $archivo->getClientOriginalExtension();
Storage::disk('ucl_reports')->put($nombre, file_get_contents($archivo->getRealPath()));
// Guardar solo $nombre en BD — la URL completa se construye desde el disk
```

**Por qué:** compartir archivos entre SIIEL_4 y SPSA/otros sistemas. Si cada uno escribe en su propio storage, el otro no puede leer.

---

## FormRequest — autorización y validación

```php
class UpdateOrdersIbdRequest extends FormRequest
{
    public function authorize(): bool
    {
        return true; // auth.basic.once ya validó identidad
    }

    public function rules(): array
    {
        $reset = (int) $this->input('estado') === 1;
        return [
            'factura'        => $reset ? 'nullable|string|max:100'  : 'required|string|max:100',
            'valor_factura'  => $reset ? 'nullable|numeric|min:0'   : 'required|numeric|min:0',
            'estado'         => 'required|integer|in:1,2,3',
            'archivo'        => 'nullable|file|mimes:pdf|max:10240',
        ];
    }
}
```

**Nota:** `authorize() { return true; }` en todos los FormRequests API — el middleware ya valida.

---

## Resources (JsonResource)

```php
class OrdersIbdResource extends JsonResource
{
    public function toArray($request): array
    {
        return [
            'id'             => $this->id,
            'estado_label'   => $this->getEstadoLabel(),
            'valor_total'    => (float) $this->valor_total,
            'fecha_inicial'  => $this->fecha_inicial?->format('Y-m-d'),
            'editorial_code' => $this->editorial?->code,
            // mb_convert_encoding para datos de siiel_3 (latin1)
        ];
    }
}
```

**Por qué:** el controller queda limpio, cambiar el shape del JSON no toca lógica de negocio.

---

## Throttle — bypass por ruta

El grupo `api` en `Kernel::$middlewareGroups` incluye `throttle:60,1` (60 req/min por IP). Integraciones B2B pueden reventar este límite.

```php
// Bypass completo para integración de alta frecuencia
Route::post('recibir/siiel/simeh', 'Catalog\ProductsController@recibirDatosSimeh')
    ->withoutMiddleware('throttle:60,1');

// Cap más alto (no eliminar del todo)
Route::post('endpoint/b2b', 'Controller@method')
    ->withoutMiddleware('throttle:60,1')
    ->middleware('throttle:600,1');
```

**Por qué:** Laravel no permite "subir" el throttle de un grupo — hay que excluirlo y declarar uno nuevo.

**Síntoma:** cliente reporta 429 → reintenta el mismo SKU → funciona → es throttle, no bug funcional.

---

## Contrato IBD — endpoint principal

### `GET /api/orders-ibd`
Parámetros: `editorial_code`, `fecha_inicial`, `fecha_final`, `estado`

### `GET /api/orders-ibd/{id}/detail`
Retorna detalle del corte (`orders_ibd_detaill` — con doble l, typo oficial).

### `POST /api/orders-ibd/{id}/factura` (multipart)

**Validation condicional por estado:**
```php
$reset = (int) $this->input('estado') === 1;
[
    'factura'        => $reset ? 'nullable|string' : 'required|string',
    'valor_factura'  => $reset ? 'nullable|numeric' : 'required|numeric',
    'fecha_emision'  => $reset ? 'nullable|date' : 'required|date',
    'fecha_recibido' => $reset ? 'nullable|date' : 'required|date',
    'estado'         => 'required|integer|in:1,2,3',
    'archivo'        => 'nullable|file|mimes:pdf|max:10240',
]
```

**Semántica de estado:**
| Estado | Acción |
|---|---|
| 1 | Reset — limpia todos los campos, ignora archivo |
| 2 | Facturado — llena campos, sube PDF a S3 |
| 3 | Rechazado |

---

## Cómo consumir desde SPSA (Guzzle)

```php
// config/services.php en SPSA
'siiel4' => [
    'base_url' => env('SIIEL4_API_URL'),
    'user'     => env('SIIEL4_API_USER'),
    'pass'     => env('SIIEL4_API_PASS'),
],

// Cliente Guzzle
$client = new Client([
    'base_uri' => config('services.siiel4.base_url'),
    'auth'     => [config('services.siiel4.user'), config('services.siiel4.pass')],
    'timeout'  => 30,
]);

// POST multipart con archivo
$response = $client->post("api/orders-ibd/{$idCorte}/factura", [
    'multipart' => [
        ['name' => 'estado',        'contents' => 2],
        ['name' => 'factura',       'contents' => $numeroFactura],
        ['name' => 'valor_factura', 'contents' => $valor],
        ['name' => 'fecha_emision', 'contents' => $fecha->format('Y-m-d H:i:s')],
        ['name' => 'archivo',
         'contents' => fopen($pdf->getRealPath(), 'r'),
         'filename' => $pdf->getClientOriginalName()],
    ],
]);
```

---

## Resolución de editorial desde SPSA

```php
// providers.code == manufacturers.code (mismo valor verificado)
$manufacturer = Manufacturer::where('code', trim($providerCode))->first();
// $manufacturer->id → usar para FK en orders_ibd.idEditorial

// NUNCA usar dian_resolutions.prefix como clave de búsqueda desde SPSA
// 'PAND' (prefix DIAN) ≠ 'UAND' (code manufacturer) → 500 en producción
```

---

## Endpoints conocidos en SIIEL_4

| Método | Ruta | Controller | Auth |
|---|---|---|---|
| GET | `/api/orders-ibd` | `Api\OrdersIbdController` | basic.once |
| GET | `/api/orders-ibd/{id}/detail` | `Api\OrdersIbdController` | basic.once |
| POST | `/api/orders-ibd/{id}/factura` | `Api\OrdersIbdController` | basic.once |
| POST | `/api/recibir/siiel/simeh` | `Catalog\ProductsController` | Ninguna |
| GET | `/api/informacion/producto/siiel/simeh/{sku?}` | `Catalog\ProductsController` | Ninguna |
| GET | `/api/test` | (test) | basic.once |
| GET | `/api/tracking` | `Api\OrderTrackingController` | basic.once |

---

## Documentar antes de codear

**Regla:** antes de crear un endpoint, escribir el contrato en `proyectos/<modulo>/api-xxx.md`:
- Método y path
- Query params / body esperado
- Shape de respuesta exitosa
- Shapes de error (404, 422, 500)

Así el contrato es negociable y hay documentación viva que el cliente puede revisar.

---

## Anti-patrones de API

- Credenciales hardcodeadas en el controller → siempre desde `.env`
- Response sin `success` field → rompe el parser del cliente
- Throttle global para integraciones B2B → aplicar `withoutMiddleware` por ruta
- `DB::connection('siiel_4')->update()` desde SPSA → falla en local, usar API
- `dd()` en catch de endpoint → rompe la respuesta JSON
- Sin FormRequest → validación mezclada con lógica de negocio
