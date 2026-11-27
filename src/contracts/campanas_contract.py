"""
Contrato estructural de campanas.csv (fuente complementaria CSV).

Una fila por campaña y mes; id_campana es la clave única.
inversion es el gasto publicitario mensual en MXN.
Columnas copiadas del diccionario del caso 14.

Contrato estricto: columna faltante, inesperada o duplicada -> ERROR de archivo.
"""

SOURCE_FILE = "campanas.csv"

REQUIRED_COLUMNS = [
    "id_campana",
    "periodo",
    "canal",
    "inversion",
]
