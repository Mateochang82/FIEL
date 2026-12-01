"""Inicio y cierre de sesión.

Base de datos: seguridad.fn_iniciar_sesion, seguridad.fn_usuario_de_sesion y
seguridad.fn_cerrar_sesion (tablas seguridad.usuario y seguridad.sesion).
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response

from ..config import COOKIE_SEGURA, COOKIE_SESION
from ..db import token_de_sesion, transaccion
from ..esquemas import Credenciales

router = APIRouter(prefix="/api/sesion", tags=["Sesión"])


@router.post("", summary="Iniciar sesión")
def iniciar_sesion(datos: Credenciales, respuesta: Response):
    """Compara la clave con el hash bcrypt **dentro de la base** y abre una sesión.

    Devuelve un token aleatorio de 256 bits. La base guarda solo su SHA-256.
    El navegador lo recibe además en una cookie `HttpOnly` (el JavaScript de la página no la puede leer).
    """
    with transaccion() as t:
        fila = t.uno("SELECT * FROM seguridad.fn_iniciar_sesion(%s, %s)", (datos.usuario, datos.clave))
    # El 401 se lanza DESPUÉS de cerrar la transacción: así el conteo de intentos fallidos queda guardado.
    if fila is None:
        raise HTTPException(401, "Usuario o clave incorrectos, o la cuenta está inactiva o bloqueada.")

    token = fila.pop("token")
    duracion = int((fila["expira_en"] - datetime.now(timezone.utc)).total_seconds())
    respuesta.set_cookie(COOKIE_SESION, token, max_age=duracion, path="/",
                         httponly=True, samesite="strict", secure=COOKIE_SEGURA)
    return {"token": token, "usuario": fila}


@router.get("", summary="Quién soy")
def sesion_actual(token: str | None = Depends(token_de_sesion)):
    """Devuelve el usuario de la sesión, su rol y su nivel. Responde 401 si no hay sesión válida."""
    with transaccion(token, nivel=1) as t:
        return t.usuario


@router.delete("", summary="Cerrar sesión")
def cerrar_sesion(respuesta: Response, token: str | None = Depends(token_de_sesion)):
    """Borra la sesión en la base: el token deja de servir de inmediato."""
    with transaccion() as t:
        fila = t.uno("SELECT seguridad.fn_cerrar_sesion(%s) AS cerrada", (token,))
    respuesta.delete_cookie(COOKIE_SESION, path="/")
    return fila
