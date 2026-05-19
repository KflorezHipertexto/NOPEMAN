# Memory Index — NOPEMAN

Asistente de Sebastian Nope en HIPERTEXTO S.A.S / SIIEL_4 + SPSA + DIDO.
Contraparte de MIA (asistente de Diego Acosta).

- [user_sebastian.md](user_sebastian.md) — Sebastian Nope: rol, empresa, accesos SSH/BD y entorno local
- [project_siiel4.md](project_siiel4.md) — ERP SIIEL_4: stack, arquitectura, BD, restricciones, deploy y WIP activo
- [project_spsa.md](project_spsa.md) — SPSA (Diego Acosta): stack, 3 conexiones DB, mapeo provider↔manufacturer, IBD completo (abr-2026)
- [project_dido.md](project_dido.md) — DIDO: puente B2B Laravel+Mongo para ebooks BOOWIRE/LIBRANDA, integrado con SIIEL_4 vía AsignacionesDido
- [skills_spsa_invoices.md](skills_spsa_invoices.md) — Patrones facturas SPSA: rango vs meses, efectos laterales SIIEL, typos, totales, flujo IBD completo, timezone Carbon
- [skills_siiel4_api.md](skills_siiel4_api.md) — API REST en SIIEL_4: routes/api.php, auth.basic.once, response {success,message,data}, disk S3 ucl_reports, throttle 60/min y bypass por ruta
- [module_simeh_integration.md](module_simeh_integration.md) — Integración SIMEH↔SIIEL_4: endpoints recibir/informacion, lookup por simeh_id, fix throttle, sin auth
- [skills_livewire_patterns.md](skills_livewire_patterns.md) — Livewire: addError vs redirect, wire:model.live + updated*, WithFileUploads, dd() trap, redirect a sí mismo
- [skills_eloquent_quirks.md](skills_eloquent_quirks.md) — Eloquent quirks: bug if(Constant) truthy, #changes vs getDirty, $fillable scope, Carbon timezone, relación cacheada
- [reference_siiel4_orders_ibd_api.md](reference_siiel4_orders_ibd_api.md) — Contrato endpoint POST api/orders-ibd/{id}/factura: estados 1/2/3, multipart, semántica reset
- [feedback_security_webshells.md](feedback_security_webshells.md) — Detección de webshells en deploy: patrón hash hex en public/, server compartido, vector farmacompendio
- [feedback_deployment.md](feedback_deployment.md) — Flujo de deploy por ingeniero, truco WIP, PHP local, checklist
- [feedback_siiel_patterns.md](feedback_siiel_patterns.md) — Patrones: loading button, exports pesados (timeout/memoria), sin migraciones, Observers, JOIN, cherry-pick con gotchas
- [vtex_integration.md](vtex_integration.md) — Módulo VTEX: flujo sync, reglas LinkId, executeRequest vs Otro, bugs resueltos
- [module_order_payment_methods.md](module_order_payment_methods.md) — Pagos mixtos: tabla opm, Observers, flujo, SQL pendiente, queries de reporte
- [module_warehouse_remisions.md](module_warehouse_remisions.md) — Remisiones: warehouse_transfers_detail, picking, envío, recepción, packs, métodos clave, bugs resueltos
- [module_warehouse_users.md](module_warehouse_users.md) — Gestión usuarios de bodega: tabla warehouse_user, flujo creación, rutas, métodos controller, vista con modales
- [module_siiel4_packs.md](module_siiel4_packs.md) — SIIEL_4 Packs: products_pack, reserva InventoryService, facturación expande a secundarios, anulación condicional legacy/post-fix, gotchas
- [skills_siiel_crud.md](skills_siiel_crud.md) — Skills CRUD SIIEL: modales con data-*, DataTables+Buttons (incl. format.body numérico con data-export), Select2, password opcional, JOIN timestamps, typo warehause
- [amazon_integration_diagnosis.md](amazon_integration_diagnosis.md) — Amazon SP-API: COMPLETO al 24-abr-2026, flujo end-to-end, observers, tablas, restricciones, APIs, scheduler
- [feedback_amazon_spapi_patterns.md](feedback_amazon_spapi_patterns.md) — SP-API: productType='PRODUCT', ACCEPTED≠aplicado, DISCOVERABLE vs BUYABLE, precio mínimo, bug TRM retry
- [skills_amazon_spapi.md](skills_amazon_spapi.md) — Skill SP-API completo: APIs activas, patches precio/stock/offer/imagen, getListingsItem diagnóstico, JSON_LISTINGS_FEED, scheduler, comandos, observers
- [skills_observers_external_integrations.md](skills_observers_external_integrations.md) — Patrones Observers con servicios externos: try-catch defensivo, FK validation, updateOrCreate, batch vs individual, multi-cuenta
- [feedback_siiel_user_password.md](feedback_siiel_user_password.md) — App\User auto-hashea password vía mutator: NUNCA pre-hashear con bcrypt/Hash::make al crear/asignar (doble hash rompe auth)
- [module_manufacturer_editor_users.md](module_manufacturer_editor_users.md) — Feature SIIEL_4: creación automática de usuarios Editoriales al crear manufacturer + envío y reenvío de credenciales
- [skills_csv_imports.md](skills_csv_imports.md) — Imports CSV Maatwebsite/PhpSpreadsheet: temp sin extensión + canRead, bytes de control 0x7F de Rappi, enclosure='', plantilla robusta
- [module_dido_management_reports.md](module_dido_management_reports.md) — DIDO: módulo Gestión de reportes, habilitar meses por proveedor, contratos, trampas (flash share Inertia, isadmin nuevo, filtrator empty, tipo provider int)
- [skills_mongo_patterns.md](skills_mongo_patterns.md) — Mongo+Laravel: type-strict en filtros (string≠int), UTCDateTime ms, regex con números, $or, sin migraciones
- [skills_inertia_vue_patterns.md](skills_inertia_vue_patterns.md) — Inertia 1.x + Vue 3: flash share manual, modal teleport, spinner por botón, route().current con wildcard, defineProps defaults
- [module_promolibro_integration.md](module_promolibro_integration.md) — SIIEL_4→Magento Promolibro: connection 57, manufacturer 259, mg2:promolibro (ficha completa), Job, integración con UpdateMarkets para crear antes de sps
- [skills_select2_bootstrap_modal.md](skills_select2_bootstrap_modal.md) — Select2 dentro de Bootstrap modal: dropdownParent + width:100% + handler global select2:open para fix de búsqueda (modal tabindex=-1 roba focus)
- [feedback_siiel_simplicity.md](feedback_siiel_simplicity.md) — Filosofía Sebastian SIIEL_4: anti-AJAX (JS solo init/visual), patrón canónico demand_products.blade.php, sin edición (solo crear/desactivar)
- [skills_siiel_excel_exports.md](skills_siiel_excel_exports.md) — Excel exports SIIEL_4: namespace App\Exports\<Categoria>, WithHeadings+WithEvents+AfterSheet, header FF00AEDD Marketing, registrar ruta literal antes de {id}
- [module_promotions_management.md](module_promotions_management.md) — Central de Promociones SIIEL_4: módulo completo con canales (13-may-2026). Pendiente: disable() y DDL en BD. Namespace Marketing.
- [module_promotions_channels.md](module_promotions_channels.md) — Nodos de conexión promociones↔SIIEL_4: tablas, métodos, archivos, reglas de canal, punto de extensión para canales nuevos
- [skills_siiel_invoice_flow.md](skills_siiel_invoice_flow.md) — validateOrder() flujo: ramas PICON vs else, dónde meter ajustes al % editor (sobrescribir antes de $valorTotalFac), observacion_edicion reutilizable, SKU=products_id, método estático en modelo para reglas cross-cutting
- [module_warehouse_product_sheets.md](module_warehouse_product_sheets.md) — Fichas warehouse SIIEL_4: vista compartida actualizar_duplicar_siiel, ramificación tipoVista, duplicar pack con manufacturer distinto, mapeo variables canónicas post-limpieza siiel_3
- [skills_blade_legacy_cleanup.md](skills_blade_legacy_cleanup.md) — Convenciones Blade post-SIIEL3: variables sin sufijo legacy, `?? ''` sobre isset(), vistas compartidas con $tipoVista, Collections vacías sobre null
- [module_buscalibre_integration.md](module_buscalibre_integration.md) — Integración Buscalibre SIIEL_4: OneDrive Graph, procesamiento CSV, pedidos automáticos, descuentos por editorial, Teams
- [skills_buscalibre_patterns.md](skills_buscalibre_patterns.md) — Buscalibre: stock multi-SKU mismo ISBN, cap negativo, Graph API gotchas, Teams Incoming Webhook, idempotencia doble, hook validateOrder
- [module_mercadolibre_integration.md](module_mercadolibre_integration.md) — MercadoLibre SIIEL_4: comando artisan, conexiones 2(COL)/46(MEX), métodos, store_id=1278, bug JOIN connection=2, tabla marketplace_mercadolibre_products

- [module_bw_comparativo.md](module_bw_comparativo.md) — BW Comparativo semanal: tarea de Leydi, artisan command acordado, PhpSpreadsheet, tabla bw_weekly_reports, EN ESPERA de documentación adicional
- [module_bw_sales_detail.md](module_bw_sales_detail.md) — Ventas digitales BookWire: tablas digital_sales_bookwire+detail, entidades, ReportsController@salesBookwire, vistas, patrón data-export numérico para DataTable Excel
- [module_cortes_ventas.md](module_cortes_ventas.md) — validateCortes() SIIEL_4: cortes editoriales MXN, bodegas 31/106, null-pvp bug+fix, INSERT MXN, gap COP non-bodega-1

## Skills técnicos avanzados (generados 2026-05-11)
- [debugging.md](debugging.md) — Debugging cross-project: trampas silenciosas (dd/json_decode/if-Constant), herramientas por proyecto, flujo de diagnóstico APIs externas, MongoDB types
- [magento2_patterns.md](magento2_patterns.md) — Magento 2: Promolibro connection 57, mg2:sps vs mg2:promolibro, payload completo, mapeos language/format/edition, scheduler --task
- [laravel_architecture.md](laravel_architecture.md) — Arquitectura Laravel por proyecto: SIIEL_4 (L7/Entities), SPSA (L10/Livewire3), DIDO (L11/Mongo/Inertia+Vue3), patrones transversales
- [sql_optimization.md](sql_optimization.md) — SQL: índices compuestos, JOINs que multiplican filas, exports pesados (timeout/memoria), DDL sin migraciones, typos oficiales, GROUP BY gotchas
- [warehouse_logic.md](warehouse_logic.md) — Bodegas completo: stock, remisiones, picking, packs, cajas, pagos mixtos, fichas, usuarios, TRANSITO + precios por bodega (pvp/moneda_origen/reglas COP vs MXN)
- [pack_flow.md](pack_flow.md) — Packs end-to-end: reserva (doble ruta), facturación (expansión a secundarios), anulación (legacy vs post-fix), remisiones, duplicación, gotchas orders_products_id ambiguo
- [integrations.md](integrations.md) — Mapa completo de integraciones: Amazon/VTEX/Magento/Buscalibre/SIMEH/DIDO/SPSA — flujos, estados, restricciones, tablas BD
- [automation_patterns.md](automation_patterns.md) — Automatización: Observers (try-catch, propiedades transientes, UPSERT), Commands (artisan), Jobs (sync), Scheduler (Kernel.php), pipeline legacy triggers
- [api_design.md](api_design.md) — API REST SIIEL_4: estructura, auth.basic.once, response shape, S3 ucl_reports, throttle bypass, FormRequests, Resources, contrato IBD, consumir desde SPSA
- [data_sync.md](data_sync.md) — Sincronización: pipeline tail/triggers, idempotencia, Amazon órdenes, SPSA↔SIIEL, DIDO ebooks, Buscalibre snapshot+lockForUpdate, resolución de conflictos
- [business_rules.md](business_rules.md) — Reglas de negocio: facturación, packs, ebooks, editoriales, inventario, descuentos, canales + diferencia moneda_corte vs moneda_origen
- [promotions_engine.md](promotions_engine.md) — Promociones SIIEL_4: tablas DDL, namespace Marketing, getApplicableFor(), aplicación en validateOrder, store() con Excel import, disable() pendiente
- [ecommerce_rules.md](ecommerce_rules.md) — E-commerce: Amazon (listings, estados BUYABLE/DISCOVERABLE, precio USD, órdenes), VTEX (LinkId), Promolibro, Buscalibre, SIMEH, reglas transversales
- [devops.md](devops.md) — DevOps: servidor producción, flujo deploy Sebastian, truco WIP, hotfix cherry-pick gotchas, rollback, PHP local 7.4, archivos solo-en-prod, seguridad webshells
- [troubleshooting.md](troubleshooting.md) — Troubleshooting: inventario (TRANSITO, packs, stock), facturación (validateOrder, promociones), APIs externas (Amazon 429/FK/ACCEPTED), MongoDB tipos, deploy PHP7.4 compat
- [ai_agent_behavior.md](ai_agent_behavior.md) — NOPEMAN: flujo estándar (recibo→brief→validación→cierre), preferencias Sebastian, cuándo delegar a LUPE/ATENEA, acciones directas, seguridad, prompts canónicos
- [picking_flow.md](picking_flow.md) — Picking físico: elegirPosicionProductoWarehouse, inventarioHipertexto formula max(0,inv-cant), pack detección por secundario, TRANSITO en eliminación
- [cronjobs.md](cronjobs.md) — Scheduler SIIEL_4: comandos activos/comentados/inactivos, frecuencias, ventanas Buscalibre, Amazon pendiente activar, monitoring, reglas de diseño
- [testing_strategy.md](testing_strategy.md) — Testing manual: checklists por módulo (facturación, packs, remisiones, Amazon), herramientas (tinker, QueryLog), definition of done
- [feedback_ai_architecture.md](feedback_ai_architecture.md) — Contrato operativo NOPEMAN: Context Router, estructura skills 13 secciones, mentalidad 9 roles, 10 preguntas operativas, mapeo dominios↔memoria
