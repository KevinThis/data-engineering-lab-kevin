"""
Transformación y calidad de las cinco fuentes del caso con Pandas.

Responsabilidades:

1. Construir el DataFrame desde los registros extraídos (list[dict]),
   ya con metadatos de origen. No se usa pd.read_csv.
2. Conservar una copia de los valores originales antes de convertir.
3. Normalizar texto: quitar espacios externos; canal y dispositivo en
   minúsculas; id_campana sin cambiar su código.
4. Convertir fechas, periodos y números.
5. Evaluar reglas de calidad y construir una máscara de validez.
6. Separar válidos (valores tipados) y rechazados (valores originales con
   _rejection_reason, que enumera todos los motivos).

Convertir un dato inválido a NaN/NaT es una detección, no una reparación:
toda conversión fallida activa una regla de rechazo.

No realiza: uniones analíticas, agregaciones, ROI/ROAS ni carga a PostgreSQL.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.extract.metadata import METADATA_COLUMNS

logger = logging.getLogger(__name__)

REJECTION_COLUMN = "_rejection_reason"
REASON_SEPARATOR = " | "

# Valores que se tratan como nulos después de quitar espacios.
NULL_TOKENS = {"", "null", "none", "nan", "na", "n/a"}

# Catálogos del diccionario (canal y dispositivo ya normalizados a minúsculas).
DIGITAL_CHANNELS = {"busqueda", "social", "email"}
DIRECT_CHANNEL = "directo"
ALL_CHANNELS = DIGITAL_CHANNELS | {DIRECT_CHANNEL}
DIGITAL_DEVICES = {"escritorio", "movil", "tableta"}
NOT_APPLICABLE_DEVICE = "no aplica"
ALL_DEVICES = DIGITAL_DEVICES | {NOT_APPLICABLE_DEVICE}
NO_CAMPAIGN = "SIN_CAMPANA"
AGE_GROUPS = {"18-29", "30-44", "45+"}
GENDERS = {"F", "M", "No declarado"}

DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"
PERIOD_PATTERN = r"\d{4}-\d{2}"


# =====================================================================
# Resultados
# =====================================================================

@dataclass
class RuleResult:
    """Una fila de docs/control_calidad.csv."""
    regla: str
    filas_revisadas: int
    incidencias: int


@dataclass
class QualityResult:
    """Resultado de transformar y validar una fuente."""
    valid: pd.DataFrame
    rejected: pd.DataFrame
    rules: list[RuleResult]
    conflicting_keys: list[str] = field(default_factory=list)


# =====================================================================
# Registro de reglas y máscara de validez
# =====================================================================

def _as_bool(mask: pd.Series) -> pd.Series:
    """Convierte una máscara con posibles <NA> en booleana pura (NA -> False)."""
    return mask.astype("boolean").fillna(False).astype(bool)


class RuleBook:
    """
    Acumula las reglas evaluadas sobre un DataFrame.

    Cada regla aporta una columna booleana de incidencias. La máscara de
    validez es la negación de "falla al menos una regla".
    """

    def __init__(self, index: pd.Index) -> None:
        self.index = index
        self.failures = pd.DataFrame(index=index)
        self.reasons: dict[str, pd.Series] = {}
        self.results: list[RuleResult] = []

    def check(
            self,
            rule: str,
            failed: pd.Series,
            reason: str | pd.Series,
            applies: pd.Series | None = None
    ) -> pd.Series:
        """
        Registra una regla.

        rule: nombre que aparece en control_calidad.csv.
        failed: True donde la fila incumple la regla.
        reason: texto del motivo (fijo o una Serie por fila).
        applies: filas a las que corresponde la regla (por defecto, todas).
        """
        applies = pd.Series(True, index=self.index) if applies is None else _as_bool(applies)
        failed = _as_bool(failed) & applies

        if isinstance(reason, str):
            reason = pd.Series(reason, index=self.index)

        self.failures[rule] = failed
        self.reasons[rule] = reason.astype("object").where(failed, None)
        self.results.append(RuleResult(rule, int(applies.sum()), int(failed.sum())))
        return failed

    def valid_mask(self) -> pd.Series:
        if self.failures.empty:
            return pd.Series(True, index=self.index)
        return ~self.failures.any(axis=1)

    def rejection_reasons(self) -> pd.Series:
        reasons = pd.DataFrame(self.reasons, index=self.index)
        return reasons.apply(
            lambda row: REASON_SEPARATOR.join(str(v) for v in row if v is not None),
            axis=1,
        ) if not reasons.empty else pd.Series("", index=self.index, dtype="object")


# =====================================================================
# Conversión y normalización
# =====================================================================

def clean_text(series: pd.Series) -> pd.Series:
    """Quita espacios externos y convierte los tokens nulos en <NA>."""
    text = series.astype("string").str.strip()
    is_null = text.isna() | text.str.lower().isin(NULL_TOKENS)
    return text.mask(_as_bool(is_null))


def to_number(text: pd.Series) -> tuple[pd.Series, pd.Series]:
    """
    Convierte texto limpio a float64.
    Devuelve (números, no_convertible). Infinito también es no convertible.
    """
    numbers = pd.to_numeric(text.astype("object"), errors="coerce").astype("float64")
    not_convertible = _as_bool(text.notna()) & (numbers.isna() | np.isinf(numbers))
    return numbers.where(~not_convertible), not_convertible


def to_date(text: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Convierte AAAA-MM-DD a fecha. Fechas imposibles (2026-02-30) quedan como inválidas."""
    good_format = _as_bool(text.str.fullmatch(DATE_PATTERN))
    dates = pd.to_datetime(text.where(good_format), format="%Y-%m-%d", errors="coerce")
    invalid = _as_bool(text.notna()) & dates.isna()
    return dates, invalid


def to_period(text: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Valida AAAA-MM (mes 01 a 12). El periodo se conserva como texto."""
    good_format = _as_bool(text.str.fullmatch(PERIOD_PATTERN))
    first_day = pd.to_datetime(text.where(good_format) + "-01", format="%Y-%m-%d", errors="coerce")
    invalid = _as_bool(text.notna()) & first_day.isna()
    return text.where(~invalid), invalid


def _quoted(text: pd.Series) -> pd.Series:
    return "'" + text.astype("object").fillna("").astype(str) + "'"


# =====================================================================
# Reglas reutilizables por columna
# =====================================================================

def require(rb: RuleBook, df: pd.DataFrame, column: str) -> None:
    rb.check(f"{column}: obligatorio", df[column].isna(), f"{column} nulo o vacío")


def integer_column(
        rb: RuleBook,
        df: pd.DataFrame,
        column: str,
        minimum: int | None = None,
        strictly_positive: bool = False
) -> None:
    """Convierte una columna a entero (Int64) y registra sus reglas."""
    text = df[column]
    require(rb, df, column)
    numbers, not_convertible = to_number(text)
    rb.check(f"{column}: numérico", not_convertible,
             f"{column} no convertible a número " + _quoted(text))
    not_integer = rb.check(f"{column}: entero", numbers.notna() & (numbers % 1 != 0),
                           f"{column} no es entero " + _quoted(text),
                           applies=numbers.notna())
    numbers = numbers.where(~not_integer)

    if strictly_positive:
        rb.check(f"{column}: mayor que 0", numbers <= 0,
                 f"{column} debe ser mayor que 0 " + _quoted(text), applies=numbers.notna())
    elif minimum is not None:
        rb.check(f"{column}: no negativo", numbers < minimum,
                 f"{column} negativo " + _quoted(text), applies=numbers.notna())

    df[column] = numbers.astype("Int64")


def decimal_column(
        rb: RuleBook,
        df: pd.DataFrame,
        column: str,
        minimum: float | None = 0,
        maximum: float | None = None
) -> None:
    """Convierte una columna a decimal (float64, MXN o proporción) y registra sus reglas."""
    text = df[column]
    require(rb, df, column)
    numbers, not_convertible = to_number(text)
    rb.check(f"{column}: numérico", not_convertible,
             f"{column} no convertible a número " + _quoted(text))

    if minimum is not None and maximum is not None:
        rb.check(f"{column}: entre {minimum} y {maximum}",
                 (numbers < minimum) | (numbers > maximum),
                 f"{column} fuera de rango [{minimum}, {maximum}] " + _quoted(text),
                 applies=numbers.notna())
    elif minimum is not None:
        rb.check(f"{column}: no negativo", numbers < minimum,
                 f"{column} negativo " + _quoted(text), applies=numbers.notna())

    df[column] = numbers


def category_column(rb: RuleBook, df: pd.DataFrame, column: str, allowed: set[str]) -> None:
    require(rb, df, column)
    rb.check(f"{column}: en catálogo", ~df[column].isin(allowed),
             f"{column} fuera de catálogo " + _quoted(df[column]),
             applies=df[column].notna())


def comparable_values(df: pd.DataFrame, clean: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """
    Valores para comparar duplicados: el valor tipado cuando se pudo convertir;
    si no, el texto limpio marcado, para no confundir dos errores distintos
    (por ejemplo 'ABC' y 'XYZ') con una copia exacta.
    """
    result = pd.DataFrame(index=df.index)
    for column in columns:
        typed = df[column].astype("object")
        raw = "¬" + clean[column].astype("object").fillna("∅").astype(str)
        result[column] = typed.where(df[column].notna(), raw).astype(str)
    return result


def duplicate_rules(
        rb: RuleBook,
        df: pd.DataFrame,
        clean: pd.DataFrame,
        business_columns: list[str],
        key_columns: list[str]
) -> list[str]:
    """
    1. Copias exactas (columnas de negocio, sin metadatos): la primera queda
       como candidata a válida; las posteriores se rechazan.
    2. Misma clave con contenidos distintos: se rechazan todos los registros
       del conflicto.
    Devuelve la lista de claves en conflicto.
    """
    key_name = " + ".join(key_columns)
    values = comparable_values(df, clean, business_columns)
    record_number = df["_source_record_number"]

    exact_copy = values.duplicated(keep="first")
    first_record = record_number.groupby(
        [values[c] for c in business_columns], dropna=False
    ).transform("first")
    rb.check(f"{key_name}: copias exactas", exact_copy,
             "Duplicado exacto del registro " + first_record.astype(str))

    complete_key = _as_bool(df[key_columns].notna().all(axis=1))
    key = values[key_columns[0]]
    for column in key_columns[1:]:
        key = key + "|" + values[column]
    candidates = complete_key & ~exact_copy
    repeated = key[candidates][key[candidates].duplicated(keep=False)]
    conflicting = sorted(set(repeated))

    in_conflict = complete_key & key.isin(conflicting)
    records_by_key = record_number[in_conflict].groupby(key[in_conflict]).agg(
        lambda s: ", ".join(str(v) for v in sorted(s))
    )
    reason = (
        f"Clave {key_name} = " + key.str.replace("|", " + ", regex=False)
        + " con contenidos distintos (registros " + key.map(records_by_key).fillna("") + ")"
    )
    rb.check(f"{key_name}: única (sin conflicto)", in_conflict, reason, applies=complete_key)
    return [k.replace("|", " + ") for k in conflicting]


def reference_rule(
        rb: RuleBook,
        values: pd.Series,
        catalog: pd.Series | None,
        rule: str,
        catalog_name: str,
        applies: pd.Series
) -> None:
    """Comprueba que cada valor exista en el catálogo válido."""
    if catalog is None:
        rb.check(rule, applies, f"Referencia no verificable: {catalog_name} no disponible",
                 applies=applies)
        return
    rb.check(rule, ~values.isin(set(catalog.dropna())),
             f"{values.name} sin referencia en el catálogo válido de {catalog_name} " + _quoted(values),
             applies=applies)


# =====================================================================
# Preparación y separación comunes
# =====================================================================

def _prepare(records: list[dict], columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Devuelve (originales, limpios, tipados).
    originales: valores tal como se extrajeron (para rechazados).
    limpios: texto sin espacios externos y nulos detectados.
    tipados: copia de limpios que cada fuente convierte.
    """
    original = pd.DataFrame(records, columns=columns + METADATA_COLUMNS)
    original["_source_record_number"] = original["_source_record_number"].astype("Int64")
    clean = original.copy()
    for column in columns:
        clean[column] = clean_text(original[column])
    return original, clean, clean.copy()


def _split(
        original: pd.DataFrame,
        typed: pd.DataFrame,
        columns: list[str],
        rb: RuleBook,
        conflicting_keys: list[str] | None = None
) -> QualityResult:
    mask = rb.valid_mask()
    output_columns = columns + METADATA_COLUMNS

    valid = typed.loc[mask, output_columns].copy()
    rejected = original.loc[~mask, output_columns].copy()
    rejected[REJECTION_COLUMN] = rb.rejection_reasons()[~mask]

    if len(valid) + len(rejected) != len(original):
        raise ValueError("La separación no concilia: extraídos != válidos + rechazados")

    return QualityResult(valid, rejected, rb.results, conflicting_keys or [])


# =====================================================================
# Fuentes
# =====================================================================

def transform_clientes(records: list[dict], columns: list[str]) -> QualityResult:
    original, clean, df = _prepare(records, columns)
    rb = RuleBook(df.index)

    integer_column(rb, df, "id_cliente")
    category_column(rb, df, "grupo_edad", AGE_GROUPS)
    category_column(rb, df, "genero", GENDERS)
    require(rb, df, "zona")

    conflicts = duplicate_rules(rb, df, clean, columns, ["id_cliente"])
    return _split(original, df, columns, rb, conflicts)


def transform_productos(records: list[dict], columns: list[str]) -> QualityResult:
    original, clean, df = _prepare(records, columns)
    rb = RuleBook(df.index)

    integer_column(rb, df, "id_producto")
    require(rb, df, "nombre")
    require(rb, df, "categoria")
    decimal_column(rb, df, "precio_base", minimum=0)

    conflicts = duplicate_rules(rb, df, clean, columns, ["id_producto"])
    return _split(original, df, columns, rb, conflicts)


def transform_campanas(records: list[dict], columns: list[str]) -> QualityResult:
    original, clean, df = _prepare(records, columns)
    rb = RuleBook(df.index)

    require(rb, df, "id_campana")

    require(rb, df, "periodo")
    df["periodo"], invalid_period = to_period(df["periodo"])
    rb.check("periodo: AAAA-MM válido", invalid_period,
             "periodo inválido " + _quoted(clean["periodo"]))

    df["canal"] = df["canal"].str.lower()
    require(rb, df, "canal")
    rb.check("canal: digital en catálogo", ~df["canal"].isin(DIGITAL_CHANNELS),
             "canal de campaña fuera de catálogo " + _quoted(clean["canal"]),
             applies=df["canal"].notna())

    decimal_column(rb, df, "inversion", minimum=0)

    conflicts = duplicate_rules(rb, df, clean, columns, ["id_campana"])
    return _split(original, df, columns, rb, conflicts)


def transform_operaciones(
        records: list[dict],
        columns: list[str],
        clientes: pd.DataFrame | None,
        productos: pd.DataFrame | None,
        campanas: pd.DataFrame | None
) -> QualityResult:
    """
    clientes, productos y campanas son los DataFrames VÁLIDOS de esas fuentes,
    o None si la fuente no se pudo extraer.
    """
    original, clean, df = _prepare(records, columns)
    rb = RuleBook(df.index)

    # Claves
    integer_column(rb, df, "id_operacion")
    integer_column(rb, df, "id_cliente")
    integer_column(rb, df, "id_producto")

    # Fecha
    require(rb, df, "fecha")
    df["fecha"], invalid_date = to_date(df["fecha"])
    rb.check("fecha: AAAA-MM-DD válida", invalid_date,
             "fecha inválida " + _quoted(clean["fecha"]))

    # Números
    integer_column(rb, df, "cantidad", strictly_positive=True)
    decimal_column(rb, df, "precio_unitario", minimum=0)
    decimal_column(rb, df, "descuento_pct", minimum=0, maximum=1)
    decimal_column(rb, df, "ingreso_neto", minimum=0)
    decimal_column(rb, df, "costo_directo", minimum=0)

    # Texto
    df["canal"] = df["canal"].str.lower()
    df["dispositivo"] = df["dispositivo"].str.lower()
    category_column(rb, df, "canal", ALL_CHANNELS)
    category_column(rb, df, "dispositivo", ALL_DEVICES)
    require(rb, df, "id_campana")

    # Coherencia del importe (diccionario: ingreso_neto = cantidad × precio_unitario × (1 − descuento_pct))
    amounts = df[["cantidad", "precio_unitario", "descuento_pct", "ingreso_neto"]]
    has_amounts = _as_bool(amounts.notna().all(axis=1))
    expected = (
        df["cantidad"].astype("float64") * df["precio_unitario"] * (1 - df["descuento_pct"])
    ).round(2)
    rb.check("ingreso_neto: coherente con cantidad, precio y descuento",
             (expected - df["ingreso_neto"]).abs() > 0.011,
             "ingreso_neto no coincide con cantidad × precio_unitario × (1 − descuento_pct) "
             "(esperado " + expected.round(2).astype(str) + ")",
             applies=has_amounts)

    # Canal directo: no aplica + SIN_CAMPANA
    is_direct = _as_bool(df["canal"] == DIRECT_CHANNEL)
    is_digital = _as_bool(df["canal"].isin(DIGITAL_CHANNELS))
    rb.check("directo: dispositivo = no aplica", df["dispositivo"] != NOT_APPLICABLE_DEVICE,
             "canal directo con dispositivo distinto de 'no aplica' " + _quoted(clean["dispositivo"]),
             applies=is_direct)
    rb.check("directo: id_campana = SIN_CAMPANA", df["id_campana"] != NO_CAMPAIGN,
             "canal directo con id_campana distinto de SIN_CAMPANA " + _quoted(clean["id_campana"]),
             applies=is_direct)

    # Canal digital: dispositivo digital y campaña válida del mismo canal y periodo
    rb.check("digital: dispositivo escritorio, movil o tableta", ~df["dispositivo"].isin(DIGITAL_DEVICES),
             "venta digital con dispositivo no digital " + _quoted(clean["dispositivo"]),
             applies=is_digital & _as_bool(df["dispositivo"].notna()))
    digital_with_campaign = is_digital & _as_bool(df["id_campana"].notna())
    reference_rule(rb, df["id_campana"], None if campanas is None else campanas["id_campana"],
                   "digital: id_campana existe en campañas", "campañas", digital_with_campaign)

    if campanas is not None:
        catalog = campanas.set_index("id_campana")
        campaign_channel = df["id_campana"].map(catalog["canal"])
        campaign_period = df["id_campana"].map(catalog["periodo"])
        found = digital_with_campaign & _as_bool(campaign_channel.notna())
        rb.check("digital: canal coincide con la campaña", df["canal"] != campaign_channel,
                 "canal distinto al de la campaña (" + campaign_channel.astype(str) + ")",
                 applies=found)
        sale_period = df["fecha"].dt.strftime("%Y-%m")
        rb.check("digital: mes de la fecha coincide con el periodo de la campaña",
                 sale_period != campaign_period,
                 "fecha fuera del periodo de la campaña (" + campaign_period.astype(str) + ")",
                 applies=found & _as_bool(df["fecha"].notna()))

    # Referencias a catálogos válidos
    reference_rule(rb, df["id_cliente"], None if clientes is None else clientes["id_cliente"],
                   "id_cliente: existe en clientes", "clientes", df["id_cliente"].notna())
    reference_rule(rb, df["id_producto"], None if productos is None else productos["id_producto"],
                   "id_producto: existe en productos", "productos", df["id_producto"].notna())

    conflicts = duplicate_rules(rb, df, clean, columns, ["id_operacion"])
    return _split(original, df, columns, rb, conflicts)


def transform_trafico_web(
        records: list[dict],
        columns: list[str],
        key_columns: list[str],
        campanas: pd.DataFrame | None
) -> QualityResult:
    original, clean, df = _prepare(records, columns)
    rb = RuleBook(df.index)

    # Periodo y campaña
    require(rb, df, "periodo")
    df["periodo"], invalid_period = to_period(df["periodo"])
    rb.check("periodo: AAAA-MM válido", invalid_period,
             "periodo inválido " + _quoted(clean["periodo"]))
    require(rb, df, "id_campana")

    # Categorías
    df["canal"] = df["canal"].str.lower()
    df["dispositivo"] = df["dispositivo"].str.lower()
    require(rb, df, "canal")
    rb.check("canal: digital en catálogo", ~df["canal"].isin(DIGITAL_CHANNELS),
             "canal de tráfico fuera de catálogo digital " + _quoted(clean["canal"]),
             applies=df["canal"].notna())
    category_column(rb, df, "dispositivo", DIGITAL_DEVICES)
    category_column(rb, df, "grupo_edad", AGE_GROUPS)
    category_column(rb, df, "genero", GENDERS)

    # Conteos
    for column in ["sesiones", "sesiones_con_compra", "sesiones_rebote", "duracion_total_seg"]:
        integer_column(rb, df, column, minimum=0)

    both = _as_bool(df["sesiones"].notna() & df["sesiones_con_compra"].notna())
    rb.check("sesiones_con_compra <= sesiones", df["sesiones_con_compra"] > df["sesiones"],
             "sesiones_con_compra mayor que sesiones", applies=both)
    both = _as_bool(df["sesiones"].notna() & df["sesiones_rebote"].notna())
    rb.check("sesiones_rebote <= sesiones", df["sesiones_rebote"] > df["sesiones"],
             "sesiones_rebote mayor que sesiones", applies=both)

    # Referencia y coherencia con campañas válidas
    with_campaign = _as_bool(df["id_campana"].notna())
    reference_rule(rb, df["id_campana"], None if campanas is None else campanas["id_campana"],
                   "id_campana: existe en campañas", "campañas", with_campaign)
    if campanas is not None:
        catalog = campanas.set_index("id_campana")
        campaign_channel = df["id_campana"].map(catalog["canal"])
        campaign_period = df["id_campana"].map(catalog["periodo"])
        found = with_campaign & _as_bool(campaign_channel.notna())
        rb.check("canal coincide con la campaña", df["canal"] != campaign_channel,
                 "canal distinto al de la campaña (" + campaign_channel.astype(str) + ")",
                 applies=found)
        rb.check("periodo coincide con la campaña", df["periodo"] != campaign_period,
                 "periodo distinto al de la campaña (" + campaign_period.astype(str) + ")",
                 applies=found & _as_bool(df["periodo"].notna()))

    conflicts = duplicate_rules(rb, df, clean, columns, key_columns)
    return _split(original, df, columns, rb, conflicts)
