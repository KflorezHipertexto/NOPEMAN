# Schedulers SIIEL_4 — Estado y patrones

## Estado al 2026-05-11

### Activos

| Command | Frecuencia | Ventana | Notas |
|---|---|---|---|
| `products:sync_markets --market=task` | c/2min | — | Pipeline legacy VTEX/Amazon/Magento |
| `mg2:promolibro --task` | c/3min | — | ~1000 productos/hora. Log: `storage/logs/mg2/promolibro_sync.log` |
| `buscalibre:fetch-emails` | c/30min | 6:00-12:00 + 15:00-18:00 Bogotá | `withoutOverlapping` |
| `buscalibre:process-orders` | c/30min | 6:00-12:00 + 15:00-18:00 Bogotá | `withoutOverlapping` |

### Comentados (listos para activar — Amazon)

```php
// $schedule->command('amazon:manage_products_tail --action=create')->everyThreeMinutes();
// $schedule->command('amazon:manage_products_tail --action=price')->everyTwoMinutes();
// $schedule->command('amazon:manage_products_tail --action=stock')->everyTwoMinutes();
// $schedule->command('amazon:manage_products_tail --action=image')->everyFifteenMinutes();
```

**Pre-requisito para activar:** limpiar `marketplace_amazon_products` con `connection_id=0/NULL/inválido`.

### Inactivos (sin cron, código intacto)

| Command | Razón |
|---|---|
| `mg2:promolibro --all` | Comentado 2026-05-05 por sobrecarga Magento |
| `amazon:process_tail` | Descartado (batch JSON_LISTINGS_FEED) |
| `amazon:manage_feeds` | Descartado (polling de feeds) |

## Patrón Kernel.php para ventanas horarias

```php
$schedule->command('buscalibre:fetch-emails')
    ->everyThirtyMinutes()
    ->between('06:00', '12:00')
    ->timezone('America/Bogota')
    ->withoutOverlapping();
```

## Monitoring rápido

```bash
# Cola pendiente Amazon
mysql -e "SELECT type, COUNT(*) FROM marketplace_amazon_products_tail GROUP BY type;"

# Productos en products_tail sin procesar
mysql -e "SELECT COUNT(*) FROM products_tail WHERE amazon = 0;"

# Últimas ejecuciones Buscalibre
grep 'buscalibre' storage/logs/laravel.log | tail -10
```

## Reglas de diseño

- `withoutOverlapping()` para commands lentos (>30 seg)
- `timezone('America/Bogota')` para ventanas horarias colombianas
- Comentar, no borrar, al suspender temporalmente
- Idempotencia en el command: si el scheduler corre dos veces, el resultado es el mismo
- Exit code 0/1 para que el scheduler detecte fallos
