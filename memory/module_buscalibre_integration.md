---
name: SIIEL_4 — Integración Automatizada Buscalibre
description: Módulo completo FUNCIONANDO: lee correos de Gregory, extrae CSV, sube a OneDrive, procesa inventario, crea pedido, notifica Teams. Correo de novedades al facturar. Panel admin con descuentos por editorial.
type: project
originSessionId: 3b0bd839-36c3-4e00-8869-52b02fe973ed
---
## Resumen del flujo completo (OPERATIVO al 2026-05-08)

```
Scheduler 6am-12pm y 3pm-6pm (cada 30 min)
       ↓
buscalibre:fetch-emails
  → Lee buzón de coordlogistica.ucl@hipertexto.com.co via Graph
  → Filtra últimos 50 correos con adjunto de remitentes Buscalibre + asunto "Orden De Compra"
  → Idempotencia por message_id en tabla buscalibre_fetched_emails
  → Descarga CSV adjunto → sube a OneDrive carpeta 01NED3AR6LAY7V542UGNEKK53BAIAYM5QC
       ↓
buscalibre:process-orders
  → Detecta CSV nuevo en OneDrive (idempotencia por onedrive_file_id en buscalibre_orders_by_email)
  → CsvParserService: normaliza UTF-8, parsea semicolon, limpia precio "$ 131.250"
  → InventoryMatcherService: match por ISBN, regla stock-1, expande packs a secundarios
  → OrderCreatorService: crea Order+OrderProduct+Kardex con descuento dinámico por editorial
  → TeamsNotificationService: Incoming Webhook al canal "Ordenes de Buscalibre"
  → Mueve CSV a /procesados dentro de la misma carpeta OneDrive
       ↓
(Manual) Gregory hace picking → Facturación ejecuta validateOrder()
  → Hook en validateOrder() detecta orden en buscalibre_orders_by_email
  → NovedadesMailService: envía correo a Carolina con BCC a desarrollo6 y desarrollo3
  → Actualiza invoice_id y novedad_email_sent=1 en buscalibre_orders_by_email
```

---

## Todos los archivos del módulo

| Archivo | Responsabilidad |
|---|---|
| `app/Console/Commands/Buscalibre/FetchBuscalibreEmails.php` | Lee correos, sube CSV a OneDrive |
| `app/Console/Commands/Buscalibre/ProcessBuscalibreOrders.php` | Detecta CSVs nuevos, encola jobs |
| `app/Jobs/Buscalibre/ProcessBuscalibreFileJob.php` | Orquesta parse→match→order→teams |
| `app/Services/Buscalibre/BuscalibreGraphAuthService.php` | Token client_credentials, cache `buscalibre_graph_access_token` TTL 50min |
| `app/Services/Buscalibre/EmailFetcherService.php` | Lectura buzón Graph, filtra remitentes+asunto, descarga CSV |
| `app/Services/Buscalibre/OneDriveService.php` | Listar/descargar/mover a procesados en OneDrive |
| `app/Services/Buscalibre/CsvParserService.php` | Parse CSV semicolon, UTF-8, precio "$ 131.250", mín N productos |
| `app/Services/Buscalibre/InventoryMatcherService.php` | Match ISBN vs warehouse_products, stock-1, expansión packs |
| `app/Services/Buscalibre/OrderCreatorService.php` | Crea Order+OrderProduct+Kardex, descuento dinámico, lockForUpdate |
| `app/Services/Buscalibre/InvoiceCreatorService.php` | Llama validateOrder con Auth::loginUsingId(5) — disponible para Fase 2 |
| `app/Services/Buscalibre/NovedadesMailService.php` | Envía correo de novedades al facturar (BCC desarrollo6+desarrollo3) |
| `app/Services/Buscalibre/TeamsNotificationService.php` | Incoming Webhook Teams — NO usa Graph API |
| `app/Http/Controllers/Buscalibre/BuscalibreAdminController.php` | CRUD descuentos + lista órdenes paginada |
| `app/Http/Controllers/Invoices/OrderController.php` | Hook en validateOrder() línea ~1322 para enviar novedades al facturar |
| `app/Models/BuscalibreOrderByEmail.php` | Tabla buscalibre_orders_by_email (trazabilidad + novedades_data JSON) |
| `app/Models/DiscountBuscaLibreByEmail.php` | Tabla discounts_buscalibre_by_email |
| `app/Models/BuscalibreEmailFetched.php` | Tabla buscalibre_fetched_emails (idempotencia correos) |
| `app/Mail/Buscalibre/BuscalibreNovedadesMail.php` | Mailable novedades |
| `resources/views/emails/buscalibre/novedades.blade.php` | Template correo novedades |
| `resources/views/buscalibre/admin/index.blade.php` | Panel admin: tabla órdenes + gestión descuentos por editorial |
| `config/buscalibre.php` | Config centralizado (todos los valores vía .env) |
| `scripts/buscalibre_orders_table.sql` | DDL + ALTER para novedades_data |
| `scripts/discounts_buscalibre_table.sql` | DDL descuentos por editorial |
| `scripts/buscalibre_fetched_emails_table.sql` | DDL idempotencia correos |

---

## Variables .env completas

```env
BUSCALIBRE_GRAPH_TENANT_ID=1bea6005-b3a9-428d-bcd1-c9862913b96c
BUSCALIBRE_GRAPH_CLIENT_ID=8cf8f731-1012-4890-a3de-df47fb91009b
BUSCALIBRE_GRAPH_CLIENT_SECRET=<REDACTED - ver .env de SIIEL_4>
BUSCALIBRE_ONEDRIVE_USER_UPN=desarrollo3@hipertexto.com.co
BUSCALIBRE_SOURCE_FOLDER_ID=01NED3AR6LAY7V542UGNEKK53BAIAYM5QC
BUSCALIBRE_MAIL_READER_UPN=coordlogistica.ucl@hipertexto.com.co
BUSCALIBRE_CUSTOMER_ID=91013
BUSCALIBRE_ORDER_TYPE=24
BUSCALIBRE_DISCOUNT_PCT=25
BUSCALIBRE_PAYMENT_METHOD="CREDITO 30 DIAS"
BUSCALIBRE_SYSTEM_USER_ID=1
BUSCALIBRE_EXCLUDED_MANUFACTURER_ID=120
BUSCALIBRE_MIN_PRODUCTS=1
BUSCALIBRE_WAREHOUSE_ID=1
BUSCALIBRE_INVOICE_PREFIX=PCLIB
BUSCALIBRE_MAIL_FROM=coordlogistica.ucl@hipertexto.com.co
BUSCALIBRE_MAIL_TO=desarrollo3@hipertexto.com.co
BUSCALIBRE_TEAMS_WEBHOOK_URL=<url_del_incoming_webhook>
BUSCALIBRE_MAIL_READER_UPN=coordlogistica.ucl@hipertexto.com.co
```

---

## Constantes de negocio

- Customer ID Buscalibre: `91013`, Order type: `24`
- Bodega: `id_warehouse = 1`, System user: `1`
- Prefijo factura: `PCLIB`
- OneDrive folder: `01NED3AR6LAY7V542UGNEKK53BAIAYM5QC` en drive de `desarrollo3@hipertexto.com.co`
- UPN real de Gregory: `coordlogistica.ucl@hipertexto.com.co` (NO `glogistica@...`)
- Teams team ID: `8083370b-869f-4cad-bab8-cca21b86bb91`
- Teams channel: `19:ns8u3x0-FoWum2vEDIh3PIQlprrL274r7zS8F7gbElw1@thread.tacv2`
- Remitentes Buscalibre: `compras@buscalibre.com`, `j.nino@buscalibre.com`, `c.bernal@buscalibre.com`

---

## Scheduler (Kernel.php)

Ambos comandos corren **cada 30 min** en dos ventanas: **6:00-12:00** y **15:00-18:00** timezone America/Bogota con `withoutOverlapping()`.

---

## Reglas de negocio

**Descuentos (OrderCreatorService):**
1. `manufacturer_id IS NULL` en `discounts_buscalibre_by_email` → descuento global para todos
2. Registro por `manufacturer_id` → descuento específico de esa editorial
3. Fallback: `config('buscalibre.order.discount_pct', 25)`

**Regla de stock (InventoryMatcherService + OrderCreatorService — versión final):**

`InventoryMatcherService::match()` itera TODOS los warehouse_products con el mismo ISBN ordenados DESC por cantidad:
```php
$give = ($wp->cantidad <= $remaining) ? $wp->cantidad : $remaining;
```
Cada contribución lleva `warehouse_product_id` para que `OrderCreatorService` haga `WHERE id = warehouse_product_id` (lockForUpdate exacto, no por products_id genérico).

`OrderCreatorService::create()` aplica defensa adicional contra race conditions / re-ejecuciones:
```php
$realStock = max(0, (int) $wp->cantidad);
$cantidad  = min((int) $item['quantity'], $realStock);
if ($cantidad === 0) continue; // stock agotado entre snapshot y lock → saltar
```
→ **Nunca se guarda stock negativo.** Si el producto ya fue agotado por otra orden, se omite silenciosamente.

**Packs:** no aparecen en órdenes Buscalibre — `expandPack()` existe pero no se llama.

**Mínimo productos:** configurable por `BUSCALIBRE_MIN_PRODUCTS` (actualmente 1 para pruebas).

---

## Rutas admin

```
GET    buscalibre/admin                              → buscalibre.admin.index
POST   buscalibre/admin/discount/global              → set global discount
DELETE buscalibre/admin/discount/global              → remove global discount
POST   buscalibre/admin/discount/manufacturer        → set by manufacturer
DELETE buscalibre/admin/discount/manufacturer/{id}   → remove by manufacturer
```

---

## Permisos Azure AD requeridos (Application)

| Permiso | Para qué |
|---|---|
| `Files.ReadWrite.All` | OneDrive: listar, descargar, subir, mover archivos |
| `Mail.Read` | Leer buzón de coordlogistica.ucl@hipertexto.com.co |
| Teams | **NO usar Graph** — usar Incoming Webhook del canal |

---

## QUEUE_CONNECTION en SIIEL_4

`QUEUE_CONNECTION=sync` → los Jobs NO van a cola real, se ejecutan **sincrónicamente** en el mismo proceso del command. No hay workers paralelos, no hay race condition por concurrencia entre jobs. El único riesgo real era: mismo CSV procesado dos veces por re-ejecución del command → cubierto por la defensa `min/max` de `OrderCreatorService`.

---

## Gotchas Graph API (aprendidos en esta integración)

- `bbc27b09-...` era el **ViewID de SharePoint**, NO el folder item ID → usar `/drive/root:/Pedidos BuscaLibre`
- `Documents/` es la **raíz del drive** en OneDrive for Business — no incluir en path
- `glogistica@hipertexto.com.co` es alias, UPN real: `coordlogistica.ucl@hipertexto.com.co`
- **No combinar `$filter` + `$orderby`** en `/messages` → error `InefficientFilter 400`
- **`contentBytes` no es seleccionable** via `$select` en `/attachments` → quitar `$select` completo
- `ChannelMessage.Send` Application requiere `Teamwork.Migrate.All` (permiso muy sensible) → usar **Incoming Webhook** en su lugar
- El link de Teams `teams.microsoft.com/l/channel/...` NO es el webhook URL — configurar en Teams → canal → Connectors → Incoming Webhook
- Token cache key: `buscalibre_graph_access_token` → `Cache::forget()` para renovar tras cambio de permisos

---

## Fase 2 pendiente

- UI dashboard con gráficas de órdenes procesadas (prometido a Sebastian)
- Mover carpeta OneDrive al drive real de Gregory para producción
- Subir `BUSCALIBRE_MIN_PRODUCTS` a 30 cuando pasen a producción real
