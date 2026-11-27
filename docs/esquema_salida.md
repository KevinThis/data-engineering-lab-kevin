# Esquema de salida

Un CSV no conserva los tipos. Este esquema describe cómo leer las salidas en la carga a PostgreSQL RAW.

## Formato común

- Codificación UTF-8 con BOM (`utf-8-sig`), delimitador coma, punto decimal, sin índice de Pandas.
- Primera fila con encabezados, incluso si el archivo no tiene registros.
- Fechas en `AAAA-MM-DD`; periodos en `AAAA-MM` (texto).
- Cada ejecución reemplaza los archivos anteriores (no anexa).

## Válidos (`data/processed/`)

Columnas del contrato con valores tipados y normalizados, más los tres metadatos.

### clientes_validos.csv
| Columna | Tipo | Tipo sugerido PostgreSQL | Nota |
|---|---|---|---|
| id_cliente | entero | INTEGER | Clave única |
| grupo_edad | texto | TEXT | 18-29, 30-44, 45+ |
| genero | texto | TEXT | F, M, No declarado |
| zona | texto | TEXT | |

### productos_validos.csv
| Columna | Tipo | Tipo sugerido PostgreSQL | Nota |
|---|---|---|---|
| id_producto | entero | INTEGER | Clave única |
| nombre | texto | TEXT | |
| categoria | texto | TEXT | |
| precio_base | decimal MXN | NUMERIC(12,2) | Referencia, no ingreso |

### campanas_validas.csv
| Columna | Tipo | Tipo sugerido PostgreSQL | Nota |
|---|---|---|---|
| id_campana | texto | TEXT | Clave única, código sin cambios |
| periodo | texto AAAA-MM | CHAR(7) | |
| canal | texto | TEXT | busqueda, social, email |
| inversion | decimal MXN | NUMERIC(12,2) | Gasto mensual |

### operaciones_validas.csv
| Columna | Tipo | Tipo sugerido PostgreSQL | Nota |
|---|---|---|---|
| id_operacion | entero | INTEGER | Clave única |
| fecha | fecha AAAA-MM-DD | DATE | |
| id_cliente | entero | INTEGER | FK a clientes |
| id_producto | entero | INTEGER | FK a productos |
| cantidad | entero | INTEGER | > 0 |
| precio_unitario | decimal MXN | NUMERIC(12,2) | |
| descuento_pct | decimal | NUMERIC(5,4) | Proporción 0–1 |
| ingreso_neto | decimal MXN | NUMERIC(12,2) | |
| costo_directo | decimal MXN | NUMERIC(12,2) | |
| canal | texto | TEXT | minúsculas |
| dispositivo | texto | TEXT | minúsculas; `no aplica` en directo |
| id_campana | texto | TEXT | `SIN_CAMPANA` en directo |

Pandas escribe los decimales enteros como `0.0` o `308.0`; al cargarlos como NUMERIC el valor es el mismo.

### trafico_web_valido.csv
| Columna | Tipo | Tipo sugerido PostgreSQL | Nota |
|---|---|---|---|
| periodo | texto AAAA-MM | CHAR(7) | Parte de la clave |
| id_campana | texto | TEXT | Parte de la clave |
| canal | texto | TEXT | minúsculas |
| dispositivo | texto | TEXT | Parte de la clave |
| grupo_edad | texto | TEXT | Parte de la clave |
| genero | texto | TEXT | Parte de la clave |
| sesiones | entero | INTEGER | ≥ 0 |
| sesiones_con_compra | entero | INTEGER | ≤ sesiones |
| sesiones_rebote | entero | INTEGER | ≤ sesiones |
| duracion_total_seg | entero | INTEGER | Suma de segundos del grupo |

### Metadatos (en todas las salidas)
| Columna | Tipo | Tipo sugerido PostgreSQL |
|---|---|---|
| _source_file | texto | TEXT |
| _source_record_number | entero | INTEGER |
| _extracted_at | fecha-hora UTC ISO 8601 | TIMESTAMPTZ |

## Rechazados (`data/rejected/`)

Mismas columnas del contrato, en el mismo orden, pero con los **valores originales como texto** (sin convertir ni
normalizar), los tres metadatos y `_rejection_reason` (TEXT, motivos separados por ` | `).
Para RAW conviene cargar todas las columnas de negocio de rechazados como TEXT, porque pueden contener
precisamente los valores que no se pudieron convertir.
