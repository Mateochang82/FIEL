"""Acceso a la base de datos.

Tres ideas, y toda la API las repite:

1. UNA TRANSACCIÓN POR PETICIÓN. Cada ruta abre `with transaccion(...) as t:`. Si el bloque
   termina bien se hace COMMIT; si algo lanza un error se hace ROLLBACK de todo.
2. LA BASE DECIDE EL ACCESO. Lo primero que hace la transacción es llamar a
   seguridad.fn_usuario_de_sesion(token, nivel): la base responde quién es el usuario o
   lanza RC401 (sin sesión) o RC403 (rol insuficiente). La API no guarda sesiones ni roles.
3. CONSULTAS PARAMETRIZADAS. Los valores nunca se pegan en el texto del SQL: viajan aparte
   (los `%s`), así que no hay inyección de SQL.
"""
import logging
from contextlib import contextmanager

import psycopg
from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import BD, COOKIE_SESION

registro = logging.getLogger("uvicorn.error")


class JSONUtf8(JSONResponse):
    """JSON que declara su codificación. Sin «charset=utf-8», Windows PowerShell 5.1 muestra mal las tildes."""

    media_type = "application/json; charset=utf-8"

# Grupo de conexiones reutilizables hacia el contenedor db (se abre al arrancar la app).
pool = ConnectionPool(
    conninfo=make_conninfo(**BD, application_name="creditos-api"),
    min_size=1,
    max_size=10,
    kwargs={"row_factory": dict_row},     # cada fila llega como diccionario {columna: valor}
    open=False,
)

_bearer = HTTPBearer(auto_error=False, description="Token que devuelve POST /api/sesion")


def token_de_sesion(request: Request,
                    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str | None:
    """Token de la petición: cabecera `Authorization: Bearer …` (scripts) o cookie HttpOnly (navegador)."""
    if credenciales is not None:
        return credenciales.credentials
    return request.cookies.get(COOKIE_SESION)


class Transaccion:
    """Atajos para ejecutar SQL dentro de la transacción de la petición."""

    def __init__(self, conexion: psycopg.Connection, usuario: dict | None):
        self.conexion = conexion
        self.usuario = usuario            # fila de fn_usuario_de_sesion (o None en rutas públicas)

    @property
    def id_usuario(self) -> int:
        return self.usuario["id_usuario"]

    def todos(self, sql, parametros=None) -> list[dict]:
        return self.conexion.execute(sql, parametros).fetchall()

    def uno(self, sql, parametros=None) -> dict | None:
        return self.conexion.execute(sql, parametros).fetchone()

    def ejecutar(self, sql, parametros=None) -> int:
        return self.conexion.execute(sql, parametros).rowcount


@contextmanager
def transaccion(token: str | None = None, nivel: int | None = None):
    """Abre una transacción. Con `nivel`, primero le pregunta a la base si el token puede pasar."""
    with pool.connection() as conexion:           # COMMIT al salir bien; ROLLBACK si hay excepción
        usuario = None
        if nivel is not None:
            usuario = conexion.execute(
                "SELECT * FROM seguridad.fn_usuario_de_sesion(%s, %s)", (token, nivel)
            ).fetchone()
        yield Transaccion(conexion, usuario)


# ---------------------------------------------------------------------------------------
# Traducción de los errores de PostgreSQL a respuestas HTTP con un mensaje claro
# ---------------------------------------------------------------------------------------
_NOMBRES = {
    "solicitud_credito": "solicitudes de crédito", "evaluacion_riesgo": "evaluaciones de riesgo",
    "evaluacion_detalle": "evaluaciones de riesgo", "credito": "créditos", "cuota": "cuotas",
    "pago": "pagos", "pago_cuota": "pagos", "alerta": "alertas", "cliente": "clientes",
    "usuario": "usuarios", "auditoria": "la bitácora de auditoría", "sesion": "sesiones",
}
_UNICOS = {
    "uq_cliente_documento": "Ya existe un cliente con ese tipo y número de documento.",
    "ux_solicitud_en_tramite": "El cliente ya tiene una solicitud en trámite para ese producto.",
    "usuario_nombre_usuario_key": "Ese nombre de usuario ya existe.",
    "sector_economico_nombre_key": "Ya existe un sector con ese nombre.",
    "producto_credito_nombre_key": "Ya existe un producto con ese nombre.",
    "regla_riesgo_codigo_key": "Ya existe una regla con ese código.",
}


def respuesta_de_error_bd(error: psycopg.Error) -> JSONUtf8:
    """Convierte un error de la base en una respuesta JSON: {detail, sqlstate, restriccion}."""
    sqlstate = error.sqlstate or ""
    diag = error.diag
    restriccion = diag.constraint_name
    primario = diag.message_primary or str(error)

    if len(sqlstate) == 5 and sqlstate.startswith("RC") and sqlstate[2:].isdigit():
        # Errores propios del sistema: RC401, RC403, RC404, RC409, RC422 → mismo código HTTP.
        codigo, detalle = int(sqlstate[2:]), primario
    elif sqlstate == "23503":                     # clave foránea
        if primario.startswith("update or delete"):
            codigo = 409
            detalle = (f"No se puede eliminar: tiene historial en {_NOMBRES.get(diag.table_name, diag.table_name)}. "
                       f"La base lo impide con la clave foránea «{restriccion}» (ON DELETE RESTRICT). "
                       "Si ya no se usa, desactívalo.")
        else:
            codigo, detalle = 422, f"El registro relacionado no existe (clave foránea «{restriccion}»)."
    elif sqlstate == "23505":                     # único
        codigo = 409
        detalle = _UNICOS.get(restriccion, f"Ya existe un registro con esos datos (restricción «{restriccion}»).")
    elif sqlstate == "23514":                     # CHECK
        codigo, detalle = 422, f"Un dato no cumple una regla de la base (restricción «{restriccion}»)."
    elif sqlstate == "23502":                     # NOT NULL
        codigo, detalle = 422, f"Falta un dato obligatorio: «{diag.column_name}»."
    elif sqlstate.startswith("22"):               # dato con formato o tamaño inválido
        codigo, detalle = 422, f"Un dato tiene un formato o tamaño inválido: {primario}"
    elif sqlstate == "42501":                     # el rol de la API no tiene ese permiso
        codigo, detalle = 403, f"La base de datos no le permite esta operación al rol de la API: {primario}"
    elif sqlstate in ("40001", "40P01", "55P03"): # choque entre transacciones simultáneas
        codigo, detalle = 409, "Otra operación estaba cambiando los mismos datos. Vuelve a intentarlo."
    else:
        registro.error("Error de base de datos no previsto [%s]: %s", sqlstate, primario)
        codigo, detalle = 500, "Error interno de la base de datos."

    return JSONUtf8(status_code=codigo,
                    content={"detail": detalle, "sqlstate": sqlstate, "restriccion": restriccion})
