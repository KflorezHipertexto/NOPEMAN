---
name: SIIEL User model auto-hashes password
description: El modelo App\User en SIIEL_4 tiene un mutator setPasswordAttribute que ya hashea con bcrypt — no se debe pre-hashear al crear/actualizar usuarios
type: feedback
originSessionId: bb93f4c4-a076-4776-a667-f8604fe66737
---
`App\User` en SIIEL_4 tiene un mutator `setPasswordAttribute` (User.php:95) que ejecuta `bcrypt($value)` automáticamente. **Nunca pasar `bcrypt($pwd)` al crear/asignar password** — produce doble hash y la autenticación nunca matchea.

**Forma correcta:**
```php
User::create(['password' => $passwordPlano]);   // ✓
$user->password = $passwordPlano;                // ✓
$user->save();
```

**Forma incorrecta (doble hash):**
```php
User::create(['password' => bcrypt($pwd)]);      // ✗
$user->password = Hash::make($pwd);              // ✗
```

**Why:** Pasó al implementar el feature de creación automática de usuarios editoriales (manufacturers): los usuarios 935 y 936 quedaron con doble bcrypt y no podían loguear, aunque "Login as customer" sí funcionaba (no requiere validar password).

**How to apply:** Cualquier código que cree o actualice `App\User` debe pasar la contraseña en plano. Si encuentras `bcrypt(...)` o `Hash::make(...)` aplicado a un campo `password` antes de guardarlo en User, es un bug.
