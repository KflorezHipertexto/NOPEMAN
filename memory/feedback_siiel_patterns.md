---
name: Patrones de desarrollo SIIEL_4 — Lecciones aprendidas
description: Patrones, anti-patrones y skills de debugging aprendidos trabajando en SIIEL_4
type: feedback
originSessionId: 5f62a7da-285d-4570-9082-51341459e4c4
---
## Packs en SIIEL_4 — regla crítica de positions lookup

**Regla:** Las posiciones físicas (`products_location_stock`) de un pack NUNCA están indexadas por `sku_principal`. Siempre están por `sku_secundario`. Cualquier operación sobre posiciones de un pack requiere resolver primero los secundarios.

**Why:** `WarehouseDetalleEnvio.products_id = sku_principal` (el pack como unidad lógica), pero `ProductLocationStock.products_id = sku_secundario` (los componentes físicos). Buscar posiciones por principal no encontrará nada y el descuento fallará silenciosamente sin error.

**How to apply:** Antes de cualquier operación sobre `ProductLocationStock` que venga de `WarehouseDetalleEnvio`, siempre verificar si el `products_id` es un pack principal:

```php
$secundarios = ProductPack::where('sku_principal', $detalle->products_id)
    ->where('estado', 1)
    ->pluck('sku_secundario');

if ($secundarios->isNotEmpty()) {
    // Pack: operar sobre posiciones de CADA secundario
    foreach ($secundarios as $secId) {
        $posiciones = ProductLocationStock::where('products_id', $secId)
            ->where('loc_cod', '!=', 'TRANSITO')
            ->get();
        // ... descuento ...
    }
} else {
    // Producto normal: operar sobre sus propias posiciones
    $posiciones = ProductLocationStock::where('products_id', $detalle->products_id)
        ->where('loc_cod', '!=', 'TRANSITO')
        ->get();
    // ... descuento ...
}
```

Esta distinción aplica en: `enviarRemision`, cualquier auto-descuento masivo, reportes de posiciones y cualquier método nuevo que toque `ProductLocationStock` a partir de una línea de remisión.

**Excepción:** En `elegirPosicionProductoWarehouse` el flujo es al revés — parte de la posición (secundario) y sube al principal. Ahí la detección es `ProductPack::where('sku_secundario', $locat->products_id)`.

---

## Loading button estándar en SIIEL_4 (Blade + jQuery)

**Regla:** El spinner estándar del proyecto usa `spinner-border spinner-border-sm d-none` dentro del botón, activado con jQuery en el evento `submit`.

**HTML:**
```html
<button type="submit" class="btn btn-outline-dark btn-sm" id="btnExportFoo">
    <span class="spinner-border spinner-border-sm d-none" role="status"></span>
    Exportar CSV
</button>
```

**JS para AJAX** (re-habilita en `complete`):
```js
$('#miForm').on('submit', function(e) {
    e.preventDefault();
    const btn = $('#btnExportFoo');
    btn.prop('disabled', true);
    btn.find('.spinner-border').removeClass('d-none');
    $.ajax({ ..., complete: function() {
        btn.prop('disabled', false);
        btn.find('.spinner-border').addClass('d-none');
    }});
});
```

**JS para descarga de archivo** (no AJAX — el browser no dispara "download complete"):
```js
$('#miForm').on('submit', function () {
    const btn = $('#btnExportFoo');
    btn.prop('disabled', true);
    btn.find('.spinner-border').removeClass('d-none');
    setTimeout(function () {   // fallback ~30s
        btn.prop('disabled', false);
        btn.find('.spinner-border').addClass('d-none');
    }, 30000);
});
```

**Why:** El timeout de 30s es el único mecanismo disponible para re-habilitar el botón en descargas directas (POST form), ya que el navegador no expone un evento de "descarga terminada" sin cookies/polling.

---

## Debugging de integraciones externas (VTEX, APIs)

**Regla:** Antes de asumir que el bug está en la lógica, verificar qué retorna realmente la API.

**Why:** En SIIEL_4 los métodos de la API hacen `json_decode()` sobre respuestas crudas. Si la API retorna texto plano en lugar de JSON, el resultado es `null` silencioso que rompe toda la lógica downstream.

**How to apply:** Siempre preguntar: "¿qué retorna exactamente este método cuando el recurso no existe?" Verificar con `is_null()` antes de comparar strings.

---

## Nunca modificar URLs de productos en VTEX al actualizar

**Regla:** `updateProduct` en VtexHandler NUNCA debe cambiar el `LinkId`.

**Why:** El LinkId es la URL del producto en VTEX. Cambiarlo rompe links existentes, afecta SEO y puede romper campañas activas. Diego/el negocio lo definió como regla crítica.

**How to apply:** Si un método de actualización incluye `LinkId` en el payload, verificar que solo envía el valor existente (leído de VTEX) y que no hay ningún loop de reintento que lo pueda modificar.

---

## Guardar siempre el estado local después de operaciones VTEX exitosas

**Regla:** Después de crear/actualizar un producto en VTEX, guardar el resultado en la BD local (`url_vtex`, IDs, etc.).

**Why:** Sin este guardado, la BD local y VTEX se desincronizán. La próxima ejecución no sabe que el producto ya fue creado y vuelve a intentarlo (con el mismo LinkId que puede estar ocupado).

**How to apply:** Revisar que después de operaciones exitosas en VTEX siempre haya un save() a la BD local con el nuevo estado.

---

## Flujo de debug para comandos artisan que no funcionan

Pasos en orden:
1. Revisar qué retorna cada método con `var_dump` temporal en el punto de falla
2. Verificar el tipo de dato retornado (null, string, object, false) antes de asumir el contenido
3. Consultar BD para entender el estado actual del recurso
4. Ejecutar en producción solo después de confirmar la lógica en local

---

## git push origin sebastian_dev:master — cuándo usarlo

**Regla:** Cuando hay WIP sin commitear en archivos que bloquean `git checkout master`, usar push directo en lugar de checkout + merge.

**Why:** Hacer stash de WIP que está "en prueba" puede ser arriesgado si hay conflictos al hacer pop. El push directo evita tocar el working directory.

**How to apply:** Solo cuando sebastian_dev ya está sincronizado con master (git pull previo exitoso). Verificar con `git diff master..sebastian_dev` antes.

---

## PHP local para artisan — siempre usar 7.4 de Laragon

**Regla:** El CLI del sistema es PHP 8.1, incompatible con Laravel 7. Para cualquier comando artisan local usar el binario de Laragon.

**How to apply:**
```bash
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan [comando]
```

---

## Observer + propiedades PHP para lógica cross-cutting sin acoplar controllers

**Regla:** Cuando un proceso de negocio (ej. registrar pagos) debe dispararse en múltiples flujos sin repetir código en cada controller, usar Eloquent Observers. Para pasar datos transientes (que no van a BD) al Observer, declarar propiedades PHP públicas en el Model.

**Why:** Si se insertan registros manualmente en cada método del controller (generarOrden, cancelar, facturar...), cualquier nuevo flujo que olvide el insert genera datos inconsistentes silenciosamente.

**How to apply:**
```php
// En el Model — propiedad PHP (no Eloquent attribute, no va a BD)
public $payment_amount = null;
public $second_payment_amount = null;

// En el controller — ANTES del save()
$order->payment_amount = $request->input('payment_amount_1');
$order->save(); // dispara Observer::created()

// En el Observer — lee la propiedad en memoria
public function created(Order $order) {
    if (is_null($order->payment_amount)) return; // guard: solo actúa si fue seteada
    OrderPaymentMethod::firstOrCreate([...]);
}
```
La propiedad pública declara en la clase → PHP la setea directamente, NO pasa por `__set()` de Eloquent → NO entra en `getDirty()` → NO va al SQL.

---

## LEFT JOIN directo vs subquery correlacionado en reportes

**Regla:** Elegir según el resultado esperado por fila:
- **Una fila por método de pago** (con su monto individual) → LEFT JOIN directo + GROUP BY incluye `opm.id`
- **Una fila por orden** (con todos los métodos concatenados) → subquery correlacionado con GROUP_CONCAT

**Why:** Un LEFT JOIN directo a `order_payment_methods` sin incluir `opm.id` en el GROUP BY colapsa los métodos en una sola fila (como GROUP_CONCAT). Incluyendo `opm.id` en GROUP BY se obtiene una fila por método SIN multiplicar los `SUM()` de otras tablas JOIN.

**How to apply:**
```php
// Una fila por método (con monto real)
->leftJoin('order_payment_methods as opm', fn($j) =>
    $j->on('opm.order_id', '=', 'orders.id')->where('opm.status', 1))
->groupBy('orders.id', 'i.status', 'opm.id')
// + COALESCE(opm.payment_method, orders.payment_method) para retrocompatibilidad

// Agregar sin multiplicar SUM → subquery correlacionado
DB::raw("(SELECT GROUP_CONCAT(...) FROM order_payment_methods WHERE order_id = orders.id) as metodos_pago")
```

---

## Deploy desde el servidor — no usar alias SSH

**Regla:** El alias `siiel4` y `ssh siiel4 "..."` están configurados SOLO en la máquina local de Sebastian (Windows). Desde dentro del servidor ese alias no existe.

**Why:** El intento `ssh siiel4 "bash ~/deploy.sh"` desde el servidor falla con "Name or service not known".

**How to apply:**
- Desde **local (Windows):** `ssh siiel4 "bash ~/deploy.sh"`
- Desde **el servidor directamente:** ejecutar los pasos del deploy uno a uno:
```bash
git pull origin master
php artisan config:cache
php artisan view:cache
php artisan queue:restart
```

---

## Anulaciones y products_location_stock — regla del TRANSITO

**Regla:** En `processAnulationInvoiceAuthorization()`, solo crear un registro TRANSITO en `products_location_stock` si la orden TIene factura (`!empty($order->invoice)`) Y el producto fue físicamente pickeado (`picked_quantity >= 1`). Si la orden NO tiene factura → no tocar `products_location_stock` en absoluto.

**Condición correcta (línea ~517 en AuthorizationsController.php):**
```php
$debeGuardar = !empty($order->invoice) && !is_null($order_product->picked_quantity) && $order_product->picked_quantity >= 1;
```

**Why:** Para facturar se DEBE hacer picking. Si no hay factura, el picking puede haber ocurrido parcialmente pero la anulación debe solo revertir `warehouse_products.cantidad` — no crear una posición TRANSITO fantasma. El bug anterior usaba `empty($order->invoice) || ...` que creaba TRANSITO siempre que NO había factura (lógica invertida).

**How to apply:**
- Sin factura → el `restoreStockFromCancellation()` ya maneja el stock; no agregar TRANSITO.
- Con factura + picking hecho → crear TRANSITO (libros físicamente sacados deben regresar por recepción).
- `picked_quantity` solo se setea en órdenes que pasan por `PickingController` (web/marketplace). Órdenes creadas en bodega directa (`create_orders`) tienen `picked_quantity = null` → `$debeGuardar = false` → correcto, no se crea TRANSITO.

---

## LEFT JOIN opm en reportes detallados — multiplicación de filas intencional

**Regla:** En reportes donde el resultado es UNA FILA POR PRODUCTO (como `newSalesReport`/`excelSalesReport`), el LEFT JOIN a `order_payment_methods` SIN filtrar por `is_secondary` genera filas multiplicadas intencionalmente: una por cada método de pago.

**Why:** A diferencia de `informeVentasBodega()` (que agrupa con `GROUP BY opm.id`), en los reportes de facturación se quiere ver el detalle de cada método como fila separada. Con `CASE WHEN is_secondary=0 THEN amount ELSE NULL END` cada fila muestra solo su monto.

**How to apply:**
- Reporte RESUMEN por orden → `GROUP BY orders.id, opm.id` (una fila por método por orden)
- Reporte DETALLE por producto → LEFT JOIN libre + `CASE WHEN is_secondary` (una fila por opm por producto)
- En ambos casos usar el status en el ON del LEFT JOIN: `$join->where('opm.status', 1)` para no excluir órdenes sin opm.
- `excelSalesReportMx()` es independiente — NO propagar el mismo JOIN ahí.

---

## Extender columnas en ExcelReportInvoice — patrón de actualización

**Regla:** Al agregar columnas al Excel de facturación, actualizar CUATRO puntos en `ExcelReportInvoice.php`:
1. Array `headings()` — agregar los títulos al final
2. Método `map()` — agregar los valores al final del array `$info`
3. `$rowRango = 'XX' . $this->row` — cambiar la letra de columna al nuevo máximo
4. `->getStyle('A1:XX1')` del header — usar la misma letra nueva
5. `->getColumnDimension('XX')->setWidth(N)` — agregar entrada por cada columna nueva

**Why:** El rango controla el borde/color del header y de toda la tabla. Si no se actualiza, las columnas nuevas quedan sin estilo.

**How to apply:** Contar columnas: A=1 → Z=26, AA=27... AL=38, AM=39, AN=40, AO=41. Al agregar 3 columnas a AL el nuevo máximo es AO.

---

## Patrón payment_change para manejo de cambio en caja

**Regla:** Cuando hay dos métodos de pago y el primero (Efectivo) puede dar cambio, NO capturar el monto al guardar. En su lugar, pasar `payment_change` como campo hidden y usarlo en el controller/caja:
- `order->payment_amount` = primaryAmount - paymentChange (monto neto Efectivo)
- `order->second_payment_amount` = secondaryAmount tal cual (sin cap)
- En caja: crear movimiento `venta` con primaryAmount + movimiento `egreso` con paymentChange

**Why:** Capping del segundo pago fue rechazado. El "cambio" pertenece al flujo de efectivo, no a la reducción del segundo método. Así los montos en `order_payment_methods` son los reales ingresados, y la caja refleja el flujo neto.

**How to apply:**
- Excluir "Efectivo" del select de pago 2 (el cambio siempre viene del pago 1)
- El JS guarda `diff` en `<input name="payment_change" hidden>` al calcular
- El controller: `$order->payment_amount = $primaryAmount - $paymentChange`
- En caja: si `$paymentChange > 0` → crear `egreso` por ese monto

---

## Caja del día — patrón de saldo por suma de movimientos

**Regla:** El saldo de una caja se calcula como `monto_base + sum(ventas) + sum(ingresos) - sum(egresos)`. Los movimientos tienen `tipo` en lugar de cantidad firmada para mayor claridad en UI y reportes.

**Why:** Facilita filtrar por tipo en la vista (`WHERE tipo = 'venta'`) y mostrar colores distintos sin hacer suma con números negativos.

**How to apply:**
- Modelos: `WarehouseCaja::saldo()` usa 3 queries; `totalVentas()` solo suma tipo=venta
- Controller: calcular ventas/ingresos/egresos/saldo por separado y pasar a la vista
- Solo `Efectivo` en `$metodosEfectivo = ['Efectivo']` genera movimientos de caja; otros métodos no

---

## Anti-patrón: freshTimestamp() en Eloquent rompe inserts

**Regla:** NUNCA sobrescribir `freshTimestamp()` en un Model Eloquent para forzar timezone. El override corrompe el sistema de timestamps de Eloquent y causa que `create()` no inserte ningún registro (falla silenciosamente en Laravel 7).

**Why:** Sebastian lo experimentó en `WarehouseCajaMovimiento` — al agregar `freshTimestamp()` devolviendo `Carbon::now('America/Bogota')`, dejaron de insertarse registros por completo sin lanzar excepción visible.

**How to apply:** Para timestamps con timezone específico en Colombia:
1. Agregar `'created_at'` al `$fillable` del Model
2. Pasar `'created_at' => Carbon::now('America/Bogota')` explícitamente en cada `create([])`
3. Compartir la instancia `$nowBogota = Carbon::now('America/Bogota')` si hay varios creates en el mismo método
```php
// En Model:
protected $fillable = ['caja_id', 'tipo', ..., 'created_at'];

// En Controller:
$nowBogota = Carbon::now('America/Bogota');
WarehouseCajaMovimiento::create([..., 'created_at' => $nowBogota]);
```

---

## status=1 para movimientos activos en warehouse_caja_movimientos

**Regla:** Todos los movimientos de caja (venta, ingreso, egreso) deben crearse con `status=1`. Status=0 significa anulado/cancelado, equivalente a `opm.status=0`.

**Why:** Bug encontrado en `generarOrdenWarehouse()` donde los creates usaban `status=0` por error, haciendo que `showCaja()` (que filtra `where('status', 1)`) no mostrara las ventas de órdenes.

**How to apply:** Al crear cualquier `WarehouseCajaMovimiento::create([])`, siempre `'status' => 1`. Solo poner 0 al ANULAR un movimiento existente con `->update(['status' => 0])`.

---

## Sin migraciones — cambios de esquema solo con SQL raw

**Regla:** En SIIEL_4 NO se usan migraciones de Laravel. Nunca crear archivos en `database/migrations/`.

**Why:** Política del proyecto. El sistema de migraciones de Laravel nunca se ha usado en SIIEL_4.

**How to apply:** Cuando se necesite crear un índice, columna o tabla, entregar el SQL raw para ejecutar directamente en la base de datos. Ej: `ALTER TABLE ... ADD INDEX ...`.

---

## Exports pesados — dos tipos de problema y su solución

### Problema 1: Timeout (60s exceeded)
**Causa:** Query sin índice en columnas del WHERE. MySQL hace full scan.
**Solución:** Índice compuesto `(col_a, col_b, col_c)` para `WHERE col_a=X AND col_b=Y ORDER BY col_c`. + `set_time_limit(0)` en el controller.
```sql
ALTER TABLE t ADD INDEX idx_name (col_a, col_b, col_c);
```

### Problema 2: Memory exhausted (512MB exceeded) con XLSX
**Causa:** PhpSpreadsheet acumula TODAS las filas en el objeto XLS en memoria antes de escribir. `FromQuery` + `WithCustomChunkSize` solo chunka los SELECTs a BD — no el buffer de PhpSpreadsheet. Con ~370k filas supera 512MB.
**Solución:** Abandonar `Excel::download()` para datasets grandes. Usar `StreamedResponse` + CSV con `fputcsv` + `chunk(500)`. PHP nunca acumula más de 500 filas.

```php
public function exportHeavy(Request $request) {
    set_time_limit(0);
    $headers = [
        'Content-Type'        => 'text/csv; charset=UTF-8',
        'Content-Disposition' => 'attachment; filename="export.csv"',
        'Pragma'              => 'no-cache',
        'Cache-Control'       => 'must-revalidate, post-check=0, pre-check=0',
        'Expires'             => '0',
    ];
    $callback = function () use ($id) {
        $handle = fopen('php://output', 'w');
        fputs($handle, "\xEF\xBB\xBF"); // BOM UTF-8 para Excel
        fputcsv($handle, ['COL1', 'COL2'], ';');
        Model::where('x', $id)->chunk(500, function ($rows) use ($handle) {
            foreach ($rows as $row) {
                fputcsv($handle, [$row->col1, $row->col2], ';');
            }
        });
        fclose($handle);
    };
    return response()->stream($callback, 200, $headers);
}
```

**Why:** El BOM `\xEF\xBB\xBF` + separador `;` hace que Excel abra el CSV con tildes/ñ correctos sin configuración extra. El CSV es aceptable para reportes operativos — no se necesita XLSX salvo que haya formato especial.

---

## Cherry-pick para hotfixes sin arrastrar todo sebastian_dev

**Regla:** Cuando sebastian_dev tiene WIP sin deployar pero hay un fix crítico listo, usar `git cherry-pick <hash>` en master en lugar de merge completo.

**Why:** El merge completo traería todos los archivos WIP de sebastian_dev, lo que puede romper producción.

**Gotchas críticos aprendidos en prod:**
1. **Verificar siempre la rama ANTES del cherry-pick.** El prompt del terminal puede mentir. Usar `git branch --show-current`.
2. **Identificar el hash correcto** con `git log --oneline sebastian_dev -10` y confirmar con `git show --stat <hash>` que los archivos sean los correctos.
3. **Cherry-pick vacío** ("empty, possibly due to conflict resolution") = o estás en la rama equivocada, o el commit ya está en el destino. Hacer `--abort` y revisar desde cero.

**How to apply:**
```bash
# 1. Commitear el fix en sebastian_dev y pushear
git add <archivos>
git commit -m "feat: ..."
git push origin sebastian_dev

# 2. Encontrar el hash exacto y verificar archivos
git log --oneline sebastian_dev -10
git show --stat <hash>        # confirmar que son los archivos correctos

# 3. Cambiar a master y verificar que realmente estás ahí
git checkout master
git branch --show-current     # debe decir "master"
git pull origin master

# 4. Cherry-pick y push
git cherry-pick <hash>
git push origin master

# 5. Volver a sebastian_dev
git checkout sebastian_dev
```
