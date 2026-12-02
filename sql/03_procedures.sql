-- =====================================================================================
-- 03_procedures.sql · Procedimientos almacenados (5)
--
--   sp_evaluar_solicitud     aplica las reglas, guarda la evaluación y decide
--   sp_decidir_solicitud     decisión manual de un aprobador (solicitudes EN_REVISION)
--   sp_desembolsar_credito   crea el crédito y genera el plan de cuotas
--   sp_registrar_pago        registra un pago y lo reparte entre las cuotas
--   sp_actualizar_mora       corte de mora: marca como VENCIDA cada cuota atrasada
--
-- TRANSACCIONES. Cada CALL es «todo o nada»: si cualquier paso lanza un error, PostgreSQL
-- deshace todo lo que el procedimiento alcanzó a hacer (ROLLBACK). La API ejecuta cada
-- petición dentro de una transacción, y en psql un CALL suelto es su propia transacción.
--
-- CONCURRENCIA. Cada procedimiento empieza bloqueando su fila principal con
-- SELECT … FOR UPDATE. Si dos personas evalúan o desembolsan la misma solicitud a la vez,
-- la segunda espera a que termine la primera y entonces encuentra la solicitud en otro
-- estado: recibe el error RC409 y no se duplica nada. Como segunda barrera están las
-- restricciones UNIQUE de evaluacion_riesgo.id_solicitud y credito.id_solicitud.
--
-- PERMISOS. Son SECURITY DEFINER: la API puede llamarlos, pero NO puede insertar
-- directamente en evaluacion_riesgo, credito, cuota, pago ni pago_cuota.
-- =====================================================================================
SET client_min_messages = warning;
SET search_path = public, seguridad;

-- -------------------------------------------------------------------------------------
-- sp_evaluar_solicitud
-- -------------------------------------------------------------------------------------
CREATE PROCEDURE sp_evaluar_solicitud(
    IN    p_id_solicitud   INTEGER,
    IN    p_id_usuario     INTEGER,
    INOUT p_id_evaluacion  INTEGER DEFAULT NULL,
    INOUT p_puntaje        INTEGER DEFAULT NULL,
    INOUT p_nivel          TEXT    DEFAULT NULL,
    INOUT p_decision       TEXT    DEFAULT NULL,
    IN    p_fecha          TIMESTAMPTZ DEFAULT now())   -- la API nunca la envía; sirve para cargar historia (seed)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    v_estado        TEXT;
    v_suma_detalle  INTEGER;
BEGIN
    IF p_fecha > now() THEN
        RAISE EXCEPTION 'La fecha de la evaluación no puede ser futura.' USING ERRCODE = 'RC422';
    END IF;

    -- 1. Bloquea la solicitud: nadie más puede evaluarla ni cambiarla hasta que esto termine.
    SELECT estado INTO v_estado
      FROM solicitud_credito
     WHERE id_solicitud = p_id_solicitud
       FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe la solicitud %.', p_id_solicitud USING ERRCODE = 'RC404';
    END IF;
    IF v_estado <> 'RADICADA' THEN
        RAISE EXCEPTION 'La solicitud % ya fue evaluada (estado %).', p_id_solicitud, v_estado
              USING ERRCODE = 'RC409';
    END IF;

    -- 2. Calcula con las funciones: puntaje → nivel → decisión automática.
    p_puntaje  := fn_puntaje_riesgo(p_id_solicitud);
    p_nivel    := fn_nivel_riesgo(p_puntaje);
    p_decision := fn_decision_por_nivel(p_nivel);

    -- 3. Guarda la evaluación (todavía abierta) y el detalle regla por regla.
    INSERT INTO evaluacion_riesgo (id_solicitud, puntaje, nivel, id_usuario_evalua, evaluada_en)
    VALUES (p_id_solicitud, p_puntaje, p_nivel, p_id_usuario, p_fecha)
    RETURNING id_evaluacion INTO p_id_evaluacion;

    INSERT INTO evaluacion_detalle (id_evaluacion, id_regla, valor_observado, operador, umbral, puntos)
    SELECT p_id_evaluacion, r.id_regla, r.valor_observado, r.operador, r.umbral, r.puntos
      FROM fn_reglas_aplicadas(p_id_solicitud) r;

    -- 4. Comprobación: el puntaje guardado debe ser la suma del detalle guardado. Si alguien
    --    cambió una regla o un dato del cliente justo en medio, se deshace todo y se reintenta.
    SELECT GREATEST(0, COALESCE(SUM(d.puntos) FILTER (WHERE fn_cumple_regla(d.valor_observado, d.operador, d.umbral)), 0))
      INTO v_suma_detalle
      FROM evaluacion_detalle d
     WHERE d.id_evaluacion = p_id_evaluacion;
    IF v_suma_detalle <> p_puntaje THEN
        RAISE EXCEPTION 'Los datos cambiaron durante la evaluación de la solicitud %. Vuelve a intentarlo.', p_id_solicitud
              USING ERRCODE = 'RC409';
    END IF;

    -- 5. Nivel BAJO o ALTO: la decisión es automática y la evaluación queda cerrada.
    --    Nivel MEDIO: queda abierta hasta que decida un aprobador (sp_decidir_solicitud).
    IF p_decision IN ('APROBADA', 'RECHAZADA') THEN
        UPDATE evaluacion_riesgo
           SET decision_final = p_decision, decidida_en = p_fecha
         WHERE id_evaluacion = p_id_evaluacion;
    END IF;

    -- 6. La solicitud pasa al estado que corresponde.
    UPDATE solicitud_credito SET estado = p_decision WHERE id_solicitud = p_id_solicitud;
END $$;
COMMENT ON PROCEDURE sp_evaluar_solicitud(INTEGER, INTEGER, INTEGER, INTEGER, TEXT, TEXT, TIMESTAMPTZ) IS 'Evalúa una solicitud RADICADA: calcula puntaje y nivel con las reglas, guarda la evaluación con su detalle y deja la solicitud APROBADA, RECHAZADA o EN_REVISION. Todo o nada.';

-- -------------------------------------------------------------------------------------
-- sp_decidir_solicitud · revisión manual (nivel MEDIO)
-- -------------------------------------------------------------------------------------
CREATE PROCEDURE sp_decidir_solicitud(
    IN p_id_solicitud  INTEGER,
    IN p_id_usuario    INTEGER,
    IN p_aprobar       BOOLEAN,
    IN p_observacion   TEXT,
    IN p_fecha         TIMESTAMPTZ DEFAULT now())   -- la API nunca la envía; sirve para cargar historia (seed)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    v_estado    TEXT;
    v_registro  INTEGER;
    v_decision  TEXT := CASE WHEN p_aprobar THEN 'APROBADA' ELSE 'RECHAZADA' END;
BEGIN
    IF p_fecha > now() THEN
        RAISE EXCEPTION 'La fecha de la decisión no puede ser futura.' USING ERRCODE = 'RC422';
    END IF;

    SELECT estado, id_usuario_registro INTO v_estado, v_registro
      FROM solicitud_credito
     WHERE id_solicitud = p_id_solicitud
       FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe la solicitud %.', p_id_solicitud USING ERRCODE = 'RC404';
    END IF;
    IF v_estado <> 'EN_REVISION' THEN
        RAISE EXCEPTION 'La solicitud % no está en revisión (estado %).', p_id_solicitud, v_estado
              USING ERRCODE = 'RC409';
    END IF;
    IF p_aprobar IS NULL THEN
        RAISE EXCEPTION 'Indica si la solicitud se aprueba o se rechaza.' USING ERRCODE = 'RC422';
    END IF;
    IF p_observacion IS NULL OR length(btrim(p_observacion)) < 10 THEN
        RAISE EXCEPTION 'La decisión manual necesita una justificación de al menos 10 caracteres.'
              USING ERRCODE = 'RC422';
    END IF;
    -- Segregación de funciones («cuatro ojos»): quien radicó la solicitud no la decide.
    IF v_registro = p_id_usuario THEN
        RAISE EXCEPTION 'Quien radicó la solicitud no puede decidirla: debe hacerlo otro usuario.'
              USING ERRCODE = 'RC403';
    END IF;

    UPDATE evaluacion_riesgo
       SET decision_final    = v_decision,
           decidida_en       = p_fecha,
           id_usuario_decide = p_id_usuario,
           observacion       = btrim(p_observacion)
     WHERE id_solicitud = p_id_solicitud;

    UPDATE solicitud_credito SET estado = v_decision WHERE id_solicitud = p_id_solicitud;
END $$;
COMMENT ON PROCEDURE sp_decidir_solicitud(INTEGER, INTEGER, BOOLEAN, TEXT, TIMESTAMPTZ) IS 'Decisión manual de una solicitud EN_REVISION: exige justificación, impide que decida quien la radicó, cierra la evaluación y actualiza la solicitud.';

-- -------------------------------------------------------------------------------------
-- sp_desembolsar_credito · crea el crédito y su plan de pagos
-- -------------------------------------------------------------------------------------
CREATE PROCEDURE sp_desembolsar_credito(
    IN    p_id_solicitud      INTEGER,
    IN    p_id_usuario        INTEGER,
    INOUT p_id_credito        INTEGER DEFAULT NULL,
    IN    p_fecha_desembolso  DATE    DEFAULT CURRENT_DATE)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    s          RECORD;
    v_cuota    NUMERIC;   -- cuota fija mensual
    v_saldo    NUMERIC;   -- capital que falta por repartir
    v_interes  NUMERIC;
    v_capital  NUMERIC;
BEGIN
    -- 1. Bloquea la solicitud (FOR UPDATE OF so: solo esa fila, no las tablas unidas).
    SELECT so.estado, so.monto_solicitado, so.plazo_meses, p.tasa_mensual, c.activo AS cliente_activo
      INTO s
      FROM solicitud_credito so
      JOIN producto_credito p ON p.id_producto = so.id_producto
      JOIN cliente c          ON c.id_cliente  = so.id_cliente
     WHERE so.id_solicitud = p_id_solicitud
       FOR UPDATE OF so;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe la solicitud %.', p_id_solicitud USING ERRCODE = 'RC404';
    END IF;
    IF s.estado = 'DESEMBOLSADA' THEN
        RAISE EXCEPTION 'La solicitud % ya fue desembolsada.', p_id_solicitud USING ERRCODE = 'RC409';
    END IF;
    IF s.estado <> 'APROBADA' THEN
        RAISE EXCEPTION 'Solo se desembolsan solicitudes APROBADAS (la % está %).', p_id_solicitud, s.estado
              USING ERRCODE = 'RC409';
    END IF;
    IF NOT s.cliente_activo THEN
        RAISE EXCEPTION 'El cliente está desactivado: no se le puede desembolsar.' USING ERRCODE = 'RC422';
    END IF;
    IF p_fecha_desembolso > CURRENT_DATE THEN
        RAISE EXCEPTION 'La fecha de desembolso no puede ser futura.' USING ERRCODE = 'RC422';
    END IF;

    -- 2. Crea el crédito con la tasa vigente del producto (queda como copia histórica).
    INSERT INTO credito (id_solicitud, tasa_mensual, fecha_desembolso, id_usuario_desembolso)
    VALUES (p_id_solicitud, s.tasa_mensual, p_fecha_desembolso, p_id_usuario)
    RETURNING id_credito INTO p_id_credito;

    -- 3. Genera las cuotas. Cada mes: interés = saldo × tasa; capital = cuota − interés.
    --    La última cuota se lleva el saldo exacto para que no queden centavos sueltos.
    v_cuota := fn_cuota_mensual(s.monto_solicitado, s.tasa_mensual, s.plazo_meses);
    v_saldo := s.monto_solicitado;
    FOR k IN 1 .. s.plazo_meses LOOP
        v_interes := round(v_saldo * s.tasa_mensual / 100, 2);
        v_capital := CASE WHEN k = s.plazo_meses THEN v_saldo ELSE v_cuota - v_interes END;
        INSERT INTO cuota (id_credito, numero, fecha_vencimiento, capital, interes)
        VALUES (p_id_credito, k, (p_fecha_desembolso + make_interval(months => k))::DATE, v_capital, v_interes);
        v_saldo := v_saldo - v_capital;
    END LOOP;

    -- 4. La solicitud queda DESEMBOLSADA.
    UPDATE solicitud_credito SET estado = 'DESEMBOLSADA' WHERE id_solicitud = p_id_solicitud;
END $$;
COMMENT ON PROCEDURE sp_desembolsar_credito(INTEGER, INTEGER, INTEGER, DATE) IS 'Desembolsa una solicitud APROBADA: crea el crédito, genera todas las cuotas (sistema francés) y deja la solicitud DESEMBOLSADA. Todo o nada.';

-- -------------------------------------------------------------------------------------
-- sp_registrar_pago · aplica el pago a las cuotas, de la más antigua a la más nueva
-- -------------------------------------------------------------------------------------
CREATE PROCEDURE sp_registrar_pago(
    IN    p_id_credito  INTEGER,
    IN    p_valor       NUMERIC,
    IN    p_medio       TEXT,
    IN    p_id_usuario  INTEGER,
    INOUT p_id_pago     INTEGER DEFAULT NULL,
    IN    p_fecha_pago  DATE    DEFAULT CURRENT_DATE)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    v_estado     TEXT;
    v_restante   NUMERIC := p_valor;   -- dinero del pago que falta por repartir
    v_pendiente  NUMERIC;              -- lo que le falta a la cuota
    v_aplicar    NUMERIC;
    q            RECORD;
BEGIN
    -- 1. Bloquea el crédito: dos pagos simultáneos del mismo crédito se atienden en fila.
    SELECT estado INTO v_estado FROM credito WHERE id_credito = p_id_credito FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe el crédito %.', p_id_credito USING ERRCODE = 'RC404';
    END IF;
    IF v_estado = 'PAGADO' THEN
        RAISE EXCEPTION 'El crédito % ya está pagado.', p_id_credito USING ERRCODE = 'RC409';
    END IF;
    IF p_valor IS NULL OR p_valor <= 0 THEN
        RAISE EXCEPTION 'El valor del pago debe ser mayor que cero.' USING ERRCODE = 'RC422';
    END IF;
    IF p_fecha_pago > CURRENT_DATE THEN
        RAISE EXCEPTION 'La fecha del pago no puede ser futura.' USING ERRCODE = 'RC422';
    END IF;

    -- 2. Registra el pago.
    INSERT INTO pago (id_credito, valor, fecha_pago, medio, id_usuario_registro)
    VALUES (p_id_credito, p_valor, p_fecha_pago, upper(btrim(p_medio)), p_id_usuario)
    RETURNING id_pago INTO p_id_pago;

    -- 3. Reparte el dinero entre las cuotas sin pagar, en orden.
    FOR q IN
        SELECT c.id_cuota, c.capital + c.interes AS valor_cuota
          FROM cuota c
         WHERE c.id_credito = p_id_credito AND c.estado <> 'PAGADA'
         ORDER BY c.numero
           FOR UPDATE
    LOOP
        EXIT WHEN v_restante <= 0;
        SELECT q.valor_cuota - COALESCE(SUM(pc.valor_aplicado), 0) INTO v_pendiente
          FROM pago_cuota pc
         WHERE pc.id_cuota = q.id_cuota;
        v_aplicar := LEAST(v_restante, v_pendiente);
        INSERT INTO pago_cuota (id_pago, id_cuota, valor_aplicado) VALUES (p_id_pago, q.id_cuota, v_aplicar);
        IF v_aplicar = v_pendiente THEN
            UPDATE cuota SET estado = 'PAGADA' WHERE id_cuota = q.id_cuota;   -- dispara trg_cuota_mora
        END IF;
        v_restante := v_restante - v_aplicar;
    END LOOP;

    -- 4. Si sobra dinero después de cubrir todas las cuotas, el pago excede la deuda:
    --    el error deshace TODO lo anterior (el pago, los repartos y las cuotas marcadas).
    IF v_restante > 0 THEN
        RAISE EXCEPTION 'El pago de % es mayor que todo lo que falta por pagar del crédito % (sobran %). No se registró nada.',
              fn_pesos(p_valor), p_id_credito, fn_pesos(v_restante) USING ERRCODE = 'RC422';
    END IF;

    -- 5. Si ya no quedan cuotas por pagar, el crédito queda PAGADO.
    IF NOT EXISTS (SELECT 1 FROM cuota WHERE id_credito = p_id_credito AND estado <> 'PAGADA') THEN
        UPDATE credito SET estado = 'PAGADO' WHERE id_credito = p_id_credito;
    END IF;
END $$;
COMMENT ON PROCEDURE sp_registrar_pago(INTEGER, NUMERIC, TEXT, INTEGER, INTEGER, DATE) IS 'Registra un pago y lo aplica a las cuotas más antiguas; marca las cuotas cubiertas y el crédito cuando queda pagado. Si el pago excede la deuda, se deshace todo.';

-- -------------------------------------------------------------------------------------
-- sp_actualizar_mora · corte de mora
-- -------------------------------------------------------------------------------------
CREATE PROCEDURE sp_actualizar_mora(
    IN    p_fecha_corte      DATE    DEFAULT CURRENT_DATE,
    INOUT p_cuotas_marcadas  INTEGER DEFAULT 0)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
BEGIN
    IF p_fecha_corte > CURRENT_DATE THEN
        RAISE EXCEPTION 'El corte de mora no puede tener fecha futura.' USING ERRCODE = 'RC422';
    END IF;
    -- Cada cuota que pasa a VENCIDA dispara el trigger trg_cuota_mora, que crea la alerta.
    UPDATE cuota
       SET estado = 'VENCIDA'
     WHERE estado = 'PENDIENTE'
       AND fecha_vencimiento < p_fecha_corte;
    GET DIAGNOSTICS p_cuotas_marcadas = ROW_COUNT;
END $$;
COMMENT ON PROCEDURE sp_actualizar_mora(DATE, INTEGER) IS 'Corte de mora: marca como VENCIDA cada cuota pendiente con fecha anterior al corte. El trigger trg_cuota_mora genera la alerta de cada una.';
