---
name: Skills MongoDB en Laravel — patrones y trampas (DIDO)
description: Patrones de Mongo en Laravel. Type-strict en filtros (string vs int), inserts manuales desde Compass, UTCDateTime, queries con $or, regex case-insensitive
type: feedback
originSessionId: 954abf0b-a18e-4927-b193-6a0f109e3046
---
# MongoDB + Laravel — Patrones y trampas (DIDO)

DIDO usa `mongodb/laravel-mongodb`. Mongo es **type-strict** en filtros: `{x: "1"}` ≠ `{x: 1}`. Esto muerde muy seguido.

## Regla 1 — Mongo es type-strict en `where()`

```php
// Modelo declara provider como int:
private function getEnabledMonths(int $provider, string $year): array {
    $record = ReportPeriod::where('provider', $provider)  // int
        ->where('year', $year)                             // string
        ->first();
}
```

Si el documento se insertó con `{provider: "1"}` (string) y la query usa int, **no encuentra nada**. La query no falla, solo retorna `null`.

**How to apply:**
- Al insertar manualmente desde Compass o tinker, respetar tipos del modelo: `provider: 1` (sin comillas), no `"1"`.
- Si vas a debuggear "el documento existe pero el query no lo encuentra", primero `db.coleccion.findOne({provider: {$type: "string"}})` para ver si hay tipos mezclados.
- Castear en el controller no soluciona si el documento ya está mal: `(int) $provider` en el where solo afecta la consulta, no el dato.

**Why:** Sebastian insertó manualmente desde Compass con `"provider": "1"` y el módulo de gestión no encontraba el doc. Resuelto reinsertando con tipo correcto.

**Migración masiva:**
```javascript
db.coleccion.updateMany(
  { provider: { $type: "string" } },
  [{ $set: { provider: { $toInt: "$provider" } } }]
)
```

## Regla 2 — `UTCDateTime` para filtros por fecha

Para filtros de rango por fecha en queries crudas (`OrderSummary::raw`):

```php
use MongoDB\BSON\UTCDateTime;

$startDate = new UTCDateTime(strtotime("$year-$month-01") * 1000);  // ms, no s
$endDate = new UTCDateTime(strtotime("$year-$month-01 +1 month") * 1000);

$match['$or'] = [
    ['created_at' => ['$gte' => $startDate, '$lt' => $endDate]],
    ['date_cancelled' => ['$gte' => $startDate, '$lt' => $endDate]],
];
```

**Trampa:** `UTCDateTime` toma **milisegundos**, `strtotime()` retorna **segundos**. Multiplicar por 1000.

**Por qué `$or` con `created_at` y `date_cancelled`:** una venta puede haberse creado en mes X pero cancelado en mes Y; debe aparecer en el reporte del mes en que se canceló para reflejar el efecto contable. Patrón usado en `ProviderController::getDataOrders` y `ReportController::getDataOrders`.

## Regla 3 — `$regex` case-insensitive para keyword search

```php
['publisher_name' => ['$regex' => $keyword, '$options' => 'i']]
['isbn' => ['$regex' => $keyword, '$options' => 'i']]
['store_order_id' => ['$regex' => $keyword, '$options' => 'i']]
```

**Cuidado con números:** si `store_order_id` está guardado como int y haces regex, no matchea. Patrón que sí funciona:

```php
$numericKeyword = is_numeric($keyword) ? (int) $keyword : null;
$pipeline[] = ['$match' => ['$or' => array_filter([
    ['store_order_id' => ['$regex' => $keyword, '$options' => 'i']],
    $numericKeyword !== null ? ['store_order_id' => $numericKeyword] : null,
])]];
```

`array_filter` quita el `null` si no aplica. Patrón usado en `ProviderController`.

## Regla 4 — `?->months ?? []` para campos que pueden no existir

```php
$record = ReportPeriod::where('provider', $provider)->where('year', $year)->first();
return $record?->months ?? [];
```

En Mongo no hay esquema fijo: un documento puede no tener un campo. Combinar **null-safe operator + null coalescing** para no caer en `Trying to access array offset on null`.

## Regla 5 — `select('campo','_id')` con `unique('_id')` para reducir duplicados

```php
$nameChannels = SalesChannel::whereNotNull('name')
    ->select('name', '_id')
    ->get()
    ->unique('_id')           // dedupe en Collection (PHP), no en query
    ->pluck('name', '_id');
```

`unique()` aquí opera sobre la Collection PHP, no en el `$group` de Mongo. Útil cuando hay duplicados en datos legacy y no quieres tocar la BD.

## Regla 6 — `_id` se compara como string en queries Eloquent

```php
SalesChannel::where('_id', $order['channel'])->first()
```

`mongodb/laravel-mongodb` acepta string para `_id`; convierte a `ObjectId` internamente. NO castear manualmente con `new ObjectId(...)` salvo casos muy específicos.

## Regla 7 — Mongo NO tiene migraciones en DIDO

DIDO usa Laravel pero **no se crean migraciones para Mongo**. Para crear una colección nueva: solo crear el modelo Eloquent (`MongoDB\Laravel\Eloquent\Model`) con `$collection` y `$connection = 'mongodb'`. La colección nace en el primer `save()`.

```php
namespace App\Models;
use MongoDB\Laravel\Eloquent\Model;

class ReportPeriod extends Model {
    protected $connection = 'mongodb';
    protected $collection = 'report_periods';
    protected $fillable = ['provider', 'year', 'months', 'updated_by'];
}
```

## Regla 8 — Pipeline de aggregate con `array_filter` para condicionales

Patrón limpio para construir pipelines dinámicos:

```php
$pipeline = [
    ['$match' => $match],
    ['$sort' => ['created_at' => -1]],
];

if ($status === 'devolution') {
    $pipeline[] = ['$match' => ['cancelled' => true]];
} elseif ($status === 'sale') {
    $pipeline[] = ['$match' => ['$or' => [
        ['cancelled' => ['$exists' => false]],
        ['cancelled' => false],
    ]]];
}

return $collection->aggregate($pipeline);
```

**Why:** mantener el pipeline lineal y agregar etapas según filtros activos hace más legible que armar un solo `$match` enorme con condicionales anidados.
