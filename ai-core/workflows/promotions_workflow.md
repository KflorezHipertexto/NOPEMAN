# Workflow — Promociones (SIIEL_4)

## Flujo: Crear una campaña de descuento

```
1. Equipo comercial decide: editorial X tiene descuento 10% durante mayo

2. Facturación/Admin abre /promotions-management
   → Botón "Nueva Campaña" → modal crear

3. Completa el formulario:
   - Nombre de campaña (único)
   - Tipo: editorial | skus | mixto
   - Porcentaje de descuento (sobre el % del editor)
   - Fechas inicio y fin
   - Si tipo=editorial: seleccionar editoriales en Select2
   - Si tipo=skus|mixto: cargar Excel con SKUs (plantilla descargable)

4. POST /promotions-management → store():
   → Validación por tipo
   → Import Excel si aplica → validar existencia de SKUs
   → DB::transaction → INSERT promotions + editorials + skus
   → huellas() auditoría
   → Redirect con flash success

5. La campaña está activa desde start_date → end_date
```

## Flujo: Aplicación automática al facturar

```
Facturador ejecuta validateOrder(orden)
  ↓ por cada producto (rama else, NO PICON):
  ↓
Promotion::getApplicableFor($productId, $manufacturerId)
  → ¿Hay promo vigente para este libro/editorial?
  → NO → $porcentaje sin cambio
  → SÍ → $porcentaje = max(0, $porcentaje - $promo->percentage)
          $promoCampaign = $promo->campaign_name
  ↓
$valorTotalFac = $op->products_quantity * $pvp
$totalEditorial = ($valorTotalFac * $porcentaje) / 100
  ↓
INSERT report_sales_detail
  porcentaje_editorial = $porcentaje (efectivo)
  observacion_edicion  = $promoCampaign (o null)
```

## Flujo: Desactivar campaña

```
Admin hace clic en "Desactivar" → modal de confirmación
  ↓
POST /promotions-management/{id}/disable
  → Promotion::find($id)->update(['is_active' => 0])
  → huellas() auditoría
  → Redirect con flash success
  ⚠️ PENDIENTE DE IMPLEMENTAR al 2026-05-11
```

## Flujo: Auditoría

```
GET /promotions-management/{id}/audit
  → Vista con: datos generales + editoriales vinculadas + SKUs incluidos + SKUs excluidos
  → Tabla SKUs con products_isxn, products_name, products_price (LEFT JOIN products)
```

## Deploy de Promociones

**Advertencia:** `OrderController.php` es modificado por 2 módulos:
- **Buscalibre** → línea ~1322
- **Promociones** → líneas ~868-965

Verificar que los cambios no se pisen antes del commit conjunto del 2026-05-11.

**Pre-deploy obligatorio:**
```sql
-- Aplicar DDL (si no se ha hecho)
SHOW TABLES LIKE 'promotions';  -- si no existe → ejecutar DDL
SHOW TABLES LIKE 'promotion_editorials';
SHOW TABLES LIKE 'promotion_skus';
```
