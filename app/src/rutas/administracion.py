"""Tablero, usuarios, auditoría y vista «Sistema».

Base de datos:
  tablero     vistas vw_indicadores, vw_mora_por_rango, vw_resumen_riesgo, vw_solicitudes_pendientes, vw_alertas
  usuarios    seguridad.usuario y seguridad.rol; seguridad.fn_crear_usuario y fn_cambiar_clave
  auditoría   vista seguridad.vw_auditoria (solo lectura)
  sistema     vistas vw_objetos_esquema, vw_diccionario_datos y vw_filas_por_tabla (catálogo en vivo)
"""
from fastapi import APIRouter, Depends, HTTPException

from ..config import MARCA
from ..db import token_de_sesion, transaccion
from ..esquemas import ClaveNueva, UsuarioCambios, UsuarioNuevo

router = APIRouter(prefix="/api")

_USUARIO = """
    SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo, u.rol, r.nivel, u.activo,
           u.intentos_fallidos, COALESCE(u.bloqueado_hasta > now(), FALSE) AS bloqueado,
           u.creado_en, u.ultimo_acceso
      FROM seguridad.usuario u
      JOIN seguridad.rol r ON r.codigo = u.rol
"""


# ---- Tablero --------------------------------------------------------------------------
@router.get("/tablero", tags=["Tablero"], summary="Indicadores del tablero")
def tablero(token: str | None = Depends(token_de_sesion)):
    """Todo lo que muestra la pantalla de inicio, leído de cinco vistas. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return {
            "indicadores": t.uno("SELECT * FROM vw_indicadores"),
            "mora_por_rango": t.todos("SELECT * FROM vw_mora_por_rango"),
            "resumen_riesgo": t.todos("SELECT * FROM vw_resumen_riesgo"),
            "pendientes": t.todos("SELECT * FROM vw_solicitudes_pendientes ORDER BY fecha_solicitud, id_solicitud"),
            "alertas": t.todos("SELECT * FROM vw_alertas WHERE estado = 'ABIERTA' ORDER BY creada_en DESC, id_alerta DESC LIMIT 8"),
        }


# ---- Usuarios y roles -----------------------------------------------------------------
@router.get("/roles", tags=["Usuarios"], summary="Roles y niveles")
def listar_roles(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return t.todos("SELECT codigo, nivel, descripcion FROM seguridad.rol ORDER BY nivel")


@router.get("/usuarios", tags=["Usuarios"], summary="Listar usuarios")
def listar_usuarios(token: str | None = Depends(token_de_sesion)):
    """Nunca devuelve la clave: el rol de la API no tiene permiso para leer `clave_hash`. Nivel 3."""
    with transaccion(token, nivel=3) as t:
        return t.todos(_USUARIO + " ORDER BY u.id_usuario")


@router.post("/usuarios", status_code=201, tags=["Usuarios"], summary="Crear usuario")
def crear_usuario(datos: UsuarioNuevo, token: str | None = Depends(token_de_sesion)):
    """`seguridad.fn_crear_usuario` cifra la clave con bcrypt dentro de la base. Nivel 3."""
    with transaccion(token, nivel=3) as t:
        fila = t.uno("SELECT seguridad.fn_crear_usuario(%s, %s, %s, %s) AS id_usuario",
                     (datos.nombre_usuario, datos.nombre_completo, datos.rol, datos.clave))
        return t.uno(_USUARIO + " WHERE u.id_usuario = %s", (fila["id_usuario"],))


@router.put("/usuarios/{id_usuario}", tags=["Usuarios"], summary="Editar, cambiar rol, activar o desactivar")
def editar_usuario(id_usuario: int, datos: UsuarioCambios, token: str | None = Depends(token_de_sesion)):
    """Un usuario desactivado no puede entrar y sus sesiones dejan de valer en el acto. Nivel 3."""
    with transaccion(token, nivel=3) as t:
        filas = t.ejecutar("UPDATE seguridad.usuario SET nombre_completo = %s, rol = upper(%s), activo = %s WHERE id_usuario = %s",
                           (datos.nombre_completo, datos.rol, datos.activo, id_usuario))
        if filas == 0:
            raise HTTPException(404, f"No existe el usuario {id_usuario}.")
        return t.uno(_USUARIO + " WHERE u.id_usuario = %s", (id_usuario,))


@router.delete("/usuarios/{id_usuario}", tags=["Usuarios"], summary="«Eliminar» usuario (lo desactiva)")
def desactivar_usuario(id_usuario: int, token: str | None = Depends(token_de_sesion)):
    """Los usuarios **no se borran**: se desactivan, para conservar la trazabilidad. Nivel 3.

    El rol de la API no tiene permiso DELETE sobre la tabla y, además, un trigger lo impide.
    """
    with transaccion(token, nivel=3) as t:
        filas = t.ejecutar("UPDATE seguridad.usuario SET activo = FALSE WHERE id_usuario = %s", (id_usuario,))
        if filas == 0:
            raise HTTPException(404, f"No existe el usuario {id_usuario}.")
        return {"eliminado": False, "desactivado": True,
                "mensaje": "Los usuarios no se borran: quedó desactivado y su historial se conserva.",
                "usuario": t.uno(_USUARIO + " WHERE u.id_usuario = %s", (id_usuario,))}


@router.post("/usuarios/{id_usuario}/clave", tags=["Usuarios"], summary="Cambiar la clave de un usuario")
def cambiar_clave(id_usuario: int, datos: ClaveNueva, token: str | None = Depends(token_de_sesion)):
    """`seguridad.fn_cambiar_clave`: guarda el nuevo hash bcrypt y cierra las sesiones del usuario. Nivel 3."""
    with transaccion(token, nivel=3) as t:
        t.uno("SELECT seguridad.fn_cambiar_clave(%s, %s)", (id_usuario, datos.clave))
        return {"clave_cambiada": True}


@router.post("/usuarios/{id_usuario}/desbloqueo", tags=["Usuarios"], summary="Desbloquear una cuenta")
def desbloquear(id_usuario: int, token: str | None = Depends(token_de_sesion)):
    """Quita el bloqueo por intentos fallidos. Nivel 3."""
    with transaccion(token, nivel=3) as t:
        filas = t.ejecutar("UPDATE seguridad.usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL WHERE id_usuario = %s",
                           (id_usuario,))
        if filas == 0:
            raise HTTPException(404, f"No existe el usuario {id_usuario}.")
        return t.uno(_USUARIO + " WHERE u.id_usuario = %s", (id_usuario,))


# ---- Auditoría ------------------------------------------------------------------------
@router.get("/auditoria", tags=["Auditoría"], summary="Bitácora de auditoría")
def auditoria(tabla: str | None = None, operacion: str | None = None, id_registro: str | None = None,
              limite: int = 100, token: str | None = Depends(token_de_sesion)):
    """Lee `seguridad.vw_auditoria`: qué cambió, antes y después, quién y cuándo. Nivel 3.

    La API solo puede leerla; un trigger impide modificarla o borrarla incluso al dueño.
    """
    with transaccion(token, nivel=3) as t:
        return t.todos("""
            SELECT * FROM seguridad.vw_auditoria
             WHERE (%(tabla)s::TEXT IS NULL OR tabla = lower(%(tabla)s))
               AND (%(operacion)s::TEXT IS NULL OR operacion = upper(%(operacion)s))
               AND (%(id_registro)s::TEXT IS NULL OR id_registro = %(id_registro)s)
             ORDER BY id_auditoria DESC
             LIMIT %(limite)s""",
            {"tabla": tabla, "operacion": operacion, "id_registro": id_registro, "limite": max(1, min(limite, 500))})


# ---- Sistema --------------------------------------------------------------------------
@router.get("/sistema/objetos", tags=["Sistema"], summary="Objetos del esquema, en vivo")
def objetos(tipo: str | None = None, token: str | None = Depends(token_de_sesion)):
    """Lee `vw_objetos_esquema`: el inventario sale del catálogo de PostgreSQL en el momento. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("""
            SELECT tipo, esquema, nombre, detalle, descripcion FROM vw_objetos_esquema
             WHERE (%(tipo)s::TEXT IS NULL OR tipo = upper(%(tipo)s))
             ORDER BY orden, esquema, nombre""", {"tipo": tipo})


@router.get("/sistema/resumen", tags=["Sistema"], summary="Motor, conexión y conteo de objetos")
def resumen(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return {
            "conexion": t.uno("""
                SELECT split_part(version(), ' on ', 1)   AS motor,
                       current_database()                 AS base,
                       session_user                       AS rol_de_la_api,
                       (SELECT rolsuper FROM pg_roles WHERE rolname = session_user) AS es_superusuario,
                       inet_server_addr()::TEXT           AS direccion_del_servidor,
                       inet_server_port()                 AS puerto_interno,
                       current_setting('TimeZone')        AS zona_horaria,
                       current_setting('server_encoding') AS codificacion,
                       now()                              AS hora_de_la_base"""),
            "conteo": t.todos("SELECT tipo, count(*) AS cantidad FROM vw_objetos_esquema GROUP BY tipo, orden ORDER BY orden"),
            "filas": t.todos("SELECT esquema, tabla, filas FROM vw_filas_por_tabla ORDER BY esquema, tabla"),
        }


@router.get("/sistema/diccionario", tags=["Sistema"], summary="Diccionario de datos, en vivo")
def diccionario(token: str | None = Depends(token_de_sesion)):
    """Lee `vw_diccionario_datos`: cada columna con su tipo, claves y descripción. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("SELECT * FROM vw_diccionario_datos ORDER BY esquema, tabla, posicion")


# ---- Público --------------------------------------------------------------------------
@router.get("/publico", tags=["Público"], summary="Nombre del producto y tamaño del esquema")
def publico():
    """Lo único que se puede consultar sin sesión: el nombre del producto y cuántos objetos tiene la base."""
    with transaccion() as t:
        conteo = t.todos("""
            SELECT tipo, count(*) AS cantidad FROM vw_objetos_esquema
             WHERE tipo IN ('TABLA', 'VISTA', 'FUNCION', 'PROCEDIMIENTO', 'TRIGGER')
             GROUP BY tipo, orden ORDER BY orden""")
    return {**MARCA, "objetos": {fila["tipo"].lower(): fila["cantidad"] for fila in conteo}}
