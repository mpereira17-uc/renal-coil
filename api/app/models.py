"""Modelos de la base de datos y esquemas de entrada.

Categoria (1) ──< (N) Senal >──< (N) Revision   (la tabla RevisionSenal une señales y revisiones)
"""
import re
from datetime import datetime, timedelta, timezone
from enum import Enum

from pydantic import field_validator
from sqlmodel import Field, Relationship, SQLModel


class Estado(str, Enum):
    activo = "activo"
    inactivo = "inactivo"


class Nivel(str, Enum):
    ninguno = "ninguno"
    consulta = "consulta"
    urgente = "urgente"


BOGOTA = timezone(timedelta(hours=-5), "America/Bogota")


def ahora() -> datetime:
    return datetime.now(BOGOTA)


def local(dt: datetime) -> datetime:
    """Fecha en hora de Colombia (SQLite guarda en UTC sin zona)."""
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(BOGOTA)


VARIABLES_DATASET = {"al", "pe", "ane", "appet", "htn", "dm"}


def _id_valido(v):
    if not re.fullmatch(r"[a-z][a-z_]*", v or ""):
        raise ValueError("solo minúsculas y guion bajo, empezando por una letra")
    return v


def _variable_valida(v):
    if v not in (None, "") and v not in VARIABLES_DATASET:
        raise ValueError("variable del dataset no reconocida")
    return v or None


def _limpiar(v):
    return " ".join(v.split()) if isinstance(v, str) else v


# ---------- Tablas ----------
class RevisionSenal(SQLModel, table=True):
    revision_id: int | None = Field(default=None, foreign_key="revision.id", primary_key=True)
    senal_id: str | None = Field(default=None, foreign_key="senal.id", primary_key=True)


class Categoria(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    titulo: str = Field(index=True, unique=True, max_length=80)
    descripcion: str = Field(default="", max_length=200)
    imagen: str | None = None
    estado: Estado = Field(default=Estado.activo)
    senales: list["Senal"] = Relationship(back_populates="categoria")


class Senal(SQLModel, table=True):
    id: str = Field(primary_key=True, max_length=40)
    texto: str = Field(index=True, max_length=120)
    urgente: bool = False
    variable_dataset: str | None = Field(default=None, max_length=10)
    imagen: str | None = None
    estado: Estado = Field(default=Estado.activo)
    categoria_id: int = Field(foreign_key="categoria.id")
    categoria: Categoria | None = Relationship(back_populates="senales")
    revisiones: list["Revision"] = Relationship(back_populates="senales", link_model=RevisionSenal)


class Revision(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    fecha: datetime = Field(default_factory=ahora)
    nivel: Nivel = Field(default=Nivel.ninguno)
    mensaje: str = ""
    nota: str = Field(default="", max_length=300)
    estado: Estado = Field(default=Estado.activo)
    senales: list[Senal] = Relationship(back_populates="revisiones", link_model=RevisionSenal)


# ---------- Esquemas de entrada (validación) ----------
class CategoriaIn(SQLModel):
    titulo: str = Field(min_length=3, max_length=80)
    descripcion: str = Field(default="", max_length=200)

    @field_validator("titulo", "descripcion", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _limpiar(v)


class CategoriaUpdate(SQLModel):
    titulo: str | None = Field(default=None, min_length=3, max_length=80)
    descripcion: str | None = Field(default=None, max_length=200)

    @field_validator("titulo", "descripcion", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _limpiar(v)


class SenalIn(SQLModel):
    id: str = Field(min_length=3, max_length=40)
    texto: str = Field(min_length=5, max_length=120)
    categoria_id: int = Field(ge=1)
    urgente: bool = False
    variable_dataset: str | None = Field(default=None)

    @field_validator("texto", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _limpiar(v)

    @field_validator("id")
    @classmethod
    def validar_id(cls, v):
        return _id_valido(v)

    @field_validator("variable_dataset")
    @classmethod
    def validar_variable(cls, v):
        return _variable_valida(v)


class SenalUpdate(SQLModel):
    texto: str | None = Field(default=None, min_length=5, max_length=120)
    categoria_id: int | None = Field(default=None, ge=1)
    urgente: bool | None = None
    variable_dataset: str | None = Field(default=None)

    @field_validator("texto", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _limpiar(v)

    @field_validator("variable_dataset")
    @classmethod
    def validar_variable(cls, v):
        return _variable_valida(v)


class RevisionIn(SQLModel):
    senales: list[str] = Field(default_factory=list, max_length=20)
    nota: str = Field(default="", max_length=300)

    @field_validator("nota", mode="before")
    @classmethod
    def limpiar(cls, v):
        return _limpiar(v)


# ---------- Respuestas ----------
class CategoriaOut(SQLModel):
    id: int
    titulo: str
    descripcion: str
    imagen: str | None
    estado: Estado
    total_senales: int = 0


class SenalOut(SQLModel):
    id: str
    texto: str
    urgente: bool
    categoria_id: int
    categoria: str
    imagen: str | None
    variable_dataset: str | None
    estado: Estado
    hallazgo: str | None = None


class RevisionOut(SQLModel):
    id: int
    fecha: datetime
    nivel: Nivel
    mensaje: str
    nota: str
    estado: Estado
    senales: list[str]
