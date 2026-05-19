---
name: Skill — Excel Exports en SIIEL_4 con Maatwebsite
description: Patrón canónico de creación de exports Excel en SIIEL_4 (namespace, traits, header style, descarga, color por categoría)
type: feedback
originSessionId: a4b8cac5-9fb1-436b-9379-2aba6c7abd79
---
Para cualquier export Excel en SIIEL_4, seguir el patrón estándar (visto en exports Marketing, AccountingReports, Warehouse del repo).

## Estructura de archivos

- Carpeta: `app/Exports/<Categoria>/` (ej: `Marketing/`, `AccountingReports/`, `Warehouse/`)
- Archivo: `<Nombre>Export.php` (ej: `PromotionsTemplateExport.php`, `ExcelTopProducts.php`, `ExportModeloOrderIbd.php`)

## Esqueleto canónico (export simple con WithHeadings + estilo header)

```php
<?php

namespace App\Exports\<Categoria>;

use Maatwebsite\Excel\Concerns\Exportable;
use Maatwebsite\Excel\Concerns\WithHeadings;
use Maatwebsite\Excel\Concerns\WithEvents;
use Maatwebsite\Excel\Events\AfterSheet;

class FooExport implements WithHeadings, WithEvents
{
    use Exportable;

    public function headings(): array
    {
        return ['SKU']; // o las columnas que apliquen
    }

    public function registerEvents(): array
    {
        return [
            AfterSheet::class => function (AfterSheet $event) {
                $event->sheet->getStyle('A1:A1')->applyFromArray([
                    'fill' => [
                        'fillType'   => 'solid',
                        'startColor' => ['rgb' => 'FF00AEDD'],
                    ],
                    'font' => ['bold' => true, 'color' => ['rgb' => 'FFFFFF']],
                ]);
            },
        ];
    }
}
```

## Variantes según necesidad

- **Plantilla descargable** (header solamente, sin filas de datos): solo `WithHeadings` + estilo. La hoja queda con cabecera para que el usuario rellene
- **Datos desde array**: agregar interface `FromArray` (`public function array(): array`)
- **Datos desde query**: `FromQuery` + opcional `WithCustomChunkSize`. Para >100k filas → abandonar Excel, usar `StreamedResponse` + CSV (ver `feedback_siiel_patterns.md` sección "Exports pesados")
- **Múltiples hojas**: `WithMultipleSheets`
- **Mapping de filas**: `WithMapping` (`public function map($row)`)
- **Style por rango**: ajustar `getStyle('A1:Z1')` con la última columna real

## Endpoint del controller

```php
use Maatwebsite\Excel\Facades\Excel;

public function template()
{
    return Excel::download(
        new \App\Exports\<Categoria>\FooExport,
        'nombre_archivo.xlsx'
    );
}
```

## Color de header por categoría (convención observada)

| Categoría | RGB | Notas |
|---|---|---|
| Marketing | `FF00AEDD` | Azul cyan — usado en PromotionsTemplate, ExcelTopProducts |
| AccountingReports / IBD | (validar con export del módulo) | Header tradicional |
| Plantillas técnicas / imports | sin estilo o gris | Aceptable |

Si el export es de un módulo nuevo, replicar el color del módulo más cercano funcional.

## Ruta de registro

Siempre dentro del grupo `auth, can:view_admin` de `routes/web/admin.php`. Si la URL contiene segmento literal (`/template`, `/export`, etc.) registrarla **antes** de cualquier ruta con parámetro variable (`/{id}/...`) para que Laravel no interprete el literal como un id.

## Trampas comunes

- **Memory exhausted** con datasets grandes: PhpSpreadsheet acumula en memoria. Solución → CSV streamed (ver `feedback_siiel_patterns.md`)
- **Timeout**: agregar `set_time_limit(0);` al inicio del método si el query toma > 30s
- **CSV con tildes/ñ corruptos en Excel**: agregar BOM UTF-8 `fputs($handle, "\xEF\xBB\xBF")` y separador `;`
- **Importar CSV con bytes 0x7F** (ej. archivos Rappi): usar PhpSpreadsheet con `setEnclosure('')` (ver `skills_csv_imports.md`)
