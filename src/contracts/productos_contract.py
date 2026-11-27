"""
Contrato estructural de productos_sql_export.csv (exportación de SQL Server).

Una fila por producto o servicio; id_producto es la clave.
precio_base es un precio de referencia en MXN, no un ingreso.
Columnas copiadas del diccionario del caso 14.

Contrato estricto: columna faltante, inesperada o duplicada -> ERROR de archivo.
"""

SOURCE_FILE = "productos_sql_export.csv"

REQUIRED_COLUMNS = [
    "id_producto",
    "nombre",
    "categoria",
    "precio_base",
]
