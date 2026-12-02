"""Punto de entrada de la aplicación (contenedor «app»).

Qué hace este archivo:
  · crea la aplicación FastAPI y registra las rutas de app/src/rutas/;
  · abre el grupo de conexiones a PostgreSQL al arrancar;
  · traduce los errores de la base a respuestas HTTP;
  · agrega las cabeceras de seguridad (CSP estricta) a todas las respuestas;
  · sirve la página web (app/web/) y la documentación de la API en /docs, todo local, sin CDN.

Dónde está cada cosa:
  rutas/sesion.py          /api/sesion                      iniciar y cerrar sesión
  rutas/clientes.py        /api/clientes                    CRUD de clientes
  rutas/catalogos.py       /api/sectores, productos, reglas, parametros
  rutas/solicitudes.py     /api/solicitudes                 radicar, evaluar, decidir, desembolsar
  rutas/creditos.py        /api/creditos, /api/mora, /api/alertas
  rutas/administracion.py  /api/tablero, usuarios, auditoria, sistema, publico
"""
from contextlib import asynccontextmanager
from html import escape

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException as HTTPExceptionBase

from .config import COOKIE_SESION, MARCA, WEB
from .db import JSONUtf8, pool, respuesta_de_error_bd, transaccion
from .rutas import administracion, catalogos, clientes, creditos, sesion, solicitudes


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    pool.open(wait=True, timeout=30)      # espera a que db acepte conexiones
    yield
    pool.close()


app = FastAPI(
    title=f"{MARCA['nombre']} · API de gestión de riesgo crediticio",
    version="1.0.0",
    description=(
        f"{MARCA['descripcion']}\n\n"
        "**Cómo probar aquí:** ejecuta `POST /api/sesion` con un usuario de demostración "
        "(están en `sql/usuarios_demo.csv`). El navegador guarda la sesión en una cookie y las demás "
        "rutas quedan habilitadas. También puedes pegar el token en el botón **Authorize**.\n\n"
        "**Niveles:** 1 = ANALISTA · 2 = APROBADOR · 3 = ADMIN. Sin sesión la API responde **401**; "
        "con un rol insuficiente, **403**. Esa decisión la toma la base de datos "
        "(`seguridad.fn_usuario_de_sesion`), no la API."
    ),
    default_response_class=JSONUtf8,      # todas las respuestas JSON declaran charset=utf-8
    docs_url=None,                        # /docs se sirve con archivos locales (más abajo), no desde un CDN
    redoc_url=None,
    lifespan=ciclo_de_vida,
    openapi_tags=[
        {"name": "Sesión", "description": "Inicio y cierre de sesión. Token aleatorio; la base guarda solo su SHA-256."},
        {"name": "Tablero", "description": "Indicadores leídos de las vistas."},
        {"name": "Clientes", "description": "CRUD completo de clientes."},
        {"name": "Solicitudes", "description": "Radicar, evaluar con reglas, decidir y desembolsar (procedimientos almacenados)."},
        {"name": "Créditos", "description": "Cartera, cuotas, pagos y corte de mora."},
        {"name": "Alertas", "description": "Avisos generados por triggers."},
        {"name": "Reglas de riesgo", "description": "Reglas parametrizables (nivel 3 para modificarlas)."},
        {"name": "Productos", "description": "Líneas de crédito."},
        {"name": "Sectores", "description": "Sectores económicos."},
        {"name": "Parámetros", "description": "Umbrales generales del sistema."},
        {"name": "Usuarios", "description": "Usuarios y roles (nivel 3)."},
        {"name": "Auditoría", "description": "Bitácora de cambios (nivel 3, solo lectura)."},
        {"name": "Sistema", "description": "Inventario en vivo de los objetos de la base."},
        {"name": "Público", "description": "Lo único disponible sin sesión."},
    ],
)

for modulo in (sesion, administracion, clientes, solicitudes, creditos, catalogos):
    app.include_router(modulo.router)


# ---------------------------------------------------------------------------------------
# Errores → respuestas JSON con un mensaje claro en español: {"detail": "..."}
# ---------------------------------------------------------------------------------------
@app.exception_handler(psycopg.Error)
async def error_de_base(_: Request, error: psycopg.Error):
    return respuesta_de_error_bd(error)


@app.exception_handler(PoolTimeout)
async def base_no_disponible(_: Request, __: PoolTimeout):
    return JSONUtf8(status_code=503, content={"detail": "La base de datos no responde."})


@app.exception_handler(RequestValidationError)
async def datos_invalidos(_: Request, error: RequestValidationError):
    mensajes = []
    for e in error.errors():
        campo = ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path")) or "cuerpo"
        tipo, contexto = e["type"], e.get("ctx", {})
        if tipo in ("missing", "string_type", "decimal_type", "int_type", "date_type", "bool_type"):
            mensajes.append(f"falta «{campo}»")
        elif tipo == "literal_error":
            mensajes.append(f"«{campo}» debe ser uno de: {contexto.get('expected', '')}")
        elif tipo in ("decimal_parsing", "int_parsing", "int_from_float", "float_parsing"):
            mensajes.append(f"«{campo}» debe ser un número")
        elif tipo.startswith("date"):
            mensajes.append(f"«{campo}» debe ser una fecha con formato AAAA-MM-DD")
        elif tipo == "bool_parsing":
            mensajes.append(f"«{campo}» debe ser verdadero o falso")
        elif tipo == "string_too_long":
            mensajes.append(f"«{campo}» admite máximo {contexto.get('max_length')} caracteres")
        elif tipo == "string_too_short":
            mensajes.append(f"«{campo}» necesita al menos {contexto.get('min_length')} caracteres")
        elif tipo == "json_invalid":
            mensajes.append("el cuerpo no es JSON válido")
        else:
            mensajes.append(f"«{campo}» tiene un valor inválido")
    return JSONUtf8(status_code=422, content={"detail": "Datos inválidos: " + "; ".join(mensajes) + "."})


@app.exception_handler(HTTPExceptionBase)
async def error_http(peticion: Request, error: HTTPExceptionBase):
    detalle = {"Not Found": "La ruta no existe.", "Method Not Allowed": "Método no permitido en esta ruta.",
               "There was an error parsing the body": "El cuerpo de la petición no es JSON válido en UTF-8."}.get(
        error.detail, error.detail)
    if error.status_code == 404 and not peticion.url.path.startswith("/api"):
        return HTMLResponse(_pagina("404.html"), status_code=404)
    return JSONUtf8(status_code=error.status_code, content={"detail": detalle})


# ---------------------------------------------------------------------------------------
# Cabeceras de seguridad en TODAS las respuestas
# ---------------------------------------------------------------------------------------
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
# Swagger UI dibuja con estilos en línea: solo para /docs se permite 'unsafe-inline' en estilos.
CSP_DOCS = CSP.replace("style-src 'self'", "style-src 'self' 'unsafe-inline'")


@app.middleware("http")
async def cabeceras_de_seguridad(peticion: Request, siguiente):
    respuesta = await siguiente(peticion)
    ruta = peticion.url.path
    respuesta.headers["Content-Security-Policy"] = CSP_DOCS if ruta == "/docs" else CSP
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    respuesta.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if ruta.startswith("/api") or ruta == "/health":
        respuesta.headers["Cache-Control"] = "no-store"          # los datos nunca se guardan en caché
    else:
        respuesta.headers.setdefault("Cache-Control", "no-cache")  # el navegador revalida cada archivo
    return respuesta


# ---------------------------------------------------------------------------------------
# Salud
# ---------------------------------------------------------------------------------------
@app.get("/health", tags=["Público"], summary="Salud de la aplicación y de la base")
def salud():
    """Responde 200 solo si la API logra consultar la base. Lo usa el healthcheck de Docker."""
    with transaccion() as t:
        fila = t.uno("SELECT current_database() AS base, now() AS hora")
    return {"estado": "ok", "api": "arriba", "base_de_datos": "conectada", **fila}


# ---------------------------------------------------------------------------------------
# Página web (archivos de app/web/). El nombre del producto se inserta al servir cada página.
# ---------------------------------------------------------------------------------------
def _marcadores() -> dict[str, str]:
    """Convierte app/marca.json en marcadores para las páginas: {{NOMBRE}}, {{LEMA}}, {{TITULAR}},
    {{PORQUE_1_TITULO}}, {{PORQUE_1_TEXTO}}… Así el nombre y los textos que juegan con él
    están en un solo archivo y ninguna página los escribe a mano."""
    marcadores = {}
    for clave, valor in MARCA.items():
        if isinstance(valor, str):
            marcadores[clave.upper()] = valor
        elif isinstance(valor, list):
            for i, elemento in enumerate(valor, start=1):
                for subclave, subvalor in elemento.items():
                    marcadores[f"{clave}_{i}_{subclave}".upper()] = str(subvalor)
    return {f"{{{{{clave}}}}}": escape(valor, quote=True) for clave, valor in marcadores.items()}


MARCADORES = _marcadores()


def _pagina(archivo: str) -> str:
    pagina = (WEB / archivo).read_text(encoding="utf-8")
    for marcador, valor in MARCADORES.items():
        pagina = pagina.replace(marcador, valor)
    return pagina


def _hay_sesion(peticion: Request) -> bool:
    """¿La cookie de la petición corresponde a una sesión válida? Lo responde la base."""
    token = peticion.cookies.get(COOKIE_SESION)
    if not token:
        return False
    try:
        with transaccion(token, nivel=1):
            return True
    except psycopg.Error:
        return False


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def portada():
    """Landing: pública."""
    return _pagina("index.html")


@app.get("/ingresar", response_class=HTMLResponse, include_in_schema=False)
def ingresar(peticion: Request):
    if _hay_sesion(peticion):
        return RedirectResponse("/plataforma", status_code=303)
    return HTMLResponse(_pagina("ingresar.html"))


@app.get("/plataforma", response_class=HTMLResponse, include_in_schema=False)
def plataforma(peticion: Request):
    """La plataforma NO es pública: sin sesión válida el servidor ni siquiera entrega la página."""
    if not _hay_sesion(peticion):
        return RedirectResponse("/ingresar", status_code=303)
    return HTMLResponse(_pagina("plataforma.html"))


@app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
def documentacion():
    """Swagger UI servido con archivos locales (app/web/vendor/): funciona sin internet."""
    return _pagina("docs.html")


for carpeta in ("css", "js", "img", "fonts", "vendor"):
    app.mount(f"/{carpeta}", StaticFiles(directory=WEB / carpeta), name=carpeta)
