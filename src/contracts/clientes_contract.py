"""
Contrato estructural de clientes_sql_export.csv (exportación de SQL Server).

Una fila por cliente; id_cliente es la clave.
Columnas copiadas del diccionario del caso 14 (DICCIONARIO.md y
ACTIVIDAD_2_TU_CASO.md), no de los encabezados del archivo que se valida.

Contrato estricto: columna faltante, inesperada o duplicada -> ERROR de archivo.
Los problemas de contenido (nulos, tipos, rangos) los evalúa Pandas después.
"""

SOURCE_FILE = "clientes_sql_export.csv"

REQUIRED_COLUMNS = [
    "id_cliente",
    "grupo_edad",
    "genero",
    "zona",
]
