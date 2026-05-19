---
name: Automatización — Jobs, Commands, Observers, Scheduler
description: Patrones de automatización en SIIEL_4: Observers Eloquent, artisan Commands, Jobs en cola sync, Scheduler con Kernel.php, y reglas de diseño
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Automatización — Patrones Cross-Project

---

## 1. Observers Eloquent — Reglas de diseño

### Regla de oro: nunca propagar excepciones
```php
public function updated(Order $order): void
{
    try {
        // lógica de integración / side effects
        $this->syncExternalSystem($order);
    } catch (\Exception $e) {
        logger()->error("[OrderObserver] order_id:{$order->id} — " . $e->getMessage());
        // NO re-lanzar — el negocio sigue aunque la integración falle
    }
}
```

### Cuándo usar Observer vs lógica en Controller
| Usar Observer | Usar Controller |
|---|---|
| Side effects que deben ocurrir en CUALQUIER flujo | Lógica específica de ese endpoint |
| Registros en tablas de trazabilidad | Validaciones de entrada |
| Sincronización con sistemas externos | Respuesta al usuario |
| Cross-cutting concerns (auditoría, pagos) | Lógica de negocio principal |

### Patrón de propiedades transientes para pasar datos al Observer
```php
// En Model — propiedad PHP (no columna BD, no Eloquent attribute)
class Order extends Model {
    public $payment_amount = null;        // transiente — no va a BD
    public $second_payment_amount = null; // transiente — no va a BD
}

// En Controller — asignar ANTES del save()
$order->payment_amount = $request->input('payment_amount_1');
$order->save(); // dispara Observer::created()

// En Observer — guard para evitar actuar en otros flujos
public function created(Order $order): void
{
    if (is_null($order->payment_amount)) return; // guard
    OrderPaymentMethod::firstOrCreate([
        'order_id' => $order->id,
        'payment_method' => $order->payment_method,
        'amount' => $order->payment_amount,
        'is_secondary' => 0,
    ]);
}
```

### Guard contra duplicación con legacy (triggers MySQL)
Antes de implementar un Observer nuevo, verificar:
```sql
SHOW TRIGGERS FROM siiel_4 WHERE Event_object_table = 'warehouse_products';
```
Si el trigger ya hace lo mismo → NO crear Observer (duplicación funcional). Caso real: Observers Amazon comentados porque triggers MySQL ya insertan en `products_tail`.

### UPSERT en lugar de CREATE en colas
```php
// MAL — falla si ya existe, no idempotente
AmazonProductTail::create([...]);

// CORRECTO — idempotente, el WHERE debe coincidir con unique constraint
AmazonProductTail::updateOrCreate(
    ['product_id' => $id, 'connection_id' => $cid, 'type' => 'stock'],
    ['product_id' => $id, 'connection_id' => $cid, 'type' => 'stock']
);
```

### Registro de Observers en AppServiceProvider
```php
public function boot()
{
    // Al inicio del boot(), antes de otros observers
    Order::observe(OrderObserver::class);
    Invoice::observe(InvoiceObserver::class);
    WarehouseProducts::observe(WarehouseProductsObserver::class);
    Product::observe(ProductObserver::class);
}
```

---

## 2. Artisan Commands — Patrones

### Estructura canónica
```php
<?php
namespace App\Console\Commands\Marketplace\Amazon;

use Illuminate\Console\Command;

class ManageProductsTail extends Command
{
    protected $signature = 'amazon:manage_products_tail 
                           {--connection= : ID de la conexión}
                           {--action= : create|price|stock|offer|image}
                           {--sku= : SKU específico (opcional)}';

    protected $description = 'Procesa cola de actualizaciones Amazon';

    const BATCH_SIZE = 100;

    public function handle()
    {
        $connectionId = $this->option('connection');
        $action = $this->option('action');
        $sku = $this->option('sku');

        // 1. Validar opciones
        if (!$connectionId || !$action) {
            $this->error('Faltan opciones requeridas');
            return 1;
        }

        // 2. Lógica principal con try-catch
        try {
            $this->processItems($connectionId, $action, $sku);
        } catch (\Throwable $e) {
            logger()->error("[ManageProductsTail] " . $e->getMessage());
            $this->error($e->getMessage());
            return 1;
        }

        return 0;
    }
}
```

### Comandos activos en SIIEL_4 (referencia)

**Amazon:**
- `amazon:diagnose --connection=31`
- `amazon:manage_products_tail --action=[create|price|stock|offer|image] [--sku=ID]`
- `amazon:get_orders --created_at=YYYY-MM-DD [--order_id=X] [--process=false]`
- `amazon:check_order --order_id=XXX`
- `amazon:enrich_orders [--order_id=X] [--limit=N]`

**Magento:**
- `mg2:promolibro [--sku=ID] [--all] [--task] [--manufacturer=ID] [--limit=50]`
- `mg2:sps --connection=N [--sku=ID]`

**Catálogo/Mercados:**
- `products:sync_markets --market=task`
- `vtex:sps --connection=N [--sku=ID]`

**Buscalibre:**
- `buscalibre:fetch-emails`
- `buscalibre:process-orders`

---

## 3. Jobs — Patrones en SIIEL_4

### QUEUE_CONNECTION=sync en SIIEL_4
Los Jobs que implementan `ShouldQueue` se ejecutan **sincrónicamente** en SIIEL_4. No hay workers paralelos. Esto significa:
- Los Jobs son básicamente clases con lógica encapsulada, no son asíncronos
- No hay race conditions entre jobs por concurrencia
- El único vector de re-ejecución es correr el command dos veces

### Estructura de Job en SIIEL_4
```php
class ProcessBuscalibreFileJob implements ShouldQueue
{
    use Dispatchable, InteractsWithQueue, Queueable, SerializesModels;

    public $tries = 3;
    public $timeout = 300;
    public $backoff = [30, 60, 120];

    public function __construct(private readonly string $fileId) {}

    public function handle(
        CsvParserService $parser,
        InventoryMatcherService $matcher,
        OrderCreatorService $creator,
        TeamsNotificationService $teams
    ): void {
        // lógica modular por services
    }

    public function failed(\Throwable $exception): void {
        logger()->error("[ProcessBuscalibreFileJob] {$this->fileId} — " . $exception->getMessage());
    }
}
```

### Job que wrappea un Command (Magento/Promolibro)
```php
class SyncPromolibroProductJob implements ShouldQueue
{
    public $tries = 3;
    public $timeout = 120;
    public $backoff = [30, 60, 120];

    public function handle(): void
    {
        Artisan::call("mg2:promolibro --sku={$this->sku}");
        // La lógica de error vive en el command, no en el job
    }
}
```

---

## 4. Scheduler (Kernel.php)

### Estructura en Kernel.php
```php
protected function schedule(Schedule $schedule)
{
    // Amazon — schedulers comentados, listos para activar
    // $schedule->command('amazon:manage_products_tail --action=create')->everyThreeMinutes();
    // $schedule->command('amazon:manage_products_tail --action=price')->everyTwoMinutes();
    // $schedule->command('amazon:manage_products_tail --action=stock')->everyTwoMinutes();
    // $schedule->command('amazon:manage_products_tail --action=image')->everyFifteenMinutes();

    // Magento Promolibro — activo
    $schedule->command('mg2:promolibro --task')->everyThreeMinutes();

    // productos:sync_markets — activo (mercados en general)
    $schedule->command('products:sync_markets --market=task')->everyTwoMinutes();

    // Buscalibre — ventanas horarias
    $schedule->command('buscalibre:fetch-emails')
        ->everyThirtyMinutes()
        ->between('06:00', '12:00')
        ->timezone('America/Bogota')
        ->withoutOverlapping();

    $schedule->command('buscalibre:fetch-emails')
        ->everyThirtyMinutes()
        ->between('15:00', '18:00')
        ->timezone('America/Bogota')
        ->withoutOverlapping();

    $schedule->command('buscalibre:process-orders')
        ->everyThirtyMinutes()
        ->between('06:00', '12:00')
        ->timezone('America/Bogota')
        ->withoutOverlapping();

    $schedule->command('buscalibre:process-orders')
        ->everyThirtyMinutes()
        ->between('15:00', '18:00')
        ->timezone('America/Bogota')
        ->withoutOverlapping();
}
```

### Buenas prácticas de scheduler
- Usar `withoutOverlapping()` para commands lentos — evita que una ejecución pise la anterior
- Usar `timezone('America/Bogota')` para ventanas horarias colombianas
- Ventanas horarias (`between`) para no correr fuera de horario de negocio
- Comentar schedulers en lugar de eliminar cuando se suspenden temporalmente

---

## 5. Automatización del flujo de legados (triggers MySQL)

SIIEL_4 tiene un sistema de automatización legacy basado en triggers MySQL:

```sql
-- Trigger after_update_warehouse_products
-- Dispara cuando cambia cantidad/pvp/estado en warehouse_products
-- INSERT en products_tail con columnas vtex/amazon/falabella/linio/mlb

-- Bug de precedencia (NO tocar — opera estable):
IF NEW.estado <> OLD.estado OR
   NEW.cantidad <> OLD.cantidad OR
   NEW.pvp <> OLD.pvp AND          -- AND tiene precedencia > OR
   NEW.id_warehouse = 1 THEN
-- Resultado: trigger inserta para CUALQUIER cambio de estado/cantidad sin importar bodega
```

**Regla:** No tocar estos triggers. Están operando estables en producción aunque tengan el bug de precedencia.

**El pipeline legacy:**
```
Trigger → products_tail → products:sync_markets (c/1-3min) → UpdateMarkets.php → 
  ├── actualizarVtex() → marketplace logic
  ├── actualizarAmazon() → marketplace_amazon_products_tail
  └── actualizarMagento() → Magento API / mg2:promolibro si manufacturer=259
```

---

## 6. Patrones de log en automatizaciones

```php
// Logger con contexto suficiente para debugging en producción
logger()->error("[NombreDelCommand/Observer] entity_id:{$id} accion:{$accion} — " . $e->getMessage());

// Canales de log por módulo (Magento)
\Log::channel('mg2_promolibro')->info("SKU {$sku}: " . $result);

// Log de Amazon (storage/logs/amazon/)
\Log::channel('amazon')->error("connection:{$cid} sku:{$sku} — " . $e->getMessage());
```

---

## 7. Anti-patrones de automatización

- Observer que hace DB query costosa en cada `updated()` sin verificar `wasChanged()` → performance hit
- `Tail::create([...])` en lugar de `updateOrCreate` → duplicate key en re-ejecuciones
- try-catch vacío (sin log) en integraciones → debugging imposible en producción
- Triggers MySQL + Observers PHP tocando la misma tabla → inserts duplicados
- `dd()` dentro de un Job o Command → mata el proceso sin log de error
- Scheduler sin `withoutOverlapping()` para commands lentos → ejecuciones simultáneas
- Commands que no retornan exit code (0=OK, 1=error) → scheduler no puede detectar fallos
