# Troubleshooting — Amazon SP-API

## ACCEPTED sin cambio visible en Amazon

**Síntoma:** `patchListingsItem` retorna ACCEPTED pero precio/stock no cambia.

**Diagnóstico:**
```bash
php artisan amazon:manage_products_tail --connection=31 --action=stock --sku=ID
# Output incluye getListingsItem post-ACCEPTED
```

**Causas y fixes:**
- Listing `DISCOVERABLE` sin precio activo → enviar precio+stock juntos: `--action=offer`
- Precio < mínimo Amazon → Seller Central → Pricing → bajar mínimo; o reducir `decrementUsd`
- SKU sin listing activo (getListingsItem = null) → usar `--action=create` primero

---

## FK violation en Observer

**Síntoma:** `SQLSTATE[23000]: Integrity constraint violation: 1452 ... marketplace_amazon_products_tail.connection_id`

**Causa:** `marketplace_amazon_products.connection_id = 0` (default MySQL cuando el campo no estaba en `$fillable`)

**Fix:**
```sql
UPDATE marketplace_amazon_products SET connection_id = 31
WHERE connection_id IS NULL OR connection_id = 0
   OR connection_id NOT IN (SELECT id FROM connections);
```

---

## 403 en API Amazon

**Diagnóstico por tipo de 403:**

| `x-amzn-ErrorType` | Causa | Fix |
|---|---|---|
| Ausente + `details:""` | Feed type deprecated o restricción de cuenta | Migrar a Listings API; verificar Seller Central |
| `Unauthorized` | Rol no aprobado en developer profile | Solicitar el rol restringido en Seller Central |
| Ausente + `{"message":"Forbidden"}` | IAM policy en API Gateway | No aplicable para SP-API |

**Feed types XML deprecated jul-2025:** `POST_PRODUCT_DATA`, `POST_PRODUCT_PRICING_DATA`, etc. → 403 siempre. Ya migrado a Listings Items API.

---

## Orden importada con placeholders

**Síntoma:** orden tiene `customers_name='Comprador Amazon'`, `customers_email='compradoAmazon@hotmail.com'`

**Causa:** sin RDT (Restricted Data Token), Amazon no entrega PII.

**Estado (2026-05-01):** solicitud de rol enviada. Cuando se apruebe:
```bash
php artisan amazon:enrich_orders --connection=31 [--order_id=XXX]
```
El SDK gestiona el RDT automáticamente. No requiere cambio de código.

---

## SKU en marketplace_amazon_strange_orders

**Síntoma:** orden de Amazon no se importó a SIIEL.

**Causa:** `SellerSKU` de Amazon no existe en `products.products_id` de SIIEL.

**Fix:**
```sql
SELECT * FROM marketplace_amazon_strange_orders WHERE processed = 0;
-- Si el SKU existe en products pero con ID diferente:
-- Actualizar el SellerSKU en Seller Central al products_id correcto
```

---

## TRM no encontrada

**Síntoma:** error en cálculo de precio USD en command Amazon.

**Fix rápido (tinker):**
```php
App\Entities\Accounting\InformacionTrm::create([
    'moneda' => 'Dolar', 'codigo_moneda' => 'USD',
    'valor' => 4380, 'estado' => 1,
    'fecha_actualizacion' => now()->format('Y-m-d'),
]);
```
