---
name: Testing — Estrategia de validación en SIIEL_4/SPSA/DIDO
description: No hay suite de tests formales. Estrategia práctica: validación manual en local, tinker para queries, verificación post-deploy, flujos críticos a probar siempre
type: feedback
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Testing — Estrategia Práctica

SIIEL_4, SPSA y DIDO no tienen suites de tests automatizados (PHPUnit, Jest, etc.). La validación es manual con un protocolo claro.

---

## Principio: probar el golden path + edge cases antes de deploy

Antes de hacer push a `master` y deployar:
1. Probar el golden path del feature (flujo feliz completo)
2. Probar los edge cases conocidos del módulo
3. Verificar que los módulos relacionados no regresaron

---

## Herramientas de validación local

### Tinker (queries de lectura)
```bash
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan tinker

# En tinker:
App\Entities\Catalog\Product::find(429526)
App\Entities\Catalog\ProductPack::where('sku_principal', 429526)->get()
App\Entities\Invoices\Order::find(456732)->orderProducts
DB::enableQueryLog(); /* queries... */ DB::getQueryLog()
```

### Ver SQL generado
```php
DB::enableQueryLog();
// ejecutar la lógica que genera queries
dd(DB::getQueryLog()); // muestra SQL + bindings
```

### Verificar integridad de un flujo
```php
// Ejemplo: verificar que el pack se factura correctamente
$order = Order::find(456732);
$reportDetails = ReportSalesDetail::where('orders_id', $order->id)->get();
// ¿Hay filas para los secundarios del pack (54 y 55)? ¿No para el principal (429526)?
```

---

## Flujos críticos a validar siempre (checklist por módulo)

### Facturación (validateOrder)
```
[ ] Crear pedido con 1 libro normal → facturar → verificar report_sales_detail con porcentaje correcto
[ ] Crear pedido con 1 pack → facturar → verificar: 0 filas del pack, N filas de secundarios
[ ] Facturar con promoción vigente → verificar porcentaje efectivo en report_sales_detail
[ ] Facturar con ebook → verificar asignación DIDO en asignaciones_dido
[ ] Facturar orden Buscalibre → verificar correo de novedades enviado (novedad_email_sent=1)
```

### Remisiones y picking
```
[ ] Agregar producto normal a remisión → inventarioHipertexto = cantidad
[ ] Pickear parcialmente → inventarioHipertexto decrece correctamente (max(0, inv - cant))
[ ] Enviar remisión con picking pendiente → auto-descuento de posiciones
[ ] Eliminar línea con picking parcial → TRANSITO = solo lo pickeado
[ ] Repetir con pack → posiciones son de secundarios, no del principal
```

### Packs
```
[ ] Reserva: stock de secundarios decrece, kardex tipo 8 creado
[ ] Facturación: report_sales_detail tiene filas de secundarios (no del pack)
[ ] Anulación: stock de secundarios se restaura, kardex tipo 9
[ ] Factura legacy (pre-2026-04-30): anulación detecta la fila del pack directamente
```

### Amazon
```
[ ] amazon:diagnose --connection=31 → todas las APIs responden OK
[ ] Cambiar pvp en warehouse_products → trigger → products_tail → amazon:manage_products_tail --action=price --sku=X
[ ] getListingsItem post-patch → ACCEPTED + BUYABLE
[ ] Si DISCOVERABLE → usar --action=offer (precio+stock juntos)
```

### Buscalibre
```
[ ] buscalibre:fetch-emails → revisa buzón, sube a OneDrive
[ ] buscalibre:process-orders → parsea CSV, crea orden, notifica Teams
[ ] Stock suficiente en multiple ISBN → reparte correctamente por warehouse_product_id
[ ] Stock insuficiente → no guarda negativo, omite silenciosamente
[ ] Facturar orden Buscalibre → correo novedades enviado
```

---

## Validación en producción post-deploy

```bash
# 1. Verificar commit activo
ssh siiel4 "git -C /home/siiel/siiel_4 log --oneline -3"

# 2. Revisar log de errores
ssh siiel4 "tail -30 /home/siiel/siiel_4/storage/logs/laravel.log"

# 3. Verificar que las nuevas rutas responden
curl -I https://siiel.hipertexto.com.co/nueva-ruta

# 4. Probar funcionalidad manualmente en la UI de producción
```

---

## Estrategia por tipo de cambio

### Cambio en validateOrder (facturación)
**Riesgo alto** — impacta revenue. Siempre:
1. Crear pedido de prueba en local con exactamente el tipo de producto que afecta
2. Facturar y verificar en BD: `report_sales`, `report_sales_detail`, `warehouse_historial`
3. Anular y verificar que el stock se restaura
4. Verificar que el cambio no afecta tipos de producto no relacionados (pack vs normal, ebook vs impreso)

### Cambio en Observer
**Riesgo medio** — puede causar FK errors silenciosos. Siempre:
1. Verificar que el Observer tiene try-catch completo
2. Provocar el evento que dispara el Observer en local y revisar BD
3. Verificar que no hay duplicación con triggers MySQL existentes

### Cambio en API REST
1. Usar curl o Tinker para llamar el endpoint directamente
2. Verificar el shape de respuesta (`success`, `message`, `data`)
3. Probar casos de error (400, 422, 404)

### Cambio en imports CSV
1. Probar con archivo "bueno" (CSV normal)
2. Probar con archivo "malo" (bytes de control, encoding raro)
3. Verificar idempotencia (importar dos veces el mismo archivo)

### Cambio de esquema (nueva columna/tabla)
1. Aplicar SQL en local primero
2. Verificar que la aplicación arranca sin errores
3. Probar el flujo que usa la nueva columna
4. Verificar COALESCE retrocompatible si es necesario

---

## Debugging durante validación

### Ver BD sin tinker (queries rápidas)
```bash
# Conectar a MySQL local
mysql -u root siiel_4

# O ejecutar query directa
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan tinker --execute="dd(DB::table('orders')->orderByDesc('id')->first())"
```

### Log temporal
```php
// En lugar de dd() → usar Log para no matar el request
\Log::info('DEBUG validateOrder: ', ['porcentaje' => $porcentaje, 'promo' => $promoApplied?->id]);
// Ver en: storage/logs/laravel.log
```

### Verificar con QueryLog
```php
DB::enableQueryLog();
// ... código a probar ...
\Log::info('QUERIES:', DB::getQueryLog());
DB::disableQueryLog();
```

---

## Lo que NO necesita testing exhaustivo

- Código que ya funciona en producción sin cambios (no regresión si no se tocó)
- Lógica de UI pura (validaciones HTML5, DataTables init, Select2) — basta con ver que funciona visualmente
- Configuraciones de cron que solo cambian frecuencia
- Migrations (no existen en SIIEL_4)
- Exports Excel de datos existentes — si el query retorna bien, el Excel estará bien

---

## Reglas de "definition of done" en SIIEL_4

Una tarea está completa cuando:
1. Funciona el golden path en local con PHP 7.4
2. No hay `dd()` o `var_dump()` olvidados en el código
3. Los edge cases documentados del módulo siguen funcionando
4. El log no muestra nuevos errores
5. Sebastian probó la UI (si es feature de frontend) y dio OK
