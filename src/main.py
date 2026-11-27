"""
Punto de entrada principal del pipeline (Actividad 2).

Coordina las cinco fuentes del caso 14 (Horizonte Viajes):

data/incoming -> contrato estricto -> extractor Python puro -> list[dict]
-> metadatos de origen -> Pandas (tipos, normalización, calidad)
-> válidos en data/processed y rechazados en data/rejected.

La carga a PostgreSQL RAW se implementa en la siguiente etapa.

Ejecutar desde la raíz del proyecto:

    python -m src.main
"""

from __future__ import annotations

import csv
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.config.logging_config import setup_logging
from src.contracts import (
    campanas_contract,
    clientes_contract,
    operaciones_contract,
    productos_contract,
    trafico_web_contract,
)
from src.extract.csv_extractor import extract_csv
from src.extract.metadata import add_source_metadata, generate_extracted_at
from src.transform.csv_quality import (
    QualityResult,
    transform_campanas,
    transform_clientes,
    transform_operaciones,
    transform_productos,
    transform_trafico_web,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

logger = logging.getLogger(__name__)


# =====================================================================
# Configuración de rutas y fuentes
# =====================================================================

@dataclass
class PipelinePaths:
    """Rutas de una ejecución. Las pruebas usan otras rutas para no tocar las definitivas."""
    incoming: Path
    processed: Path
    rejected: Path
    docs: Path

    @classmethod
    def from_root(cls, root: Path) -> "PipelinePaths":
        return cls(
            incoming=root / "data" / "incoming",
            processed=root / "data" / "processed",
            rejected=root / "data" / "rejected",
            docs=root / "docs",
        )


@dataclass
class Source:
    name: str
    file_name: str
    columns: list[str]
    valid_output: str
    rejected_output: str


# El orden importa: los catálogos (clientes, productos, campañas) se validan
# antes de comprobar las referencias de operaciones y tráfico.
SOURCES = [
    Source("clientes", clientes_contract.SOURCE_FILE, clientes_contract.REQUIRED_COLUMNS,
           "clientes_validos.csv", "clientes_rechazados.csv"),
    Source("productos", productos_contract.SOURCE_FILE, productos_contract.REQUIRED_COLUMNS,
           "productos_validos.csv", "productos_rechazados.csv"),
    Source("campanas", campanas_contract.SOURCE_FILE, campanas_contract.REQUIRED_COLUMNS,
           "campanas_validas.csv", "campanas_rechazadas.csv"),
    Source("operaciones", operaciones_contract.SOURCE_FILE, operaciones_contract.REQUIRED_COLUMNS,
           "operaciones_validas.csv", "operaciones_rechazadas.csv"),
    Source("trafico_web", trafico_web_contract.SOURCE_FILE, trafico_web_contract.REQUIRED_COLUMNS,
           "trafico_web_valido.csv", "trafico_web_rechazado.csv"),
]


@dataclass
class SourceSummary:
    """Resultado de una fuente para logs, conteos y control de calidad."""
    source: Source
    status: str                    # PROCESADA o FALLA_DE_ARCHIVO
    extracted: int = 0
    valid: int = 0
    rejected: int = 0
    error: str = ""
    result: QualityResult | None = None


# =====================================================================
# Pasos
# =====================================================================

def transform_source(source: Source, records: list[dict], catalogs: dict[str, pd.DataFrame | None]) -> QualityResult:
    """Dirige cada fuente a su transformación en csv_quality."""
    if source.name == "clientes":
        return transform_clientes(records, source.columns)
    if source.name == "productos":
        return transform_productos(records, source.columns)
    if source.name == "campanas":
        return transform_campanas(records, source.columns)
    if source.name == "operaciones":
        return transform_operaciones(
            records, source.columns,
            catalogs.get("clientes"), catalogs.get("productos"), catalogs.get("campanas"),
        )
    if source.name == "trafico_web":
        return transform_trafico_web(
            records, source.columns, trafico_web_contract.KEY_COLUMNS, catalogs.get("campanas"),
        )
    raise ValueError(f"Fuente sin transformación definida: {source.name}")


def export_csv(df: pd.DataFrame, path: Path) -> None:
    """utf-8-sig, coma, punto decimal, sin índice, fechas AAAA-MM-DD. Reemplaza la salida anterior."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(
        path,
        index=False,
        sep=",",
        decimal=".",
        encoding="utf-8-sig",
        date_format="%Y-%m-%d",
        lineterminator="\n",
    )


def remove_previous_outputs(source: Source, paths: PipelinePaths) -> None:
    """
    Si una fuente falla, sus salidas de una ejecución anterior ya no
    corresponden a esta ejecución y se retiran.
    """
    for path in (paths.processed / source.valid_output, paths.rejected / source.rejected_output):
        if path.exists():
            try:
                path.unlink()
                logger.warning("Salida anterior retirada por fallo de la fuente: %s", path.name)
            except OSError as error:
                logger.warning("No se pudo retirar la salida anterior %s: %s", path.name, error)


def log_rejection_reasons(source: Source, result: QualityResult) -> None:
    """Resume en el log las reglas incumplidas y cuántos registros afectó cada una."""
    for rule in result.rules:
        if rule.incidencias:
            logger.warning(
                "%s | regla incumplida: %s -> %s de %s registros revisados",
                source.file_name, rule.regla, rule.incidencias, rule.filas_revisadas,
            )


def process_source(
        source: Source,
        paths: PipelinePaths,
        extracted_at: str,
        catalogs: dict[str, pd.DataFrame | None]
) -> SourceSummary:
    logger.info("---- Fuente: %s ----", source.file_name)

    # 1-2. Contrato y extractor Python puro
    try:
        records = extract_csv(paths.incoming / source.file_name, source.columns)
    except (FileNotFoundError, ValueError, UnicodeDecodeError, csv.Error) as error:
        logger.error("FALLA DE ARCHIVO %s: %s", source.file_name, error)
        logger.error("%s no se extrae ni se transforma; no se generan sus salidas.", source.file_name)
        remove_previous_outputs(source, paths)
        catalogs[source.name] = None
        return SourceSummary(source, "FALLA_DE_ARCHIVO", error=str(error))

    logger.info("%s | contrato: CUMPLE | filas extraídas: %s", source.file_name, len(records))

    # 3. Metadatos de origen
    records = add_source_metadata(records, source.file_name, extracted_at)

    # 4. Pandas: tipos, normalización y calidad
    result = transform_source(source, records, catalogs)

    if result.conflicting_keys:
        logger.warning(
            "%s | %s claves con contenidos distintos (todos sus registros se rechazan): %s",
            source.file_name, len(result.conflicting_keys), ", ".join(result.conflicting_keys[:20]),
        )
        if source.name in ("clientes", "productos", "campanas"):
            logger.warning(
                "Catálogo %s ambiguo: las referencias a esas claves se rechazarán en las fuentes dependientes.",
                source.name,
            )

    # 5. Separación y exportación
    export_csv(result.valid, paths.processed / source.valid_output)
    export_csv(result.rejected, paths.rejected / source.rejected_output)
    catalogs[source.name] = result.valid

    summary = SourceSummary(
        source, "PROCESADA",
        extracted=len(records), valid=len(result.valid), rejected=len(result.rejected),
        result=result,
    )
    reconciled = summary.extracted == summary.valid + summary.rejected
    logger.info(
        "%s | extraídas: %s | válidas: %s | rechazadas: %s | conciliación: %s",
        source.file_name, summary.extracted, summary.valid, summary.rejected,
        "OK" if reconciled else "NO CONCILIA",
    )
    log_rejection_reasons(source, result)
    logger.info("%s -> %s y %s", source.file_name, source.valid_output, source.rejected_output)
    return summary


def write_quality_control(summaries: list[SourceSummary], paths: PipelinePaths) -> None:
    """docs/control_calidad.csv: archivo, regla, filas_revisadas, incidencias, resultado."""
    rows = []
    for s in summaries:
        if s.status != "PROCESADA":
            rows.append([s.source.file_name, "contrato estructural", 0, 1, "FALLA DE ARCHIVO"])
            continue
        rows.append([s.source.file_name, "contrato estructural", s.extracted, 0, "CUMPLE"])
        for rule in s.result.rules:
            rows.append([
                s.source.file_name, rule.regla, rule.filas_revisadas, rule.incidencias,
                "CUMPLE" if rule.incidencias == 0 else "CON INCIDENCIAS",
            ])
        rows.append([
            s.source.file_name, "conciliación: extraídas = válidas + rechazadas", s.extracted,
            0 if s.extracted == s.valid + s.rejected else 1,
            "CUMPLE" if s.extracted == s.valid + s.rejected else "NO CUMPLE",
        ])
    df = pd.DataFrame(rows, columns=["archivo", "regla", "filas_revisadas", "incidencias", "resultado"])
    export_csv(df, paths.docs / "control_calidad.csv")


def write_counts(summaries: list[SourceSummary], paths: PipelinePaths, extracted_at: str) -> None:
    """docs/conteos.csv: conteos de la última ejecución por fuente."""
    df = pd.DataFrame([
        {
            "archivo": s.source.file_name,
            "estado": s.status,
            "filas_extraidas": s.extracted,
            "filas_validas": s.valid,
            "filas_rechazadas": s.rejected,
            "conciliado": "SI" if s.status == "PROCESADA" and s.extracted == s.valid + s.rejected else "NO",
            "salida_validos": f"data/processed/{s.source.valid_output}" if s.status == "PROCESADA" else "",
            "salida_rechazados": f"data/rejected/{s.source.rejected_output}" if s.status == "PROCESADA" else "",
            "extracted_at": extracted_at,
        }
        for s in summaries
    ])
    export_csv(df, paths.docs / "conteos.csv")


def run_pipeline(paths: PipelinePaths) -> list[SourceSummary]:
    """Ejecuta las cinco fuentes y devuelve su resumen. No configura el logging."""
    extracted_at = generate_extracted_at()
    logger.info("Inicio del pipeline | _extracted_at de la ejecución: %s", extracted_at)

    catalogs: dict[str, pd.DataFrame | None] = {}
    summaries = [process_source(source, paths, extracted_at, catalogs) for source in SOURCES]

    write_quality_control(summaries, paths)
    write_counts(summaries, paths, extracted_at)

    failed = [s.source.file_name for s in summaries if s.status != "PROCESADA"]
    total = sum(s.extracted for s in summaries)
    logger.info(
        "Resumen | fuentes procesadas: %s de %s | extraídas: %s | válidas: %s | rechazadas: %s",
        len(summaries) - len(failed), len(summaries), total,
        sum(s.valid for s in summaries), sum(s.rejected for s in summaries),
    )
    if failed:
        logger.error("Fuentes con falla de archivo: %s", ", ".join(failed))
    logger.info("Fin del pipeline")
    return summaries


def main() -> None:
    setup_logging(PROJECT_ROOT)
    summaries = run_pipeline(PipelinePaths.from_root(PROJECT_ROOT))
    if any(s.status != "PROCESADA" for s in summaries):
        sys.exit(1)


if __name__ == "__main__":
    main()
