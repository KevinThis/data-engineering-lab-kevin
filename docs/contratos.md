# Contratos estructurales por archivo

Cada contrato es una lista explícita de columnas copiada del diccionario del caso 14
(`DICCIONARIO.md` y `ACTIVIDAD_2_TU_CASO.md`). No se construye a partir de los encabezados del archivo que se valida.

## Política (igual para las cinco fuentes)

El extractor (`src/extract/csv_extractor.py`) valida la estructura antes de leer filas y antes de construir cualquier DataFrame:

| Situación | Resultado |
|---|---|
| Archivo inexistente o ruta que no es archivo | Falla de archivo |
| Archivo sin encabezados (vacío) | Falla de archivo |
| Columna faltante | Falla de archivo |
| Columna inesperada | Falla de archivo |
| Columna duplicada | Falla de archivo |
| Fila con más o menos campos que el encabezado | Falla de archivo |
| Archivo con solo encabezados | Entrada vacía: se registra, 0 filas, salidas con encabezados |

Una falla de archivo se registra con nivel ERROR en `logs/pipeline.log`, aparece como `FALLA DE ARCHIVO` en
`docs/control_calidad.csv` y `docs/conteos.csv`, la fuente no se transforma y sus salidas no se generan
(si existían de una ejecución anterior, se retiran). No se presenta como una fuente procesada con cero errores.

A los encabezados solo se les quitan espacios externos antes de compararlos. El orden de las columnas no forma parte del contrato.

Los problemas de contenido (nulos, tipos, rangos, duplicados, referencias) no son estructurales: los evalúa Pandas.

## Contratos

| Archivo | Módulo | Columnas requeridas | Filas originales |
|---|---|---|---:|
| clientes_sql_export.csv | `src/contracts/clientes_contract.py` | id_cliente, grupo_edad, genero, zona | 180 |
| productos_sql_export.csv | `src/contracts/productos_contract.py` | id_producto, nombre, categoria, precio_base | 12 |
| operaciones_sql_export.csv | `src/contracts/operaciones_contract.py` | id_operacion, fecha, id_cliente, id_producto, cantidad, precio_unitario, descuento_pct, ingreso_neto, costo_directo, canal, dispositivo, id_campana | 1,200 |
| campanas.csv | `src/contracts/campanas_contract.py` | id_campana, periodo, canal, inversion | 18 |
| trafico_web.csv | `src/contracts/trafico_web_contract.py` | periodo, id_campana, canal, dispositivo, grupo_edad, genero, sesiones, sesiones_con_compra, sesiones_rebote, duracion_total_seg | 486 |

`src/contracts/ventas_contract.py` se conserva del ejemplo de clase y no se aplica a operaciones porque sus columnas son distintas.

## Metadatos de origen (no forman parte del contrato)

Se añaden en `src/extract/metadata.py`, después de extraer y antes de transformar:

| Campo | Contenido |
|---|---|
| `_source_file` | Nombre del CSV del que proviene la fila. |
| `_source_record_number` | Número del registro de datos, desde 1, sin contar el encabezado. No es la línea física. |
| `_extracted_at` | Fecha y hora UTC de extracción, ISO 8601 (`2026-11-27T19:56:48Z`). Una sola marca por ejecución. |

Como el contrato es estricto, un CSV que trajera una columna llamada igual que un metadato se rechazaría como columna inesperada.

## Cambios al extractor de clase

Se reutiliza `extract_csv(file_path, required_columns)` con `csv.DictReader` y salida `list[dict]`. Cambios:

1. `validate_columns` ahora también detecta columnas inesperadas. El mensaje de error enumera faltantes, inesperadas y duplicadas; antes se sobrescribía y solo mostraba las faltantes.
2. Se quitó `source_row_number` (línea física) del registro; lo sustituyen los metadatos de origen.
3. Un archivo con solo encabezados se registra como entrada vacía, sin acceder a `records[0]`.
