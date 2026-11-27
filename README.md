# Data Engineering Lab · Actividad 2

**Preparación y validación de archivos CSV**
Proyecto: dataengineering_proyecto_didactico · Inteligencia de Negocios
Caso 14: Horizonte Viajes (agencia de viajes) · Kevin Avendaño Ramírez

Esta entrega amplía el extractor construido en clase para procesar los cinco CSV del caso.
Termina con los CSV válidos y rechazados; la carga a PostgreSQL RAW corresponde a la siguiente etapa.

```
data/incoming/ (5 CSV originales)
   → contrato estricto por fuente          src/contracts/
   → extractor Python puro → list[dict]    src/extract/csv_extractor.py
   → metadatos de origen                   src/extract/metadata.py
   → Pandas: tipos, normalización, calidad src/transform/csv_quality.py
   → válidos   data/processed/
   → rechazados con motivo   data/rejected/
   → logs/pipeline.log y docs/control_calidad.csv
```

## Requisitos

- Python 3.11 o superior (probado con 3.13).
- Dependencias declaradas en `requirements.txt` (pandas 3.0.6).

## Preparar el entorno (Windows, PowerShell)

Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Comprueba antes con `python --version`. Si el `python` del PATH es anterior a 3.11, pip no encuentra
pandas 3; crea el entorno con un intérprete más reciente, por ejemplo
`C:\Users\<usuario>\anaconda3\python.exe -m venv .venv` o `py -3.13 -m venv .venv`.

En CMD la activación es `.venv\Scripts\activate.bat`; en macOS o Linux, `source .venv/bin/activate`.

## Ejecutar el pipeline

```powershell
python -m src.main
```

El proceso lee los cinco archivos de `data/incoming/`, escribe los diez CSV de salida y actualiza
`logs/pipeline.log`, `docs/control_calidad.csv` y `docs/conteos.csv`. Cada ejecución reemplaza las salidas
anteriores; no anexa filas. Termina con código 1 si alguna fuente tuvo una falla de archivo.

## Ejecutar las pruebas controladas

```powershell
python -m tests.pruebas_controladas
```

Las pruebas trabajan con copias en `data/temp/pruebas/` y no tocan los originales ni las salidas definitivas.
Escriben `docs/resultados_pruebas.md`, `docs/resultados_pruebas.csv` y las evidencias en `docs/pruebas/`.

## Estructura

```
src/
  main.py                      Coordina las cinco fuentes: extraer, metadatos, transformar, validar, exportar.
  config/logging_config.py     setup_logging de clase (consola + logs/pipeline.log).
  contracts/                   Un contrato por fuente + ventas_contract.py del ejemplo de clase.
  extract/csv_extractor.py     extract_csv de clase: csv.DictReader → list[dict].
  extract/metadata.py          _source_file, _source_record_number, _extracted_at.
  transform/csv_quality.py     DataFrame, conversiones, normalización, reglas y separación.
tests/pruebas_controladas.py   Pruebas A–D del caso, adicionales E–H y doble ejecución.
data/incoming/                 CSV originales sin modificar.
data/processed/                *_validos.csv / *_validas.csv / trafico_web_valido.csv
data/rejected/                 *_rechazados.csv / *_rechazadas.csv / trafico_web_rechazado.csv
docs/                          Contratos, reglas, esquema de salida, conteos, control de calidad, pruebas, Git.
logs/pipeline.log              Evidencia de ejecución (excluida de Git, incluida en el ZIP).
```

## Resultado con los archivos originales

| Archivo | Extraídas | Válidas | Rechazadas |
|---|---:|---:|---:|
| clientes_sql_export.csv | 180 | 180 | 0 |
| productos_sql_export.csv | 12 | 12 | 0 |
| campanas.csv | 18 | 18 | 0 |
| operaciones_sql_export.csv | 1,200 | 1,200 | 0 |
| trafico_web.csv | 486 | 486 | 0 |

Los originales no tienen incidencias, como anticipa la guía. La corrección del pipeline se demuestra con las
pruebas controladas (`docs/resultados_pruebas.md`).

## Documentación

- `docs/contratos.md`: contrato estructural por archivo.
- `docs/reglas_calidad.md`: conversiones, normalización, reglas, duplicados y referencias.
- `docs/esquema_salida.md`: tipos de cada columna de salida para la carga posterior.
- `docs/control_calidad.csv`: archivo, regla, filas revisadas, incidencias y resultado (última ejecución).
- `docs/conteos.csv`: conciliación extraídas = válidas + rechazadas (última ejecución).
- `docs/resultados_pruebas.md` y `docs/pruebas/`: pruebas y evidencias.
- `docs/evidencia_git.md`: rama feature y commit.

## Fuera del alcance de esta entrega

Conexión a SQL Server o Excel, carga a PostgreSQL, uniones analíticas, agregaciones mensuales, ROI/ROAS,
modelos dbt y dashboard. Las relaciones entre archivos se validan como calidad, sin construir un dataset combinado.
