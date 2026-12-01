"""Clientes: CRUD completo (crear, consultar, editar, desactivar y eliminar).

Base de datos: tabla cliente (+ sector_economico), funciones fn_capacidad_pago,
fn_endeudamiento y fn_compromiso_mensual, trigger trg_cliente_cambios y auditoría.
"""
from fastapi import APIRouter, Depends, HTTPException

from ..db import token_de_sesion, transaccion
from ..esquemas import Cliente

router = APIRouter(prefix="/api/clientes", tags=["Clientes"])

_SELECT = """
    SELECT c.id_cliente, c.tipo_persona, c.tipo_documento, c.numero_documento, c.nombre,
           c.id_sector, s.nombre AS sector, s.riesgo_sector,
           c.ingresos_mensuales, c.gastos_mensuales, c.fecha_inicio_actividad,
           c.correo, c.telefono, c.ciudad, c.activo, c.creado_en,
           fn_compromiso_mensual(c.id_cliente) AS compromiso_mensual,
           fn_capacidad_pago(c.id_cliente)     AS capacidad_pago,
           fn_endeudamiento(c.id_cliente)      AS endeudamiento_pct,
           (SELECT count(*) FROM solicitud_credito so WHERE so.id_cliente = c.id_cliente) AS solicitudes
      FROM cliente c
      JOIN sector_economico s ON s.id_sector = c.id_sector
"""
_COLUMNAS = ("tipo_persona", "tipo_documento", "numero_documento", "nombre", "id_sector",
             "ingresos_mensuales", "gastos_mensuales", "fecha_inicio_actividad",
             "correo", "telefono", "ciudad", "activo")


@router.get("", summary="Listar clientes")
def listar(buscar: str | None = None, activo: bool | None = None, token: str | None = Depends(token_de_sesion)):
    """Lista los clientes con su sector, capacidad de pago y endeudamiento. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos(_SELECT + """
             WHERE (%(buscar)s::TEXT IS NULL
                    OR c.nombre ILIKE '%%' || %(buscar)s || '%%'
                    OR c.numero_documento ILIKE '%%' || %(buscar)s || '%%')
               AND (%(activo)s::BOOLEAN IS NULL OR c.activo = %(activo)s)
             ORDER BY c.nombre""", {"buscar": buscar, "activo": activo})


@router.get("/{id_cliente}", summary="Ver un cliente")
def ver(id_cliente: int, token: str | None = Depends(token_de_sesion)):
    """Un cliente con sus solicitudes, créditos y alertas. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        cliente = t.uno(_SELECT + " WHERE c.id_cliente = %s", (id_cliente,))
        if cliente is None:
            raise HTTPException(404, f"No existe el cliente {id_cliente}.")
        cliente["historial_solicitudes"] = t.todos(
            "SELECT id_solicitud, fecha_solicitud, producto, monto_solicitado, plazo_meses, estado, puntaje, nivel "
            "FROM vw_solicitudes WHERE id_cliente = %s ORDER BY fecha_solicitud DESC", (id_cliente,))
        cliente["creditos"] = t.todos(
            "SELECT id_credito, producto, monto, saldo, dias_mora, situacion "
            "FROM vw_creditos WHERE id_cliente = %s ORDER BY id_credito DESC", (id_cliente,))
        cliente["alertas"] = t.todos(
            "SELECT id_alerta, tipo, estado, mensaje, creada_en "
            "FROM vw_alertas WHERE id_cliente = %s ORDER BY creada_en DESC", (id_cliente,))
        return cliente


@router.post("", status_code=201, summary="Crear cliente")
def crear(datos: Cliente, token: str | None = Depends(token_de_sesion)):
    """INSERT en cliente. El trigger de auditoría registra quién lo creó. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        valores = datos.model_dump()
        fila = t.uno(
            f"INSERT INTO cliente ({', '.join(_COLUMNAS)}) "
            f"VALUES ({', '.join('%(' + c + ')s' for c in _COLUMNAS)}) RETURNING id_cliente", valores)
        return t.uno(_SELECT + " WHERE c.id_cliente = %s", (fila["id_cliente"],))


@router.put("/{id_cliente}", summary="Editar o desactivar cliente")
def editar(id_cliente: int, datos: Cliente, token: str | None = Depends(token_de_sesion)):
    """UPDATE de cliente (con `activo: false` se desactiva). Nivel 1.

    Si cambian los ingresos o los gastos, el trigger `trg_cliente_cambios` puede generar alertas.
    """
    with transaccion(token, nivel=1) as t:
        valores = datos.model_dump() | {"id_cliente": id_cliente}
        filas = t.ejecutar(
            f"UPDATE cliente SET {', '.join(c + ' = %(' + c + ')s' for c in _COLUMNAS)} "
            "WHERE id_cliente = %(id_cliente)s", valores)
        if filas == 0:
            raise HTTPException(404, f"No existe el cliente {id_cliente}.")
        return t.uno(_SELECT + " WHERE c.id_cliente = %s", (id_cliente,))


@router.delete("/{id_cliente}", summary="Eliminar cliente")
def eliminar(id_cliente: int, token: str | None = Depends(token_de_sesion)):
    """DELETE de cliente. Nivel 2.

    Si el cliente tiene solicitudes, la base lo impide con la clave foránea
    `solicitud_credito_id_cliente_fkey` (ON DELETE RESTRICT) y la API responde 409.
    """
    with transaccion(token, nivel=2) as t:
        fila = t.uno("DELETE FROM cliente WHERE id_cliente = %s RETURNING id_cliente, nombre", (id_cliente,))
        if fila is None:
            raise HTTPException(404, f"No existe el cliente {id_cliente}.")
        return {"eliminado": True, **fila}
