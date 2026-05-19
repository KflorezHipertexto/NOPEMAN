---
name: SIIEL_4 API — endpoints orders-ibd
description: Contrato del endpoint POST api/orders-ibd/{id}/factura, validaciones, estados y semántica
type: reference
originSessionId: 49bee4d7-2320-4710-82ec-7be2e411800d
---
# SIIEL_4 — `/api/orders-ibd` API contract

## Endpoint base
- **GET** `api/orders-ibd?editorial_code=X&fecha_inicial=Y&fecha_final=Z&estado=N` — listar cortes
- **GET** `api/orders-ibd/{id}/detail` — obtener detalle (`orders_ibd_detaill`)
- **POST** `api/orders-ibd/{id}/factura` — actualizar corte (facturar / rechazar / resetear)

Auth: `auth.basic.once` middleware. Creds en `config/services.siiel4.user|pass` desde SPSA.

## POST `api/orders-ibd/{id}/factura` — multipart

**Validation (`UpdateOrdersIbdRequest.php`):**
```php
$reset = (int) $this->input('estado') === 1;
return [
    'factura'        => $reset ? 'nullable|string|max:100'  : 'required|string|max:100',
    'valor_factura'  => $reset ? 'nullable|numeric|min:0'   : 'required|numeric|min:0',
    'fecha_emision'  => $reset ? 'nullable|date'            : 'required|date',
    'fecha_recibido' => $reset ? 'nullable|date'            : 'required|date',
    'estado'         => 'required|integer|in:1,2,3',
    'archivo'        => 'nullable|file|mimes:pdf|max:10240',
];
```

## Semántica de `estado`

| Valor | Label       | Cuándo usar                                                                                              |
|-------|-------------|----------------------------------------------------------------------------------------------------------|
| 1     | Pendiente   | **Reset** — limpia factura, valor_factura, fecha_emision, fecha_recibido y anexo a `null`. No procesa archivo. |
| 2     | Facturado   | El corte ya tiene factura emitida. Llena todos los campos. Si viene `archivo`, lo sube a S3.             |
| 3     | Rechazado   | El corte fue rechazado por la editorial.                                                                 |

**Comportamiento del controller:** cuando `estado === 1`, el método ignora `archivo` y limpia todos los campos. Para `2` y `3`, fill normal con persistencia de PDF a S3 disk `ucl_reports` con prefix `facturas-{uniqid}.pdf`.

## Cómo invocar desde SPSA

```php
$client->post("api/orders-ibd/{$idCorte}/factura", [
    'multipart' => [
        ['name' => 'factura',        'contents' => $numeroFactura],
        ['name' => 'valor_factura',  'contents' => $valorFactura],
        ['name' => 'fecha_emision',  'contents' => $expedition->format('Y-m-d H:i:s')],
        ['name' => 'fecha_recibido', 'contents' => $reception->format('Y-m-d H:i:s')],
        ['name' => 'estado',         'contents' => 2],
        [
            'name'     => 'archivo',
            'contents' => fopen($pdf->getRealPath(), 'r'),  // o readStream desde S3
            'filename' => $pdf->getClientOriginalName(),
        ],
    ],
]);
```

Para reset (eliminar factura en SPSA):
```php
'multipart' => [
    ['name' => 'factura',        'contents' => ''],
    ['name' => 'valor_factura',  'contents' => ''],
    ['name' => 'fecha_emision',  'contents' => ''],
    ['name' => 'fecha_recibido', 'contents' => ''],
    ['name' => 'estado',         'contents' => 1],
    // sin archivo
]
```

## NO hacer DB::connection('siiel_4') a `orders_ibd` desde SPSA

`forge@localhost` no tiene credenciales válidas en local — el `DB::connection('siiel_4')->table('orders_ibd')->update(...)` falla con `Access denied`. El API resuelve esto: SIIEL_4 (en su propio host) tiene sus credenciales reales y procesa el update.

**En producción ambos enfoques funcionan**, pero el API es el camino correcto: desacopla schemas, evita compartir creds AWS para S3, mantiene reglas de negocio en SIIEL.

## Archivos en SPSA que consumen este endpoint
- `InvoiceCreate::createInvoice()` — al crear factura IBD: estado=2 + PDF
- `InvoiceEdit::uploadFile()` — al reemplazar PDF: estado=2 + nuevo PDF
- `InvoiceEdit::deleteInvoice()` — al eliminar factura: estado=1 + campos vacíos
