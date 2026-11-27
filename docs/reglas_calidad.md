# Reglas de transformación y calidad

Implementadas en `src/transform/csv_quality.py` con Pandas. El DataFrame se construye desde los registros
del extractor (no con `pd.read_csv`).

## Principios

1. **Se conserva una copia de los valores originales** antes de convertir. Los rechazados se exportan con esos
   valores exactos (incluidos espacios o texto erróneo); los válidos se exportan con los valores tipados y normalizados.
2. **NaN o NaT no son una reparación.** Si un valor no vacío no se puede convertir, la fila se rechaza con el
   motivo "no convertible" o "fecha/periodo inválido". No se inventan valores ni se usa la fecha actual.
3. **Máscara de validez.** Cada regla aporta una columna booleana de incidencias. Una fila es válida solo si no
   incumple ninguna regla que le corresponda. `_rejection_reason` enumera todos los motivos, separados por ` | `.
4. **Cada registro extraído pertenece exactamente a un grupo.** El pipeline verifica extraídas = válidas + rechazadas
   y lo registra por fuente. Un registro con varios motivos cuenta una vez como rechazado.

## Normalización

| Dato | Tratamiento |
|---|---|
| Todo valor de texto | Se quitan espacios externos. |
| Nulos | Vacío y los tokens `NULL`, `None`, `NaN`, `NA`, `N/A` (sin distinguir mayúsculas) se tratan como nulo. |
| `canal`, `dispositivo` | Minúsculas en todos los archivos: `busqueda`, `social`, `email`, `directo`; `escritorio`, `movil`, `tableta`, `no aplica`. |
| `id_campana` | Solo se quitan espacios externos; el código no cambia (`C14_01_Busqueda`, `SIN_CAMPANA`). |
| `grupo_edad`, `genero` | Se conservan las categorías del diccionario: `18-29`, `30-44`, `45+`; `F`, `M`, `No declarado`. |
| Importes | En MXN, sin conversión de moneda. `descuento_pct` es proporción: 0.05 = 5 %. |

## Conversiones

| Tipo | Regla | Detección |
|---|---|---|
| Entero | `id_cliente`, `id_producto`, `id_operacion`, `cantidad` y conteos de tráfico | Texto no numérico → "no convertible"; con decimales (1.5) → "no es entero". |
| Decimal | `precio_base`, `precio_unitario`, `descuento_pct`, `ingreso_neto`, `costo_directo`, `inversion` | Texto no numérico o infinito → "no convertible". |
| Fecha | `fecha` con formato AAAA-MM-DD | Formato distinto o fecha imposible (2026-02-30, 2026-13-01) → "fecha inválida". |
| Periodo | `periodo` con formato AAAA-MM, mes 01–12 | Formato distinto (2026-1) o mes imposible → "periodo inválido". Se conserva como texto. |

## Campos obligatorios y opcionales

En este caso **todos los campos del contrato son obligatorios**: son claves, importes, fechas o categorías
del diccionario, y ninguno se describe como opcional (`genero` ya tiene la categoría `No declarado`).
Un valor nulo se rechaza con el motivo "nulo o vacío"; no se completan claves ni importes con valores inventados.

## Reglas por fuente

### clientes_sql_export.csv
- `id_cliente`: obligatorio, entero, único.
- `grupo_edad`, `genero`: obligatorios y dentro del catálogo.
- `zona`: obligatoria (texto libre; el diccionario no la limita a un catálogo).

### productos_sql_export.csv
- `id_producto`: obligatorio, entero, único.
- `nombre`, `categoria`: obligatorios.
- `precio_base`: obligatorio, decimal ≥ 0.

### campanas.csv
- `id_campana`: obligatorio y único.
- `periodo`: AAAA-MM válido.
- `canal`: obligatorio y digital (`busqueda`, `social`, `email`).
- `inversion`: obligatorio, decimal ≥ 0.

### operaciones_sql_export.csv
- `id_operacion`: obligatorio, entero, único.
- `fecha`: AAAA-MM-DD válida.
- `id_cliente`, `id_producto`: enteros con referencia en los catálogos **válidos** de clientes y productos.
- `cantidad`: entero > 0.
- `precio_unitario`, `ingreso_neto`, `costo_directo`: decimales ≥ 0. `descuento_pct`: entre 0 y 1.
- `canal` y `dispositivo`: dentro del catálogo.
- Canal **directo**: `dispositivo = no aplica` e `id_campana = SIN_CAMPANA`.
- Canal **digital**: dispositivo `escritorio`, `movil` o `tableta`; `id_campana` existe en campañas válidas; el
  canal coincide con el de la campaña; el mes de `fecha` coincide con el `periodo` de la campaña.
- Coherencia del importe (regla adicional tomada del diccionario):
  `ingreso_neto = round(cantidad × precio_unitario × (1 − descuento_pct), 2)` con tolerancia de 1 centavo.

### trafico_web.csv
- `periodo`: AAAA-MM válido. `id_campana`: obligatorio.
- `canal`: digital. `dispositivo`: `escritorio`, `movil` o `tableta`. `grupo_edad`, `genero`: catálogo.
- `sesiones`, `sesiones_con_compra`, `sesiones_rebote`, `duracion_total_seg`: enteros ≥ 0.
- `sesiones_con_compra ≤ sesiones` y `sesiones_rebote ≤ sesiones`.
- `id_campana` existe en campañas válidas, con el mismo canal y el mismo periodo.
- Clave compuesta única: `periodo + id_campana + dispositivo + grupo_edad + genero`.

## Duplicados

Se comparan las columnas de negocio ya normalizadas, sin metadatos.

1. **Copia exacta:** la primera aparición queda como candidata a válida; las copias posteriores se rechazan con
   "Duplicado exacto del registro N".
2. **Misma clave con contenidos distintos:** se rechazan **todos** los registros del conflicto con
   "Clave … con contenidos distintos (registros N, M)".

Si un valor no se pudo convertir, se compara su texto original, para no confundir dos errores distintos con una copia exacta.

## Orden y referencias

Las fuentes se procesan en este orden: clientes → productos → campañas → operaciones → tráfico.
Las referencias se comprueban contra los registros **válidos** de cada catálogo. Por eso un error en un catálogo
se propaga: si el producto 1 se rechaza, sus operaciones se rechazan por "sin referencia" (ver prueba B).

Si un catálogo queda ambiguo (claves en conflicto), el log lo advierte antes de validar operaciones o tráfico.
Si un catálogo tuvo una falla de archivo, sus referencias se rechazan como "Referencia no verificable".

## Qué no se hace en esta etapa

No se unen tablas para análisis, no se agregan por mes ni se calcula ROI o ROAS. Las operaciones se conservan a su
nivel de detalle. Tampoco se filtran fechas fuera de enero–junio de 2026: no es una regla del caso y se dejaría
para el modelo analítico.
