# Integración IBD — Plan de implementación (v2)

Agregar soporte para el tipo de factura **IBD (Impreso Bajo Demanda)** en `/invoices/create` de SPSA.

**Decisión arquitectónica clave (2026-04-22):** SPSA NO consultará la BD `siiel_4` directamente para IBD. En vez de eso, se expone una **API REST en SIIEL_4** y SPSA la consume vía Guzzle. Contratos y endpoints en [api-ibd-siiel4.md](api-ibd-siiel4.md).

Motivos:
- Desacopla SPSA del schema de siiel_4.
- El PDF anexo se guarda en S3 (`ucl_reports` disk) — mejor que SPSA lo POSTee al API de siiel_4 en multipart y siiel_4 lo suba a S3 (evita compartir creds AWS entre proyectos).
- Si siiel_4 cambia tabla/columna, solo cambia la API, no SPSA.
- Patrón ya establecido en siiel_4 (ver `Api/OrderTrackingController`, `Api/VtexInvoiceController`).

---

## Decisiones confirmadas con Sebastian (2026-04-22)

| # | Pregunta                                             | Respuesta                                                                 |
|---|------------------------------------------------------|---------------------------------------------------------------------------|
| 1 | `orders_ibd_detaill.pvp` unitario vs total           | **Total por línea** (no unitario)                                         |
| 2 | 1 InvoiceProcess abarca ¿1 o N cortes?               | **N cortes**. Cortes son trimestrales hoy, pero debe quedar abierto a mensual. Puede abarcar varios trimestres en una sola factura |
| 3 | Formulario IBD                                       | Mantener: proveedor + tipo + fechas factura (expedición/recepción/vencimiento) + `range_start_date` + `range_end_date`. Una sola factura del proveedor cubre todos los cortes en el rango |
| 4 | PDF anexo                                            | Se sube en SPSA → UPDATE `orders_ibd.anexo` en siiel_4                    |
| 5 | Moneda                                               | Agregar columna `currency` en `invoice_processes`, pero UI transparente   |
| 6 | Credenciales BD                                      | Usar accesos siiel_4 ya documentados (no creds dedicadas por ahora)       |
| 7 | 🆕 API en SIIEL_4                                    | **Sí, generar API para consultar/actualizar `orders_ibd` y `orders_ibd_detaill`** |

---

## Cambios en SPSA

### 1. Modelo `InvoiceProcess`
```php
const TYPE_IBD = 'ibd';
```

### 2. Migración nueva — `currency`
```php
// 2026_04_22_000001_add_currency_to_invoice_processes_table.php
Schema::table('invoice_processes', function (Blueprint $table) {
    $table->string('currency', 10)->nullable()->default('COP')->after('total_lu');
});
```
`$fillable` en el modelo añade `currency`.

### 3. Vista `resources/views/livewire/invoices/invoice-create.blade.php`
- Añadir `<option value="{{ InvoiceProcess::TYPE_IBD }}">IBD</option>` al select de tipo.
- Reusar el bloque de `range_start_date`/`range_end_date` para IBD:
  ```blade
  @elseif(in_array($type, [App\Models\InvoiceProcess::TYPE_EBOOK, App\Models\InvoiceProcess::TYPE_IBD]))
      {{-- bloque de rango de fechas --}}
  @endif
  ```
- Añadir input `<input type="file" wire:model="pdf">` solo visible cuando `$type === TYPE_IBD` (para el anexo).

### 4. Componente `InvoiceCreate.php`

#### 4.1 Propiedades nuevas
```php
use Livewire\WithFileUploads;

class InvoiceCreate extends Component
{
    use WithFileUploads;

    public $pdf;        // archivo PDF anexo
    // el resto existente
}
```

#### 4.2 Validación dentro de `createInvoice()`
```php
$this->validate([
    // ... validaciones existentes
    'pdf' => 'required_if:type,' . InvoiceProcess::TYPE_IBD . '|nullable|file|mimes:pdf|max:10240',
]);

if (in_array($this->type, [InvoiceProcess::TYPE_EBOOK, InvoiceProcess::TYPE_IBD])
    && (empty($this->range_start_date) || empty($this->range_end_date))) {
    return redirect()->route('invoices.create');
}
```

#### 4.3 Rama nueva — consumo de la API SIIEL_4
```php
elseif ($this->type == InvoiceProcess::TYPE_IBD) {
    $client = new \GuzzleHttp\Client([
        'base_uri' => config('services.siiel4.base_url'),
        'auth'     => [config('services.siiel4.user'), config('services.siiel4.pass')], // auth.basic.once
        'timeout'  => 30,
    ]);

    // 1) Buscar cortes IBD en el rango
    $resp = $client->get('api/orders-ibd', [
        'query' => [
            'editorial_code' => $provider->code,
            'fecha_inicial'  => $cutStartDate->format('Y-m-d'),
            'fecha_final'    => $cutEndDate->format('Y-m-d'),
            'estado'         => 1, // solo pendientes
        ],
    ]);
    $cortes = json_decode($resp->getBody(), true)['data'];

    if (empty($cortes)) {
        $invoiceprocess->delete();
        session()->flash('error', 'No hay cortes IBD pendientes en el rango seleccionado.');
        return redirect()->route('invoices.create');
    }

    $siielIds = [];
    $currency = null;

    foreach ($cortes as $corte) {
        // 2) Traer detalle por corte
        $respDet = $client->get("api/orders-ibd/{$corte['id']}/detail");
        $detalles = json_decode($respDet->getBody(), true)['data'];

        foreach ($detalles as $det) {
            $totalPrice     = (float) $det['pvp']; // total por línea
            $editorialPct   = (int)   $corte['porcentaje'];
            $editorialPrice = $totalPrice * $editorialPct / 100;
            $quantity       = max(1, (int) $det['cantidad']);

            InvoiceDetail::create([
                'invoice_process_id'   => $invoiceprocess->id,
                'invoice_sale_id'      => $det['id'],
                'detail_date'          => $det['fecha_venta'] ?? $det['fecha_inicial'],
                'order'                => $det['canal'] ?? null,
                'invoice'              => null,
                'product_id'           => null,
                'product_name'         => $det['titulo'],
                'isbn'                 => $det['isbn'],
                'quantity'             => $quantity,
                'pvp'                  => $totalPrice / $quantity,   // unitario derivado
                'total_price'          => $totalPrice,
                'editorial_price'      => $editorialPrice,
                'editorial_percentage' => $editorialPct,
                'lu_price'             => $totalPrice - $editorialPrice,
                'lu_percentage'        => 100 - $editorialPct,
                'status'               => 1,
            ]);
        }

        $invoiceprocess->total_pvp      += (float) $corte['total'];
        $invoiceprocess->total_provider += (float) $corte['total_editorial'];
        $invoiceprocess->total_lu       += (float) $corte['total'] - (float) $corte['total_editorial'];
        $currency = $currency ?? $corte['moneda'];
        $siielIds[] = $corte['id'];
    }

    $invoiceprocess->currency  = $currency;
    $invoiceprocess->siiel_ids = json_encode($siielIds);
    $invoiceprocess->save();

    // 3) Facturar — multipart con PDF, se ejecuta una vez por corte
    foreach ($siielIds as $idCorte) {
        $client->post("api/orders-ibd/{$idCorte}/factura", [
            'multipart' => [
                ['name' => 'factura',        'contents' => $invoiceprocess->invoiceProcesseds->pluck('processed_invoice')->implode(',')],
                ['name' => 'valor_factura',  'contents' => $invoiceprocess->invoiceProcesseds->sum('processed_value')],
                ['name' => 'fecha_emision',  'contents' => $invoiceprocess->expedition_date->format('Y-m-d H:i:s')],
                ['name' => 'fecha_recibido', 'contents' => $invoiceprocess->reception_date->format('Y-m-d H:i:s')],
                ['name' => 'estado',         'contents' => 2], // Facturado
                ['name' => 'archivo',        'contents' => fopen($this->pdf->getRealPath(), 'r'), 'filename' => $this->pdf->getClientOriginalName()],
            ],
        ]);
    }
}
```

#### 4.4 Config `config/services.php` (SPSA)
```php
'siiel4' => [
    'base_url' => env('SIIEL4_API_URL', 'https://siiel4.example.com/'),
    'user'     => env('SIIEL4_API_USER'),
    'pass'     => env('SIIEL4_API_PASS'),
],
```

Añadir al `.env` de SPSA:
```
SIIEL4_API_URL=https://siiel-4.hipertexto.com.co/
SIIEL4_API_USER=spsa
SIIEL4_API_PASS=<pedir a Diego>
```

---

## Puntos a validar antes de desplegar

- [ ] Diego aprueba: agregar columna `currency` a `invoice_processes`.
- [ ] Diego aprueba: auth basic en API SIIEL_4 (o prefiere token).
- [ ] Usuario BASIC/contraseña para SPSA↔SIIEL_4 (generarla).
- [ ] Transaccionalidad: si el POST factura falla a mitad de iteración, ¿rollback de `InvoiceProcess` o retry manual? — propuesta: wrap en try/catch con rollback de SPSA y 0 updates en siiel_4 hasta terminar todos.
- [ ] `InvoiceEdit`/`InvoicesExport` deben reconocer `type = ibd` (grep de `TYPE_IMPRESO` y añadir casos).

---

## Checklist de entrega

**SIIEL_4** (ver `api-ibd-siiel4.md`)
- [ ] Crear `App\Http\Controllers\Api\OrdersIbdApiController`
- [ ] Crear `App\Http\Requests\Api\OrdersIbd\ListOrdersIbdRequest`, `UpdateOrdersIbdRequest`
- [ ] Crear `App\Http\Resources\OrdersIbdResource`, `OrdersIbdDetailResource`
- [ ] Registrar rutas bajo `auth.basic.once` en `routes/api.php`
- [ ] Commit a `sebastian_dev` → PR → master → `ssh siiel4 ~/deploy.sh`

**SPSA**
- [ ] Agregar `TYPE_IBD` + migración `currency` + `$fillable`
- [ ] Actualizar vista con `<option>` IBD + input PDF + bloque rango
- [ ] Rama IBD en `createInvoice()` + `WithFileUploads`
- [ ] `config/services.php` + `.env` + `config:clear`
- [ ] Probar: crear factura IBD real contra siiel_4 QA
- [ ] Verificar que `orders_ibd.estado=2` y `anexo` se actualizan en siiel_4
- [ ] Verificar renderizado en `InvoiceEdit`/`InvoicesExport`

---

## Riesgos actualizados

| Riesgo                                             | Mitigación                                                 |
|----------------------------------------------------|------------------------------------------------------------|
| Subida de PDF falla a mitad → cortes a medio actualizar | Transacción lógica: llamar API de factura SOLO después de que SPSA haya guardado todos los detalles |
| BD siiel_3/siiel_4 cambia schema                   | Ahora SPSA depende solo del contrato de la API             |
| Auth basic en claro                                | Usar HTTPS + rotación de credenciales + IP whitelist si aplica |
| S3 down al subir el PDF                            | API retorna 503, SPSA reintenta o marca como "pendiente anexo" |
