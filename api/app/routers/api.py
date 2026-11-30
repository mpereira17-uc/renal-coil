"""API JSON (/api). Responde a cualquier cliente: fetch, curl, Postman o /docs."""
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlmodel import Session

from app import dataset
from app import servicios as sv
from app.db import get_session
from app.models import (
    CategoriaIn,
    CategoriaOut,
    CategoriaUpdate,
    Estado,
    Nivel,
    RevisionIn,
    RevisionOut,
    SenalIn,
    SenalOut,
    SenalUpdate,
)

router = APIRouter(prefix="/api")
S = Depends(get_session)

# ---------- Categorías ----------
cat = APIRouter(prefix="/categorias", tags=["Categorías"])


@cat.get("/", response_model=list[CategoriaOut])
def listar_categorias(estado: Estado = Estado.activo, q: str = Query("", max_length=60), s: Session = S):
    return [sv.categoria_out(c) for c in sv.listar_categorias(s, estado, q)]


@cat.post("/", response_model=CategoriaOut, status_code=201)
def crear_categoria(datos: CategoriaIn, s: Session = S):
    return sv.categoria_out(sv.crear_categoria(s, datos))


@cat.get("/{cid}", response_model=CategoriaOut)
def ver_categoria(cid: int, s: Session = S):
    return sv.categoria_out(sv.obtener_categoria(s, cid))


@cat.put("/{cid}", response_model=CategoriaOut)
def editar_categoria(cid: int, datos: CategoriaUpdate, s: Session = S):
    return sv.categoria_out(sv.editar_categoria(s, cid, datos))


@cat.delete("/{cid}", response_model=CategoriaOut)
def eliminar_categoria(cid: int, s: Session = S):
    """Eliminación lógica: pasa a inactivo. 409 si aún tiene señales activas."""
    return sv.categoria_out(sv.eliminar_categoria(s, cid))


@cat.patch("/{cid}/restaurar", response_model=CategoriaOut)
def restaurar_categoria(cid: int, s: Session = S):
    return sv.categoria_out(sv.restaurar_categoria(s, cid))


@cat.post("/{cid}/imagen", response_model=CategoriaOut)
async def subir_imagen_categoria(cid: int, imagen: UploadFile = File(...), s: Session = S):
    ruta = await sv.guardar_imagen(imagen)
    return sv.categoria_out(sv.editar_categoria(s, cid, CategoriaUpdate(), ruta))


# ---------- Señales ----------
sen = APIRouter(prefix="/senales", tags=["Señales"])


@sen.get("/", response_model=list[SenalOut])
def listar_senales(estado: Estado = Estado.activo, q: str = Query("", max_length=60),
                   categoria_id: int | None = Query(None, ge=1), urgente: bool | None = None, s: Session = S):
    return [sv.senal_out(x) for x in sv.listar_senales(s, estado, q, categoria_id, urgente)]


@sen.post("/", response_model=SenalOut, status_code=201)
def crear_senal(datos: SenalIn, s: Session = S):
    return sv.senal_out(sv.crear_senal(s, datos))


@sen.get("/{sid}", response_model=SenalOut)
def ver_senal(sid: str, s: Session = S):
    return sv.senal_out(sv.obtener_senal(s, sid))


@sen.put("/{sid}", response_model=SenalOut)
def editar_senal(sid: str, datos: SenalUpdate, s: Session = S):
    return sv.senal_out(sv.editar_senal(s, sid, datos))


@sen.delete("/{sid}", response_model=SenalOut)
def eliminar_senal(sid: str, s: Session = S):
    return sv.senal_out(sv.cambiar_estado_senal(s, sid, Estado.inactivo))


@sen.patch("/{sid}/restaurar", response_model=SenalOut)
def restaurar_senal(sid: str, s: Session = S):
    return sv.senal_out(sv.cambiar_estado_senal(s, sid, Estado.activo))


@sen.post("/{sid}/imagen", response_model=SenalOut)
async def subir_imagen_senal(sid: str, imagen: UploadFile = File(...), s: Session = S):
    ruta = await sv.guardar_imagen(imagen)
    return sv.senal_out(sv.editar_senal(s, sid, SenalUpdate(), ruta))


# ---------- Revisiones ----------
rev = APIRouter(prefix="/revisiones", tags=["Revisiones"])


@rev.get("/", response_model=list[RevisionOut])
def listar_revisiones(estado: Estado = Estado.activo, nivel: Nivel | None = None,
                      q: str = Query("", max_length=60), s: Session = S):
    return [sv.revision_out(r) for r in sv.listar_revisiones(s, estado, nivel, q)]


@rev.post("/", response_model=RevisionOut, status_code=201)
def crear_revision(datos: RevisionIn, s: Session = S):
    """El servidor calcula el nivel: si hay una señal urgente, gana urgente."""
    return sv.revision_out(sv.crear_revision(s, datos))


@rev.get("/{rid}", response_model=RevisionOut)
def ver_revision(rid: int, s: Session = S):
    return sv.revision_out(sv.obtener_revision(s, rid))


@rev.put("/{rid}", response_model=RevisionOut)
def editar_revision(rid: int, datos: RevisionIn, s: Session = S):
    return sv.revision_out(sv.editar_revision(s, rid, datos))


@rev.delete("/{rid}", response_model=RevisionOut)
def eliminar_revision(rid: int, s: Session = S):
    return sv.revision_out(sv.cambiar_estado_revision(s, rid, Estado.inactivo))


@rev.patch("/{rid}/restaurar", response_model=RevisionOut)
def restaurar_revision(rid: int, s: Session = S):
    return sv.revision_out(sv.cambiar_estado_revision(s, rid, Estado.activo))


# ---------- Búsqueda, estadísticas y dataset ----------
extra = APIRouter(tags=["Búsqueda y reportes"])


@extra.get("/buscar")
def buscar(q: str = Query(..., min_length=2, max_length=60), s: Session = S):
    return {
        "q": q,
        "categorias": [sv.categoria_out(c) for c in sv.listar_categorias(s, q=q)],
        "senales": [sv.senal_out(x) for x in sv.listar_senales(s, q=q)],
        "revisiones": [sv.revision_out(r) for r in sv.listar_revisiones(s, q=q)],
    }


@extra.get("/estadisticas")
def estadisticas(s: Session = S):
    return sv.estadisticas(s)


@extra.get("/dataset")
def ver_dataset():
    return {"fuente": "UCI Chronic Kidney Disease (DOI 10.24432/C5G020, CC BY 4.0)",
            "resumen": dataset.resumen(), "comparacion": dataset.todas()}


for r in (cat, sen, rev, extra):
    router.include_router(r)
