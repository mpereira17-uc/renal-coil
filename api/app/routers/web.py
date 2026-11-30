"""Páginas HTML (Jinja2). Los formularios usan las mismas reglas del negocio que el API."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlmodel import Session

from app import dataset
from app import servicios as sv
from app.db import get_session
from app.models import CategoriaIn, CategoriaUpdate, Estado, Nivel, RevisionIn, SenalIn, SenalUpdate, local

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
templates.env.filters["fecha"] = lambda dt, fmt="%d/%m/%Y %H:%M": local(dt).strftime(fmt)
router = APIRouter(include_in_schema=False)
S = Depends(get_session)

NOMBRES = {"titulo": "Título", "descripcion": "Descripción", "id": "Identificador", "texto": "Texto",
           "categoria_id": "Categoría", "nota": "Nota", "senales": "Señales", "variable_dataset": "Variable"}


def errores(e: ValidationError) -> dict:
    out = {}
    for err in e.errors():
        campo = str(err["loc"][0]) if err["loc"] else "general"
        msg = err["msg"].replace("String should have at least", "Debe tener al menos") \
            .replace("String should have at most", "Debe tener como máximo") \
            .replace("characters", "caracteres").replace("String should match pattern", "Formato no válido:") \
            .replace("Input should be greater than or equal to", "Debe ser mayor o igual a")
        out[campo] = f"{NOMBRES.get(campo, campo)}: {msg}"
    return out


def render(request: Request, plantilla: str, status: int = 200, **ctx):
    return templates.TemplateResponse(request, plantilla, ctx, status_code=status)


def volver(url: str, msg: str):
    return RedirectResponse(f"{url}?ok={msg}", status_code=303)


async def _form(request: Request) -> tuple[dict, UploadFile | None]:
    f = await request.form()
    datos = {k: v for k, v in f.multi_items() if not hasattr(v, "filename")}
    archivo = f.get("imagen")
    return datos, archivo if hasattr(archivo, "filename") and archivo.filename else None


# ---------- Inicio y dashboard ----------
@router.get("/", response_class=HTMLResponse)
def inicio(request: Request, s: Session = S):
    return render(request, "inicio.html", est=sv.estadisticas(s),
                  categorias=[sv.categoria_out(c) for c in sv.listar_categorias(s)])


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, s: Session = S):
    return render(request, "dashboard.html", est=sv.estadisticas(s))


@router.get("/buscar", response_class=HTMLResponse)
def buscar(request: Request, q: str = "", s: Session = S):
    q = q.strip()[:60]
    res = None
    if len(q) >= 2:
        res = {"categorias": [sv.categoria_out(c) for c in sv.listar_categorias(s, q=q)],
               "senales": [sv.senal_out(x) for x in sv.listar_senales(s, q=q)],
               "revisiones": sv.listar_revisiones(s, q=q)}
    return render(request, "buscar.html", q=q, res=res)


# ---------- Categorías ----------
@router.get("/categorias", response_class=HTMLResponse)
def categorias(request: Request, estado: Estado = Estado.activo, q: str = "", s: Session = S):
    return render(request, "categorias.html", estado=estado.value, q=q,
                  items=[sv.categoria_out(c) for c in sv.listar_categorias(s, estado, q.strip())])


@router.get("/categorias/nueva", response_class=HTMLResponse)
def categoria_nueva(request: Request):
    return render(request, "categoria_form.html", item=None, datos={}, err={})


@router.post("/categorias/nueva", response_class=HTMLResponse)
async def categoria_crear(request: Request, s: Session = S):
    datos, archivo = await _form(request)
    try:
        c = sv.crear_categoria(s, CategoriaIn(**datos), await sv.guardar_imagen(archivo))
    except ValidationError as e:
        return render(request, "categoria_form.html", 422, item=None, datos=datos, err=errores(e))
    except HTTPException as e:
        return render(request, "categoria_form.html", e.status_code, item=None, datos=datos, err={"general": e.detail})
    return volver(f"/categorias/{c.id}", "Categoría creada")


@router.get("/categorias/{cid}", response_class=HTMLResponse)
def categoria_ver(request: Request, cid: int, s: Session = S):
    c = sv.obtener_categoria(s, cid)
    return render(request, "categoria.html", item=sv.categoria_out(c),
                  senales=[sv.senal_out(x) for x in c.senales if x.estado == Estado.activo])


@router.get("/categorias/{cid}/editar", response_class=HTMLResponse)
def categoria_editar(request: Request, cid: int, s: Session = S):
    c = sv.obtener_categoria(s, cid)
    return render(request, "categoria_form.html", item=c, datos=c.model_dump(), err={})


@router.post("/categorias/{cid}/editar", response_class=HTMLResponse)
async def categoria_guardar(request: Request, cid: int, s: Session = S):
    c = sv.obtener_categoria(s, cid)
    datos, archivo = await _form(request)
    try:
        sv.editar_categoria(s, cid, CategoriaUpdate(**datos), await sv.guardar_imagen(archivo))
    except ValidationError as e:
        return render(request, "categoria_form.html", 422, item=c, datos=datos, err=errores(e))
    except HTTPException as e:
        return render(request, "categoria_form.html", e.status_code, item=c, datos=datos, err={"general": e.detail})
    return volver(f"/categorias/{cid}", "Cambios guardados")


@router.post("/categorias/{cid}/eliminar")
def categoria_eliminar(cid: int, s: Session = S):
    sv.eliminar_categoria(s, cid)
    return volver("/categorias", "Categoría enviada al histórico")


@router.post("/categorias/{cid}/restaurar")
def categoria_restaurar(cid: int, s: Session = S):
    sv.restaurar_categoria(s, cid)
    return volver(f"/categorias/{cid}", "Categoría restaurada")


# ---------- Señales ----------
@router.get("/senales", response_class=HTMLResponse)
def senales(request: Request, estado: Estado = Estado.activo, q: str = "", categoria_id: int | None = None,
            urgente: str = "", s: Session = S):
    urg = {"si": True, "no": False}.get(urgente)
    return render(request, "senales.html", estado=estado.value, q=q, categoria_id=categoria_id, urgente=urgente,
                  categorias=sv.listar_categorias(s),
                  items=[sv.senal_out(x) for x in sv.listar_senales(s, estado, q.strip(), categoria_id, urg)])


def _ctx_senal(s: Session):
    return {"categorias": sv.listar_categorias(s), "variables": {k: v[0] for k, v in dataset.VARIABLES.items()}}


def _senal_datos(datos: dict) -> dict:
    d = dict(datos)
    d["urgente"] = d.get("urgente") == "on"
    d["variable_dataset"] = d.get("variable_dataset") or None
    return d


@router.get("/senales/nueva", response_class=HTMLResponse)
def senal_nueva(request: Request, categoria_id: int | None = None, s: Session = S):
    return render(request, "senal_form.html", item=None, datos={"categoria_id": categoria_id}, err={}, **_ctx_senal(s))


@router.post("/senales/nueva", response_class=HTMLResponse)
async def senal_crear(request: Request, s: Session = S):
    datos, archivo = await _form(request)
    try:
        x = sv.crear_senal(s, SenalIn(**_senal_datos(datos)), await sv.guardar_imagen(archivo))
    except ValidationError as e:
        return render(request, "senal_form.html", 422, item=None, datos=datos, err=errores(e), **_ctx_senal(s))
    except HTTPException as e:
        return render(request, "senal_form.html", e.status_code, item=None, datos=datos, err={"general": e.detail},
                      **_ctx_senal(s))
    return volver(f"/senales/{x.id}", "Señal creada")


@router.get("/senales/{sid}", response_class=HTMLResponse)
def senal_ver(request: Request, sid: str, s: Session = S):
    x = sv.obtener_senal(s, sid)
    return render(request, "senal.html", item=sv.senal_out(x),
                  comp=dataset.comparacion(x.variable_dataset) if x.variable_dataset else None,
                  veces=sum(1 for r in x.revisiones if r.estado == Estado.activo))


@router.get("/senales/{sid}/editar", response_class=HTMLResponse)
def senal_editar(request: Request, sid: str, s: Session = S):
    x = sv.obtener_senal(s, sid)
    return render(request, "senal_form.html", item=x, datos=x.model_dump(), err={}, **_ctx_senal(s))


@router.post("/senales/{sid}/editar", response_class=HTMLResponse)
async def senal_guardar(request: Request, sid: str, s: Session = S):
    x = sv.obtener_senal(s, sid)
    datos, archivo = await _form(request)
    d = _senal_datos(datos); d.pop("id", None)
    try:
        sv.editar_senal(s, sid, SenalUpdate(**d), await sv.guardar_imagen(archivo))
    except ValidationError as e:
        return render(request, "senal_form.html", 422, item=x, datos=datos, err=errores(e), **_ctx_senal(s))
    except HTTPException as e:
        return render(request, "senal_form.html", e.status_code, item=x, datos=datos, err={"general": e.detail},
                      **_ctx_senal(s))
    return volver(f"/senales/{sid}", "Cambios guardados")


@router.post("/senales/{sid}/eliminar")
def senal_eliminar(sid: str, s: Session = S):
    sv.cambiar_estado_senal(s, sid, Estado.inactivo)
    return volver("/senales", "Señal enviada al histórico")


@router.post("/senales/{sid}/restaurar")
def senal_restaurar(sid: str, s: Session = S):
    sv.cambiar_estado_senal(s, sid, Estado.activo)
    return volver(f"/senales/{sid}", "Señal restaurada")


# ---------- Revisiones ----------
@router.get("/revisiones", response_class=HTMLResponse)
def revisiones(request: Request, estado: Estado = Estado.activo, nivel: str = "", q: str = "", s: Session = S):
    niv = Nivel(nivel) if nivel in Nivel._value2member_map_ else None
    return render(request, "revisiones.html", estado=estado.value, nivel=nivel, q=q,
                  items=sv.listar_revisiones(s, estado, niv, q.strip()))


def _ctx_rev(s: Session):
    return {"categorias": [(c, [x for x in c.senales if x.estado == Estado.activo]) for c in sv.listar_categorias(s)]}


async def _rev_datos(request: Request) -> dict:
    f = await request.form()
    return {"senales": f.getlist("senales"), "nota": f.get("nota", "")}


@router.get("/revisiones/nueva", response_class=HTMLResponse)
def revision_nueva(request: Request, s: Session = S):
    return render(request, "revision_form.html", item=None, datos={"senales": [], "nota": ""}, err={}, **_ctx_rev(s))


@router.post("/revisiones/nueva", response_class=HTMLResponse)
async def revision_crear(request: Request, s: Session = S):
    datos = await _rev_datos(request)
    try:
        r = sv.crear_revision(s, RevisionIn(**datos))
    except ValidationError as e:
        return render(request, "revision_form.html", 422, item=None, datos=datos, err=errores(e), **_ctx_rev(s))
    except HTTPException as e:
        return render(request, "revision_form.html", e.status_code, item=None, datos=datos,
                      err={"general": e.detail}, **_ctx_rev(s))
    return volver(f"/revisiones/{r.id}", "Revisión guardada")


@router.get("/revisiones/{rid}", response_class=HTMLResponse)
def revision_ver(request: Request, rid: int, s: Session = S):
    r = sv.obtener_revision(s, rid)
    return render(request, "revision.html", item=r, senales=[sv.senal_out(x) for x in r.senales])


@router.get("/revisiones/{rid}/editar", response_class=HTMLResponse)
def revision_editar(request: Request, rid: int, s: Session = S):
    r = sv.obtener_revision(s, rid)
    return render(request, "revision_form.html", item=r, datos={"senales": [x.id for x in r.senales], "nota": r.nota},
                  err={}, **_ctx_rev(s))


@router.post("/revisiones/{rid}/editar", response_class=HTMLResponse)
async def revision_guardar(request: Request, rid: int, s: Session = S):
    r = sv.obtener_revision(s, rid)
    datos = await _rev_datos(request)
    try:
        sv.editar_revision(s, rid, RevisionIn(**datos))
    except ValidationError as e:
        return render(request, "revision_form.html", 422, item=r, datos=datos, err=errores(e), **_ctx_rev(s))
    except HTTPException as e:
        return render(request, "revision_form.html", e.status_code, item=r, datos=datos,
                      err={"general": e.detail}, **_ctx_rev(s))
    return volver(f"/revisiones/{rid}", "Cambios guardados")


@router.post("/revisiones/{rid}/eliminar")
def revision_eliminar(rid: int, s: Session = S):
    sv.cambiar_estado_revision(s, rid, Estado.inactivo)
    return volver("/revisiones", "Revisión enviada al histórico")


@router.post("/revisiones/{rid}/restaurar")
def revision_restaurar(rid: int, s: Session = S):
    sv.cambiar_estado_revision(s, rid, Estado.activo)
    return volver(f"/revisiones/{rid}", "Revisión restaurada")


@router.get("/acerca", response_class=HTMLResponse)
def acerca(request: Request):
    return render(request, "acerca.html", ds=dataset.resumen())
