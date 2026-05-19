# Módulo Facturas — SPSA

Análisis funcional del flujo `invoices/create` (Livewire `InvoiceCreate`). Base del requerimiento **IBD**.

## Archivo clave
- **Componente**: [`app/Livewire/Invoices/InvoiceCreate.php`](../../../spsa/app/Livewire/Invoices/InvoiceCreate.php)
- **Vista**: [`resources/views/livewire/invoices/invoice-create.blade.php`](../../../spsa/resources/views/livewire/invoices/invoice-create.blade.php)
- **Ruta funcional**: `/invoices/create`

## Entidad central
**`InvoiceProcess`** — constantes relevantes:
```php
const TYPE_IMPRESO   = 'impreso';
const TYPE_EBOOK     = 'ebook';
const TYPE_INVENTORY = 'inventario';
// → agregar: const TYPE_IBD = 'ibd';

const EBOOK_CLOUD    = 'cloud';
const EBOOK_CATALOG  = 'catalogo';
const EBOOK_BOOKWIRE = 'bookwire';
```

## Flujo actual (según tipo)

### 1) `TYPE_IMPRESO` con corte ≥ 2023-12-01
- Lee de `siiel_4.report_sales` filtrando por `codigo_editorial = provider->code` y mes/año del corte.
- Si existe el corte, lee `report_sales_detail` (considera `estado=1` normal, y `estado_anulacion=1` como resta vía `id_report_sales_resta`).
- Inserta en `invoice_details` con mapeo directo de columnas `report_sales_detail → invoice_details`.
- Acumula en `invoice_process.total_pvp`, `total_provider`, `total_lu`.
- **Efecto lateral**: UPDATE sobre `siiel_4.report_sales` con `fecha_recepcion_factura`, `estado_conciliar=0`, `valor_aprobado=0`, `numero_factura_proveedor`.
- Guarda `siiel_ids` en el `InvoiceProcess` como JSON.

### 2) `TYPE_IMPRESO` legado (< 2023-12-01)
- Usa UNION de dos queries sobre `products_history`:
  - Con join a `products` (productos normales)
  - Con join a `products_extern` (externos)
- Calcula `editorial_price` y `lu_price` en PHP (no vienen precalculados como en `report_sales`).
- Itera mes a mes (cada mes es un corte separado).

### 3) `TYPE_EBOOK`
- Busca `manufacturers` en `siiel_3` por `manufacturers_code = provider->code`.
- Según `type_ebook`:
  - **bookwire**: `digital_sales_bookwire` filtrando por `start_date/final_date` y `editorial`. **Hardcodeado**: varios `manufacturers_id` especiales mapean a editoriales distintas (48694 → [48695], 48566 → [48566, 48630], 48720/48714 → 48714, además varios `provider_id` literales que se mapean a editoriales concretas cuando `manufacturers_code` no existe).
  - **cloud**: `digital_sales_hipextexto_cloud` + detalles `detail_digital_sales_cloud`.
  - **catalogo**: `digital_sales_multitiendas` (agregado sin tabla de detalle específica).
- Crea `DigitalSale` + `DetailDigitalSale` y actualiza totales.

### 4) `TYPE_INVENTORY`
- No tiene rama propia en el `createInvoice()`; no carga detalles automáticos.

## Validaciones en `createInvoice()`

- `provider_id` obligatorio y existe.
- Fechas `expedition/reception/expiration` obligatorias, formato `Y-m-d`, posteriores a `2020-01-01`.
- Para `impreso`: `months` + `years` obligatorios; valida duplicado por `(provider_id, type, cut_start_date, cut_end_date)`.
- Para `ebook`: `range_start_date` + `range_end_date` obligatorios.
- Al menos una factura en `$invoices` (cada una con `number` + `value`).

## Totales

Al final se recalculan:
- `total_invoices` = sum(`invoice_processeds.processed_value` o `processed_total`)
- `total_pvp`, `total_provider`, `total_lu`:
  - impreso ≥ 2023-12: desde `report_sales` (`valor_total`, `valor_editorial`)
  - impreso legado: se acumula mientras se crean los `InvoiceDetail`
  - ebook: desde `DigitalSale` (`total_sales`, `total_charged`)

## Post-creación
- Agrega observación `{user, date, observation}` a `process_observations` (JSON).
- `flash('message', …)` + redirect a `invoices.edit`.

---

## Tipo nuevo: `IBD` — Impreso Bajo Demanda

### Origen de datos en SIIEL_4

Estudio del controller [`App\Http\Controllers\AccountingReports\OrdersIbdController`](../../../siiel_4/app/Http/Controllers/AccountingReports/OrdersIbdController.php) y el importador [`App\Imports\AccountingReports\ExcelVentasIbd`](../../../siiel_4/app/Imports/AccountingReports/ExcelVentasIbd.php):

**⚠️ Característica crítica:** los datos IBD NO se generan automáticamente desde ventas (como `report_sales`). Se cargan manualmente por un Excel en la ruta `/orders/excel/ibd` (SIIEL_4), que poblado llena `orders_ibd` + `orders_ibd_detaill`.

### Tabla `orders_ibd` (corte agregado)

Verificado con `DESCRIBE siiel_4.orders_ibd`:

| Columna           | Tipo              | Uso                                              |
|-------------------|-------------------|--------------------------------------------------|
| `id`              | int PK            | ID único del corte                               |
| `fecha_inicial`   | datetime          | Inicio del período de corte                      |
| `fecha_final`     | datetime          | Fin del período de corte                         |
| `cantidad`        | int               | Cantidad total de unidades del corte             |
| `total`           | float             | PVP total del corte                              |
| `total_editorial` | float             | Valor total para la editorial                    |
| `estado`          | tinyint           | 1=Pendiente, 2=Facturado, 3=Rechazado            |
| `porcentaje`      | int               | % de la editorial                                |
| `moneda`          | varchar(100)      | COP, USD, MXN                                    |
| `facturas`        | varchar(250)      | (campo viejo? — OrdersIbdController no lo usa)   |
| `idEditorial`     | bigint            | FK → `manufacturers.id` (⚠️ ID, NO code)         |
| `factura`         | varchar(100)      | Número de factura (se llena al facturar)         |
| `valor_factura`   | float             | Valor factura (se llena al facturar)             |
| `fecha_emision`   | datetime          | Fecha de emisión (se llena al facturar)          |
| `fecha_recibido`  | datetime          | Fecha de recepción (se llena al facturar)        |
| `anexo`           | varchar(250)      | Nombre archivo PDF (se llena al facturar)        |

**Unicidad lógica del corte** (del importer Excel): `(fecha_inicial, fecha_final, idEditorial, moneda)`.

### Tabla `orders_ibd_detaill` (detalle por venta)

⚠️ Tabla **con typo `detaill` (doble l)** — respetar el nombre tal cual.
⚠️ No existe en mi BD local (solo existe en producción).

Columnas deducidas del importer:

| Columna           | Tipo (inferido)    | Uso                                               |
|-------------------|--------------------|---------------------------------------------------|
| `id`              | int PK             |                                                   |
| `id_orders_ibd`   | int FK             | → `orders_ibd.id`                                 |
| `titulo`          | varchar            | Título del libro                                  |
| `isbn`            | varchar            | ISBN del producto                                 |
| `pvp`             | float              | PVP unitario (o total por venta — verificar)      |
| `cantidad`        | int                | Unidades vendidas                                 |
| `estado`          | tinyint            | 1                                                 |
| `fecha_inicial`   | datetime           | Denormalizado del corte                           |
| `fecha_final`     | datetime           | Denormalizado del corte                           |
| `fecha_venta`     | datetime           | Fecha específica de la venta (opcional)           |
| `canal`           | varchar            | Canal de venta (ej. "Librería U", etc.)           |
| `pais`            | varchar            | País de la venta                                  |

### Ruta `/editor/reports/ibd/detaill`

Es **POST** (no GET): `Route::post('reports/ibd/detaill', 'AccountingReports\OrdersIbdController@verCorteIbd')->name('ver.corte.ibd')` — definido en `routes/web/editors.php` y `routes/web/admin.php`.

Recibe `idCorte` (FormData) y responde renderizando la vista. El controller `verCorteIbd()` hace 3 queries:
1. `OrdersIbd::find($idCorte)` — el corte
2. `OrdersIbdDetail::where('id_orders_ibd', $idCorte)->get()` — todos los detalles
3. Agregados por `canal` y por `titulo` para la vista.

**Uso desde SPSA**: NO consumir este endpoint HTTP. Consultar directamente las tablas por la conexión `siiel_4` (igual que hace `impreso`). El endpoint solo es útil como referencia funcional.

### Obtención del reporte agregado (ruta pregunta del requerimiento)

El "reporte agregado" es precisamente **`orders_ibd`** — no hace falta otro endpoint. El listado completo por editorial está en:
- Vista: `/editor/reports/ibd/manufacturers` (GET) — listado
- Controller: `viewReportsIbdManufacturer($code, $id)` → `OrdersIbd::where('idEditorial', $id)->get()`
- Export: `/editor/reports/ibd/sales/general/{idEditorial}` → `ExportVentasTrimestral`
