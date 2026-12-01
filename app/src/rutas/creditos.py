"""Créditos, pagos, corte de mora y alertas.

Base de datos:
  consultar   vistas vw_creditos, vw_cartera_vigente y vw_alertas; tablas cuota, pago y pago_cuota
  pagar       CALL sp_registrar_pago     (trigger trg_cuota_mora cierra la alerta al pagar)
  corte       CALL sp_actualizar_mora    (trigger trg_cuota_mora crea las alertas)
  cerrar      UPDATE de alerta (solo las columnas de cierre)
"""
from fastapi import APIRouter, Depends, HTTPException

from ..db import token_de_sesion, transaccion
from ..esquemas import CierreAlerta, Pago

router = APIRouter(prefix="/api")


def _credito(t, id_credito: int) -> dict:
    credito = t.uno("SELECT * FROM vw_creditos WHERE id_credito = %s", (id_credito,))
    if credito is None:
        raise HTTPException(404, f"No existe el crédito {id_credito}.")
    credito["cuotas"] = t.todos("""
        SELECT q.id_cuota, q.numero, q.fecha_vencimiento, q.capital, q.interes,
               q.capital + q.interes                                       AS valor,
               COALESCE(SUM(pc.valor_aplicado), 0)                         AS pagado,
               q.capital + q.interes - COALESCE(SUM(pc.valor_aplicado), 0) AS pendiente,
               q.estado
          FROM cuota q
          LEFT JOIN pago_cuota pc ON pc.id_cuota = q.id_cuota
         WHERE q.id_credito = %s
         GROUP BY q.id_cuota
         ORDER BY q.numero""", (id_credito,))
    credito["pagos"] = t.todos("""
        SELECT p.id_pago, p.fecha_pago, p.valor, p.medio, u.nombre_usuario AS registrado_por,
               (SELECT string_agg('cuota ' || q.numero || ': ' || pc.valor_aplicado, ' · ' ORDER BY q.numero)
                  FROM pago_cuota pc JOIN cuota q ON q.id_cuota = pc.id_cuota
                 WHERE pc.id_pago = p.id_pago) AS reparto
          FROM pago p
          JOIN seguridad.usuario u ON u.id_usuario = p.id_usuario_registro
         WHERE p.id_credito = %s
         ORDER BY p.fecha_pago DESC, p.id_pago DESC""", (id_credito,))
    return credito


# ---- Créditos -------------------------------------------------------------------------
@router.get("/creditos", tags=["Créditos"], summary="Listar créditos")
def listar(situacion: str | None = None, token: str | None = Depends(token_de_sesion)):
    """Lee la vista `vw_creditos` (situación: AL_DIA, EN_MORA o PAGADO). Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("""
            SELECT * FROM vw_creditos
             WHERE (%(situacion)s::TEXT IS NULL OR situacion = upper(%(situacion)s))
             ORDER BY dias_mora DESC, id_credito DESC""", {"situacion": situacion})


@router.get("/creditos/{id_credito}", tags=["Créditos"], summary="Ver un crédito con sus cuotas y pagos")
def ver(id_credito: int, token: str | None = Depends(token_de_sesion)):
    with transaccion(token, nivel=1) as t:
        return _credito(t, id_credito)


@router.post("/creditos/{id_credito}/pagos", status_code=201, tags=["Créditos"], summary="Registrar un pago")
def pagar(id_credito: int, datos: Pago, token: str | None = Depends(token_de_sesion)):
    """`CALL sp_registrar_pago`. Nivel 1.

    Reparte el pago entre las cuotas más antiguas. Si el valor es mayor que todo lo que
    falta por pagar, la base lanza un error y **no queda nada registrado** (rollback).
    """
    with transaccion(token, nivel=1) as t:
        resultado = t.uno("CALL sp_registrar_pago(%s, %s, %s, %s)",
                          (id_credito, datos.valor, datos.medio, t.id_usuario))
        return {"id_pago": resultado["p_id_pago"], "credito": _credito(t, id_credito)}


# ---- Corte de mora --------------------------------------------------------------------
@router.post("/mora/corte", tags=["Créditos"], summary="Corte de mora")
def corte_de_mora(token: str | None = Depends(token_de_sesion)):
    """`CALL sp_actualizar_mora()` con fecha de hoy. Nivel 2.

    Marca como VENCIDA cada cuota atrasada; el trigger `trg_cuota_mora` crea una alerta por cada una.
    Repetir el corte no duplica alertas (índice único parcial `ux_alerta_mora_abierta`).
    """
    with transaccion(token, nivel=2) as t:
        resultado = t.uno("CALL sp_actualizar_mora()")
        return {"cuotas_marcadas": resultado["p_cuotas_marcadas"],
                "alertas_de_mora_abiertas": t.uno(
                    "SELECT count(*) AS n FROM vw_alertas WHERE tipo = 'MORA' AND estado = 'ABIERTA'")["n"],
                "mora_por_rango": t.todos("SELECT * FROM vw_mora_por_rango")}


# ---- Alertas --------------------------------------------------------------------------
@router.get("/alertas", tags=["Alertas"], summary="Listar alertas")
def listar_alertas(estado: str | None = None, tipo: str | None = None, token: str | None = Depends(token_de_sesion)):
    """Lee la vista `vw_alertas`. Las alertas las crean los triggers, no la API. Nivel 1."""
    with transaccion(token, nivel=1) as t:
        return t.todos("""
            SELECT * FROM vw_alertas
             WHERE (%(estado)s::TEXT IS NULL OR estado = upper(%(estado)s))
               AND (%(tipo)s::TEXT IS NULL OR tipo = upper(%(tipo)s))
             ORDER BY (estado = 'ABIERTA') DESC, creada_en DESC, id_alerta DESC""", {"estado": estado, "tipo": tipo})


@router.post("/alertas/{id_alerta}/cierre", tags=["Alertas"], summary="Cerrar una alerta")
def cerrar_alerta(id_alerta: int, datos: CierreAlerta, token: str | None = Depends(token_de_sesion)):
    """UPDATE de las columnas de cierre de la alerta, con la nota de lo que se hizo. Nivel 2."""
    with transaccion(token, nivel=2) as t:
        fila = t.uno("""
            UPDATE alerta SET cerrada_en = now(), id_usuario_cierre = %s, nota_cierre = %s
             WHERE id_alerta = %s AND cerrada_en IS NULL
            RETURNING id_alerta""", (t.id_usuario, datos.nota, id_alerta))
        if fila is None:
            existe = t.uno("SELECT 1 FROM alerta WHERE id_alerta = %s", (id_alerta,))
            if existe is None:
                raise HTTPException(404, f"No existe la alerta {id_alerta}.")
            raise HTTPException(409, f"La alerta {id_alerta} ya estaba cerrada.")
        return t.uno("SELECT * FROM vw_alertas WHERE id_alerta = %s", (id_alerta,))
