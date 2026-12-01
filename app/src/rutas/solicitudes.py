"""Solicitudes de crédito: radicar, evaluar, decidir y desembolsar.

Base de datos:
  radicar      INSERT en solicitud_credito   (trigger trg_solicitud_validar)
  evaluar      CALL sp_evaluar_solicitud     (fn_puntaje_riesgo, fn_nivel_riesgo, fn_reglas_aplicadas)
  decidir      CALL sp_decidir_solicitud
  desembolsar  CALL sp_desembolsar_credito   (trigger trg_credito_endeudamiento)
  consultar    vistas vw_solicitudes, vw_solicitudes_pendientes y vw_detalle_evaluacion
"""
from fastapi import APIRouter, Depends, HTTPException

from ..db import token_de_sesion, transaccion
from ..esquemas import Decision, Solicitud

router = APIRouter(prefix="/api/solicitudes", tags=["Solicitudes"])


def _detalle(t, id_solicitud: int) -> dict:
    """La solicitud con el detalle regla por regla (guardado, o preliminar si aún no se evalúa)."""
    solicitud = t.uno("SELECT * FROM vw_solicitudes WHERE id_solicitud = %s", (id_solicitud,))
    if solicitud is None:
        raise HTTPException(404, f"No existe la solicitud {id_solicitud}.")
    if solicitud["id_evaluacion"] is not None:
        solicitud["reglas_preliminares"] = False
        solicitud["reglas"] = t.todos(
            "SELECT codigo, regla, variable, valor_observado, operador, umbral, aplica, puntos_regla, puntos_obtenidos "
            "FROM vw_detalle_evaluacion WHERE id_evaluacion = %s ORDER BY codigo", (solicitud["id_evaluacion"],))
    else:
        solicitud["reglas_preliminares"] = True      # todavía no hay evaluación: se calcula al vuelo
        solicitud["reglas"] = t.todos(
            "SELECT codigo, nombre AS regla, variable, valor_observado, operador, umbral, aplica, "
            "       puntos AS puntos_regla, puntos_obtenidos "
            "FROM fn_reglas_aplicadas(%s)", (id_solicitud,))
        solicitud["puntaje_preliminar"] = t.uno(
            "SELECT fn_puntaje_riesgo(%(id)s) AS puntaje, fn_nivel_riesgo(fn_puntaje_riesgo(%(id)s)) AS nivel",
            {"id": id_solicitud})
    return solicitud


@router.get("", summary="Listar solicitudes")
def listar(estado: str | None = None, id_cliente: int | None = None, token: str | None = Depends(token_de_sesion)):
    """Lee la vista `vw_solicitudes`. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("""
            SELECT * FROM vw_solicitudes
             WHERE (%(estado)s::TEXT IS NULL OR estado = upper(%(estado)s))
               AND (%(id_cliente)s::INTEGER IS NULL OR id_cliente = %(id_cliente)s)
             ORDER BY fecha_solicitud DESC, id_solicitud DESC""", {"estado": estado, "id_cliente": id_cliente})


@router.get("/pendientes", summary="Solicitudes que esperan una acción")
def pendientes(token: str | None = Depends(token_de_sesion)):
    """Lee la vista `vw_solicitudes_pendientes` (por evaluar, por decidir y por desembolsar). Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("SELECT * FROM vw_solicitudes_pendientes ORDER BY fecha_solicitud, id_solicitud")


@router.get("/{id_solicitud}", summary="Ver una solicitud con su evaluación")
def ver(id_solicitud: int, token: str | None = Depends(token_de_sesion)):
    """La solicitud y **qué reglas aplicaron y cuántos puntos dio cada una**. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return _detalle(t, id_solicitud)


@router.post("", status_code=201, summary="Radicar solicitud")
def radicar(datos: Solicitud, token: str | None = Depends(token_de_sesion)):
    """INSERT en solicitud_credito con estado RADICADA. Nivel 1.

    El trigger `trg_solicitud_validar` revisa los límites del producto y que el cliente esté activo;
    el índice único parcial `ux_solicitud_en_tramite` impide dos solicitudes en trámite iguales.
    """
    with transaccion(token, nivel=1) as t:
        fila = t.uno("""
            INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, id_usuario_registro)
            VALUES (%(id_cliente)s, %(id_producto)s, %(monto_solicitado)s, %(plazo_meses)s, %(destino)s, %(usuario)s)
            RETURNING id_solicitud""", datos.model_dump() | {"usuario": t.id_usuario})
        return _detalle(t, fila["id_solicitud"])


@router.delete("/{id_solicitud}", summary="Eliminar solicitud sin evaluar")
def eliminar(id_solicitud: int, token: str | None = Depends(token_de_sesion)):
    """DELETE de una solicitud RADICADA. Nivel 1.

    Si ya fue evaluada, la clave foránea de `evaluacion_riesgo` impide borrarla (409).
    """
    with transaccion(token, nivel=1) as t:
        fila = t.uno("DELETE FROM solicitud_credito WHERE id_solicitud = %s RETURNING id_solicitud", (id_solicitud,))
        if fila is None:
            raise HTTPException(404, f"No existe la solicitud {id_solicitud}.")
        return {"eliminado": True, **fila}


@router.post("/{id_solicitud}/evaluacion", summary="Evaluar el riesgo")
def evaluar(id_solicitud: int, token: str | None = Depends(token_de_sesion)):
    """`CALL sp_evaluar_solicitud`. Nivel 1.

    La base aplica las reglas, guarda puntaje, nivel y detalle, y deja la solicitud
    APROBADA (riesgo bajo), RECHAZADA (alto) o EN_REVISION (medio). Si ya fue evaluada: 409.
    """
    with transaccion(token, nivel=1) as t:
        resultado = t.uno("CALL sp_evaluar_solicitud(%s, %s)", (id_solicitud, t.id_usuario))
        return {"id_evaluacion": resultado["p_id_evaluacion"], "puntaje": resultado["p_puntaje"],
                "nivel": resultado["p_nivel"], "decision": resultado["p_decision"],
                "solicitud": _detalle(t, id_solicitud)}


@router.post("/{id_solicitud}/decision", summary="Decidir una solicitud en revisión")
def decidir(id_solicitud: int, datos: Decision, token: str | None = Depends(token_de_sesion)):
    """`CALL sp_decidir_solicitud`. Nivel 2 (APROBADOR).

    Exige justificación y que quien decide no sea quien radicó la solicitud.
    """
    with transaccion(token, nivel=2) as t:
        t.ejecutar("CALL sp_decidir_solicitud(%s, %s, %s, %s)",
                   (id_solicitud, t.id_usuario, datos.aprobar, datos.observacion))
        return _detalle(t, id_solicitud)


@router.post("/{id_solicitud}/desembolso", status_code=201, summary="Desembolsar")
def desembolsar(id_solicitud: int, token: str | None = Depends(token_de_sesion)):
    """`CALL sp_desembolsar_credito`. Nivel 2 (APROBADOR).

    Crea el crédito y todas sus cuotas en una sola transacción. Si ya fue desembolsada: 409.
    """
    with transaccion(token, nivel=2) as t:
        resultado = t.uno("CALL sp_desembolsar_credito(%s, %s)", (id_solicitud, t.id_usuario))
        credito = t.uno("SELECT * FROM vw_creditos WHERE id_credito = %s", (resultado["p_id_credito"],))
        credito["alertas_del_cliente"] = t.todos(
            "SELECT id_alerta, tipo, mensaje FROM vw_alertas WHERE id_cliente = %s AND estado = 'ABIERTA' ORDER BY id_alerta",
            (credito["id_cliente"],))
        return credito
