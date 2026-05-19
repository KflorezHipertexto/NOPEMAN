# DIDO

**Puente B2B de licencias de ebooks — HIPERTEXTO Netizen**

Plataforma Laravel + MongoDB que registra y administra órdenes de **ebooks** provenientes de proveedores externos (**BOOWIRE**, **LIBRANDA**) y entrega licencias de lectura a los clientes finales. Funciona como puente entre los canales de venta (SIIEL_4 / VTEX) y los proveedores que emiten la licencia digital.

DIDO **no es un ERP**: solo se preocupa por crear órdenes, asignar licencias y cancelarlas/anularlas. La parte contable y de facturación vive en SIIEL_4.

---

## Stack técnico

| Componente   | Tecnología                              |
|-------------|-----------------------------------------|
| Framework    | Laravel 11                              |
| PHP          | 8.2+                                    |
| BD           | MongoDB                                 |
| Auth API     | Tokens (Bearer) — `/api/generate-token` |
| HTTP externo | `Http` facade (Guzzle interno)          |

## Rutas

- **Local:** `C:\laragon\www\dido`
- **Producción API base:** `https://bookstore.spiralreader.com`
- **Proveedor licencias (BOOWIRE/LIBRANDA):** `https://didows.azurewebsites.net`
- **Proveedor licencias (alterno A103/A104):** `https://p3test.ebooks7-24.com/yoleows`

## Convenciones de código

- Controllers API → `app/Http/Controllers/Api/`
- Models (Mongo) → `app/Models/`
- Idioma: respuestas API en inglés, mensajes internos en español

## Modelos clave (MongoDB)

| Modelo         | Propósito                                                                 |
|---------------|---------------------------------------------------------------------------|
| `Order`        | Orden con array embebido `products[]`. Campos clave: `store_order_id` (único), `email`, `channel`, `customer_id`, `products[]`, `license` |
| `OrderSummary` | Colección "espejo" plana: un documento por (orden, producto). Al cancelar **se crea otro documento** con `cancelled=true` (no se actualiza el original — historial) |
| `Client`       | `email` único, `name`                                                     |
| `Product`      | Catálogo ebook. Lookup por `metadata.ProductIdentifier.IDValue` (ISBN)    |
| `SalesChannel` | Cada usuario API tiene canales asignados                                  |

### Estructura de `Order.products[]`
```
{
  id, isbn, title, image, licence, price, price_channel,
  currency, message, status,
  // al cancelar:
  cancelled: true, reason: "...", date_cancelled: UTCDateTime
}
```

## Endpoints API conocidos

Todos bajo `/api/`. Auth: header `Authorization: Bearer {accessToken}`.

| Endpoint                       | Método | Acción                                                |
|--------------------------------|--------|-------------------------------------------------------|
| `/generate-token`              | POST   | `email` + `password` → `accessToken`                  |
| `/order/create-platform-client`| POST   | Crea usuario en plataforma de lectura digital         |
| `/order/validate-user`         | POST   | Verifica si el `email` existe en la plataforma        |
| `/order/create`                | POST   | Crea `Order` y asigna licencia(s) por `getlicence`    |
| `/order/cancel-product`        | POST   | Cancela ISBNs dentro de una orden (soft, con `reason`) |
| `/order/all-by-channel`        | POST   | Lista órdenes por `email` + `channel`                 |
| `/order/assign-license`        | POST   | Asigna licencia a un ISBN ya en la orden              |
| `/order/assign-license-masive` | POST   | Lote de asignaciones                                  |
| `/order/assign-license-one`    | POST   | Asignar licencia sin orden previa (validación pura)   |

## Reglas / restricciones

- ❌ Una orden DIDO **no puede tener el mismo ISBN dos veces** — los ebooks se asignan 1-a-1 por correo.
- ⚠️ La validación del API exige `products.*.isbn` como **integer**. Si llega como string desde SIIEL falla con 422.
- ⚠️ `store_order_id` es único en `Order`. Cuando la orden tiene múltiples destinatarios, SIIEL_4 manda consecutivos: `{idOrden}_1`, `{idOrden}_2`...
- ⚠️ Para órdenes de origen VTEX, el correo trae sufijo `-xxx` después de `@`; SIIEL_4 lo recorta antes de mandarlo a DIDO.
- ⚠️ Productos con `ProductFormDetail ∈ {A103, A104}` (descargables específicos) usan el endpoint alterno `p3test.ebooks7-24.com/yoleows/getlicence` en lugar del genérico de Azure.

## Convenciones de commits

```
fix:    descripcion del bug corregido
feat:   descripcion de la nueva funcionalidad
perf:   mejora de rendimiento
refactor: refactorizacion de codigo
config: cambio de configuracion
```

## Equipo

| Persona        | Rol                          | Asistente |
|---------------|------------------------------|-----------|
| Sebastian Nope | Ingeniero de desarrollo      | NOPEMAN   |
| Diego Acosta   | Gerente transversal / Lider  | MIA       |

---

_Ver `conexion.md` para datos de acceso y `integracion-siiel.md` para el flujo SIIEL_4 ↔ DIDO_

---

## Navegación Obsidian

← [[HOME]]

**Este proyecto:** [[proyectos/DIDO/conexion|conexion]] · [[proyectos/DIDO/integracion-siiel|integracion-siiel]]
**Memoria:** [[memory/project_dido|project_dido]] · [[memory/module_dido_management_reports|gestión reportes]] · [[memory/skills_mongo_patterns|MongoDB patterns]] · [[memory/skills_inertia_vue_patterns|Inertia+Vue]]
**Agentes:** [[ai-core/agents/lupe|LUPE]] · [[ai-core/agents/atenea|ATENEA]]
