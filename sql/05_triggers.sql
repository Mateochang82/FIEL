-- =====================================================================================
-- 05_triggers.sql · Funciones de trigger (8) y triggers (22)
--
-- Un trigger es código que la base ejecuta SOLA cuando una tabla cambia. Sirve para lo
-- que no puede depender de que la aplicación «se acuerde» de hacerlo.
--
--   AUDITORÍA
--     seguridad.trg_fn_auditar              → trg_auditoria_* (12 tablas)   deja la bitácora
--     seguridad.trg_fn_auditoria_inmutable  → trg_auditoria_inmutable       la bitácora no se edita ni se borra
--                                           → trg_auditoria_no_truncar      ni se vacía
--   ALERTAS AUTOMÁTICAS
--     trg_fn_cuota_mora                     → trg_cuota_mora                alerta al entrar en mora; se cierra al pagar
--     trg_fn_credito_endeudamiento          → trg_credito_endeudamiento     alerta de sobreendeudamiento al desembolsar
--     trg_fn_cliente_cambios                → trg_cliente_cambios           alerta por cambio sospechoso de ingresos o gastos
--   PROTECCIÓN Y VALIDACIÓN
--     trg_fn_evaluacion_cerrada             → trg_evaluacion_cerrada        una evaluación cerrada no se cambia
--                                           → trg_detalle_cerrado           ni su detalle
--     trg_fn_solicitud_validar              → trg_solicitud_validar         límites del producto y cliente activo
--     seguridad.trg_fn_usuario_proteger     → trg_usuario_proteger          los usuarios no se borran; siempre queda un ADMIN
--
-- Las funciones que escriben en alerta o en auditoria son SECURITY DEFINER: la API no
-- tiene permiso para insertar en esas tablas; solo los triggers pueden.
-- =====================================================================================
SET client_min_messages = warning;
SET search_path = public, seguridad;

-- =====================================================================================
-- AUDITORÍA
-- =====================================================================================

-- Función genérica: sirve para cualquier tabla. Recibe como argumento el nombre de la
-- columna que es clave primaria (TG_ARGV[0]) y guarda la fila de antes y la de después en JSON.
CREATE FUNCTION seguridad.trg_fn_auditar() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
DECLARE
    v_antes    JSONB;
    v_despues  JSONB;
    v_usuario  INTEGER := NULLIF(current_setting('app.id_usuario', TRUE), '')::INTEGER;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN v_antes   := to_jsonb(OLD); END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN v_despues := to_jsonb(NEW); END IF;

    -- La clave cifrada nunca entra a la bitácora: solo queda la marca de que cambió.
    IF TG_OP = 'UPDATE' AND (v_antes ->> 'clave_hash') IS DISTINCT FROM (v_despues ->> 'clave_hash') THEN
        v_despues := v_despues || '{"clave_cambiada": true}'::JSONB;
    END IF;
    v_antes   := v_antes   - 'clave_hash';
    v_despues := v_despues - 'clave_hash';

    -- Un UPDATE que no cambió nada no se registra.
    IF TG_OP = 'UPDATE' AND v_antes = v_despues THEN
        RETURN NULL;
    END IF;

    INSERT INTO seguridad.auditoria (tabla, operacion, id_registro, datos_antes, datos_despues, id_usuario)
    VALUES (TG_TABLE_NAME, TG_OP, COALESCE(v_despues, v_antes) ->> TG_ARGV[0], v_antes, v_despues, v_usuario);
    RETURN NULL;   -- en un trigger AFTER el valor devuelto no se usa
END $$;
COMMENT ON FUNCTION seguridad.trg_fn_auditar() IS 'Función genérica de auditoría: registra en seguridad.auditoria cada INSERT, UPDATE o DELETE con la fila de antes y de después en JSON, el usuario de la aplicación y el rol de la base.';

CREATE TRIGGER trg_auditoria_cliente     AFTER INSERT OR UPDATE OR DELETE ON cliente
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_cliente');
CREATE TRIGGER trg_auditoria_sector      AFTER INSERT OR UPDATE OR DELETE ON sector_economico
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_sector');
CREATE TRIGGER trg_auditoria_producto    AFTER INSERT OR UPDATE OR DELETE ON producto_credito
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_producto');
CREATE TRIGGER trg_auditoria_regla       AFTER INSERT OR UPDATE OR DELETE ON regla_riesgo
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_regla');
CREATE TRIGGER trg_auditoria_parametro   AFTER INSERT OR UPDATE OR DELETE ON parametro
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('clave');
CREATE TRIGGER trg_auditoria_solicitud   AFTER INSERT OR UPDATE OR DELETE ON solicitud_credito
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_solicitud');
CREATE TRIGGER trg_auditoria_evaluacion  AFTER INSERT OR UPDATE OR DELETE ON evaluacion_riesgo
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_evaluacion');
CREATE TRIGGER trg_auditoria_credito     AFTER INSERT OR UPDATE OR DELETE ON credito
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_credito');
CREATE TRIGGER trg_auditoria_pago        AFTER INSERT OR UPDATE OR DELETE ON pago
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_pago');
CREATE TRIGGER trg_auditoria_alerta      AFTER INSERT OR UPDATE OR DELETE ON alerta
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_alerta');
CREATE TRIGGER trg_auditoria_rol         AFTER INSERT OR UPDATE OR DELETE ON seguridad.rol
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('codigo');
-- En usuario solo se auditan los cambios de datos, rol, estado o clave. Los contadores de
-- inicio de sesión (ultimo_acceso, intentos_fallidos) no llenan la bitácora.
CREATE TRIGGER trg_auditoria_usuario
    AFTER INSERT OR DELETE OR UPDATE OF nombre_usuario, nombre_completo, rol, activo, clave_hash ON seguridad.usuario
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditar('id_usuario');

-- La bitácora solo crece: ni el dueño del esquema puede editarla o borrarla sin desactivar
-- antes este trigger (y eso solo lo puede hacer el dueño, a propósito).
CREATE FUNCTION seguridad.trg_fn_auditoria_inmutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'La bitácora de auditoría no se puede modificar ni borrar (intento de % por %).', TG_OP, session_user
          USING ERRCODE = 'RC403';
END $$;
COMMENT ON FUNCTION seguridad.trg_fn_auditoria_inmutable() IS 'Rechaza cualquier UPDATE, DELETE o TRUNCATE sobre seguridad.auditoria.';

CREATE TRIGGER trg_auditoria_inmutable BEFORE UPDATE OR DELETE ON seguridad.auditoria
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_auditoria_inmutable();
CREATE TRIGGER trg_auditoria_no_truncar BEFORE TRUNCATE ON seguridad.auditoria
    FOR EACH STATEMENT EXECUTE FUNCTION seguridad.trg_fn_auditoria_inmutable();

-- =====================================================================================
-- ALERTAS AUTOMÁTICAS
-- =====================================================================================

-- Cuota que entra en mora → alerta. Cuota vencida que se paga → la alerta se cierra sola.
CREATE FUNCTION trg_fn_cuota_mora() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
BEGIN
    IF OLD.estado = 'PENDIENTE' AND NEW.estado = 'VENCIDA' THEN
        INSERT INTO alerta (tipo, id_cuota, mensaje)
        VALUES ('MORA', NEW.id_cuota,
                format('La cuota %s del crédito %s venció el %s y no se ha pagado.',
                       NEW.numero, NEW.id_credito, to_char(NEW.fecha_vencimiento, 'DD/MM/YYYY')))
        ON CONFLICT DO NOTHING;      -- el índice único parcial evita duplicar la alerta abierta
    ELSIF OLD.estado = 'VENCIDA' AND NEW.estado = 'PAGADA' THEN
        UPDATE alerta
           SET cerrada_en = now(), nota_cierre = 'Cierre automático: la cuota fue pagada.'
         WHERE id_cuota = NEW.id_cuota AND cerrada_en IS NULL;
    END IF;
    RETURN NULL;
END $$;
COMMENT ON FUNCTION trg_fn_cuota_mora() IS 'Crea la alerta de MORA cuando una cuota pasa de PENDIENTE a VENCIDA y la cierra cuando la cuota vencida se paga.';

CREATE TRIGGER trg_cuota_mora AFTER UPDATE OF estado ON cuota
    FOR EACH ROW WHEN (OLD.estado IS DISTINCT FROM NEW.estado)
    EXECUTE FUNCTION trg_fn_cuota_mora();

-- Al desembolsar: si las cuotas del cliente superan el tope de endeudamiento → alerta.
CREATE FUNCTION trg_fn_credito_endeudamiento() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    v_cliente  INTEGER;
    v_pct      NUMERIC;
    v_tope     NUMERIC := fn_parametro('ENDEUDAMIENTO_MAX_PCT');
BEGIN
    SELECT id_cliente INTO v_cliente FROM solicitud_credito WHERE id_solicitud = NEW.id_solicitud;
    v_pct := fn_endeudamiento(v_cliente);
    IF v_pct > v_tope THEN
        INSERT INTO alerta (tipo, id_cliente, mensaje)
        VALUES ('SOBREENDEUDAMIENTO', v_cliente,
                format('Con el crédito %s el cliente compromete el %s %% de sus ingresos en cuotas (tope: %s %%).',
                       NEW.id_credito, replace(round(v_pct, 1)::TEXT, '.', ','), round(v_tope)))
        ON CONFLICT DO NOTHING;
    END IF;
    RETURN NULL;
END $$;
COMMENT ON FUNCTION trg_fn_credito_endeudamiento() IS 'Al crear un crédito, calcula el endeudamiento del cliente con fn_endeudamiento y genera una alerta si supera ENDEUDAMIENTO_MAX_PCT.';

CREATE TRIGGER trg_credito_endeudamiento AFTER INSERT ON credito
    FOR EACH ROW EXECUTE FUNCTION trg_fn_credito_endeudamiento();

-- Cambio de ingresos o gastos de un cliente:
--  (a) si tiene una solicitud en trámite y los ingresos suben o los gastos bajan más de
--      VARIACION_SOSPECHOSA_PCT → alerta de CAMBIO_SOSPECHOSO (podría ser un intento de
--      mejorar el puntaje antes de la evaluación);
--  (b) si con los datos nuevos supera el tope de endeudamiento → alerta de SOBREENDEUDAMIENTO.
CREATE FUNCTION trg_fn_cliente_cambios() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, seguridad, pg_temp AS $$
DECLARE
    v_limite    NUMERIC := fn_parametro('VARIACION_SOSPECHOSA_PCT');
    v_tope      NUMERIC := fn_parametro('ENDEUDAMIENTO_MAX_PCT');
    v_sube      NUMERIC := round((NEW.ingresos_mensuales - OLD.ingresos_mensuales) * 100 / OLD.ingresos_mensuales, 1);
    v_baja      NUMERIC := CASE WHEN OLD.gastos_mensuales > 0
                                THEN round((OLD.gastos_mensuales - NEW.gastos_mensuales) * 100 / OLD.gastos_mensuales, 1)
                                ELSE 0 END;
    v_pct       NUMERIC;
BEGIN
    IF (v_sube > v_limite OR v_baja > v_limite)
       AND EXISTS (SELECT 1 FROM solicitud_credito s
                    WHERE s.id_cliente = NEW.id_cliente AND s.estado IN ('RADICADA', 'EN_REVISION')) THEN
        INSERT INTO alerta (tipo, id_cliente, mensaje)
        VALUES ('CAMBIO_SOSPECHOSO', NEW.id_cliente,
                format('Con una solicitud en trámite, los ingresos pasaron de %s a %s y los gastos de %s a %s (variación permitida: %s %%).',
                       fn_pesos(OLD.ingresos_mensuales), fn_pesos(NEW.ingresos_mensuales),
                       fn_pesos(OLD.gastos_mensuales), fn_pesos(NEW.gastos_mensuales), round(v_limite)))
        ON CONFLICT DO NOTHING;
    END IF;

    v_pct := fn_endeudamiento(NEW.id_cliente);
    IF v_pct > v_tope THEN
        INSERT INTO alerta (tipo, id_cliente, mensaje)
        VALUES ('SOBREENDEUDAMIENTO', NEW.id_cliente,
                format('Con los ingresos actualizados el cliente compromete el %s %% en cuotas (tope: %s %%).',
                       replace(round(v_pct, 1)::TEXT, '.', ','), round(v_tope)))
        ON CONFLICT DO NOTHING;
    END IF;
    RETURN NULL;
END $$;
COMMENT ON FUNCTION trg_fn_cliente_cambios() IS 'Vigila los cambios de ingresos y gastos de un cliente: alerta de CAMBIO_SOSPECHOSO si mejoran mucho con una solicitud en trámite y de SOBREENDEUDAMIENTO si supera el tope.';

CREATE TRIGGER trg_cliente_cambios AFTER UPDATE OF ingresos_mensuales, gastos_mensuales ON cliente
    FOR EACH ROW WHEN (OLD.ingresos_mensuales IS DISTINCT FROM NEW.ingresos_mensuales
                    OR OLD.gastos_mensuales   IS DISTINCT FROM NEW.gastos_mensuales)
    EXECUTE FUNCTION trg_fn_cliente_cambios();

-- =====================================================================================
-- PROTECCIÓN Y VALIDACIÓN
-- =====================================================================================

-- Una evaluación con decisión final está cerrada: no se puede cambiar ni borrar, ni ella
-- ni su detalle. Mientras está abierta (en revisión), lo único permitido es cerrarla: el
-- puntaje, el nivel y quién evaluó no cambian nunca.
CREATE FUNCTION trg_fn_evaluacion_cerrada() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_id       INTEGER;
    v_cerrada  BOOLEAN;
BEGIN
    IF TG_TABLE_NAME = 'evaluacion_riesgo' THEN
        IF OLD.decision_final IS NOT NULL THEN
            RAISE EXCEPTION 'La evaluación % está cerrada (%): no se puede modificar ni borrar.',
                  OLD.id_evaluacion, OLD.decision_final USING ERRCODE = 'RC409';
        END IF;
        IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'Las evaluaciones no se borran: son la evidencia de la decisión.' USING ERRCODE = 'RC409';
        END IF;
        IF (NEW.id_solicitud, NEW.puntaje, NEW.nivel, NEW.id_usuario_evalua, NEW.evaluada_en)
           IS DISTINCT FROM (OLD.id_solicitud, OLD.puntaje, OLD.nivel, OLD.id_usuario_evalua, OLD.evaluada_en) THEN
            RAISE EXCEPTION 'El resultado de la evaluación % no se puede alterar: solo se puede cerrar con una decisión.',
                  OLD.id_evaluacion USING ERRCODE = 'RC409';
        END IF;
        RETURN NEW;
    END IF;

    -- Tabla evaluacion_detalle
    IF TG_OP = 'INSERT' THEN
        v_id := NEW.id_evaluacion;
    ELSE
        v_id := OLD.id_evaluacion;
    END IF;
    SELECT decision_final IS NOT NULL INTO v_cerrada FROM evaluacion_riesgo WHERE id_evaluacion = v_id;
    IF TG_OP <> 'INSERT' OR v_cerrada THEN
        RAISE EXCEPTION 'El detalle de la evaluación % no se puede modificar.', v_id USING ERRCODE = 'RC409';
    END IF;
    RETURN NEW;
END $$;
COMMENT ON FUNCTION trg_fn_evaluacion_cerrada() IS 'Impide cambiar o borrar una evaluación cerrada y su detalle; en una evaluación abierta solo permite registrar la decisión.';

CREATE TRIGGER trg_evaluacion_cerrada BEFORE UPDATE OR DELETE ON evaluacion_riesgo
    FOR EACH ROW EXECUTE FUNCTION trg_fn_evaluacion_cerrada();
CREATE TRIGGER trg_detalle_cerrado BEFORE INSERT OR UPDATE OR DELETE ON evaluacion_detalle
    FOR EACH ROW EXECUTE FUNCTION trg_fn_evaluacion_cerrada();

-- Validación al radicar: el cliente y el producto deben estar activos, y el monto y el
-- plazo dentro de los límites del producto. Vale para cualquier INSERT, venga de donde venga.
CREATE FUNCTION trg_fn_solicitud_validar() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    p               producto_credito%ROWTYPE;
    v_cliente_activo BOOLEAN;
BEGIN
    SELECT activo INTO v_cliente_activo FROM cliente WHERE id_cliente = NEW.id_cliente;
    SELECT * INTO p FROM producto_credito WHERE id_producto = NEW.id_producto;
    IF v_cliente_activo IS NULL OR p.id_producto IS NULL THEN
        RETURN NEW;      -- el cliente o el producto no existen: lo rechaza la clave foránea
    END IF;
    IF NOT v_cliente_activo THEN
        RAISE EXCEPTION 'El cliente % está desactivado: no puede radicar solicitudes.', NEW.id_cliente
              USING ERRCODE = 'RC422';
    END IF;
    IF NOT p.activo THEN
        RAISE EXCEPTION 'El producto «%» está desactivado.', p.nombre USING ERRCODE = 'RC422';
    END IF;
    IF NEW.monto_solicitado < p.monto_min OR NEW.monto_solicitado > p.monto_max THEN
        RAISE EXCEPTION 'El monto % está fuera de los límites del producto «%» (de % a %).',
              fn_pesos(NEW.monto_solicitado), p.nombre, fn_pesos(p.monto_min), fn_pesos(p.monto_max) USING ERRCODE = 'RC422';
    END IF;
    IF NEW.plazo_meses > p.plazo_max_meses THEN
        RAISE EXCEPTION 'El plazo de % meses supera el máximo del producto «%» (% meses).',
              NEW.plazo_meses, p.nombre, p.plazo_max_meses USING ERRCODE = 'RC422';
    END IF;
    RETURN NEW;
END $$;
COMMENT ON FUNCTION trg_fn_solicitud_validar() IS 'Valida una solicitud nueva: cliente y producto activos, monto dentro de los límites del producto y plazo no mayor al máximo.';

CREATE TRIGGER trg_solicitud_validar
    BEFORE INSERT OR UPDATE OF id_cliente, id_producto, monto_solicitado, plazo_meses ON solicitud_credito
    FOR EACH ROW EXECUTE FUNCTION trg_fn_solicitud_validar();

-- Los usuarios no se borran (se desactivan) y siempre debe quedar un ADMIN activo.
CREATE FUNCTION seguridad.trg_fn_usuario_proteger() RETURNS trigger
LANGUAGE plpgsql SET search_path = seguridad, public, pg_temp AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Los usuarios no se borran: se desactivan, para conservar la trazabilidad (usuario «%»).',
              OLD.nombre_usuario USING ERRCODE = 'RC409';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM seguridad.usuario WHERE rol = 'ADMIN' AND activo) THEN
        RAISE EXCEPTION 'Debe quedar al menos un usuario ADMIN activo.' USING ERRCODE = 'RC409';
    END IF;
    RETURN NULL;
END $$;
COMMENT ON FUNCTION seguridad.trg_fn_usuario_proteger() IS 'Impide borrar usuarios y dejar el sistema sin ningún ADMIN activo.';

CREATE TRIGGER trg_usuario_no_borrar BEFORE DELETE ON seguridad.usuario
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_usuario_proteger();
CREATE TRIGGER trg_usuario_ultimo_admin AFTER UPDATE OF rol, activo ON seguridad.usuario
    FOR EACH ROW EXECUTE FUNCTION seguridad.trg_fn_usuario_proteger();

-- Descripción de cada trigger (se ve en la vista «Sistema» y en scripts/objetos.sql).
COMMENT ON TRIGGER trg_auditoria_cliente     ON cliente            IS 'Auditoría de cliente.';
COMMENT ON TRIGGER trg_auditoria_sector      ON sector_economico   IS 'Auditoría de sector_economico.';
COMMENT ON TRIGGER trg_auditoria_producto    ON producto_credito   IS 'Auditoría de producto_credito.';
COMMENT ON TRIGGER trg_auditoria_regla       ON regla_riesgo       IS 'Auditoría de regla_riesgo.';
COMMENT ON TRIGGER trg_auditoria_parametro   ON parametro          IS 'Auditoría de parametro.';
COMMENT ON TRIGGER trg_auditoria_solicitud   ON solicitud_credito  IS 'Auditoría de solicitud_credito.';
COMMENT ON TRIGGER trg_auditoria_evaluacion  ON evaluacion_riesgo  IS 'Auditoría de evaluacion_riesgo.';
COMMENT ON TRIGGER trg_auditoria_credito     ON credito            IS 'Auditoría de credito.';
COMMENT ON TRIGGER trg_auditoria_pago        ON pago               IS 'Auditoría de pago.';
COMMENT ON TRIGGER trg_auditoria_alerta      ON alerta             IS 'Auditoría de alerta.';
COMMENT ON TRIGGER trg_auditoria_rol         ON seguridad.rol      IS 'Auditoría de rol.';
COMMENT ON TRIGGER trg_auditoria_usuario     ON seguridad.usuario  IS 'Auditoría de usuario (sin la clave cifrada ni los contadores de acceso).';
COMMENT ON TRIGGER trg_auditoria_inmutable   ON seguridad.auditoria IS 'La bitácora no admite UPDATE ni DELETE.';
COMMENT ON TRIGGER trg_auditoria_no_truncar  ON seguridad.auditoria IS 'La bitácora no admite TRUNCATE.';
COMMENT ON TRIGGER trg_cuota_mora            ON cuota              IS 'Genera la alerta de mora y la cierra al pagar la cuota.';
COMMENT ON TRIGGER trg_credito_endeudamiento ON credito            IS 'Genera la alerta de sobreendeudamiento al desembolsar.';
COMMENT ON TRIGGER trg_cliente_cambios       ON cliente            IS 'Genera alertas por cambios sospechosos de ingresos o gastos.';
COMMENT ON TRIGGER trg_evaluacion_cerrada    ON evaluacion_riesgo  IS 'Una evaluación cerrada no se modifica ni se borra.';
COMMENT ON TRIGGER trg_detalle_cerrado       ON evaluacion_detalle IS 'El detalle de una evaluación no se modifica.';
COMMENT ON TRIGGER trg_solicitud_validar     ON solicitud_credito  IS 'Valida límites del producto y que cliente y producto estén activos.';
COMMENT ON TRIGGER trg_usuario_no_borrar     ON seguridad.usuario  IS 'Los usuarios no se borran: se desactivan.';
COMMENT ON TRIGGER trg_usuario_ultimo_admin  ON seguridad.usuario  IS 'Siempre debe quedar un ADMIN activo.';
