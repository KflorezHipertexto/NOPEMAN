# Workflow — Buscalibre Order Automation (SIIEL_4)

## Flujo normal (automático)

```
1. Buscalibre envía correo a coordlogistica.ucl@hipertexto.com.co
   (remitentes: compras@buscalibre.com / j.nino@ / c.bernal@)
   (asunto contiene: "Orden De Compra")
           ↓
2. Scheduler buscalibre:fetch-emails (30min, ventanas 6-12 y 15-18 Bogotá)
   → Detecta correo nuevo (message_id no en buscalibre_fetched_emails)
   → Descarga CSV adjunto
   → Sube a OneDrive (folder: 01NED3AR6LAY7V542UGNEKK53BAIAYM5QC)
           ↓
3. Scheduler buscalibre:process-orders (30min, mismas ventanas)
   → Detecta CSV nuevo (onedrive_file_id no en buscalibre_orders_by_email)
   → ProcessBuscalibreFileJob:
     a. CsvParserService → normaliza + parsea
     b. InventoryMatcherService → match ISBN → snapshot stock
     c. OrderCreatorService → DB::transaction + lockForUpdate → Order + karma
     d. TeamsNotificationService → notifica canal "Ordenes de Buscalibre"
     e. OneDriveService → mueve CSV a /procesados
           ↓
4. Gregory hace picking manualmente
           ↓
5. Facturación ejecuta validateOrder()
   → Hook en línea ~1322 detecta orden Buscalibre
   → NovedadesMailService.send() → correo a Carolina (BCC desarrollo6 + desarrollo3)
   → UPDATE buscalibre_orders_by_email SET invoice_id=X, novedad_email_sent=1
```

## Flujo manual (debugging/retroceso)

```bash
# Correr fetch manualmente (fuera de ventana)
php artisan buscalibre:fetch-emails

# Correr process manualmente
php artisan buscalibre:process-orders

# Re-procesar un archivo específico (borrar barrera)
mysql -e "DELETE FROM buscalibre_orders_by_email WHERE onedrive_file_id = 'FILE_ID';"
php artisan buscalibre:process-orders
```

## Flujo de configuración de descuentos

```
Panel admin: GET /buscalibre/admin
  → Ver tabla de órdenes + gestión de descuentos

POST /buscalibre/admin/discount/global       → descuento global (todos los manufacturers)
POST /buscalibre/admin/discount/manufacturer → descuento específico por editorial
DELETE /buscalibre/admin/discount/global     → eliminar descuento global
DELETE /buscalibre/admin/discount/manufacturer/{id} → eliminar descuento editorial
```

## Novedades al facturar — tipos

El campo `novedades_data` (JSON en `buscalibre_orders_by_email`) puede contener:
- Productos sin stock al momento de crear la orden (omitidos)
- Diferencias de cantidad entre el CSV y lo que se pudo crear
- Observaciones del sistema

El correo se envía siempre (incluso con `novedades=[]`) para confirmar el despacho total.
