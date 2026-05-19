# API IBD — SIIEL_4

API REST en SIIEL_4 para que SPSA consulte y actualice cortes IBD sin depender directamente del schema de BD.

- Base URL (prod): `https://siiel-4.hipertexto.com.co/api/`
- Prefix de rutas: `api/orders-ibd`
- Auth: `auth.basic.once` middleware (patrón ya usado en `/api/test`)
- Formato respuesta: `{success: bool, message: string, data: object|array}` (mismo que `OrderTrackingController`)

## Estructura de archivos a crear en SIIEL_4

```
app/Http/Controllers/Api/OrdersIbdApiController.php
app/Http/Requests/Api/OrdersIbd/ListOrdersIbdRequest.php
app/Http/Requests/Api/OrdersIbd/UpdateOrdersIbdRequest.php
app/Http/Resources/OrdersIbdResource.php
app/Http/Resources/OrdersIbdDetailResource.php
app/Services/OrdersIbdApiService.php   (opcional — encapsula lógica)
```

Rutas en `routes/api.php`:
```php
Route::group(['middleware' => ['auth.basic.once'], 'prefix' => 'orders-ibd'], function () {
    Route::get('/',               'Api\OrdersIbdApiController@index')->name('api.orders-ibd.index');
    Route::get('/{id}',           'Api\OrdersIbdApiController@show')->name('api.orders-ibd.show');
    Route::get('/{id}/detail',    'Api\OrdersIbdApiController@detail')->name('api.orders-ibd.detail');
    Route::post('/{id}/factura',  'Api\OrdersIbdApiController@factura')->name('api.orders-ibd.factura');
});
```

---

## Endpoints

### 1) Listar cortes IBD

**`GET /api/orders-ibd`**

Query params:
| Param             | Tipo    | Obligatorio | Descripción                                              |
|-------------------|---------|-------------|----------------------------------------------------------|
| `editorial_code`  | string  | Sí          | `manufacturers.code` — se resuelve a `manufacturers.id`  |
| `editorial_id`    | int     | Alt.        | Si se pasa, prioriza sobre `editorial_code`              |
| `fecha_inicial`   | date    | No          | Filtra `orders_ibd.fecha_inicial >= X`                   |
| `fecha_final`     | date    | No          | Filtra `orders_ibd.fecha_final <= Y`                     |
| `estado`          | int     | No          | `1` pendiente, `2` facturado, `3` rechazado              |

**Respuesta 200**
```json
{
  "success": true,
  "message": "Cortes encontrados.",
  "data": [
    {
      "id": 197,
      "fecha_inicial": "2025-10-01 00:00:00",
      "fecha_final":   "2025-12-31 00:00:00",
      "cantidad": 3,
      "total": 330596.0,
      "total_editorial": 82649.0,
      "porcentaje": 25,
      "moneda": "COP",
      "estado": 1,
      "estado_label": "Pendiente",
      "editorial": {"id": 30, "code": "UDEN", "name": "UniAndes"},
      "factura": null,
      "valor_factura": null,
      "fecha_emision": null,
      "fecha_recibido": null,
      "anexo": null
    }
  ]
}
```

**404** si no hay resultados — `{success: false, message: "..."}`.
**422** si faltan parámetros obligatorios.

---

### 2) Mostrar un corte específico

**`GET /api/orders-ibd/{id}`**

Respuesta con la misma estructura `data: {...}` (un objeto, no array).

---

### 3) Detalle del corte

**`GET /api/orders-ibd/{id}/detail`**

**Respuesta 200**
```json
{
  "success": true,
  "message": "Detalles encontrados.",
  "data": [
    {
      "id": 9812,
      "id_orders_ibd": 197,
      "titulo": "Cálculo diferencial",
      "isbn": "9789581234567",
      "pvp": 110198.66,
      "cantidad": 1,
      "fecha_venta": "2025-11-15 00:00:00",
      "fecha_inicial": "2025-10-01 00:00:00",
      "fecha_final":   "2025-12-31 00:00:00",
      "canal": "Librería U",
      "pais": "CO",
      "estado": 1
    }
  ]
}
```

⚠️ `pvp` es **total por línea**, no unitario (confirmado con Sebastian).

---

### 4) Marcar corte como facturado (con PDF)

**`POST /api/orders-ibd/{id}/factura`**

Content-Type: `multipart/form-data`

| Campo             | Tipo       | Descripción                                        |
|-------------------|------------|----------------------------------------------------|
| `factura`         | string     | Número de factura del proveedor                    |
| `valor_factura`   | float      | Valor total facturado                              |
| `fecha_emision`   | datetime   | `Y-m-d H:i:s`                                      |
| `fecha_recibido`  | datetime   | `Y-m-d H:i:s`                                      |
| `estado`          | int        | `2` facturado, `3` rechazado                       |
| `archivo`         | file (pdf) | PDF anexo — se sube al disk `ucl_reports` (S3)     |

**Respuesta 200**
```json
{
  "success": true,
  "message": "Corte actualizado correctamente.",
  "data": {
    "id": 197,
    "estado": 2,
    "factura": "FV-928342",
    "anexo": "facturas-66245a12b8e11.pdf"
  }
}
```

**404** si el corte no existe.
**422** si la validación falla.

---

## Implementación — Controller de referencia

```php
<?php
namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Entities\AccountingReports\OrdersIbd;
use App\Entities\AccountingReports\OrdersIbdDetail;
use App\Entities\Catalog\Manufacturer;
use App\Http\Resources\OrdersIbdResource;
use App\Http\Resources\OrdersIbdDetailResource;
use App\Http\Requests\Api\OrdersIbd\ListOrdersIbdRequest;
use App\Http\Requests\Api\OrdersIbd\UpdateOrdersIbdRequest;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Storage;

class OrdersIbdApiController extends Controller
{
    public function index(ListOrdersIbdRequest $request)
    {
        $editorialId = $request->editorial_id;
        if (!$editorialId && $request->editorial_code) {
            $manufacturer = Manufacturer::where('code', trim($request->editorial_code))->first();
            if (!$manufacturer) {
                return response()->json(['success' => false, 'message' => 'Editorial no encontrada.'], 404);
            }
            $editorialId = $manufacturer->id;
        }

        $query = OrdersIbd::where('idEditorial', $editorialId);
        if ($request->filled('fecha_inicial')) {
            $query->where('fecha_inicial', '>=', $request->fecha_inicial);
        }
        if ($request->filled('fecha_final')) {
            $query->where('fecha_final', '<=', $request->fecha_final);
        }
        if ($request->filled('estado')) {
            $query->where('estado', $request->estado);
        }

        $cortes = $query->orderByDesc('fecha_final')->get();

        if ($cortes->isEmpty()) {
            return response()->json(['success' => false, 'message' => 'Sin cortes en el rango.'], 404);
        }

        return response()->json([
            'success' => true,
            'message' => 'Cortes encontrados.',
            'data'    => OrdersIbdResource::collection($cortes),
        ]);
    }

    public function show($id)
    {
        $corte = OrdersIbd::find($id);
        if (!$corte) {
            return response()->json(['success' => false, 'message' => 'Corte no encontrado.'], 404);
        }
        return response()->json([
            'success' => true,
            'message' => 'Corte encontrado.',
            'data'    => new OrdersIbdResource($corte),
        ]);
    }

    public function detail($id)
    {
        $detalles = OrdersIbdDetail::where('id_orders_ibd', $id)->get();
        if ($detalles->isEmpty()) {
            return response()->json(['success' => false, 'message' => 'Sin detalles.'], 404);
        }
        return response()->json([
            'success' => true,
            'message' => 'Detalles encontrados.',
            'data'    => OrdersIbdDetailResource::collection($detalles),
        ]);
    }

    public function factura($id, UpdateOrdersIbdRequest $request)
    {
        $corte = OrdersIbd::find($id);
        if (!$corte) {
            return response()->json(['success' => false, 'message' => 'Corte no encontrado.'], 404);
        }

        $anexo = null;
        if ($request->hasFile('archivo')) {
            $file = $request->file('archivo');
            $anexo = 'facturas-' . uniqid() . '.' . $file->getClientOriginalExtension();
            Storage::disk('ucl_reports')->put($anexo, file_get_contents($file));
        }

        $corte->fill([
            'factura'        => $request->factura,
            'valor_factura'  => $request->valor_factura,
            'fecha_emision'  => $request->fecha_emision,
            'fecha_recibido' => $request->fecha_recibido,
            'estado'         => $request->estado,
        ]);
        if ($anexo) $corte->anexo = $anexo;
        $corte->save();

        return response()->json([
            'success' => true,
            'message' => 'Corte actualizado correctamente.',
            'data'    => new OrdersIbdResource($corte),
        ]);
    }
}
```

## Resources (mapeos JSON)

```php
// app/Http/Resources/OrdersIbdResource.php
namespace App\Http\Resources;

use Illuminate\Http\Resources\Json\JsonResource;
use App\Entities\Catalog\Manufacturer;

class OrdersIbdResource extends JsonResource
{
    public function toArray($request)
    {
        $editorial = Manufacturer::find($this->idEditorial);
        $estados = [1 => 'Pendiente', 2 => 'Facturado', 3 => 'Rechazado'];

        return [
            'id'              => $this->id,
            'fecha_inicial'   => $this->fecha_inicial,
            'fecha_final'     => $this->fecha_final,
            'cantidad'        => (int) $this->cantidad,
            'total'           => (float) $this->total,
            'total_editorial' => (float) $this->total_editorial,
            'porcentaje'      => (int) $this->porcentaje,
            'moneda'          => $this->moneda,
            'estado'          => (int) $this->estado,
            'estado_label'    => $estados[$this->estado] ?? 'Desconocido',
            'editorial'       => $editorial ? [
                'id' => $editorial->id, 'code' => $editorial->code, 'name' => $editorial->name,
            ] : null,
            'factura'         => $this->factura,
            'valor_factura'   => $this->valor_factura ? (float) $this->valor_factura : null,
            'fecha_emision'   => $this->fecha_emision,
            'fecha_recibido'  => $this->fecha_recibido,
            'anexo'           => $this->anexo,
        ];
    }
}
```

```php
// app/Http/Resources/OrdersIbdDetailResource.php
namespace App\Http\Resources;

use Illuminate\Http\Resources\Json\JsonResource;

class OrdersIbdDetailResource extends JsonResource
{
    public function toArray($request)
    {
        return [
            'id'             => $this->id,
            'id_orders_ibd'  => (int) $this->id_orders_ibd,
            'titulo'         => $this->titulo,
            'isbn'           => $this->isbn,
            'pvp'            => (float) $this->pvp,   // total por línea
            'cantidad'       => (int) $this->cantidad,
            'fecha_venta'    => $this->fecha_venta,
            'fecha_inicial'  => $this->fecha_inicial,
            'fecha_final'    => $this->fecha_final,
            'canal'          => $this->canal,
            'pais'           => $this->pais,
            'estado'         => (int) $this->estado,
        ];
    }
}
```

## Form Requests

```php
// app/Http/Requests/Api/OrdersIbd/ListOrdersIbdRequest.php
namespace App\Http\Requests\Api\OrdersIbd;

use Illuminate\Foundation\Http\FormRequest;

class ListOrdersIbdRequest extends FormRequest
{
    public function authorize() { return true; }

    public function rules()
    {
        return [
            'editorial_code' => 'required_without:editorial_id|string',
            'editorial_id'   => 'required_without:editorial_code|integer',
            'fecha_inicial'  => 'nullable|date',
            'fecha_final'    => 'nullable|date',
            'estado'         => 'nullable|integer|in:1,2,3',
        ];
    }
}
```

```php
// app/Http/Requests/Api/OrdersIbd/UpdateOrdersIbdRequest.php
namespace App\Http\Requests\Api\OrdersIbd;

use Illuminate\Foundation\Http\FormRequest;

class UpdateOrdersIbdRequest extends FormRequest
{
    public function authorize() { return true; }

    public function rules()
    {
        return [
            'factura'        => 'required|string|max:100',
            'valor_factura'  => 'required|numeric|min:0',
            'fecha_emision'  => 'required|date',
            'fecha_recibido' => 'required|date',
            'estado'         => 'required|integer|in:2,3',
            'archivo'        => 'nullable|file|mimes:pdf|max:10240',
        ];
    }
}
```

## Despliegue en SIIEL_4

1. Branch `sebastian_dev` → crear archivos listados arriba
2. `git add <archivos>` + `git commit -m "feat: API IBD para consumo desde SPSA"`
3. `git push origin sebastian_dev`
4. PR `sebastian_dev → master`
5. `ssh siiel4 "bash ~/deploy.sh"`
6. Probar:
   ```bash
   curl -u spsa:XXX "https://siiel-4.hipertexto.com.co/api/orders-ibd?editorial_code=UDEN&estado=1"
   ```

## Checklist de validación funcional

- [ ] Listar: devuelve 404 si editorial no existe
- [ ] Listar: filtra correctamente por rango de fechas
- [ ] Detalle: respeta el typo `orders_ibd_detaill`
- [ ] Factura: sube PDF a S3 (`ucl_reports` disk)
- [ ] Factura: el `anexo` guardado es el mismo formato que usa `OrdersIbdController@addInvoiceIbdManufacturer` (compat backward)
- [ ] Factura: revisar qué pasa si la editorial vuelve a cargar el mismo corte después de facturado
