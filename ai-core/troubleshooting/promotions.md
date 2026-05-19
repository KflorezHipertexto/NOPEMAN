# Troubleshooting — Promociones

## Promo no aplica al facturar

**Diagnóstico:**
```php
// Tinker — ejecutar getApplicableFor directamente
App\Entities\Marketing\Promotion::getApplicableFor($productId, $manufacturerId);
```

**Causas frecuentes:**
```sql
-- ¿La promo está activa y vigente?
SELECT * FROM promotions WHERE campaign_name = 'Nombre' AND is_active = 1
AND CURDATE() BETWEEN start_date AND end_date;

-- ¿El manufacturer está vinculado?
SELECT * FROM promotion_editorials WHERE promotion_id = X AND manufacturer_id = Y;

-- ¿El SKU está excluido?
SELECT * FROM promotion_skus WHERE promotion_id = X AND sku = Z AND is_excluded = 1;
```

---

## Porcentaje incorrecto en report_sales_detail

**Verificar que la lógica está en la rama correcta (else, NO PICON):**
```bash
grep -n 'getApplicableFor' app/Http/Controllers/Invoices/OrderController.php
# Debe estar en la rama else, ANTES de $valorTotalFac
```

**Verificar que no se está en un pack:**
```php
// Si el producto es un pack, tiene __skipReportSalesDetail = true
// → la promo no aplica al pack (solo a los secundarios)
```

---

## Import Excel falla

**"Los SKUs no cumplieron con el formato"** — mensaje unificado que cubre:
1. SKUs no existen en `products.products_id`
2. Bytes de control en el Excel
3. Valores no numéricos en la columna SKU

**Debug:**
```php
// En store() antes del mensaje de error:
\Log::info('SKUs del Excel: ', $importedSkus);
// Verificar en log qué valores llegan
```

---

## disable() no implementado

Al 2026-05-11, `disable($id)` no está implementado. Si se necesita urgente:
```php
// Implementación mínima (~10 líneas):
public function disable($id) {
    Promotion::findOrFail($id)->update(['is_active' => 0]);
    // huellas(auth()->id(), 'Desactivar', ..., 'Promociones');
    return redirect()->route('promotions.management.index')->with('success', 'Promoción desactivada.');
}
```
