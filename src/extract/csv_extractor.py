"""
Extractor Generico de Archivos CSV (Comma Separated Values)

Responsabilidades:

1. Verficar que el archivo exista
2. Abrir el archivo
3. Leer encabezados
4. Validar el contrato
5. Leer registros
6. Regresar list[dict]

No realiza todavia:

- Conversion de tipos
- Validacion de fechas
- Tratamiento de nulos
- Reglas del negocio
- Eliminacion de duplicados

Cambios de la Actividad 2 (se conserva el extractor de clase):

- validate_columns ahora también rechaza columnas inesperadas y su mensaje
  enumera faltantes, inesperadas y duplicadas (antes el mensaje se sobrescribía
  y solo mostraba las faltantes).
- Ya no agrega source_row_number. Los metadatos de origen se añaden después
  de extraer, en src/extract/metadata.py, para que el extractor devuelva
  únicamente las columnas del contrato.
- Un archivo con solo encabezados devuelve una lista vacía y se registra como
  entrada vacía, sin acceder a records[0].
"""

import csv
import logging
from pathlib import Path
logger = logging.getLogger(__name__)

# Importamos el path por que el extractor no construye la ruta del proyecto, pero si recibe un objeto PATH

# ================================ Funcion que valida la existencia de un archivo y que sea un archivo  ==========================
def validate_file(file_path: Path) -> None:
    """
    Valida que la ruta exista y sea un archivo
    """

    # file_path -> esta en el paquete pathlib y verifica si el archivo existe
    if not file_path.exists():
        raise FileNotFoundError(f"No existe el archivo: {file_path}")

    # is_file() -> Verifica que el csv sea un archivo no una carpeta
    if not file_path.is_file():
        raise ValueError(f"La ruta no corresponde a un archivo: {file_path}")

    # raise -> genera una excepcion y detiene el flujo normal

    # ================================ Funcion que valida las columnas ==========================

def validate_columns(
        actual_columns: list[str],
        required_columns: list[str]
) -> None:
    """
    Valida estrictamente la estructura del archivo:
    sin columnas faltantes, inesperadas ni duplicadas.
    """
    actual_set = set(actual_columns)
    required_set = set(required_columns)

    missing_columns = required_set - actual_set
    unexpected_columns = actual_set - required_set

    seen_columns: set[str] = set()
    duplicated_columns: set[str] = set()

    for column in actual_columns:
        if column in seen_columns:
            duplicated_columns.add(column)
        else:
            seen_columns.add(column)

    if missing_columns or unexpected_columns or duplicated_columns:
        message = "El archivo no cumple con el contrato estructural."

        if missing_columns:
            message += f" Columnas faltantes: {sorted(missing_columns)}."

        if unexpected_columns:
            message += f" Columnas inesperadas: {sorted(unexpected_columns)}."

        if duplicated_columns:
            message += f" Columnas duplicadas: {sorted(duplicated_columns)}."

        raise ValueError(message)

def extract_csv(
        file_path: Path,
        required_columns: list[str]
) -> list[dict[str, str]]:
    """
    Extrae registros despues de validar la estructura del CSV
    """

    logger.info("Iniciando extraccion del archivo: %s", file_path.name)

    validate_file(file_path)

    logger.info("Archivo localizado correctamente: %s", file_path.name)

    with open(
        file_path,
        mode="r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        reader = csv.DictReader(csv_file)

        if reader.fieldnames is None:
            raise ValueError(f"El archivo csv no contiene encabezados: {file_path.name}")

        actual_columns: list[str] = []

        for column in reader.fieldnames:
            actual_columns.append(column.strip())

        validate_columns(actual_columns, required_columns)

        reader.fieldnames = actual_columns

        logger.info("Contrato estructural validado correctamente: %s", file_path.name)

        records = []

        # row_number es la línea física (el encabezado es la línea 1).
        # Solo se usa para mensajes de error estructural.
        for row_number, record in enumerate (reader, start=2):

            if None in record:
                raise ValueError(
                    f"Fila {row_number}: contiene más campos que el encabezado")

            if any(value is None for value in record.values()):
                raise ValueError (
                    f"Fila {row_number}: contiene menos campos que el encabezado"
                )

            records.append(record)

        # records = list(reader)

        if not records:
            logger.warning(
                "Entrada vacía: %s solo contiene encabezados (0 registros)",
                file_path.name
            )
        else:
            logger.info("Registros extraidos: %s", len(records))

        return records
