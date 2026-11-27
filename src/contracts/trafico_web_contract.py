"""
Contrato estructural de trafico_web.csv (fuente complementaria CSV).

Una fila por mes, campaña, dispositivo, grupo_edad y género.
Clave compuesta: periodo + id_campana + dispositivo + grupo_edad + genero.
Columnas copiadas del diccionario del caso 14.

Contrato estricto: columna faltante, inesperada o duplicada -> ERROR de archivo.
"""

SOURCE_FILE = "trafico_web.csv"

REQUIRED_COLUMNS = [
    "periodo",
    "id_campana",
    "canal",
    "dispositivo",
    "grupo_edad",
    "genero",
    "sesiones",
    "sesiones_con_compra",
    "sesiones_rebote",
    "duracion_total_seg",
]

KEY_COLUMNS = [
    "periodo",
    "id_campana",
    "dispositivo",
    "grupo_edad",
    "genero",
]
