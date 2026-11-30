"""Reglas del negocio. Las usan igual el API JSON y las páginas HTML."""
import re
import unicodedata
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlmodel import Session, func, select

from app import dataset
from app.models import (
    Categoria,
    CategoriaIn,
    CategoriaOut,
    CategoriaUpdate,
    Estado,
    Nivel,
    Revision,
    RevisionIn,
    RevisionOut,
    Senal,
    SenalIn,
    SenalOut,
    SenalUpdate,
    local,
)

UPLOADS = Path(__file__).resolve().parent / "static" / "uploads"
TIPOS_IMAGEN = {b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg", b"RIFF": ".webp"}
MAX_BYTES = 2 * 1024 * 1024


def sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


# ---------- Multimedia ----------
async def guardar_imagen(archivo: UploadFile | None) -> str | None:
    """Valida tipo (por contenido, no por nombre) y tamaño. Devuelve la ruta pública."""
    if archivo is None or not archivo.filename:
        return None
    datos = await archivo.read()
    if len(datos) > MAX_BYTES:
        raise HTTPException(422, "La imagen pesa más de 2 MB.")
    ext = next((e for firma, e in TIPOS_IMAGEN.items() if datos.startswith(firma)), None)
    if ext is None or (ext == ".webp" and datos[8:12] != b"WEBP"):
        raise HTTPException(422, "La imagen debe ser PNG, JPG o WEBP.")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    nombre = f"{uuid.uuid4().hex}{ext}"
    (UPLOADS / nombre).write_bytes(datos)
    return f"/static/uploads/{nombre}"


# ---------- Categorías ----------
def categoria_out(c: Categoria) -> CategoriaOut:
    activas = sum(1 for s in c.senales if s.estado == Estado.activo)
    return CategoriaOut(**c.model_dump(exclude={"senales"}), total_senales=activas)


def obtener_categoria(s: Session, cid: int) -> Categoria:
    c = s.get(Categoria, cid)
    if not c:
        raise HTTPException(404, f"La categoría {cid} no existe.")
    return c


def listar_categorias(s: Session, estado: Estado = Estado.activo, q: str = "") -> list[Categoria]:
    filas = list(s.exec(select(Categoria).where(Categoria.estado == estado).order_by(Categoria.id)))
    if q:
        nq = sin_tildes(q)
        filas = [c for c in filas if nq in sin_tildes(c.titulo) or nq in sin_tildes(c.descripcion)]
    return filas


def _titulo_unico(s: Session, titulo: str, excepto: int | None = None):
    otra = s.exec(select(Categoria).where(func.lower(Categoria.titulo) == titulo.lower())).first()
    if otra and otra.id != excepto:
        raise HTTPException(409, f"Ya existe una categoría llamada «{titulo}».")


def crear_categoria(s: Session, datos: CategoriaIn, imagen: str | None = None) -> Categoria:
    _titulo_unico(s, datos.titulo)
    c = Categoria(**datos.model_dump(), imagen=imagen)
    s.add(c); s.commit(); s.refresh(c)
    return c


def editar_categoria(s: Session, cid: int, datos: CategoriaUpdate, imagen: str | None = None) -> Categoria:
    c = obtener_categoria(s, cid)
    if c.estado == Estado.inactivo:
        raise HTTPException(409, "No se puede editar una categoría inactiva. Restáurala primero.")
    cambios = datos.model_dump(exclude_unset=True, exclude_none=True)
    if "titulo" in cambios:
        _titulo_unico(s, cambios["titulo"], excepto=cid)
    for k, v in cambios.items():
        setattr(c, k, v)
    if imagen:
        c.imagen = imagen
    s.add(c); s.commit(); s.refresh(c)
    return c


def eliminar_categoria(s: Session, cid: int) -> Categoria:
    c = obtener_categoria(s, cid)
    if any(x.estado == Estado.activo for x in c.senales):
        raise HTTPException(409, "No se puede eliminar: la categoría todavía tiene señales activas.")
    c.estado = Estado.inactivo
    s.add(c); s.commit(); s.refresh(c)
    return c


def restaurar_categoria(s: Session, cid: int) -> Categoria:
    c = obtener_categoria(s, cid)
    c.estado = Estado.activo
    s.add(c); s.commit(); s.refresh(c)
    return c


# ---------- Señales ----------
def senal_out(x: Senal) -> SenalOut:
    return SenalOut(id=x.id, texto=x.texto, urgente=x.urgente, categoria_id=x.categoria_id,
                    categoria=x.categoria.titulo if x.categoria else "", imagen=x.imagen,
                    variable_dataset=x.variable_dataset, estado=x.estado,
                    hallazgo=dataset.hallazgo(x.variable_dataset))


def obtener_senal(s: Session, sid: str) -> Senal:
    x = s.get(Senal, sid)
    if not x:
        raise HTTPException(404, f"La señal «{sid}» no existe.")
    return x


def listar_senales(s: Session, estado: Estado = Estado.activo, q: str = "", categoria_id: int | None = None,
                   urgente: bool | None = None) -> list[Senal]:
    stmt = select(Senal).where(Senal.estado == estado)
    if categoria_id:
        stmt = stmt.where(Senal.categoria_id == categoria_id)
    if urgente is not None:
        stmt = stmt.where(Senal.urgente == urgente)
    filas = list(s.exec(stmt.order_by(Senal.categoria_id, Senal.texto)))
    if q:
        nq = sin_tildes(q)
        filas = [x for x in filas if nq in sin_tildes(x.texto) or nq in x.id]
    return filas


def _categoria_activa(s: Session, cid: int):
    c = s.get(Categoria, cid)
    if not c or c.estado != Estado.activo:
        raise HTTPException(409, "La señal debe pertenecer a una categoría activa.")


def crear_senal(s: Session, datos: SenalIn, imagen: str | None = None) -> Senal:
    if s.get(Senal, datos.id):
        raise HTTPException(409, f"Ya existe una señal con el id «{datos.id}».")
    _categoria_activa(s, datos.categoria_id)
    x = Senal(**datos.model_dump(), imagen=imagen)
    s.add(x); s.commit(); s.refresh(x)
    return x


def editar_senal(s: Session, sid: str, datos: SenalUpdate, imagen: str | None = None) -> Senal:
    x = obtener_senal(s, sid)
    if x.estado == Estado.inactivo:
        raise HTTPException(409, "No se puede editar una señal inactiva. Restáurala primero.")
    cambios = datos.model_dump(exclude_unset=True)
    if cambios.get("categoria_id"):
        _categoria_activa(s, cambios["categoria_id"])
    for k, v in cambios.items():
        if v is not None or k == "variable_dataset":
            setattr(x, k, v)
    if imagen:
        x.imagen = imagen
    s.add(x); s.commit(); s.refresh(x)
    return x


def cambiar_estado_senal(s: Session, sid: str, estado: Estado) -> Senal:
    x = obtener_senal(s, sid)
    if estado == Estado.activo:
        _categoria_activa(s, x.categoria_id)
    x.estado = estado
    s.add(x); s.commit(); s.refresh(x)
    return x


# ---------- Revisiones ----------
MENSAJES = {
    Nivel.urgente: "Busca atención médica de inmediato.",
    Nivel.consulta: "Comenta estas señales con tu médico pronto.",
    Nivel.ninguno: "Sin señales marcadas. Mantén tus controles.",
}


def revision_out(r: Revision) -> RevisionOut:
    return RevisionOut(id=r.id, fecha=local(r.fecha), nivel=r.nivel, mensaje=r.mensaje, nota=r.nota,
                       estado=r.estado, senales=[x.id for x in r.senales])


def obtener_revision(s: Session, rid: int) -> Revision:
    r = s.get(Revision, rid)
    if not r:
        raise HTTPException(404, f"La revisión {rid} no existe.")
    return r


def _evaluar(r: Revision, senales: list[Senal]):
    """Regla: si alguna señal marcada es urgente, gana 'urgente'."""
    r.nivel = Nivel.urgente if any(x.urgente for x in senales) else Nivel.consulta if senales else Nivel.ninguno
    r.mensaje = MENSAJES[r.nivel]


def _senales_validas(s: Session, ids: list[str]) -> list[Senal]:
    ids = list(dict.fromkeys(ids))
    encontradas = [s.get(Senal, i) for i in ids]
    malas = [i for i, x in zip(ids, encontradas) if not x or x.estado != Estado.activo]
    if malas:
        raise HTTPException(422, f"Señales inexistentes o inactivas: {', '.join(malas)}.")
    return encontradas


def crear_revision(s: Session, datos: RevisionIn) -> Revision:
    senales = _senales_validas(s, datos.senales)
    r = Revision(nota=datos.nota, senales=senales)
    _evaluar(r, senales)
    s.add(r); s.commit(); s.refresh(r)
    return r


def editar_revision(s: Session, rid: int, datos: RevisionIn) -> Revision:
    r = obtener_revision(s, rid)
    if r.estado == Estado.inactivo:
        raise HTTPException(409, "No se puede editar una revisión inactiva.")
    senales = _senales_validas(s, datos.senales)
    r.senales = senales
    r.nota = datos.nota
    _evaluar(r, senales)
    s.add(r); s.commit(); s.refresh(r)
    return r


def cambiar_estado_revision(s: Session, rid: int, estado: Estado) -> Revision:
    r = obtener_revision(s, rid)
    r.estado = estado
    s.add(r); s.commit(); s.refresh(r)
    return r


def listar_revisiones(s: Session, estado: Estado = Estado.activo, nivel: Nivel | None = None,
                      q: str = "") -> list[Revision]:
    stmt = select(Revision).where(Revision.estado == estado)
    if nivel:
        stmt = stmt.where(Revision.nivel == nivel)
    filas = list(s.exec(stmt.order_by(Revision.fecha.desc())))
    if q:
        nq = sin_tildes(q)
        filas = [r for r in filas if nq in sin_tildes(r.nota) or any(nq in sin_tildes(x.texto) for x in r.senales)]
    return filas


# ---------- Estadísticas (dashboard) ----------
def estadisticas(s: Session) -> dict:
    revs = listar_revisiones(s)
    por_nivel = {n.value: sum(1 for r in revs if r.nivel == n) for n in Nivel}
    conteo: dict[str, int] = {}
    for r in revs:
        for x in r.senales:
            conteo[x.texto] = conteo.get(x.texto, 0) + 1
    top = sorted(conteo.items(), key=lambda kv: -kv[1])[:6]
    por_dia: dict[str, int] = {}
    for r in sorted(revs, key=lambda r: local(r.fecha)):
        k = local(r.fecha).strftime("%Y-%m-%d")
        por_dia[k] = por_dia.get(k, 0) + 1
    total = len(revs)
    return {
        "total_revisiones": total,
        "total_senales": len(listar_senales(s)),
        "total_categorias": len(listar_categorias(s)),
        "pct_urgente": round(100 * por_nivel["urgente"] / total, 1) if total else 0.0,
        "por_nivel": por_nivel,
        "senales_mas_marcadas": [{"senal": k, "veces": v} for k, v in top],
        "por_dia": _acumulado(por_dia),
        "dataset": {"resumen": dataset.resumen(), "comparacion": dataset.todas()},
    }


def _acumulado(por_dia: dict[str, int]) -> list[dict]:
    total, out = 0, []
    for dia, n in por_dia.items():
        total += n
        out.append({"dia": dia, "revisiones": n, "acumulado": total})
    return out


def slug(texto: str) -> str:
    return re.sub(r"[^a-z]+", "_", sin_tildes(texto)).strip("_")[:40]
