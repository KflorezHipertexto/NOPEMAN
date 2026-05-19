# Conexión — DIDO

## Local

**Ruta proyecto:** `C:\laragon\www\dido`
**URL local típica:** `http://dido.test` o `http://localhost:8000` (según Laragon)

## API DIDO en producción

**Base URL:** `https://bookstore.spiralreader.com`

### Credenciales SIIEL_4 → DIDO (para integración server-to-server)

Tomadas del constructor de `DidoController` en SIIEL_4 ([app/Http/Controllers/Integraciones/DidoController.php:43-49](C:/laragon/www/siiel_4/app/Http/Controllers/Integraciones/DidoController.php#L43-L49)):

```
DIDO_API_BASE_URL=https://bookstore.spiralreader.com
DIDO_API_USER_EMAIL=desarrollo6@hipertexto.com.co
DIDO_API_USER_PASSWORD=59Q3&Rz$cla+
```

Password fijo asignado a usuarios nuevos creados desde SIIEL: `libreriadelaU`.

### Flujo de autenticación

```
POST /api/generate-token
Body: { "email": "...", "password": "..." }
→ { "accessToken": "..." }
```

Luego: `Authorization: Bearer {accessToken}` en cada request.

## API proveedores externos (consumidos por DIDO)

| Proveedor                    | Base URL                                           | Usado para                  |
|------------------------------|----------------------------------------------------|----------------------------|
| Azure (BOOWIRE/LIBRANDA)     | `https://didows.azurewebsites.net`                | createuser, validateuser, getlicence (default) |
| EBooks 7-24                  | `https://p3test.ebooks7-24.com/yoleows`           | getlicence cuando `ProductFormDetail ∈ {A103, A104}` |
| Cmli (consulta Librantida)   | `http://146.190.161.221/api/v1/librantida-prices` | Consulta auxiliar de precios |

## Base de datos

| Campo   | Valor                  |
|--------|------------------------|
| Motor  | MongoDB                |
| Host   | (a confirmar — producción y local) |
| BD     | (a confirmar)          |

> ⚠️ Sin acceso documentado todavía a la BD MongoDB de DIDO. Para operar/diagnosticar se usa la **API HTTP** de DIDO desde SIIEL_4.

## Tienda fija usada por SIIEL_4

```
channel (sales_channel _id en Mongo): 66105d05155529b8cb0e10a4
currency_code: COP
```

## Comandos útiles

```bash
# Probar token desde SIIEL local (Laragon php 7.4)
c:/laragon/bin/php/php-7.4.0-Win32-vc15-x64/php.exe artisan tinker
> $r = Http::post('https://bookstore.spiralreader.com/api/generate-token', ['email'=>'desarrollo6@hipertexto.com.co','password'=>'59Q3&Rz$cla+']);
> $r->json();
```

```bash
# Ver logs de integración DIDO desde SIIEL en producción
ssh siiel4 "grep -i 'DIDO' /home/siiel/siiel_4/storage/logs/laravel.log | tail -50"
```

---
_Actualizado: 2026-04-28_
