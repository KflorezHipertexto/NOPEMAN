# MOC — Módulos SIIEL_4

← [[HOME]]

## Warehouse

- [[memory/module_warehouse_remisions|Remisiones]] — warehouse_transfers_detail, picking, envío, recepción, packs
- [[memory/module_warehouse_users|Usuarios bodega]] — tabla warehouse_user, flujo creación, modales
- [[memory/module_warehouse_product_sheets|Fichas de producto]] — actualizar_duplicar_siiel, tipoVista, duplicar pack
- [[memory/warehouse_logic|Warehouse Logic]] — stock, remisiones, picking, packs, cajas, pagos mixtos
- [[memory/picking_flow|Picking Flow]] — elegirPosicionProductoWarehouse, TRANSITO, fórmula max(0,inv-cant)

## Packs

- [[memory/module_siiel4_packs|Módulo Packs]] — products_pack, reserva, facturación, anulación legacy/post-fix
- [[memory/pack_flow|Pack Flow end-to-end]] — doble ruta reserva, expansión factura, remisiones, gotchas

## Facturas & Contabilidad

- [[memory/skills_siiel_invoice_flow|Invoice Flow]] — validateOrder(), PICON vs else, ajuste % editor, SKU
- [[memory/module_cortes_ventas|Cortes de ventas]] — validateCortes(), MXN, bodegas 31/106, null-pvp bug
- [[memory/business_rules|Reglas de negocio]] — facturación, packs, ebooks, editoriales, inventario, descuentos

## Pagos

- [[memory/module_order_payment_methods|Pagos mixtos]] — tabla opm, Observers, flujo, SQL reporte

## Promociones

- [[memory/module_promotions_management|Promociones Management]] — Central de Promociones, canales, namespace Marketing
- [[memory/module_promotions_channels|Promociones Channels]] — tablas, métodos, reglas de canal
- [[memory/promotions_engine|Promotions Engine]] — getApplicableFor(), validateOrder, store(), disable() pendiente

## Catálogo & Editoriales

- [[memory/module_manufacturer_editor_users|Usuarios Editoriales]] — creación automática al crear manufacturer, reenvío credenciales

## Reportes

- [[memory/module_bw_sales_detail|Ventas BookWire]] — tablas digital_sales_bookwire+detail, ReportsController@salesBookwire
- [[memory/module_bw_comparativo|BW Comparativo]] — artisan command, PhpSpreadsheet, tabla bw_weekly_reports

## SPSA

- [[memory/skills_spsa_invoices|Facturas SPSA]] — rango vs meses, efectos SIIEL, totales, IBD, timezone Carbon
- [[proyectos/SPSA/modulo-facturas|Módulo Facturas SPSA]]
- [[proyectos/SPSA/api-ibd-siiel4|API IBD SIIEL4]]
- [[proyectos/SPSA/integracion-ibd|Integración IBD]]

## DIDO

- [[memory/module_dido_management_reports|Gestión Reportes DIDO]] — habilitar meses, contratos, trampas Inertia/isadmin
- [[proyectos/DIDO/integracion-siiel|Integración SIIEL↔DIDO]]
