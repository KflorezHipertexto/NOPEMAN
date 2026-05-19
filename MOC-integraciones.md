# MOC — Integraciones

← [[HOME]]

## Amazon SP-API

- [[memory/amazon_integration_diagnosis|Diagnóstico Amazon]] — estado completo al 24-abr-2026, end-to-end
- [[memory/skills_amazon_spapi|Skills SP-API]] — APIs activas, patches precio/stock/offer/imagen
- [[memory/feedback_amazon_spapi_patterns|Feedback Amazon]] — productType=PRODUCT, ACCEPTED≠aplicado, DISCOVERABLE vs BUYABLE
- [[ai-core/integrations/amazon/README|Amazon (ai-core)]]
- [[ai-core/integrations/amazon/sp_api_listings|SP-API Listings (ai-core)]]
- [[ai-core/workflows/amazon_listings_workflow|Amazon Listings Workflow]]
- [[ai-core/troubleshooting/amazon|Troubleshooting Amazon]]

## Buscalibre

- [[memory/module_buscalibre_integration|Integración Buscalibre]] — OneDrive Graph, CSV, pedidos automáticos, Teams
- [[memory/skills_buscalibre_patterns|Patterns Buscalibre]] — stock multi-SKU, cap negativo, Graph API, Teams webhook
- [[ai-core/integrations/buscalibre/README|Buscalibre (ai-core)]]
- [[ai-core/integrations/buscalibre/order_automation|Order Automation (ai-core)]]
- [[ai-core/workflows/buscalibre_order_workflow|Buscalibre Order Workflow]]
- [[ai-core/troubleshooting/buscalibre|Troubleshooting Buscalibre]]

## VTEX

- [[memory/vtex_integration|VTEX Integration]] — flujo sync, reglas LinkId, executeRequest, bugs resueltos

## Magento 2 / Promolibro

- [[memory/module_promolibro_integration|Promolibro]] — connection 57, manufacturer 259, mg2:promolibro, Job
- [[memory/magento2_patterns|Magento 2 Patterns]] — connection 57, mg2:sps vs mg2:promolibro, payload completo

## MercadoLibre

- [[memory/module_mercadolibre_integration|MercadoLibre]] — comando artisan, connections 2/46, store_id=1278, bug JOIN

## SIMEH

- [[memory/module_simeh_integration|SIMEH Integration]] — endpoints recibir/informacion, lookup simeh_id, fix throttle

## DIDO ↔ SIIEL

- [[proyectos/DIDO/integracion-siiel|Integración DIDO↔SIIEL]]
- [[memory/project_dido|DIDO overview]]

## SPSA ↔ SIIEL (IBD)

- [[proyectos/SPSA/api-ibd-siiel4|API IBD SIIEL4]]
- [[proyectos/SPSA/integracion-ibd|Integración IBD]]
- [[memory/reference_siiel4_orders_ibd_api|Contrato endpoint orders-ibd]] — POST api/orders-ibd/{id}/factura, estados 1/2/3

## Mapa completo

- [[memory/integrations|Integrations Map]] — todos los flujos, estados, restricciones, tablas BD
- [[memory/data_sync|Data Sync]] — pipeline, idempotencia, resolución de conflictos
