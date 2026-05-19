---
name: Reglas de negocio — HIPERTEXTO / SIIEL_4
description: Reglas de negocio transversales del ecosistema: facturación, editoriales, descuentos, packs, ebooks, inventario y flujos comerciales
type: project
originSessionId: a629cf81-f99e-4170-9fb7-5413ae112117
---
# Reglas de Negocio — HIPERTEXTO S.A.S

HIPERTEXTO S.A.S es una empresa de comercio de libros (editorial, distribución multicanal, Colombia). El ERP principal es SIIEL_4.

---

## Dominio: Facturación (validateOrder)

### La facturación es el momento de verdad
`OrderController::validateOrder()` es donde se materializan los reportes de ventas que determinan lo que se le paga al editor. Cualquier ajuste comercial (descuentos, promociones, comisiones) **debe insertarse aquí**.

### Porcentaje del editor
- `manufacturers.percentage` = % de la venta que le corresponde al editor.
- Ej: 60% → el editor cobra 60% del PVP por cada libro vendido.
- La diferencia (40%) queda en Hipertexto (margen/comisión de distribución).
- `$totalEditorial = ($valorTotalFac * $porcentaje) / 100`

### Dos ramas de facturación
- **Rama PICON (`if($prefix == 'PICON')`):** catálogos virtuales/cursos. Líneas ~750-867. No mezclar con impresos.
- **Rama else:** libros impresos y catálogos normales. Líneas ~868-965. Aquí van promociones y descuentos.

### Tablas afectadas al facturar
| Tabla | Efecto |
|---|---|
| `report_sales` | Acumula valor_total + valor_editorial por editorial/mes |
| `report_sales_detail` | 1 fila por libro facturado con porcentaje efectivo |
| `warehouse_historial` | Kardex tipo 6 (VENTA) por libro |
| `order_payment_methods` | Actualiza invoice_id via InvoiceObserver |

---

## Dominio: Packs (productos agrupados)

### Concepto
Un pack es una oferta comercial creada por Hipertexto (no por el editor). El descuento del pack lo absorbe Hipertexto. El editor recibe regalías por cada **libro secundario** a su PVP individual.

### Regla de facturación de packs
Al facturar 1 pack de N libros:
- **NO** insertar en `report_sales_detail` para el pack
- **SÍ** insertar 1 fila por cada libro secundario con datos del secundario
- El editor ve: "vendiste N libros de tu catálogo" (no "vendiste 1 pack")

### Tabla `products_pack`
```sql
products_pack (id, sku_principal, sku_secundario, estado)
-- 1 pack → N filas (una por secundario)
-- Sin cantidad por secundario: 1 pack = 1 de cada secundario
```

### SKU principal vs secundario
- `WarehouseDetalleEnvio.products_id` = sku_principal (el pack como unidad lógica)
- `ProductLocationStock.products_id` = sku_secundario (posiciones físicas por componente)
- **Nunca buscar posiciones de pack por sku_principal** — no existen ahí

---

## Dominio: Ebooks (productos digitales)

### Identificación
```php
OrderProduct.products_model IN ('eBook', 'e-book', 'E-book')
AND isbn IS NOT NULL
```

### Flujo de ebook
1. Se vende desde SIIEL (order creada)
2. Al facturar → DIDO asigna licencia digital (BOOWIRE o LIBRANDA)
3. Si se anula (nota crédito o bono devolución) → DIDO cancela la licencia

### Proveedor de licencias según `isbn`
- BOOWIRE: productos con `ProductFormDetail IN (A103, A104)` en `ebooks7-24.com`
- LIBRANDA: resto de ebooks con ISBN

### Nota crédito vs Bono devolución (DIDO)
DIDO no distingue contablemente — solo recibe `reason` como texto libre. La diferenciación contable vive en SIIEL:
- Nota crédito: mes ≠ mes de venta → `"Nota crédito - Pedido {id} - SKU {sku}"`
- Bono devolución: mismo mes de venta → `"Bono devolución {code} - Pedido {id} - SKU {sku}"`

---

## Dominio: Editoriales (manufacturers)

### Identificadores
- `manufacturers.id` → PK interna SIIEL
- `manufacturers.code` → código editorial (ej. `'UAND'`) — coincide con `SPSA.providers.code`
- `manufacturers.simeh_id` → ID en plataforma SIMEH
- `dian_resolutions.prefix` → código DIAN (DISTINTO a code — ej. `'PAND'` para `'UAND'`)

**Regla de búsqueda:** siempre buscar por `manufacturers.code` al venir de SPSA. Nunca por `dian_resolutions.prefix`.

### Usuarios editoriales
Cuando se crea un manufacturer con `create_editor_users=1`:
- Los contactos con email reciben cuentas de acceso con rol `'Editorial'` (exacto, no `'Editor'`)
- Contraseña en plano al crear → mutator de User la hashea → no pre-hashear
- Email de credenciales vía `EditorUserCreatedMail`

---

## Dominio: Inventario

### Reserva al crear pedido
- Estado `orders_status = 20` (Reserva)
- Se descuenta stock de `warehouse_products.cantidad` (bodega 1)
- Se crea kardex tipo 8 (Reserva) en `warehouse_historial`

### Stock se recupera al anular
- `InventoryService::restoreStockFromCancellation()` — soporta packs nativamente
- Crea kardex tipo 9 (Anulación)
- Para packs: itera secundarios y restaura stock de cada uno

### Stock multi-bodega
- `warehouse_products` tiene una fila por (products_id, id_warehouse)
- Las posiciones físicas (`products_location_stock`) solo existen para bodega 1
- El stock total de un producto = suma de `warehouse_products.cantidad` por bodega

### Concurrencia en órdenes automáticas (Buscalibre)
```php
// Patrón snapshot → lockForUpdate para evitar negativos
// 1. Snapshot (sin lock)
$give = ($wp->cantidad <= $remaining) ? $wp->cantidad : $remaining;

// 2. Al crear orden (con lock)
$wp = WarehouseProducts::where('id', $item['warehouse_product_id'])->lockForUpdate()->first();
$cantidad = min((int) $item['quantity'], max(0, (int) $wp->cantidad));
if ($cantidad === 0) continue; // stock agotado — omitir silenciosamente
```

---

## Dominio: Reportes y Contabilidad

### report_sales (corte mensual por editorial)
Acumula por mes:
- `valor_total` = suma de PVPs de libros vendidos por esa editorial
- `valor_editorial` = `valor_total * porcentaje / 100`
- Se incrementa al facturar, se decrementa al anular

### report_sales_detail (detalle por libro)
- 1 fila por libro facturado
- `porcentaje_editorial` = porcentaje efectivo (post-descuento de promoción)
- `observacion_edicion` = campaña de promoción aplicada (si aplica)
- Al anular: `estado=0` o `estado_anulacion=1` + FK al report_sales del mes actual

### moneda_corte vs moneda_origen — diferencia crítica

| Campo | Tabla | Semántica |
|---|---|---|
| `moneda_corte` | `manufacturers` | Divisa en que se le reporta al editor (COP o MXN) |
| `moneda_origen` | `warehouse_products` | Precio del libro en la divisa del editor |

`moneda_corte` define qué bodega usa `validateCortes()`:
- `'COP'` → bodega 1, pvp en pesos colombianos
- `'MXN'` → bodega 31 o 106, pvp = moneda_origen (precio MXN)

El valor que entra en `report_sales.valor_total` es siempre `pvp × cantidad` de la bodega correspondiente. Por eso si el pvp de la bodega MXN está desincronizado de `moneda_origen`, el corte que ve el editor es incorrecto.

Ver lógica de precios por bodega → [[warehouse_logic]].

### Cortes IBD (facturas directas de editoriales)
- `orders_ibd` con `fecha_inicial` / `fecha_final` (pueden ser trimestres)
- Al facturar desde SPSA → SIIEL recibe PDF + datos via API
- Estados: 1=Pendiente (reset), 2=Facturado, 3=Rechazado

---

## Dominio: Descuentos y Promociones

### Tipos de descuento
1. **Descuento por canal** (ej. Buscalibre 25%) → se aplica al crear la orden
2. **Descuento por editorial** (manufacturers.percentage) → porcentaje de regalía
3. **Promoción comercial** (tabla `promotions`) → resta puntos al % del editor al facturar

### Reglas de promociones
- Solo libros impresos (los que pasan por picking)
- Resta del porcentaje del editor: `porcentaje = max(0, porcentaje - promo.percentage)`
- Mínimo 0% (nunca negativo)
- SKUs excluidos: no reciben descuento aunque pertenezcan a editorial promocionada
- Campaña guardada en `report_sales_detail.observacion_edicion`
- Prioridad en empate: gana la de **mayor `percentage`**

### Aplicación al facturar
```php
// En validateOrder() rama else, ANTES de calcular $valorTotalFac:
$promo = Promotion::getApplicableFor($op->products_id, $existeProducto->manufacturers_id);
if ($promo) {
    $porcentaje = max(0, $porcentaje - $promo->percentage);
    $promoCampaign = $promo->campaign_name;
}
$valorTotalFac = $op->products_quantity * $pvp; // ← usa $porcentaje ajustado
```

---

## Dominio: Canales de venta

| Prefijo | Canal | Bodega |
|---|---|---|
| `PEXTE` | Venta externa general | 1 |
| `PICON` | Catálogos virtuales/cursos | — |
| `PCLIB` | Buscalibre | 1 |
| `PCLMX` | Buscalibre MX | — |
| `PCLIB` | Buscalibre Chile | — |
| `PTPUAM` | — | — |

### Regla de prefijo
El `$prefix` en `validateOrder` determina qué rama de facturación se usa. Hoy en código: **PICON** es la única rama IF; todo lo demás va al ELSE (incluido PCLIB, PEXTE, etc.).

---

## Reglas de coordinación de negocio

- **Deploy:** preferir fuera de 9am-6pm hora Colombia en días hábiles
- **Cambios de BD:** acordar con Diego fuera del horario laboral
- **Hotfix urgente:** deployar de inmediato, notificar después
- **Feature grande:** notificar a Diego, esperar 10 min antes de hacer push a master
- **Diego Acosta** tiene acceso a BD producción via `mia_siiel_db.py` y es quien aprueba SQLs de Diego
- **SQL pendiente de Diego:** esperar confirmación antes de que Sebastian pueda deployar módulos que los requieran
