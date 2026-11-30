"""Renal COIL API: FastAPI + SQLModel + Jinja2."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import semilla
from app.db import crear_tablas, engine
from app.routers import api, web

APP_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI):
    crear_tablas()
    with Session(engine) as s:
        semilla.cargar(s)
    yield


app = FastAPI(
    title="Renal COIL API",
    description="Señales de alerta renal en personas con diabetes. Proyecto COIL · Universidad Católica de Colombia. "
                "Educativo: no diagnostica.",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
app.include_router(api.router)
app.include_router(web.router)


def quiere_html(request: Request) -> bool:
    """Responde según el cliente: HTML al navegador, JSON a /api y a clientes que piden JSON."""
    if request.url.path.startswith("/api"):
        return False
    return "text/html" in request.headers.get("accept", "")


TITULOS = {404: "No encontramos esa página", 409: "No se pudo completar", 422: "Datos no válidos",
           500: "Algo salió mal"}


def _respuesta(request: Request, status: int, detalle):
    if quiere_html(request):
        return web.render(request, "error.html", status, codigo=status,
                          titulo=TITULOS.get(status, "Error"), detalle=detalle)
    return JSONResponse({"detail": detalle}, status_code=status)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detalle = exc.detail if exc.status_code != 404 or isinstance(exc, HTTPException) else "La ruta no existe."
    if exc.detail == "Not Found":
        detalle = "La ruta no existe."
    return _respuesta(request, exc.status_code, detalle)


@app.exception_handler(RequestValidationError)
async def validacion_error(request: Request, exc: RequestValidationError):
    detalle = [{"campo": ".".join(str(x) for x in e["loc"][1:]), "mensaje": e["msg"]} for e in exc.errors()]
    if quiere_html(request):
        detalle = "; ".join(f"{d['campo']}: {d['mensaje']}" for d in detalle)
    return _respuesta(request, 422, detalle)


@app.exception_handler(Exception)
async def error_general(request: Request, exc: Exception):
    return _respuesta(request, 500, "Error interno. El servidor sigue funcionando.")
