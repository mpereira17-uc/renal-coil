"""Dataset externo: Chronic Kidney Disease (UCI Machine Learning Repository, 400 pacientes).

Fuente: Rubini, L., Soundarapandian, P. y Eswaran, P. (2015). Chronic Kidney Disease.
UCI Machine Learning Repository. https://doi.org/10.24432/C5G020 (licencia CC BY 4.0).
Copia usada: kidney_disease.csv (versión publicada en Kaggle, mansoordaku/ckdisease).

Se usa para enriquecer cada señal con un hallazgo: en qué porcentaje de pacientes
con enfermedad renal crónica (ERC) aparece, frente a quienes no la tienen.
"""
import csv
from functools import lru_cache
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "data" / "externo" / "kidney_disease.csv"

# variable del dataset -> (nombre legible, función que dice si el hallazgo está presente)
VARIABLES = {
    "al": ("Albúmina en orina (orina con espuma)", lambda v: _num(v) is not None and _num(v) > 0),
    "pe": ("Edema en pies (hinchazón)", lambda v: v == "yes"),
    "ane": ("Anemia (cansancio)", lambda v: v == "yes"),
    "appet": ("Apetito pobre", lambda v: v == "poor"),
    "htn": ("Hipertensión", lambda v: v == "yes"),
    "dm": ("Diabetes mellitus", lambda v: v == "yes"),
}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


@lru_cache
def filas() -> list[dict]:
    with RUTA.open(encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in fila.items()} for fila in csv.DictReader(f)]


def resumen() -> dict:
    datos = filas()
    ckd = [f for f in datos if f["classification"] == "ckd"]
    sin = [f for f in datos if f["classification"] == "notckd"]
    return {"total": len(datos), "con_erc": len(ckd), "sin_erc": len(sin)}


@lru_cache
def comparacion(variable: str) -> dict | None:
    """Porcentaje con el hallazgo presente entre pacientes con y sin ERC (sin contar vacíos)."""
    if variable not in VARIABLES:
        return None
    nombre, presente = VARIABLES[variable]
    out = {"variable": variable, "nombre": nombre}
    for grupo, clase in (("con_erc", "ckd"), ("sin_erc", "notckd")):
        validos = [f for f in filas() if f["classification"] == clase and f[variable] != ""]
        si = sum(1 for f in validos if presente(f[variable]))
        out[grupo] = round(100 * si / len(validos), 1) if validos else 0.0
    return out


def hallazgo(variable: str | None) -> str | None:
    c = comparacion(variable) if variable else None
    if not c:
        return None
    return (f"{c['nombre']}: presente en {c['con_erc']} % de los pacientes con ERC "
            f"y en {c['sin_erc']} % de los que no la tienen (dataset UCI, 400 pacientes).")


def todas() -> list[dict]:
    return [comparacion(v) for v in VARIABLES]


def diabetes_y_erc() -> dict:
    """Hallazgo general: cuántos pacientes con ERC tienen diabetes."""
    c = comparacion("dm")
    return {"con_erc": c["con_erc"], "sin_erc": c["sin_erc"]}
