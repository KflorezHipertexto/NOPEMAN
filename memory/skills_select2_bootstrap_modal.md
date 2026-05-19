---
name: Select2 dentro de Bootstrap modal
description: Patrón obligatorio para que Select2 funcione (búsqueda incluida) dentro de un modal Bootstrap en SIIEL_4 / SPSA / cualquier proyecto con jQuery + Bootstrap 4
type: feedback
originSessionId: a4b8cac5-9fb1-436b-9379-2aba6c7abd79
---
Para que un Select2 funcione bien dentro de un modal Bootstrap (búsqueda activa, dropdown visible, no se cierra), siempre incluir los **3 elementos juntos**:

```js
$('#mi-select').select2({
    dropdownParent: $('#mi-modal'),  // (1) sin esto el dropdown queda detrás del backdrop
    width: '100%'                    // (2) sin esto el contenedor puede colapsar
});

// (3) Forzar focus al input de búsqueda al abrir el dropdown
$(document).on('select2:open', function () {
    var input = document.querySelector('.select2-container--open .select2-search__field');
    if (input) { input.focus(); }
});
```

**Why:** Bootstrap modal tiene `tabindex="-1"` y registra un handler `focusin.bs.modal` que revierte el focus a cualquier elemento que no sea el modal. Select2 crea su input de búsqueda dinámicamente y Bootstrap lo trata como "elemento externo", quitándole el focus apenas abre. Sin focus → no llega el teclado → "el select no permite buscar". El listener global `select2:open` se ejecuta después del `focusin.bs.modal` y devuelve el focus al input correcto.

Caso confirmado: módulo "Central de Promociones" SIIEL_4 (5-may-2026). Aplica al modal create con Select2 múltiple de editoriales.

**How to apply:**
- Cualquier vez que metas un Select2 dentro de un modal Bootstrap, pegar el bloque completo (los 3 elementos)
- El handler global `select2:open` se registra una sola vez en el document — no es necesario duplicarlo si ya hay otro Select2 en la misma página
- Si ves "el select no abre" → falta `dropdownParent`
- Si ves "el dropdown se ve cortado o de ancho 0" → falta `width: '100%'`
- Si ves "el dropdown abre pero no puedo escribir" → falta el handler `select2:open`
