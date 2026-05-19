---
name: Cron Jobs y Scheduler — SIIEL_4
description: Todos los cron jobs y schedulers activos e inactivos en SIIEL_4: frecuencias, ventanas horarias, dependencias y estado al 11-may-2026
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Cron Jobs y Scheduler — SIIEL_4

`Kernel.php` en `app/Console/Kernel.php`. El cron del servidor ejecuta `php artisan schedule:run` cada minuto.

---

## Estado al 11-may-2026

### Activos en producción

| Command | Frecuencia | Ventana | withoutOverlapping | Notas |
|---|---|---|---|---|
| `products:sync_markets --market=task` | everyTwoMinutes | — | No | Pipeline legacy VTEX/Amazon/Magento |
| `mg2:promolibro --task` | everyThreeMinutes | — | No | Incremental Promolibro desde products_tail |
| `buscalibre:fetch-emails` | everyThirtyMinutes | 6:00-12:00 Bogotá | Sí | Lectura buzón + subida OneDrive |
| `buscalibre:fetch-emails` | everyThirtyMinutes | 15:00-18:00 Bogotá | Sí | Segunda ventana |
| `buscalibre:process-orders` | everyThirtyMinutes | 6:00-12:00 Bogotá | Sí | Procesa CSVs OneDrive → pedidos |
| `buscalibre:process-orders` | everyThirtyMinutes | 15:00-18:00 Bogotá | Sí | Segunda ventana |

### Comentados (listos para activar)

| Command | Frecuencia planificada | Cuándo activar |
|---|---|---|
| `amazon:manage_products_tail --action=create` | everyThreeMinutes | Tras deploy Amazon y limpieza BD |
| `amazon:manage_products_tail --action=price` | everyTwoMinutes | Tras deploy Amazon |
| `amazon:manage_products_tail --action=stock` | everyTwoMinutes | Tras deploy Amazon |
| `amazon:manage_products_tail --action=image` | everyFifteenMinutes | Tras deploy Amazon |

### Inactivos (código intacto, sin uso programado)

| Command | Estado | Razón |
|---|---|---|
| `mg2:promolibro --all` | Comentado desde 2026-05-05 | Sobrecarga sobre Magento; usar `--task` |
| `amazon:process_tail` | Sin cron | Código batch JSON_LISTINGS_FEED — descartado |
| `amazon:manage_feeds` | Sin cron | Polling de feeds — descartado |

---

## Detalle por comando

### `products:sync_markets --market=task`
- **Archivo:** `app/Console/Commands/Catalog/UpdateMarkets.php`
- **Hace:** consume `products_tail` (cola del trigger MySQL), sincroniza a VTEX, Amazon tail e inserta a Magento
- **Dependencias:** `products_tail` nutrída por trigger MySQL `after_update_warehouse_products`
- **Output:** log en Laravel log estándar
- **Risk:** si falla, se acumula en `products_tail` — la próxima ejecución retoma

### `mg2:promolibro --task`
- **Archivo:** `app/Console/Commands/Magento2/MGPromolibroFullProduct.php`
- **Hace:** INNER JOIN `products_tail + products` con `manufacturers_id=259`, `pt.estado=0`, `pt.tipo=1`, ORDER BY `pt.id` DESC LIMIT 50
- **Log:** `storage/logs/mg2/promolibro_sync.log`
- **Capacidad:** ~1.000 productos/hora
- **No modifica products_tail** — el flag `estado` lo sigue marcando `actualizarTodos`
- **Risk:** si la API de Magento está caída, el cron falla silenciosamente — revisar log periódicamente

### `buscalibre:fetch-emails`
- **Archivo:** `app/Console/Commands/Buscalibre/FetchBuscalibreEmails.php`
- **Hace:** lee buzón `coordlogistica.ucl@hipertexto.com.co` via Graph API, sube CSV a OneDrive
- **Idempotencia:** por `message_id` en `buscalibre_fetched_emails`
- **Token Graph:** cache `buscalibre_graph_access_token` TTL 50 min
- **Risk:** si el token de Graph expira o los permisos cambian → 401/403 silencioso

### `buscalibre:process-orders`
- **Archivo:** `app/Console/Commands/Buscalibre/ProcessBuscalibreOrders.php`
- **Hace:** detecta CSVs nuevos en OneDrive, encola `ProcessBuscalibreFileJob` (sync), crea pedidos, notifica Teams
- **Idempotencia:** por `onedrive_file_id` en `buscalibre_orders_by_email`
- **Risk:** si Teams Webhook no responde → falla silenciosa (log warning); el pedido se crea igual

### `amazon:manage_products_tail --action=X` (cuando se active)
- **Archivo:** `app/Console/Commands/Marketplace/Amazon/ManageProductsTail.php`
- **Hace:** procesa hasta 100 SKUs del tail con la acción indicada via Listings Items API
- **Tiempo estimado:** ~40 seg para 100 SKUs (dentro del margen para scheduler de 2-3 min)
- **Risk:** si `marketplace_amazon_products_tail` tiene registros con `connection_id` inválido → FK error. **Solución antes de activar:** limpiar connection_id=0 en `marketplace_amazon_products`.

---

## Cron del servidor

```bash
# En crontab del servidor (revisar con: crontab -l -u siiel)
* * * * * cd /home/siiel/siiel_4 && php artisan schedule:run >> /dev/null 2>&1
```

---

## Patrones de Scheduler en Laravel 7

```php
// Frecuencias útiles
$schedule->command('cmd')->everyMinute();
$schedule->command('cmd')->everyTwoMinutes();
$schedule->command('cmd')->everyThreeMinutes();
$schedule->command('cmd')->everyFiveMinutes();
$schedule->command('cmd')->everyFifteenMinutes();
$schedule->command('cmd')->everyThirtyMinutes();
$schedule->command('cmd')->hourly();
$schedule->command('cmd')->hourlyAt(17); // HH:17

// Con ventana horaria (crítico para Buscalibre)
$schedule->command('cmd')
    ->everyThirtyMinutes()
    ->between('06:00', '12:00')
    ->timezone('America/Bogota')
    ->withoutOverlapping();

// Solo en días hábiles
$schedule->command('cmd')->weekdays()->at('09:00');

// Con overlapping protection (importante para commands lentos)
->withoutOverlapping()    // espera a que termine la ejecución anterior
->withoutOverlapping(10)  // timeout de 10 minutos para el lock
```

---

## Monitoring y alertas

### Verificar que el cron está corriendo
```bash
ssh siiel4 "php -r \"echo shell_exec('cat /tmp/laravel-scheduler.lock 2>/dev/null || echo no lock');\""
```

### Ver última ejecución de un command
```bash
ssh siiel4 "grep 'buscalibre:fetch' /home/siiel/siiel_4/storage/logs/laravel.log | tail -5"
```

### Ver cola pendiente Amazon
```bash
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT type, COUNT(*) as pendientes FROM marketplace_amazon_products_tail GROUP BY type;'"
```

### Ver productos en products_tail
```bash
ssh siiel4 "mysql -u sebastian -p siiel_4 -e 'SELECT COUNT(*) as pendientes FROM products_tail WHERE amazon = 0;'"
```

---

## Reglas de diseño de cron jobs

1. **`withoutOverlapping()`** para commands que pueden tardar más que su período
2. **Timezone explícita** para ventanas horarias colombianas
3. **Idempotencia** en el command — el cron puede correr dos veces (restart, bug)
4. **Log suficiente** para saber qué procesó cada ejecución
5. **No side effects destructivos** — si el command falla, el sistema queda en estado anterior (no a medias)
6. **Exit code 0/1** — el scheduler lo usa para detectar fallos
7. **Comentar, no borrar** al suspender temporalmente un cron
