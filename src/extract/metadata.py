"""
Metadatos de origen del pipeline.

Se añaden después de extraer y antes de transformar. Son columnas internas
del pipeline: no forman parte del contrato del CSV original.

- _source_file: nombre del CSV del que proviene la fila.
- _source_record_number: número del registro de datos, empezando en 1 y
  excluyendo el encabezado (no es la línea física del archivo).
- _extracted_at: fecha y hora UTC de extracción en ISO 8601. Una sola marca
  por ejecución, compartida por las cinco fuentes.
"""

from datetime import datetime, timezone

METADATA_COLUMNS = [
    "_source_file",
    "_source_record_number",
    "_extracted_at",
]


def generate_extracted_at() -> str:
    """
    Genera la marca temporal UTC de la ejecución, por ejemplo 2026-11-27T19:55:12Z.
    """
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return now.isoformat().replace("+00:00", "Z")


def add_source_metadata(
        records: list[dict[str, str]],
        source_file: str,
        extracted_at: str
) -> list[dict]:
    """
    Devuelve una nueva lista de registros con los metadatos de origen.
    No modifica los registros extraídos.
    """
    return [
        {
            **record,
            "_source_file": source_file,
            "_source_record_number": record_number,
            "_extracted_at": extracted_at,
        }
        for record_number, record in enumerate(records, start=1)
    ]
