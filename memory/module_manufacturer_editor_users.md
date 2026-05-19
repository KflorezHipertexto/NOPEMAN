---
name: Creación automática de usuarios editores por editorial
description: Feature SIIEL_4 — al crear un manufacturer (editorial) se generan usuarios con rol Editorial a partir de los contactos, envío de credenciales por correo y reenvío
type: project
originSessionId: bb93f4c4-a076-4776-a667-f8604fe66737
---
Feature implementado 2026-04-28 que extiende el CRUD de manufacturers (editoriales) para crear usuarios con rol Editorial a partir de los `contact_data` y enviarles credenciales por correo.

**Why:** Hipertexto necesitaba automatizar la creación de cuentas de acceso al portal SIIEL para los contactos de cada editorial. Antes era manual: crear el manufacturer, luego crear cada usuario, asignar rol, asociarlo. Ahora un checkbox lo hace todo.

**How to apply:** Cualquier ajuste al flujo de alta de editoriales debe respetar el patrón: usuario en plano (sin pre-hash), rol literal `'Editorial'`, asociación vía pivot `manufacturer_user`, envío de correo en try/catch fuera de la transacción.

## Componentes

### Frontend
- **`resources/views/catalog/manufacturers/fields.blade.php`** — checkbox `create_editor_users` visible solo en CREATE (`@if(empty($manufacturer))`).
- **`resources/views/catalog/manufacturers/show.blade.php`** — botón "Reenviar credenciales" en cada usuario vinculado, POST con `@csrf` y confirm.

### Backend
- **`app/Http/Controllers/Catalog/ManufacturerController.php`**:
  - `store()` — captura `$contacts` ANTES del `json_encode`, llama `createEditorUsersFromContacts()` DESPUÉS de `DB::commit()`. Catch global con `Log::error` + redirect (NO dd).
  - `createEditorUsersFromContacts(Manufacturer, array)` — crea usuarios nuevos o reutiliza existentes; envío de correo en try/catch.
  - `resendUserCredentials($id)` — regenera contraseña, guarda y reenvía.
- **`app/Mail/Manufacturers/EditorUserCreatedMail.php`** — Mailable con `$user` y `$password` públicos. Subject: "Hipertexto - SIIEL 4.0 - Datos de acceso."
- **`resources/views/emails/manufacturers/editorUserCreated.blade.php`** — Vista HTML del correo. Banner: `img/LOGO-HN-BANNER.png`. Botón "Ingresar al portal".

### Ruta
- **`routes/web/admin.php`** — `POST manufacturer/user/{id}/resend` → `manufacturer.user.resend` (dentro del grupo `auth + can:view_admin`).

## Patrones críticos

1. **NO pre-hashear el password** — `App\User` tiene mutator `setPasswordAttribute` que ya hashea con bcrypt. Pasar `bcrypt($pwd)` produce doble hash. Ver `feedback_siiel_user_password.md`.

2. **Rol literal `'Editorial'`** (no `'Editor'`) — coincide con el middleware de `routes/web/editors.php` y el código histórico en `exportAllContactData()`.

3. **`syncWithoutDetaching`** para usuarios existentes — evita duplicados en pivot sin borrar otras asociaciones.

4. **Correo en try/catch** dentro del foreach — un fallo SMTP no debe romper la creación del manufacturer ni de los demás usuarios.

5. **User creation FUERA de la transacción** (post-commit) — si el correo falla, el manufacturer queda guardado igual.

## Flujo end-to-end

```
POST manufacturers (con create_editor_users=1 + contact_data[])
  └─> beginTransaction
  └─> save manufacturer + storeS3 + VTEX brand
  └─> commit
  └─> foreach contact con email:
        ├─ existe? → assignRole('Editorial') si falta + syncWithoutDetaching
        └─ no existe? → User::create(plano) + assignRole('Editorial') + attach + Mail (try/catch)
  └─> redirect index
```

## Bugs resueltos durante implementación

- Doble bcrypt en password (User mutator) — usuarios 935 y 936 quedaron rotos en BD.
- `dd($th)` en catch global del store reemplazado por `Log::error` + redirect.
- Mail::send sin manejo de errores reventaba la response cuando SMTP fallaba.
