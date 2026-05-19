---
name: Laravel — Arquitectura y patrones por proyecto
description: Arquitectura, convenciones, restricciones y patrones Laravel en SIIEL_4 (L7/PHP7.4), SPSA (L10/Livewire3), DIDO (L11/Inertia+Vue3+Mongo)
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Laravel — Arquitectura Cross-Project

---

## SIIEL_4 — Laravel 7 + PHP 7.4

### Estructura de directorios
```
app/
  Entities/          ← Modelos Eloquent (NO en app/Models/)
    Catalog/         ← Product, ProductPack, Manufacturer, Connection...
    Inventory/       ← WarehouseProducts, WarehouseCaja...
    Invoices/        ← Order, Invoice, OrderProduct, OrderPaymentMethod...
    Marketing/       ← Promotion, PromotionEditorial, PromotionSku...
    Accounting/      ← InformacionTrm...
  Http/
    Controllers/
      Catalog/
      Warehouse/
      Invoices/
      Accounting/
      Api/           ← Controllers REST (XxxApiController.php)
      Marketing/
      Integraciones/ ← DidoController
    Requests/
      Api/           ← FormRequests para endpoints API
    Resources/       ← JsonResources para transformar respuestas API
  Integrations/
    Amazon/          ← AmazonHandler, AmazonProduct, AmazonOrder
    Magento/         ← MagentoTwoHandler
    Vtex/            ← VtexHandler
  Services/
    Buscalibre/      ← Services modulares (BuscalibreGraphAuthService, etc.)
    InventoryService ← reservePack, restoreStockFromCancellation
  Observers/         ← OrderObserver, InvoiceObserver, ProductObserver, WarehouseProductsObserver
  Console/
    Commands/
      Marketplace/
        Amazon/      ← GetOrders, ManageProducts, ManageProductsTail, ...
        Vtex/        ← VtexStockPriceStatus
      Magento2/      ← MGPromolibroFullProduct
      Catalog/       ← UpdateMarkets
      Buscalibre/    ← FetchBuscalibreEmails, ProcessBuscalibreOrders
  Jobs/
    Buscalibre/      ← ProcessBuscalibreFileJob
    Magento/         ← SyncPromolibroProductJob
  Exports/
    Marketing/       ← PromotionsTemplateExport
    AccountingReports/
    Warehouse/
  Imports/
    Marketplace/CSV/ ← Order.php
  Mail/
    Manufacturers/   ← EditorUserCreatedMail
    Buscalibre/      ← BuscalibreNovedadesMail
routes/
  web/
    admin.php        ← rutas autenticadas (auth + can:view_admin)
    editors.php      ← rutas editoriales
  api.php            ← endpoints REST (auth.basic.once + throttle:60,1)
```

### Restricciones absolutas SIIEL_4
- **NUNCA** ejecutar migraciones — cambios de esquema con SQL raw
- **NUNCA** usar features Laravel > 7 sin verificar compatibilidad
- **NUNCA** `route:cache` — rutas de Closure en api/test no son serializables
- PHP local CLI es 8.1 (incompatible) → siempre `c:/laragon/bin/php/php-7.4.0.../php.exe artisan`
- Modelos en `app/Entities/`, no en `app/Models/`

### Convenciones de commits
```
feat:    nueva funcionalidad
fix:     corrección de bug
perf:    mejora de rendimiento
refactor: refactoring sin cambio funcional
config:  configuración o entorno
```
Descripción siempre en español.

### Patrón de Observer + propiedades PHP transientes
Para cruzar datos entre controller y Observer sin guardar en BD:
```php
// En el Model — propiedad PHP (no columna BD)
public $payment_amount = null;

// En controller — ANTES del save()
$order->payment_amount = $request->input('amount');
$order->save(); // → dispara Observer::created()

// En Observer — guard para no actuar en otros flujos
public function created(Order $order) {
    if (is_null($order->payment_amount)) return;
    OrderPaymentMethod::firstOrCreate([...]);
}
```

### API REST estándar en SIIEL_4
```php
// Response shape canónico
return response()->json(['success' => true, 'message' => 'OK', 'data' => $data], 200);

// Middleware: auth.basic.once (NO inventar auth custom)
Route::group(['middleware' => ['auth.basic.once']], function () { ... });

// Throttle bypass por ruta problemática
Route::post('endpoint/pesado', 'Controller@method')
    ->withoutMiddleware('throttle:60,1');
```

---

## SPSA — Laravel 10 + Livewire 3 + Tailwind

### Estructura clave
```
app/
  Livewire/
    Invoices/        ← InvoiceCreate, InvoiceEdit (componentes principales)
  Models/            ← Modelos Eloquent (aquí sí van en Models/)
routes/
  web.php            ← rutas Livewire
config/
  database.php       ← 3 conexiones: mysql (SPSA), siiel_4, siiel_3
```

### 3 conexiones DB
```php
// config/database.php — prefijos .env
DB_*           → mysql    (SPSA propia)
DB_SIIEL4_*    → siiel_4  (report_sales, products_history, orders_ibd)
DB_SIIEL3_*    → siiel_3  (digital_sales_*, charset latin1)
```

**Regla:** usar `DB::connection('siiel_4')->...` solo para READ en local (el write va por API). En producción ambos funcionan, pero API desacopla y es preferible.

### Livewire 3 — patrones en SPSA
```php
// addError() conserva el form; redirect() lo destruye
$this->addError('campo', 'mensaje'); // ← correcto para validaciones corregibles
return redirect()->route('invoices.index'); // ← solo al terminar con éxito

// wire:model.live + hooks para side effects
public function updatedRangeStartDate() {
    if ($this->type === TYPE_IBD && $this->range_end_date) {
        $this->fetchIbdCortes();
    }
}

// WithFileUploads — el archivo YA está en disco en el submit
Storage::disk('ucl_reports')->put($path, file_get_contents($this->pdf->getRealPath()));
```

### Mapeo provider↔editorial
```php
// providers.code == manufacturers.code (mismo valor)
Manufacturer::where('code', trim($code))->first();
// NO usar dian_resolutions.prefix como clave — es distinto
```

---

## DIDO — Laravel 11 + MongoDB + Inertia 1.x + Vue 3

### Estructura clave
```
app/
  Models/            ← Modelos Eloquent MongoDB
  Http/
    Controllers/     ← Controladores Inertia
    Middleware/      ← CheckAdmin (isadmin), CheckAdminSuper (isadmin.super), etc.
routes/
  web.php
resources/
  js/
    Pages/           ← PascalCase OBLIGATORIO (Linux es case-sensitive)
      Reports/
      Management/
    Layouts/
      AuthenticatedLayout.vue
```

### Modelos MongoDB
```php
use MongoDB\Laravel\Eloquent\Model;

class ReportPeriod extends Model {
    protected $connection = 'mongodb';
    protected $collection = 'report_periods';
    protected $fillable = ['provider', 'year', 'months', 'updated_by'];
    // NO hay migraciones para Mongo
    // La colección nace en el primer save()
}
```

### Inertia 1.x — flash manual
```php
// HandleInertiaRequests::share() — obligatorio
'flash' => [
    'success' => fn () => $request->session()->get('success'),
    'error'   => fn () => $request->session()->get('error'),
],
```

### Vue 3 — gotchas
```js
// NO desestructurar usePage() — rompe reactividad
const { props } = usePage(); // ❌ — props pierde reactividad
const page = usePage();      // ✅
page.props.flash?.success;   // acceso reactivo

// defineProps defaults para arrays/objetos → función
defineProps({
    enabledMonths: { type: Array, default: () => [] }, // ✅
    enabledMonths: { type: Array, default: [] },        // ❌
});

// Modal siempre con teleport
<teleport to="body">
    <div v-if="show" class="fixed inset-0 z-50 ..."> ... </div>
</teleport>
```

---

## Patrones transversales (todos los proyectos)

### Sin AJAX en SIIEL_4 (filosofía Sebastian)
- Forms `<form method="POST">` tradicionales — recarga la página
- Filtros como `<form method="GET">` con query params
- DataTables client-side sobre filas server-rendered
- JS solo para: init DataTables, init Select2, abrir modales, toggles visuales

### CRUD estándar SIIEL_4
1. Index → tabla server-rendered + DataTables + botón modal create
2. Store → POST → redirect con flash
3. No editar → solo crear y desactivar
4. DDL sin migración → SQL raw entregado al DBA

### Exports Excel (SIIEL_4)
```php
// Namespace: App\Exports\<Categoria>/
// Traits: Exportable + WithHeadings + WithEvents + AfterSheet
// Header color Marketing: FF00AEDD (azul cyan)
// Para >100k filas → CSV StreamedResponse + fputcsv + chunk(500)
```

### Autorización por roles (Spatie)
```php
// Middleware en rutas
Route::group(['middleware' => ['role:Super Admin|Administrador']], function() { ... });

// En Blade
@hasanyrole('Super Admin|Facturacion|Administrador')
    <button>Desactivar</button>
@endhasanyrole
```

### Queue en SIIEL_4
`QUEUE_CONNECTION=sync` — jobs se ejecutan sincrónicamente, sin workers. Los Jobs que implementan `ShouldQueue` en SIIEL corren inline en el mismo proceso.

### Observers — registro en AppServiceProvider
```php
// Siempre al inicio del boot(), antes de otros observers
public function boot() {
    Order::observe(OrderObserver::class);
    Invoice::observe(InvoiceObserver::class);
    WarehouseProducts::observe(WarehouseProductsObserver::class);
    Product::observe(ProductObserver::class);
}
```

### Password en App\User (SIIEL_4)
`setPasswordAttribute` hashea automáticamente. **NUNCA** pre-hashear con `bcrypt()` o `Hash::make()` al asignar a User — produce doble hash.
