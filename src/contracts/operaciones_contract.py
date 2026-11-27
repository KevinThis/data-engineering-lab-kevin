"""
Contrato estructural de operaciones_sql_export.csv (exportación de SQL Server).

Una fila por operación de venta de un único producto o servicio.
id_operacion es la clave; id_cliente e id_producto son claves foráneas.
Columnas copiadas del diccionario del caso 14. No se reutiliza
ventas_contract.py porque la estructura de esta fuente es distinta.

Contrato estricto: columna faltante, inesperada o duplicada -> ERROR de archivo.
"""

SOURCE_FILE = "operaciones_sql_export.csv"

REQUIRED_COLUMNS = [
    "id_operacion",
    "fecha",
    "id_cliente",
    "id_producto",
    "cantidad",
    "precio_unitario",
    "descuento_pct",
    "ingreso_neto",
    "costo_directo",
    "canal",
    "dispositivo",
    "id_campana",
]
