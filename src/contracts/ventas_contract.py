"""
Contrato estructural de la fuente ventas.csv

Política  del contrato:

El contrato será estricto:

- Falta una columna -> ERROR
- Aparece una columna desconocida -> ERROR
- Hay un encabezado duplicado -> ERROR

Los siguientes casos pueden pasar:

- Fecha_invalida -> ABC
- precio -> ABC
- Cantidad negativa
- NULL

por que son problemas de contenido, no de estructura

Actividad 2: se conserva como referencia del ejemplo de clase.
No se aplica a operaciones_sql_export.csv porque sus columnas son distintas.
"""

REQUIRED_COLUMNS = [
    "venta_id",
    "linea_id",
    "fecha",
    "cliente_id",
    "producto_id",
    "sucursal_id",
    "cantidad",
    "precio_unitario",
    "descuento_pct",
]

# El contrato define "que esperamos", mientras el extractor define "como leemos el csv"
