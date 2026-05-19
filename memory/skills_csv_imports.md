---
name: SIIEL/Maatwebsite Excel — Imports CSV (gotchas y plantilla robusta)
description: Diagnosticar y resolver fallos de import CSV con Maatwebsite/PhpSpreadsheet (Invalid Spreadsheet file, parseo roto). Aplica a SIIEL_4 con PHP 7.4 y Rappi/MLI/MSL.
type: project
originSessionId: 84347096-c3c0-499d-990a-992b17f81752
---
# Imports CSV en SIIEL_4 con Maatwebsite/Excel

Aprendido durante el bug del import de Rappi (28-abr-2026). Caso: `OrderController::importExternalOrderCSV` reventaba con `PhpOffice\PhpSpreadsheet\Reader\Exception: ... is an Invalid Spreadsheet file.` aunque el `.csv` se viera bien al abrirlo.

## Cómo funciona el `canRead()` de PhpSpreadsheet (CSV reader)

`vendor/phpoffice/phpspreadsheet/src/PhpSpreadsheet/Reader/Csv.php::canRead()`:

1. Confía en la extensión: si termina en `.csv` o `.tsv` → `true` (sin más checks).
2. Si no, hace `mime_content_type()` y exige uno de:
   `application/csv`, `text/csv`, `text/plain`, `inode/x-empty`.
3. Si nada matchea → `false` → `openFileOrMemory()` lanza `... is an Invalid Spreadsheet file.` (línea ~258).

## Por qué (casi) siempre cae al paso 2

`Excel::toCollection(new Importer(), $request->file('upload'), ...)` recibe un `UploadedFile`. Maatwebsite lo copia a un temporal con nombre tipo `laravel-excel-h3JzWlb0kD4qF1CXnsHrnpBrgi62ve05` — **sin extensión**. Por eso aunque el usuario suba un `.csv`, el `canRead()` ignora la extensión original y depende del mime detection sobre el contenido.

## Trampa específica: Rappi inyecta bytes de control (`0x7F` DEL)

Los CSV de Rappi a veces traen caracteres no imprimibles incrustados dentro de descripciones de productos (probablemente al concatenar campos desde su origen). Caso comprobado: `0x7F` (DEL) en mitad de la descripción del libro "Tumba de Indio".

Efecto: libmagic ve un control byte y clasifica el archivo como `data` (= `application/octet-stream`), no como `text/csv` ni `text/plain`. → Falla el paso 2 del `canRead()`.

Cómo detectarlo:

```bash
file ARCHIVO.csv                                           # "data" en vez de "CSV Unicode text" → sospecha
LC_ALL=C grep -bao $'\x7f' ARCHIVO.csv                     # localiza offsets exactos
LC_ALL=C tr -d '\n\r\t -~' < ARCHIVO.csv | xxd | head      # muestra bytes raros (excluye ASCII imprimible + LF/CR/TAB)
```

Variante: el archivo "bueno" arroja `CSV Unicode text, UTF-8 text` y `grep -bao $'\x7f'` no devuelve nada.

## Otra trampa: `enclosure => ''` en `WithCustomCsvSettings`

En `App\Imports\Marketplace\CSV\Order` estaba con enclosure vacío. Con eso `fgetcsv` no desenvuelve campos entrecomillados, y filas con descripciones que llevan comas internas (ej. `"Monstruos En Colombia Si Exist, Cruz Niño, Esteban"`) se parten mal en columnas. El correcto es `'"'`. **Why:** Rappi y MLI exportan descripciones largas con comas frecuentemente. **How to apply:** revisar siempre el `getCsvSettings()` de los Importers; el enclosure default debe ser `'"'`, no string vacío.

## Plantilla robusta para imports CSV en SIIEL_4

Cubre las dos cosas (extensión perdida + bytes de control que rompen mime y/o llegan a BD):

```php
public function importXxxCSV(Request $request)
{
    try {
        $uploaded = $request->file('upload');
        $csvPath  = $uploaded->getRealPath() . '.csv';
        $contents = file_get_contents($uploaded->getRealPath());
        // strip de ASCII control bytes (preserva \t \n \r); 0x7F lo mete Rappi a veces
        $contents = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/u', '', $contents);
        file_put_contents($csvPath, $contents);

        try {
            $data = Excel::toCollection(new XxxImporter(), $csvPath, null, \Maatwebsite\Excel\Excel::CSV)->first();
            // ... lógica de import ...
        } finally {
            @unlink($csvPath);
        }
    } catch (\Throwable $th) {
        dd($th);  // pattern del proyecto, dejarlo igual
    }
}
```

## Aplicado en producción (28-abr-2026)

- [app/Http/Controllers/Invoices/OrderController.php:1295](c:/laragon/www/siiel_4/app/Http/Controllers/Invoices/OrderController.php#L1295) — wrapper de `Excel::toCollection` con strip de control bytes y path `.csv`
- [app/Imports/Marketplace/CSV/Order.php:26](c:/laragon/www/siiel_4/app/Imports/Marketplace/CSV/Order.php#L26) — `enclosure` cambiado de `''` a `'"'`

## Reglas para futuros Importers en SIIEL_4

1. Si el upload viene de un marketplace externo (Rappi, MLI, MSL), usar la **plantilla robusta** — no pasar el `UploadedFile` directo a `Excel::toCollection`.
2. `enclosure` siempre `'"'` en `WithCustomCsvSettings::getCsvSettings()` salvo razón explícita.
3. Si un import falla con "Invalid Spreadsheet file" y el archivo "se ve bien", lo primero es `file ARCHIVO.csv` y `grep -bao $'\x7f'` — no asumir que el problema es de encoding o BOM.
4. Revisar también `0x00-0x1F` (excepto `\t \n \r`) — Excel exports a veces inyectan `0x0B` (VT) o `0x1A` (SUB).
