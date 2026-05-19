# SPSA

**Sistema de Pago Simplificado Automático — HIPERTEXTO Netizen**

Sistema interno complementario de SIIEL para gestionar los **cortes de venta de editoriales** y el ciclo de facturación/pago a proveedores (editoriales).

Consolida las ventas registradas en SIIEL_4 (libros impresos) y SIIEL_3 (libros digitales / ebooks), las agrupa por proveedor y período de corte, y administra el flujo: `pendiente → aprobado → pagado`.

---

## Stack técnico

| Componente      | Tecnología                                  |
|-----------------|---------------------------------------------|
| Framework       | Laravel 10                                  |
| Frontend        | Livewire 3 + Volt, Tailwind CSS 3, Vite     |
| PHP             | 8.1+                                        |
| BD              | MySQL — 3 conexiones (spsa, siiel_4, siiel_3) |
| Auth            | Laravel Breeze (session)                    |
| Permisos        | spatie/laravel-permission                   |
| Exports         | Maatwebsite/Excel                           |
| HTTP externo    | Guzzle                                      |

---

## Rutas

- **Local:** `C:\laragon\www\spsa`
- **Repositorio:** [Hipertexto-SAS/spsa](https://github.com/Hipertexto-SAS/spsa)
- **Responsable del área:** Diego Acosta (MIA — Gerencia de Áreas Transversales / Tecnología)

---

## Convenciones de código

- Livewire full-page components → `app/Livewire/{Dominio}/`
- Blade views → `resources/views/livewire/` y `resources/views/pages/`
- Models → `app/Models/`
- Exports → `app/Exports/`
- Mails → `app/Mail/`
- Idioma: `es` (todas las respuestas del asistente en español)

---

## Conexiones de base de datos

| Conexión            | Prefijo `.env`  | Propósito                                                                 |
|---------------------|-----------------|---------------------------------------------------------------------------|
| `mysql` (default)   | `DB_`           | Datos propios SPSA (providers, invoice_processes, invoice_details, etc.) |
| `siiel_4`           | `DB_SIIEL4_`    | Ventas de libros impresos. Usa `report_sales` (≥2023-12) o `products_history` (<2023-12). Tablas IBD: `orders_ibd`, `orders_ibd_detaill`. Usuario dedicado `spsa`. |
| `siiel_3`           | `DB_SIIEL3_`    | Ventas digitales. Tablas `digital_sales_bookwire`, `digital_sales_hipextexto_cloud`, `digital_sales_multitiendas`. Charset `latin1` — usar `mb_convert_encoding(..., 'UTF-8', 'ISO-8859-1')` al leer strings. |

> ⚠️ Las conexiones `siiel_4` y `siiel_3` NO están configuradas en el `.env` local por defecto — falta copiarlas desde SIIEL_4 o solicitar las credenciales dedicadas del usuario `spsa`.

---

## Entidades centrales

**`InvoiceProcess`** (corte/factura de editorial) — entidad central:
- `type`: `impreso` | `ebook` | `inventario` (y se añade `ibd` en este requerimiento)
- `ebook_type`: `bookwire` | `cloud` | `catalogo` — solo cuando `type = ebook`
- `status`: `pendiente` | `aprobado` | `pagado`
- `cut_start_date`, `cut_end_date` — rango del corte
- `siiel_ids` — JSON con los `report_sales.id` asociados (para impreso)
- `process_observations` — JSON array `[{user, date, observation}]`

**Relaciones:**
- `hasMany(InvoiceProcessed)` — números/valores de la factura real del proveedor
- `hasMany(InvoiceDetail)` — líneas de venta (para impreso e IBD)
- `hasMany(DigitalSale)` + `DetailDigitalSale` — agregados/detalles para ebook

---

## Módulos principales

| Módulo        | Ruta                 | Descripción                                    |
|---------------|----------------------|------------------------------------------------|
| Facturas      | `/invoices`          | Crear/listar/editar cortes y facturas         |
| Facturas create | `/invoices/create` | Livewire `InvoiceCreate` — ORIGEN del requerimiento IBD |
| Proveedores   | `/providers`         | CRUD editoriales                              |
| Usuarios      | `/users`             | Administración usuarios                       |
| Roles         | `/roles`             | Gestión roles/permisos Spatie                 |
| Bookwire      | `/ebooks/bookwire`   | Reportes Bookwire                             |

---

## Mapeo proveedor SPSA ↔ editorial SIIEL

| Sistema   | Campo clave         | Observación                                                 |
|-----------|---------------------|-------------------------------------------------------------|
| SPSA      | `providers.code`    | Código textual editorial (ej. `UDEN`, `HIPER`, `ITME`)     |
| siiel_4   | `manufacturers.code` | Mismo código — join directo                                |
| siiel_4   | `manufacturers.id`  | ID numérico — usado en `orders_ibd.idEditorial`            |
| siiel_4   | `report_sales.codigo_editorial` | Mismo código que `providers.code`               |
| siiel_3   | `manufacturers.manufacturers_code` | Mismo código (hay casos especiales hardcodeados para Bookwire) |

---

## Restricciones / cosas a recordar

- ❌ El `InvoiceCreate` actual NO valida duplicados para `ebook` ni `inventario` — solo para `impreso`.
- ⚠️ Al crear factura `impreso`, se ACTUALIZA `siiel_4.report_sales` con `fecha_recepcion_factura`, `estado_conciliar=0`, `valor_aprobado=0`, `numero_factura_proveedor`. El flujo IBD debe hacer algo análogo sobre `orders_ibd` (marcar `estado=2`, `factura`, `valor_factura`, `fecha_emision`, `fecha_recibido`).
- ⚠️ Bookwire tiene mapeo hardcodeado proveedor→editorial dentro de `InvoiceCreate::createInvoice()` — no es candidato ideal de copiar/pegar sin pensar.
- ⚠️ siiel_3 es `latin1` — siempre aplicar `mb_convert_encoding(..., 'UTF-8', 'ISO-8859-1')` a strings.

---

## Equipo

- **Diego Acosta** — Responsable SPSA (contraparte de MIA). Gerencia de Áreas Transversales / Tecnología.
- **Sebastian Nope** — Desarrollo / integración (NOPEMAN).

---

## Navegación Obsidian

← [[HOME]]

**Este proyecto:** [[proyectos/SPSA/conexion|conexion]] · [[proyectos/SPSA/modulo-facturas|modulo-facturas]] · [[proyectos/SPSA/api-ibd-siiel4|api-ibd]] · [[proyectos/SPSA/integracion-ibd|integracion-ibd]]
**Memoria:** [[memory/project_spsa|project_spsa]] · [[memory/skills_spsa_invoices|skills_spsa_invoices]] · [[memory/reference_siiel4_orders_ibd_api|orders-ibd API]]
**Agentes:** [[ai-core/agents/lupe|LUPE]] · [[ai-core/agents/atenea|ATENEA]]
