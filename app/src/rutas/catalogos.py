"""Catálogos que administra el rol ADMIN: sectores, productos, reglas de riesgo y parámetros.

Base de datos: tablas sector_economico, producto_credito, regla_riesgo y parametro.
Leer exige nivel 1; crear, editar y eliminar exige nivel 3.
Si un registro ya se usó (por ejemplo, una regla que aparece en una evaluación), la base
impide eliminarlo con una clave foránea RESTRICT y la API responde 409: se desactiva.
"""
from fastapi import APIRouter, Depends, HTTPException

from ..db import token_de_sesion, transaccion
from ..esquemas import Producto, Regla, Sector, ValorParametro

router = APIRouter(prefix="/api")

# Variables que pueden medir las reglas. Cada una la calcula fn_valor_variable en la base
# (sql/02_functions.sql) y está en el CHECK de regla_riesgo.variable (sql/01_schema.sql).
VARIABLES = [
    {"codigo": "CUOTA_INGRESO_PCT",   "nombre": "Cuota / ingreso",          "unidad": "%",     "descripcion": "Porcentaje del ingreso mensual que se llevaría la cuota del crédito solicitado."},
    {"codigo": "COBERTURA_CUOTA",     "nombre": "Cobertura de la cuota",    "unidad": "veces", "descripcion": "Cuántas veces cabe la cuota nueva en la capacidad de pago. Menos de 1 = no le alcanza."},
    {"codigo": "ENDEUDAMIENTO_PCT",   "nombre": "Endeudamiento total",      "unidad": "%",     "descripcion": "Porcentaje del ingreso comprometido sumando los créditos vigentes y la cuota nueva."},
    {"codigo": "ANTIGUEDAD_MESES",    "nombre": "Antigüedad",               "unidad": "meses", "descripcion": "Meses de actividad laboral o de existencia de la empresa."},
    {"codigo": "RIESGO_SECTOR",       "nombre": "Riesgo del sector",        "unidad": "1 a 5", "descripcion": "Nivel de riesgo del sector económico del cliente."},
    {"codigo": "DIAS_MORA_MAX",       "nombre": "Días de mora",             "unidad": "días",  "descripcion": "Mayor número de días de mora entre los créditos vigentes del cliente."},
    {"codigo": "CREDITOS_VIGENTES",   "nombre": "Créditos vigentes",        "unidad": "",      "descripcion": "Cantidad de créditos vigentes del cliente."},
    {"codigo": "RECHAZOS_12M",        "nombre": "Rechazos en 12 meses",     "unidad": "",      "descripcion": "Solicitudes rechazadas al cliente en los últimos 12 meses."},
    {"codigo": "MONTO_INGRESO_VECES", "nombre": "Monto / ingreso",          "unidad": "veces", "descripcion": "Cuántos ingresos mensuales representa el monto solicitado."},
    {"codigo": "PLAZO_MESES",         "nombre": "Plazo",                    "unidad": "meses", "descripcion": "Plazo solicitado."},
]


def _guardar(t, tabla: str, clave: str, columnas: tuple, datos: dict, id_registro: int | None = None):
    """INSERT (sin id) o UPDATE (con id) de un catálogo. Los nombres de tabla y columnas son constantes del código."""
    if id_registro is None:
        return t.uno(f"INSERT INTO {tabla} ({', '.join(columnas)}) "
                     f"VALUES ({', '.join('%(' + c + ')s' for c in columnas)}) RETURNING *", datos)
    fila = t.uno(f"UPDATE {tabla} SET {', '.join(c + ' = %(' + c + ')s' for c in columnas)} "
                 f"WHERE {clave} = %(_id)s RETURNING *", datos | {"_id": id_registro})
    if fila is None:
        raise HTTPException(404, f"No existe el registro {id_registro}.")
    return fila


def _eliminar(t, tabla: str, clave: str, id_registro: int):
    fila = t.uno(f"DELETE FROM {tabla} WHERE {clave} = %s RETURNING *", (id_registro,))
    if fila is None:
        raise HTTPException(404, f"No existe el registro {id_registro}.")
    return {"eliminado": True, **fila}


# ---- Sectores -------------------------------------------------------------------------
_SECTOR = ("nombre", "riesgo_sector", "activo")


@router.get("/sectores", tags=["Sectores"], summary="Listar sectores")
def listar_sectores(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return t.todos("""SELECT s.*, (SELECT count(*) FROM cliente c WHERE c.id_sector = s.id_sector) AS clientes
                            FROM sector_economico s ORDER BY s.nombre""")


@router.post("/sectores", status_code=201, tags=["Sectores"], summary="Crear sector")
def crear_sector(datos: Sector, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "sector_economico", "id_sector", _SECTOR, datos.model_dump())


@router.put("/sectores/{id_sector}", tags=["Sectores"], summary="Editar sector")
def editar_sector(id_sector: int, datos: Sector, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "sector_economico", "id_sector", _SECTOR, datos.model_dump(), id_sector)


@router.delete("/sectores/{id_sector}", tags=["Sectores"], summary="Eliminar sector")
def eliminar_sector(id_sector: int, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _eliminar(t, "sector_economico", "id_sector", id_sector)


# ---- Productos ------------------------------------------------------------------------
_PRODUCTO = ("nombre", "descripcion", "tasa_mensual", "plazo_max_meses", "monto_min", "monto_max", "activo")


@router.get("/productos", tags=["Productos"], summary="Listar productos de crédito")
def listar_productos(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return t.todos("""SELECT p.*, (SELECT count(*) FROM solicitud_credito s WHERE s.id_producto = p.id_producto) AS solicitudes
                            FROM producto_credito p ORDER BY p.nombre""")


@router.post("/productos", status_code=201, tags=["Productos"], summary="Crear producto")
def crear_producto(datos: Producto, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "producto_credito", "id_producto", _PRODUCTO, datos.model_dump())


@router.put("/productos/{id_producto}", tags=["Productos"], summary="Editar producto")
def editar_producto(id_producto: int, datos: Producto, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "producto_credito", "id_producto", _PRODUCTO, datos.model_dump(), id_producto)


@router.delete("/productos/{id_producto}", tags=["Productos"], summary="Eliminar producto")
def eliminar_producto(id_producto: int, token: str | None = Depends(token_de_sesion)):
    """Si el producto tiene solicitudes, la clave foránea lo impide (409)."""
    with transaccion(token, nivel=3) as t:
        return _eliminar(t, "producto_credito", "id_producto", id_producto)


# ---- Reglas de riesgo -----------------------------------------------------------------
_REGLA = ("codigo", "nombre", "variable", "operador", "umbral", "puntos", "activa")


@router.get("/reglas", tags=["Reglas de riesgo"], summary="Listar reglas")
def listar_reglas(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return t.todos("""SELECT r.*, (SELECT count(*) FROM evaluacion_detalle d WHERE d.id_regla = r.id_regla) AS usos
                            FROM regla_riesgo r ORDER BY r.codigo""")


@router.get("/reglas/variables", tags=["Reglas de riesgo"], summary="Variables que puede medir una regla")
def listar_variables(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1):
        return VARIABLES


@router.post("/reglas", status_code=201, tags=["Reglas de riesgo"], summary="Crear regla")
def crear_regla(datos: Regla, token: str | None = Depends(token_de_sesion)):
    """Una regla nueva se aplica desde la siguiente evaluación. Las evaluaciones cerradas no cambian."""
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "regla_riesgo", "id_regla", _REGLA, datos.model_dump())


@router.put("/reglas/{id_regla}", tags=["Reglas de riesgo"], summary="Editar o desactivar regla")
def editar_regla(id_regla: int, datos: Regla, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=3) as t:
        return _guardar(t, "regla_riesgo", "id_regla", _REGLA, datos.model_dump(), id_regla)


@router.delete("/reglas/{id_regla}", tags=["Reglas de riesgo"], summary="Eliminar regla")
def eliminar_regla(id_regla: int, token: str | None = Depends(token_de_sesion)):
    """Si la regla ya se usó en una evaluación, la clave foránea lo impide (409): se desactiva."""
    with transaccion(token, nivel=3) as t:
        return _eliminar(t, "regla_riesgo", "id_regla", id_regla)


# ---- Parámetros -----------------------------------------------------------------------
@router.get("/parametros", tags=["Parámetros"], summary="Listar parámetros")
def listar_parametros(token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return t.todos("SELECT * FROM parametro ORDER BY clave")


@router.put("/parametros/{clave}", tags=["Parámetros"], summary="Cambiar el valor de un parámetro")
def cambiar_parametro(clave: str, datos: ValorParametro, token: str | None = Depends(token_de_sesion)):
    """El rol de la API solo tiene permiso para cambiar la columna `valor` (GRANT UPDATE (valor))."""
    with transaccion(token, nivel=3) as t:
        fila = t.uno("UPDATE parametro SET valor = %s WHERE clave = %s RETURNING *", (datos.valor, clave.upper()))
        if fila is None:
            raise HTTPException(404, f"No existe el parámetro {clave}.")
        return fila
