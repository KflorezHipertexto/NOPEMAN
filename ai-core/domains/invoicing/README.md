# Domain — Invoicing (Facturación)

Lógica de facturación, cortes editoriales, descuentos y reportes de ventas.

## Módulos

| Módulo | Archivo | Proyecto |
|---|---|---|
| Motor de Promociones | `../../projects/siiel4/promotions/promotions_management.md` | SIIEL_4 |
| Flujo validateOrder | `→ memory: skills_siiel_invoice_flow.md` | SIIEL_4 |
| Facturas SPSA | `→ memory: skills_spsa_invoices.md` | SPSA |
| Cortes IBD | `→ memory: reference_siiel4_orders_ibd_api.md` | SIIEL_4/SPSA |

## Reglas de negocio clave

- `manufacturers.percentage` = % que cobra el editor por cada venta
- Ajustes (promociones, descuentos) se aplican ANTES de `$valorTotalFac`
- El porcentaje EFECTIVO (post-ajuste) se guarda en `report_sales_detail.porcentaje_editorial`
- `report_sales_detail.observacion_edicion` = razón del ajuste (campaign_name, acuerdo, etc.)
- Rama PICON ≠ rama impresos — no mezclar lógica entre ellas
- Packs: se facturan expandiendo a secundarios, el principal tiene `__skipReportSalesDetail=true`

## Punto de entrada

`app/Http/Controllers/Invoices/OrderController::validateOrder()`
