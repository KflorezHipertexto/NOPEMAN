---
name: Filosofía Sebastian — server-side, anti-AJAX, sin edición compleja
description: Tres principios que Sebastian aplica en módulos CRUD de SIIEL_4 — minimizar JS/AJAX, render del lado servidor, no permitir edición (solo crear/desactivar)
type: feedback
originSessionId: a4b8cac5-9fb1-436b-9379-2aba6c7abd79
---
Decidido y validado por Sebastian al refactorizar el módulo "Central de Promociones" (5-may-2026). Aplica a TODO módulo CRUD nuevo en SIIEL_4 — y por defecto en SPSA/DIDO cuando él lidera la decisión arquitectónica.

## 1. Anti-AJAX

**Regla:** Minimizar AJAX. JS solo se usa para: inicializar DataTables, inicializar Select2, abrir modales, toggles visuales. Validaciones, transformaciones, imports y submits van al backend.

**Why:** Cita textual: *"Tanto AJAX y tantas peticiones asíncronas en nuestro stack es peligroso; las funciones de validación y de actualización mejor emitirlas y hacerlas por el controlador."* En SIIEL_4 (Laravel 7 + jQuery + Bootstrap 4 viejo) el debugging de peticiones asíncronas es costoso, los timeouts inconsistentes y el manejo de errores poco visible. Server-side render es predecible y testeable.

**How to apply:**
- NO `$.ajax`, `fetch`, `FormData` (salvo Select2 con dataset enorme via AJAX search)
- NO parsing de Excel en cliente (SheetJS, etc.) — el import lo hace Maatwebsite/Excel server-side
- NO validaciones JS custom — usar atributos HTML5 (`required`, `min`, `max`, `type=date`) + validación server-side con redirect back + `withErrors()` + `@error('campo')`
- Forms `<form method="POST" action="...">` tradicionales, recargan la página
- Filtros como `<form method="GET">` con query params; el controller filtra y devuelve la misma vista
- Tabla server-side rendered con `@foreach`; DataTables corre **client-side** sobre las filas pre-pintadas
- Loading button con setTimeout de 30s para descargas (ver `feedback_siiel_patterns.md`)

## 2. Patrón canónico de vista CRUD: demand_products.blade.php

**Regla:** Para cualquier vista lista en SIIEL_4, copiar la estructura de `resources/views/inventory/warehouse/demand_products.blade.php`.

Estructura:
- `@extends('layouts.app')` + CDNs CSS inline (DataTables, Select2, Buttons)
- `@section('content')` con header `app-page-title`
- Card 1: filtros como `<form method="GET|POST">` con `@csrf` (si POST)
- Card 2 (si aplica): botón "Nuevo X" que abre modal create
- Card 3: tabla server-side `@foreach` + DataTables client-side con Buttons Excel/CSV
- Modales al final del archivo como `@include('module._modal_x')`
- CDNs JS al final de `@section('content')` — copiar literal de demand_products: jQuery 3.5.1, DataTables 1.13.4, Select2 4.1.0-rc.0, Buttons 2.4.1, JSZip 3.10.1, pdfmake 0.2.7
- Mensajes flash con `@include('layouts.messages')`

## 3. Crear sí, editar no, desactivar siempre

**Regla:** En módulos CRUD nuevos, evitar la edición compleja. Permitir solo crear y desactivar. Si los datos se ingresaron mal, se desactiva y se crea uno nuevo.

**Why:** Cita textual: *"Para evitarnos problemas en la edición o la vista detalle simplemente agreguemos un botón de desactivar. De esta manera los obligamos a que inserten bien desde el comienzo y no hardcodeen el proceso."* La edición trae bugs de consistencia (campos a medias, FK apuntando a estados intermedios, auditoría difusa). Estado binario activo/inactivo es más simple y auditable.

**How to apply:**
- Tabla principal: lista + acción única **Desactivar** (modal con confirmación + form POST tradicional)
- Sin modal de "Editar"
- Sin modal de "Detalle" (la fila ya muestra lo necesario; si se requiere más, página separada)
- Auditoría: vista separada (NO modal con AJAX) que lista huellas
- DDL: tabla con `is_active TINYINT(1)` + UNIQUE en el campo de identificación de negocio (ej. `campaign_name`) para evitar duplicados accidentales
- El botón Desactivar va envuelto en `@hasanyrole('Super Admin|Facturacion|Administrador')` cuando aplique restricción de rol

## Anti-patrones a evitar

- DataTables con `serverSide: true` + endpoint AJAX `/data` — Sebastian lo rechazó explícitamente, prefiere server-rendered + client-side DataTables
- Submit de form vía AJAX con feedback toastr — usar redirect back con flash message
- Previsualización de Excel en cliente con SheetJS — el back lo procesa con Maatwebsite y devuelve errores agrupados con `withErrors`
- Validaciones JS replicando reglas del back — solo HTML5 attributes
- Modal de edición que reabra ante errores — directamente NO crear modal de edición
