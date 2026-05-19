---
name: module_bw_sales_detail
description: "Módulo ventas digitales BookWire en SIIEL_4 — tablas, entidades, controlador, vistas, patrón de export Excel numérico"
metadata: 
  node_type: memory
  type: project
  originSessionId: c6bffe73-d6ab-4bac-8722-c2e438bf45e9
---

## Módulo Ventas BookWire — `ReportsController@salesBookwire`

**Ruta:** `distribucion-bw-reporte-ventas/{detail?}` → named `editor.reports.sales-bookwire`

**Controlador:** `app/Http/Controllers/Editorial/ReportsController.php` → método `salesBookwire()`

---

## Tablas

### `digital_sales_bookwire` (cabecera / corte)
| Campo | Tipo | Notas |
|---|---|---|
| `id_sales_bookwire` | PK | |
| `editorial` | | id manufacturer |
| `type_of_currency` | varchar | ej. `"COP"`, `"USD"` — SOLO en este padre, no en el detalle |
| `total_sales` | | sumatoria del corte |
| `percent` | | porcentaje editorial |
| `editorial_commission` | | |
| `total_charged` | | |
| `start_date` / `final_date` | | rango del corte |
| `insert_date` | | |

### `detail_digital_sales_bookwire` (líneas)
| Campo | Tipo | Notas |
|---|---|---|
| `id_sales_bookwire` | FK | enlaza al corte padre |
| `title` | varchar(200) | puede tener mojibake — siempre pasar por `fixMojibake()` |
| `code` | varchar(200) | ISBN |
| `quantity` | int(11) | |
| `total_sales` | **float(10,2)** | valor real; NO tiene prefijo de moneda aquí |
| `tienda` | varchar | puede tener mojibake |
| `agregador` | varchar | |
| `pais` | varchar | |
| `proveedor` | varchar | |
| `modelo_negocio` | varchar | |
| `estado_conciliar` | tinyint(1) | 0=pendiente, 1=conciliado |

**Why:** `type_of_currency` vive en el padre. Al mostrar el detalle, se hace JOIN o se pasa `$row` (el padre) al map para concatenar la moneda. Nunca asumir que el detalle tiene este campo.

---

## Entidades Eloquent

```
App\Entities\AccountingReports\Bookwire\DigitalSalesBookwire
App\Entities\AccountingReports\Bookwire\DetailDigitalSalesBookwire
```

`DigitalSalesBookwire` tiene `hasMany(DetailDigitalSalesBookwire)` via `id_sales_bookwire`.

---

## Vistas

| Vista | Ruta Blade | Rol |
|---|---|---|
| Principal / lista de cortes | `editor.sales_bookwire` | ag-Grid para cortes; inyecta el partial en `#sale-detail` |
| Detalle de un corte | `editor.sales_bookwire_detail` | Partial sin layout; cargado vía `innerHTML` desde app.js |
| Subida de Excel | `editor.sales_bookwire_upload` | Formulario + instrucciones |

**Gotcha:** La vista `sales_bookwire_detail` se inyecta con `innerHTML`, por lo que los `<script>` inline NO se ejecutan. El DataTable del detalle se inicializa desde `sales_bookwire.blade.php` con un `MutationObserver` sobre `#sale-detail`.

---

## Patrón de formateo en el controlador

```php
// En salesBookwire() — bloque $detail
$details = $details->map(function ($element, $index) use ($row) {
    $element->title  = fixMojibake($element->title);
    $element->tienda = fixMojibake($element->tienda);
    $element->total_sales_raw = (float) $element->total_sales;   // float puro para Excel
    $element->total_sales = $row->type_of_currency . ' ' . number_format($element->total_sales, 2, ".", ",");
    return $element;
});
```

- `total_sales_raw` → float limpio que se pone en `data-export` del `<td>` → Excel lo lee como número
- `total_sales` → string de display: `"COP 61,500.00"` (separadores americanos: `.` decimal, `,` miles)

**Why:** Si se muta `total_sales` directo a string, el DataTable Buttons exporta texto y Excel no puede sumar. El `data-export` + `format.body` resuelve sin duplicar columnas visibles.

---

## Patrón DataTable Buttons — export numérico con `data-export`

### Blade (detail)
```html
<td class="col-num" data-export="{{ $detail->total_sales_raw }}">
    <strong>{{ $detail->total_sales }}</strong>
</td>
```

### JS (en sales_bookwire.blade.php — botón Excel)
```javascript
{ extend: 'excelHtml5', text: 'Excel',
  className: 'btn btn-sm btn-outline-success',
  filename: fileBase, title: tituloDoc,
  exportOptions: {
      columns: ':visible',
      format: {
          body: function (data, row, column, node) {
              var exp = node.getAttribute ? node.getAttribute('data-export') : null;
              if (exp !== null) return parseFloat(exp);
              // Strip HTML para columnas normales (evita exportar <span>, <code>, etc.)
              return data ? String(data).replace(/<[^>]+>/g, '').trim() : data;
          }
      }
  }
}
```

**Why:** Al sobreescribir `format.body`, el auto-strip de HTML de DataTable Buttons se desactiva. Hay que hacerlo manualmente con `replace(/<[^>]+>/g, '')` para las columnas que no tienen `data-export`.

---

## Otras rutas del módulo

| Ruta | Método | Acción |
|---|---|---|
| `view.upload.bookwire` | GET | `viewUploadSalesBW()` — formulario subida |
| (sin nombre?) | POST | `cargarExcelBw()` — procesa Excel con `ExcelVentasBw` import |
| (sin nombre?) | GET | `downloadExcelFormatBookwire()` — descarga plantilla `ExportModeloOrderBw` |

Import: `App\Imports\AccountingReports\ExcelVentasBw`
Export plantilla: `App\Exports\AccountingReports\Bookwire\ExportModeloOrderBw`

**How to apply:** Si hay que tocar la lógica de carga de ventas BW, el punto de entrada es `cargarExcelBw()` y el import `ExcelVentasBw`. Si hay que tocar el reporte/detalle, es `salesBookwire()`.

Relacionado con: [[module_bw_comparativo]] (comparativo semanal, tarea de Leydi, tabla `bw_weekly_reports`)
