"""Carga datos iniciales coherentes si la base está vacía."""
import csv
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from app.models import BOGOTA, Categoria, Estado, Revision, Senal
from app.servicios import _evaluar

DIR = Path(__file__).resolve().parent.parent / "data" / "semilla"


def _leer(nombre):
    with (DIR / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cargar(session: Session) -> bool:
    if session.exec(select(Categoria)).first():
        return False
    for f in _leer("categorias.csv"):
        session.add(Categoria(id=int(f["id"]), titulo=f["titulo"], descripcion=f["descripcion"],
                              imagen=f["imagen"] or None, estado=Estado(f["estado"])))
    for f in _leer("senales.csv"):
        session.add(Senal(id=f["id"], texto=f["texto"], categoria_id=int(f["categoria_id"]),
                          urgente=f["urgente"] == "true", variable_dataset=f["variable_dataset"] or None,
                          estado=Estado(f["estado"])))
    session.commit()
    for f in _leer("revisiones.csv"):
        senales = [session.get(Senal, i) for i in f["senales"].split("|") if i]
        r = Revision(id=int(f["id"]), fecha=datetime.fromisoformat(f["fecha"]).replace(tzinfo=BOGOTA), nota=f["nota"],
                     estado=Estado(f["estado"]), senales=senales)
        _evaluar(r, senales)
        session.add(r)
    session.commit()
    return True
