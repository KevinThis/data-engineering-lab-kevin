"""
Pruebas controladas de la Actividad 2.

Cada prueba trabaja con COPIAS de los cinco CSV originales en
data/temp/pruebas/<prueba>/data/incoming/ y escribe sus salidas y su log en esa
misma carpeta. Los originales de data/incoming/ y las salidas definitivas de
data/processed/ y data/rejected/ no se tocan (se comprueba con SHA-256).

Pruebas pedidas en ACTIVIDAD_2_TU_CASO.md:
  A. Fecha inválida (2026-02-30) en la primera operación.
  B. precio_base = ABC en el primer producto.
  C. Una operación repetida exactamente.
  D. Encabezado precio_unitario renombrado a precio.
Pruebas adicionales:
  E. Clave de cliente con contenidos distintos (catálogo ambiguo).
  F. Archivo con solo encabezados.
  G. Archivo inexistente.
  H. Archivo sin encabezados (vacío).
  I. Doble ejecución con los mismos datos.

Ejecutar desde la raíz del proyecto:

    python -m tests.pruebas_controladas

Resultados: docs/resultados_pruebas.csv, docs/resultados_pruebas.md y
evidencias en docs/pruebas/<prueba>/.
"""

from __future__ import annotations

import csv
import hashlib
import logging
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from src.config.logging_config import setup_logging
from src.main import PROJECT_ROOT, SOURCES, PipelinePaths, SourceSummary, run_pipeline

ORIGINALS = PROJECT_ROOT / "data" / "incoming"
TEMP_ROOT = PROJECT_ROOT / "data" / "temp" / "pruebas"
EVIDENCE_ROOT = PROJECT_ROOT / "docs" / "pruebas"
DOCS = PROJECT_ROOT / "docs"

OPERACIONES = "operaciones_sql_export.csv"
PRODUCTOS = "productos_sql_export.csv"
CLIENTES = "clientes_sql_export.csv"
TRAFICO = "trafico_web.csv"


# =====================================================================
# Utilidades
# =====================================================================

def sha256_dir(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.glob("*.csv"))}


def read_rows(path: Path) -> list[list[str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def write_rows(path: Path, rows: list[list[str]]) -> None:
    # Mismo formato que los originales: UTF-8 con BOM y CRLF.
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows(rows)


def set_value(path: Path, record: int, column: str, value: str) -> None:
    """Cambia el valor de una columna en el registro de datos número `record` (desde 1)."""
    rows = read_rows(path)
    rows[record][rows[0].index(column)] = value
    write_rows(path, rows)


def read_output(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def summary_of(summaries: list[SourceSummary], file_name: str) -> SourceSummary:
    return next(s for s in summaries if s.source.file_name == file_name)


def output_paths(paths: PipelinePaths, file_name: str) -> tuple[Path, Path]:
    source = next(s for s in SOURCES if s.file_name == file_name)
    return paths.processed / source.valid_output, paths.rejected / source.rejected_output


def log_text(folder: Path) -> str:
    return (folder / "logs" / "pipeline.log").read_text(encoding="utf-8")


# =====================================================================
# Definición de pruebas
# =====================================================================

@dataclass
class Prueba:
    id: str
    nombre: str
    preparacion: str
    esperado: str
    preparar: Callable[[Path], None]
    verificar: Callable[[Path, PipelinePaths, list[SourceSummary]], tuple[bool, str]]
    evidencias: tuple[str, ...]


def preparar_a(incoming: Path) -> None:
    set_value(incoming / OPERACIONES, 1, "fecha", "2026-02-30")


def verificar_a(folder, paths, summaries):
    s = summary_of(summaries, OPERACIONES)
    _, rejected_path = output_paths(paths, OPERACIONES)
    rej = read_output(rejected_path)
    row = rej[rej["_source_record_number"] == "1"]
    ok = (
        s.status == "PROCESADA" and s.extracted == 1200 and s.valid == 1199 and s.rejected == 1
        and len(row) == 1
        and row["fecha"].iloc[0] == "2026-02-30"
        and "fecha inválida '2026-02-30'" in row["_rejection_reason"].iloc[0]
    )
    obtenido = (
        f"operaciones: {s.extracted} extraídas = {s.valid} válidas + {s.rejected} rechazada. "
        f"Registro 1 rechazado conservando fecha original "
        f"'{row['fecha'].iloc[0] if len(row) else '-'}'; motivo: "
        f"{row['_rejection_reason'].iloc[0] if len(row) else '-'}"
    )
    return ok, obtenido


def preparar_b(incoming: Path) -> None:
    set_value(incoming / PRODUCTOS, 1, "precio_base", "ABC")


def verificar_b(folder, paths, summaries):
    s = summary_of(summaries, PRODUCTOS)
    _, rejected_path = output_paths(paths, PRODUCTOS)
    rej = read_output(rejected_path)
    row = rej[rej["_source_record_number"] == "1"]
    ops = summary_of(summaries, OPERACIONES)
    _, ops_rejected = output_paths(paths, OPERACIONES)
    ops_rej = read_output(ops_rejected)
    cascade = int(ops_rej["_rejection_reason"].str.contains("id_producto sin referencia").sum())
    ok = (
        s.status == "PROCESADA" and s.extracted == 12 and s.valid == 11 and s.rejected == 1
        and len(row) == 1 and row["precio_base"].iloc[0] == "ABC"
        and "precio_base no convertible a número 'ABC'" in row["_rejection_reason"].iloc[0]
        and ops.extracted == ops.valid + ops.rejected
    )
    obtenido = (
        f"productos: {s.extracted} = {s.valid} + {s.rejected}. Registro 1 rechazado con precio_base "
        f"original 'ABC'; motivo: {row['_rejection_reason'].iloc[0] if len(row) else '-'}. "
        f"Efecto en cascada: {cascade} operaciones del producto 1 se rechazan por referencia "
        f"(operaciones: {ops.extracted} = {ops.valid} + {ops.rejected})."
    )
    return ok, obtenido


def preparar_c(incoming: Path) -> None:
    rows = read_rows(incoming / OPERACIONES)
    rows.append(list(rows[1]))  # copia exacta del registro 1 al final
    write_rows(incoming / OPERACIONES, rows)


def verificar_c(folder, paths, summaries):
    s = summary_of(summaries, OPERACIONES)
    valid_path, rejected_path = output_paths(paths, OPERACIONES)
    rej = read_output(rejected_path)
    val = read_output(valid_path)
    ok = (
        s.extracted == 1201 and s.valid == 1200 and s.rejected == 1
        and rej["_source_record_number"].tolist() == ["1201"]
        and rej["_rejection_reason"].iloc[0] == "Duplicado exacto del registro 1"
        and (val["_source_record_number"] == "1").sum() == 1
    )
    obtenido = (
        f"operaciones: {s.extracted} = {s.valid} + {s.rejected}. El registro 1 queda en válidos; "
        f"la copia (registro {', '.join(rej['_source_record_number'])}) se rechaza con motivo: "
        f"{rej['_rejection_reason'].iloc[0] if len(rej) else '-'}"
    )
    return ok, obtenido


def preparar_d(incoming: Path) -> None:
    rows = read_rows(incoming / OPERACIONES)
    rows[0][rows[0].index("precio_unitario")] = "precio"
    write_rows(incoming / OPERACIONES, rows)


def verificar_d(folder, paths, summaries):
    s = summary_of(summaries, OPERACIONES)
    valid_path, rejected_path = output_paths(paths, OPERACIONES)
    others = [x for x in summaries if x.source.file_name != OPERACIONES]
    log = log_text(folder)
    ok = (
        s.status == "FALLA_DE_ARCHIVO"
        and "Columnas faltantes: ['precio_unitario']" in s.error
        and "Columnas inesperadas: ['precio']" in s.error
        and not valid_path.exists() and not rejected_path.exists()
        and all(x.status == "PROCESADA" for x in others)
        and "Registros extraidos: 1200" not in log
    )
    obtenido = (
        f"operaciones: {s.status}. Error del contrato: {s.error} "
        f"No se construyó DataFrame ni se generaron operaciones_validas/rechazadas. "
        f"Las otras {len(others)} fuentes se procesaron."
    )
    return ok, obtenido


def preparar_e(incoming: Path) -> None:
    rows = read_rows(incoming / CLIENTES)
    conflicto = list(rows[1])
    conflicto[rows[0].index("zona")] = "Otra" if conflicto[rows[0].index("zona")] != "Otra" else "Tula"
    rows.append(conflicto)
    write_rows(incoming / CLIENTES, rows)


def verificar_e(folder, paths, summaries):
    s = summary_of(summaries, CLIENTES)
    _, rejected_path = output_paths(paths, CLIENTES)
    rej = read_output(rejected_path)
    ops = summary_of(summaries, OPERACIONES)
    _, ops_rejected = output_paths(paths, OPERACIONES)
    ops_rej = read_output(ops_rejected)
    afectadas = int((ops_rej["id_cliente"] == "1").sum())
    ok = (
        s.extracted == 181 and s.rejected == 2
        and sorted(rej["_source_record_number"].tolist()) == ["1", "181"]
        and rej["_rejection_reason"].str.contains("con contenidos distintos").all()
        and "Catálogo clientes ambiguo" in log_text(folder)
        and afectadas == ops.rejected and afectadas > 0
    )
    obtenido = (
        f"clientes: {s.extracted} = {s.valid} + {s.rejected}; se rechazan los registros "
        f"{', '.join(rej['_source_record_number'])} ({rej['_rejection_reason'].iloc[0] if len(rej) else '-'}). "
        f"El log advierte el catálogo ambiguo antes de operaciones; {afectadas} operaciones del "
        f"cliente 1 se rechazan por referencia."
    )
    return ok, obtenido


def preparar_f(incoming: Path) -> None:
    rows = read_rows(incoming / TRAFICO)
    write_rows(incoming / TRAFICO, rows[:1])


def verificar_f(folder, paths, summaries):
    s = summary_of(summaries, TRAFICO)
    valid_path, rejected_path = output_paths(paths, TRAFICO)
    ok = (
        s.status == "PROCESADA" and s.extracted == 0 and s.valid == 0 and s.rejected == 0
        and valid_path.exists() and rejected_path.exists()
        and len(read_output(valid_path)) == 0 and "_rejection_reason" in read_output(rejected_path).columns
        and "Entrada vacía" in log_text(folder)
    )
    obtenido = (
        f"trafico_web: {s.status}, 0 = 0 + 0. Se registra 'Entrada vacía' y se generan ambos CSV "
        f"solo con encabezados."
    )
    return ok, obtenido


def preparar_g(incoming: Path) -> None:
    (incoming / TRAFICO).unlink()


def verificar_g(folder, paths, summaries):
    s = summary_of(summaries, TRAFICO)
    ok = s.status == "FALLA_DE_ARCHIVO" and "No existe el archivo" in s.error
    return ok, f"trafico_web: {s.status}. Error: {s.error.split(': ')[0]}: .../{TRAFICO}"


def preparar_h(incoming: Path) -> None:
    (incoming / TRAFICO).write_bytes(b"")


def verificar_h(folder, paths, summaries):
    s = summary_of(summaries, TRAFICO)
    ok = s.status == "FALLA_DE_ARCHIVO" and "no contiene encabezados" in s.error
    return ok, f"trafico_web: {s.status}. Error: {s.error}"


PRUEBAS = [
    Prueba("A_fecha_invalida", "Fecha inválida",
           "operaciones, registro 1: fecha = 2026-02-30",
           "Registro 1 a rechazados por fecha inválida, con su valor original.",
           preparar_a, verificar_a,
           ("data/rejected/operaciones_rechazadas.csv",)),
    Prueba("B_numero_no_convertible", "Número no convertible",
           "productos, registro 1: precio_base = ABC",
           "Producto 1 a rechazados por número no convertible.",
           preparar_b, verificar_b,
           ("data/rejected/productos_rechazados.csv", "data/rejected/operaciones_rechazadas.csv")),
    Prueba("C_clave_duplicada", "Operación duplicada exactamente",
           "operaciones: copia exacta del registro 1 al final (registro 1201)",
           "Se conserva el registro 1 como válido y se rechaza la copia con su motivo.",
           preparar_c, verificar_c,
           ("data/rejected/operaciones_rechazadas.csv",)),
    Prueba("D_columna_faltante", "Encabezado renombrado",
           "operaciones: encabezado precio_unitario -> precio",
           "El contrato falla antes de Pandas; no se generan salidas de operaciones.",
           preparar_d, verificar_d, ()),
    Prueba("E_conflicto_catalogo", "Clave con contenidos distintos (adicional)",
           "clientes: registro 181 con id_cliente 1 y otra zona",
           "Se rechazan los dos registros del conflicto y se advierte el catálogo ambiguo.",
           preparar_e, verificar_e,
           ("data/rejected/clientes_rechazados.csv", "data/rejected/operaciones_rechazadas.csv")),
    Prueba("F_solo_encabezados", "Archivo con solo encabezados (adicional)",
           "trafico_web.csv solo con la fila de encabezados",
           "Entrada vacía registrada; CSV válido y rechazado con encabezados.",
           preparar_f, verificar_f,
           ("data/processed/trafico_web_valido.csv", "data/rejected/trafico_web_rechazado.csv")),
    Prueba("G_archivo_inexistente", "Archivo inexistente (adicional)",
           "trafico_web.csv eliminado de la copia",
           "Falla de archivo clara; no se presenta como fuente con cero errores.",
           preparar_g, verificar_g, ()),
    Prueba("H_sin_encabezados", "Archivo sin encabezados (adicional)",
           "trafico_web.csv vacío (0 bytes)",
           "Falla de archivo por falta de encabezados.",
           preparar_h, verificar_h, ()),
]


# =====================================================================
# Ejecución
# =====================================================================

def new_workspace(test_id: str) -> tuple[Path, PipelinePaths]:
    folder = TEMP_ROOT / test_id
    if folder.exists():
        shutil.rmtree(folder)
    paths = PipelinePaths.from_root(folder)
    paths.incoming.mkdir(parents=True)
    for original in ORIGINALS.glob("*.csv"):
        shutil.copy2(original, paths.incoming / original.name)
    return folder, paths


def save_evidence(test_id: str, folder: Path, files: tuple[str, ...]) -> None:
    target = EVIDENCE_ROOT / test_id
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    shutil.copy2(folder / "logs" / "pipeline.log", target / "log_prueba.txt")
    shutil.copy2(folder / "docs" / "control_calidad.csv", target / "control_calidad.csv")
    shutil.copy2(folder / "docs" / "conteos.csv", target / "conteos.csv")
    for relative in files:
        shutil.copy2(folder / relative, target / Path(relative).name)


def run_test(prueba: Prueba) -> dict:
    folder, paths = new_workspace(prueba.id)
    prueba.preparar(paths.incoming)
    setup_logging(folder)
    logging.getLogger(__name__).info("PRUEBA %s: %s", prueba.id, prueba.preparacion)
    summaries = run_pipeline(paths)
    ok, obtenido = prueba.verificar(folder, paths, summaries)
    save_evidence(prueba.id, folder, prueba.evidencias)
    return {"id": prueba.id, "prueba": prueba.nombre, "preparacion": prueba.preparacion,
            "esperado": prueba.esperado, "obtenido": obtenido, "resultado": "PASA" if ok else "NO PASA"}


def run_idempotency() -> dict:
    test_id = "I_doble_ejecucion"
    folder, paths = new_workspace(test_id)
    setup_logging(folder)

    def business_snapshot() -> dict[str, pd.DataFrame]:
        files = sorted(paths.processed.glob("*.csv")) + sorted(paths.rejected.glob("*.csv"))
        return {f.name: read_output(f).drop(columns="_extracted_at") for f in files}

    first = run_pipeline(paths)
    snap1 = business_snapshot()
    stamp1 = read_output(paths.docs / "conteos.csv")["extracted_at"].iloc[0]
    shutil.copy2(paths.docs / "conteos.csv", paths.docs / "conteos_ejecucion_1.csv")

    import time
    time.sleep(1.1)  # para que la marca temporal pueda cambiar

    second = run_pipeline(paths)
    snap2 = business_snapshot()
    stamp2 = read_output(paths.docs / "conteos.csv")["extracted_at"].iloc[0]
    shutil.copy2(paths.docs / "conteos.csv", paths.docs / "conteos_ejecucion_2.csv")

    counts1 = [(s.extracted, s.valid, s.rejected) for s in first]
    counts2 = [(s.extracted, s.valid, s.rejected) for s in second]
    same_content = snap1.keys() == snap2.keys() and all(snap1[k].equals(snap2[k]) for k in snap1)
    ok = same_content and counts1 == counts2 and len(snap1) == 10

    save_evidence(test_id, folder, ())
    for name in ("conteos_ejecucion_1.csv", "conteos_ejecucion_2.csv"):
        shutil.copy2(paths.docs / name, EVIDENCE_ROOT / test_id / name)

    return {
        "id": test_id, "prueba": "Doble ejecución",
        "preparacion": "Dos ejecuciones seguidas con las mismas copias de los originales",
        "esperado": "Mismo contenido de negocio y mismos conteos; solo cambia _extracted_at; las salidas se reemplazan.",
        "obtenido": (
            f"10 salidas comparadas sin _extracted_at: {'idénticas' if same_content else 'DIFERENTES'}. "
            f"Conteos (extraídas, válidas, rechazadas) por fuente: {counts1} y {counts2}. "
            f"_extracted_at: {stamp1} -> {stamp2}. "
            f"Filas de operaciones_validas tras la 2.ª ejecución: {len(snap2.get('operaciones_validas.csv', []))} (no se anexan)."
        ),
        "resultado": "PASA" if ok else "NO PASA",
    }


def write_reports(results: list[dict], originals_ok: bool) -> None:
    df = pd.DataFrame(results)
    df.to_csv(DOCS / "resultados_pruebas.csv", index=False, encoding="utf-8-sig", lineterminator="\n")

    lines = [
        "# Resultados de las pruebas controladas",
        "",
        "Generado por `python -m tests.pruebas_controladas`. Cada prueba usa copias de los originales en "
        "`data/temp/pruebas/<prueba>/` (carpeta excluida de Git); las evidencias se copian a `docs/pruebas/<prueba>/`.",
        "",
        f"**Originales de data/incoming/ intactos (SHA-256 antes = después):** {'SÍ' if originals_ok else 'NO'}",
        "",
        f"**Pruebas que pasan:** {sum(r['resultado'] == 'PASA' for r in results)} de {len(results)}",
        "",
    ]
    for r in results:
        lines += [
            f"## {r['id']} · {r['prueba']} — {r['resultado']}",
            "",
            f"- **Preparación:** {r['preparacion']}",
            f"- **Esperado:** {r['esperado']}",
            f"- **Obtenido:** {r['obtenido']}",
            f"- **Evidencia:** `docs/pruebas/{r['id']}/`",
            "",
        ]
    (DOCS / "resultados_pruebas.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    before = sha256_dir(ORIGINALS)
    results = [run_test(p) for p in PRUEBAS]
    results.append(run_idempotency())
    originals_ok = sha256_dir(ORIGINALS) == before

    write_reports(results, originals_ok)

    print()
    for r in results:
        print(f"{r['resultado']:8} {r['id']}")
    print(f"Originales intactos: {'SÍ' if originals_ok else 'NO'}")

    if not originals_ok or any(r["resultado"] != "PASA" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
