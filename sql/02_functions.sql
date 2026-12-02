-- =====================================================================================
-- 02_functions.sql · Funciones
--
-- PARTE A · Funciones de NEGOCIO (esquema public): 14
--   fn_parametro            valor de un parámetro general
--   fn_pesos                escribe un valor como dinero legible ($ 1.234.567) para los mensajes
--   fn_cuota_mensual        cuota fija de un crédito (sistema francés)
--   fn_compromiso_mensual   cuánto paga al mes un cliente por sus créditos vigentes
--   fn_capacidad_pago       ingresos − gastos − compromiso mensual
--   fn_endeudamiento        porcentaje de los ingresos comprometido en cuotas
--   fn_dias_mora            días de atraso de un crédito a una fecha de corte
--   fn_saldo_credito        saldo de capital de un crédito
--   fn_valor_variable       valor de una variable de riesgo para una solicitud
--   fn_cumple_regla         compara un valor con un umbral según un operador
--   fn_reglas_aplicadas     regla por regla: valor observado, si aplica y puntos
--   fn_puntaje_riesgo       puntaje de riesgo de una solicitud (suma de las reglas)
--   fn_nivel_riesgo         BAJO, MEDIO o ALTO según el puntaje
--   fn_decision_por_nivel   decisión automática que corresponde a cada nivel
--
-- PARTE B · Funciones de SEGURIDAD (esquema seguridad): 7
--   fn_hash_token, fn_validar_clave, fn_crear_usuario, fn_cambiar_clave,
--   fn_iniciar_sesion, fn_usuario_de_sesion, fn_cerrar_sesion
--
-- Errores propios (SQLSTATE): la clase «RC» es de este sistema y los tres dígitos son
-- el código HTTP con el que responde la API: RC401, RC403, RC404, RC409 y RC422.
-- =====================================================================================
SET client_min_messages = warning;
SET search_path = public, seguridad;

-- =====================================================================================
-- PARTE A · NEGOCIO
-- =====================================================================================

-- Valor de un parámetro general. Falla si la clave no existe.
CREATE FUNCTION fn_parametro(p_clave TEXT) RETURNS NUMERIC
LANGUAGE plpgsql STABLE AS $$
DECLARE
    v_valor NUMERIC;
BEGIN
    SELECT valor INTO v_valor FROM parametro WHERE clave = p_clave;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe el parámetro «%».', p_clave USING ERRCODE = 'RC404';
    END IF;
    RETURN v_valor;
END $$;
COMMENT ON FUNCTION fn_parametro(TEXT) IS 'Devuelve el valor de un parámetro de la tabla parametro. La usan fn_nivel_riesgo, los triggers de alertas y el inicio de sesión.';

-- Dinero legible para los mensajes de error y de alerta: 1234567.8 → «$ 1.234.568».
CREATE FUNCTION fn_pesos(p_valor NUMERIC) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT '$ ' || replace(to_char(round(p_valor), 'FM999,999,999,999,990'), ',', '.');
$$;
COMMENT ON FUNCTION fn_pesos(NUMERIC) IS 'Devuelve un valor como texto de dinero legible ($ 1.234.567). La usan los mensajes de los procedimientos y de los triggers.';

-- Cuota fija mensual (sistema francés): cuota = M·i / (1 − (1+i)^−n), con i = tasa/100.
CREATE FUNCTION fn_cuota_mensual(p_monto NUMERIC, p_tasa_mensual NUMERIC, p_plazo_meses INTEGER) RETURNS NUMERIC
LANGUAGE sql IMMUTABLE RETURNS NULL ON NULL INPUT AS $$
    SELECT round(p_monto * (p_tasa_mensual / 100)
                 / (1 - power(1 + p_tasa_mensual / 100, -p_plazo_meses::NUMERIC)), 2);
$$;
COMMENT ON FUNCTION fn_cuota_mensual(NUMERIC, NUMERIC, INTEGER) IS 'Cuota fija mensual de un crédito (sistema francés) a partir del monto, la tasa mensual en porcentaje y el plazo en meses.';

-- Lo que el cliente ya paga cada mes por sus créditos vigentes en este sistema.
CREATE FUNCTION fn_compromiso_mensual(p_id_cliente INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT COALESCE(SUM(fn_cuota_mensual(s.monto_solicitado, c.tasa_mensual, s.plazo_meses)), 0)
      FROM credito c
      JOIN solicitud_credito s ON s.id_solicitud = c.id_solicitud
     WHERE s.id_cliente = p_id_cliente
       AND c.estado = 'VIGENTE';
$$;
COMMENT ON FUNCTION fn_compromiso_mensual(INTEGER) IS 'Suma de las cuotas mensuales de los créditos vigentes de un cliente.';

-- Capacidad de pago: lo que le queda libre al mes.
CREATE FUNCTION fn_capacidad_pago(p_id_cliente INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT c.ingresos_mensuales - c.gastos_mensuales - fn_compromiso_mensual(c.id_cliente)
      FROM cliente c
     WHERE c.id_cliente = p_id_cliente;
$$;
COMMENT ON FUNCTION fn_capacidad_pago(INTEGER) IS 'Capacidad de pago mensual de un cliente: ingresos − gastos − cuotas de sus créditos vigentes.';

-- Endeudamiento: qué porcentaje de los ingresos se va en cuotas de créditos vigentes.
CREATE FUNCTION fn_endeudamiento(p_id_cliente INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT round(fn_compromiso_mensual(c.id_cliente) / c.ingresos_mensuales * 100, 2)
      FROM cliente c
     WHERE c.id_cliente = p_id_cliente;
$$;
COMMENT ON FUNCTION fn_endeudamiento(INTEGER) IS 'Porcentaje de los ingresos de un cliente comprometido en cuotas de créditos vigentes.';

-- Días de mora a una fecha de corte: días desde la cuota sin pagar más antigua ya vencida.
CREATE FUNCTION fn_dias_mora(p_id_credito INTEGER, p_fecha_corte DATE DEFAULT CURRENT_DATE) RETURNS INTEGER
LANGUAGE sql STABLE AS $$
    SELECT COALESCE(p_fecha_corte - MIN(q.fecha_vencimiento), 0)
      FROM cuota q
     WHERE q.id_credito = p_id_credito
       AND q.estado <> 'PAGADA'
       AND q.fecha_vencimiento < p_fecha_corte;
$$;
COMMENT ON FUNCTION fn_dias_mora(INTEGER, DATE) IS 'Días de mora de un crédito a una fecha de corte (hoy si no se indica): días transcurridos desde su cuota impaga más antigua. 0 = al día.';

-- Saldo de capital del crédito: lo que el cliente todavía debe del dinero prestado.
-- En cada cuota el pago cubre primero el interés y después el capital, así que el
-- capital pendiente de una cuota es el menor entre su capital y lo que le falta por pagar.
CREATE FUNCTION fn_saldo_credito(p_id_credito INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT COALESCE(SUM(LEAST(q.capital, q.capital + q.interes - COALESCE(a.aplicado, 0))), 0)
      FROM cuota q
      LEFT JOIN (SELECT pc.id_cuota, SUM(pc.valor_aplicado) AS aplicado
                   FROM pago_cuota pc
                  GROUP BY pc.id_cuota) a ON a.id_cuota = q.id_cuota
     WHERE q.id_credito = p_id_credito;
$$;
COMMENT ON FUNCTION fn_saldo_credito(INTEGER) IS 'Saldo de capital de un crédito: capital de sus cuotas que aún no se ha pagado (cada pago cubre primero el interés de la cuota y luego su capital).';

-- Valor de una variable de riesgo para una solicitud. Es el «diccionario» de lo que
-- pueden medir las reglas: cada variable de regla_riesgo.variable se calcula aquí.
CREATE FUNCTION fn_valor_variable(p_id_solicitud INTEGER, p_variable TEXT) RETURNS NUMERIC
LANGUAGE plpgsql STABLE AS $$
DECLARE
    s        RECORD;
    v_cuota  NUMERIC;   -- cuota mensual que tendría el crédito solicitado
    v_valor  NUMERIC;
BEGIN
    SELECT so.id_solicitud, so.id_cliente, so.monto_solicitado, so.plazo_meses,
           p.tasa_mensual, c.ingresos_mensuales, c.fecha_inicio_actividad, se.riesgo_sector
      INTO s
      FROM solicitud_credito so
      JOIN cliente c           ON c.id_cliente  = so.id_cliente
      JOIN sector_economico se ON se.id_sector  = c.id_sector
      JOIN producto_credito p  ON p.id_producto = so.id_producto
     WHERE so.id_solicitud = p_id_solicitud;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe la solicitud %.', p_id_solicitud USING ERRCODE = 'RC404';
    END IF;

    v_cuota := fn_cuota_mensual(s.monto_solicitado, s.tasa_mensual, s.plazo_meses);

    v_valor := CASE p_variable
        -- Porcentaje del ingreso que se llevaría la cuota nueva.
        WHEN 'CUOTA_INGRESO_PCT'   THEN v_cuota / s.ingresos_mensuales * 100
        -- Cuántas veces cabe la cuota nueva en la capacidad de pago (menos de 1 = no le alcanza).
        WHEN 'COBERTURA_CUOTA'     THEN fn_capacidad_pago(s.id_cliente) / v_cuota
        -- Porcentaje del ingreso comprometido sumando créditos vigentes y la cuota nueva.
        WHEN 'ENDEUDAMIENTO_PCT'   THEN (fn_compromiso_mensual(s.id_cliente) + v_cuota) / s.ingresos_mensuales * 100
        -- Meses completos de actividad laboral o de la empresa.
        WHEN 'ANTIGUEDAD_MESES'    THEN extract(YEAR  FROM age(CURRENT_DATE, s.fecha_inicio_actividad)) * 12
                                      + extract(MONTH FROM age(CURRENT_DATE, s.fecha_inicio_actividad))
        -- Riesgo del sector económico del cliente (1 a 5).
        WHEN 'RIESGO_SECTOR'       THEN s.riesgo_sector
        -- Mayor número de días de mora entre los créditos vigentes del cliente.
        WHEN 'DIAS_MORA_MAX'       THEN (SELECT COALESCE(MAX(fn_dias_mora(cr.id_credito)), 0)
                                           FROM credito cr
                                           JOIN solicitud_credito s2 ON s2.id_solicitud = cr.id_solicitud
                                          WHERE s2.id_cliente = s.id_cliente AND cr.estado = 'VIGENTE')
        -- Cuántos créditos vigentes tiene el cliente.
        WHEN 'CREDITOS_VIGENTES'   THEN (SELECT count(*)
                                           FROM credito cr
                                           JOIN solicitud_credito s2 ON s2.id_solicitud = cr.id_solicitud
                                          WHERE s2.id_cliente = s.id_cliente AND cr.estado = 'VIGENTE')
        -- Solicitudes rechazadas al cliente en los últimos 12 meses.
        WHEN 'RECHAZOS_12M'        THEN (SELECT count(*)
                                           FROM solicitud_credito s3
                                          WHERE s3.id_cliente = s.id_cliente
                                            AND s3.estado = 'RECHAZADA'
                                            AND s3.id_solicitud <> p_id_solicitud
                                            AND s3.fecha_solicitud >= now() - INTERVAL '12 months')
        -- Cuántos ingresos mensuales representa el monto pedido.
        WHEN 'MONTO_INGRESO_VECES' THEN s.monto_solicitado / s.ingresos_mensuales
        -- Plazo pedido, en meses.
        WHEN 'PLAZO_MESES'         THEN s.plazo_meses
    END;

    IF v_valor IS NULL THEN
        RAISE EXCEPTION 'La variable de riesgo «%» no existe.', p_variable USING ERRCODE = 'RC422';
    END IF;
    RETURN round(v_valor, 2);
END $$;
COMMENT ON FUNCTION fn_valor_variable(INTEGER, TEXT) IS 'Calcula el valor de una variable de riesgo (cuota/ingreso, cobertura, endeudamiento, antigüedad, sector, mora, etc.) para una solicitud.';

-- ¿Se cumple la condición «valor OPERADOR umbral»?
CREATE FUNCTION fn_cumple_regla(p_valor NUMERIC, p_operador TEXT, p_umbral NUMERIC) RETURNS BOOLEAN
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE p_operador
               WHEN '<'  THEN p_valor <  p_umbral
               WHEN '<=' THEN p_valor <= p_umbral
               WHEN '>'  THEN p_valor >  p_umbral
               WHEN '>=' THEN p_valor >= p_umbral
               WHEN '='  THEN p_valor =  p_umbral
               WHEN '<>' THEN p_valor <> p_umbral
           END;
$$;
COMMENT ON FUNCTION fn_cumple_regla(NUMERIC, TEXT, NUMERIC) IS 'Compara un valor con un umbral usando el operador de una regla y dice si la condición se cumple.';

-- Todas las reglas activas aplicadas a una solicitud, una fila por regla.
CREATE FUNCTION fn_reglas_aplicadas(p_id_solicitud INTEGER)
RETURNS TABLE (id_regla INTEGER, codigo VARCHAR, nombre VARCHAR, variable VARCHAR, operador VARCHAR,
               umbral NUMERIC, puntos SMALLINT, valor_observado NUMERIC, aplica BOOLEAN, puntos_obtenidos INTEGER)
LANGUAGE sql STABLE AS $$
    SELECT r.id_regla, r.codigo, r.nombre, r.variable, r.operador, r.umbral, r.puntos,
           v.valor,
           fn_cumple_regla(v.valor, r.operador, r.umbral),
           CASE WHEN fn_cumple_regla(v.valor, r.operador, r.umbral) THEN r.puntos::INTEGER ELSE 0 END
      FROM regla_riesgo r
     CROSS JOIN LATERAL (SELECT fn_valor_variable(p_id_solicitud, r.variable) AS valor) v
     WHERE r.activa
     ORDER BY r.codigo;
$$;
COMMENT ON FUNCTION fn_reglas_aplicadas(INTEGER) IS 'Aplica cada regla activa a una solicitud y devuelve, regla por regla, el valor observado, si la condición se cumple y los puntos que suma.';

-- Puntaje de riesgo: suma de los puntos de las reglas que se cumplen (nunca menos de 0).
CREATE FUNCTION fn_puntaje_riesgo(p_id_solicitud INTEGER) RETURNS INTEGER
LANGUAGE sql STABLE AS $$
    SELECT GREATEST(0, COALESCE(SUM(r.puntos_obtenidos), 0))::INTEGER
      FROM fn_reglas_aplicadas(p_id_solicitud) r;
$$;
COMMENT ON FUNCTION fn_puntaje_riesgo(INTEGER) IS 'Puntaje de riesgo de una solicitud: suma de los puntos de las reglas activas que se cumplen. Más puntos = más riesgo.';

-- Nivel de riesgo según los cortes de la tabla parametro.
CREATE FUNCTION fn_nivel_riesgo(p_puntaje INTEGER) RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT CASE
               WHEN p_puntaje >= fn_parametro('PUNTAJE_ALTO_DESDE')  THEN 'ALTO'
               WHEN p_puntaje >= fn_parametro('PUNTAJE_MEDIO_DESDE') THEN 'MEDIO'
               ELSE 'BAJO'
           END;
$$;
COMMENT ON FUNCTION fn_nivel_riesgo(INTEGER) IS 'Convierte un puntaje en nivel de riesgo (BAJO, MEDIO o ALTO) con los cortes PUNTAJE_MEDIO_DESDE y PUNTAJE_ALTO_DESDE.';

-- Decisión automática por nivel: BAJO se aprueba, ALTO se rechaza y MEDIO lo decide una persona.
CREATE FUNCTION fn_decision_por_nivel(p_nivel TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE p_nivel
               WHEN 'BAJO'  THEN 'APROBADA'
               WHEN 'MEDIO' THEN 'EN_REVISION'
               WHEN 'ALTO'  THEN 'RECHAZADA'
           END;
$$;
COMMENT ON FUNCTION fn_decision_por_nivel(TEXT) IS 'Decisión automática de cada nivel de riesgo: BAJO → APROBADA, MEDIO → EN_REVISION (decide un aprobador), ALTO → RECHAZADA.';

-- =====================================================================================
-- PARTE B · SEGURIDAD
-- Todas son SECURITY DEFINER: se ejecutan con los permisos de su dueño. Así la API puede
-- iniciar sesión o crear usuarios SIN tener permiso para leer clave_hash ni la tabla sesion.
-- =====================================================================================

-- Huella SHA-256 (hexadecimal) de un token. Es lo único del token que se guarda.
CREATE FUNCTION seguridad.fn_hash_token(p_token TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT encode(sha256(convert_to(COALESCE(p_token, ''), 'UTF8')), 'hex');
$$;
COMMENT ON FUNCTION seguridad.fn_hash_token(TEXT) IS 'Devuelve el SHA-256 en hexadecimal de un token de sesión.';

-- Política de claves: mínimo 8 caracteres, con al menos una letra y un número.
CREATE FUNCTION seguridad.fn_validar_clave(p_clave TEXT) RETURNS VOID
LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
    IF p_clave IS NULL OR length(p_clave) < 8 OR p_clave !~ '[A-Za-z]' OR p_clave !~ '[0-9]' THEN
        RAISE EXCEPTION 'La clave debe tener al menos 8 caracteres, con letras y números.' USING ERRCODE = 'RC422';
    END IF;
END $$;
COMMENT ON FUNCTION seguridad.fn_validar_clave(TEXT) IS 'Comprueba la política de claves (8 caracteres o más, con letras y números).';

-- Crea un usuario y guarda su clave cifrada con bcrypt. Devuelve el id nuevo.
CREATE FUNCTION seguridad.fn_crear_usuario(p_nombre_usuario TEXT, p_nombre_completo TEXT, p_rol TEXT, p_clave TEXT)
RETURNS INTEGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
DECLARE
    v_id INTEGER;
BEGIN
    PERFORM seguridad.fn_validar_clave(p_clave);
    INSERT INTO seguridad.usuario (nombre_usuario, nombre_completo, rol, clave_hash)
    VALUES (lower(btrim(p_nombre_usuario)), btrim(p_nombre_completo), upper(btrim(p_rol)),
            extensiones.crypt(p_clave, extensiones.gen_salt('bf', 10)))
    RETURNING id_usuario INTO v_id;
    RETURN v_id;
END $$;
COMMENT ON FUNCTION seguridad.fn_crear_usuario(TEXT, TEXT, TEXT, TEXT) IS 'Crea un usuario con la clave cifrada en bcrypt (pgcrypto). Es la única forma en que la API puede crear usuarios.';

-- Cambia la clave de un usuario y cierra todas sus sesiones.
CREATE FUNCTION seguridad.fn_cambiar_clave(p_id_usuario INTEGER, p_clave_nueva TEXT) RETURNS VOID
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
BEGIN
    PERFORM seguridad.fn_validar_clave(p_clave_nueva);
    UPDATE seguridad.usuario
       SET clave_hash = extensiones.crypt(p_clave_nueva, extensiones.gen_salt('bf', 10)),
           intentos_fallidos = 0,
           bloqueado_hasta = NULL
     WHERE id_usuario = p_id_usuario;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe el usuario %.', p_id_usuario USING ERRCODE = 'RC404';
    END IF;
    DELETE FROM seguridad.sesion WHERE id_usuario = p_id_usuario;
END $$;
COMMENT ON FUNCTION seguridad.fn_cambiar_clave(INTEGER, TEXT) IS 'Reemplaza la clave de un usuario (bcrypt), quita el bloqueo y cierra sus sesiones abiertas.';

-- Inicio de sesión. Si la clave es correcta devuelve UNA fila con el token; si no, NINGUNA.
-- No lanza error cuando la clave es incorrecta: un error desharía la transacción y con ella
-- el conteo de intentos fallidos. La API responde 401 cuando no recibe fila.
CREATE FUNCTION seguridad.fn_iniciar_sesion(p_usuario TEXT, p_clave TEXT)
RETURNS TABLE (token TEXT, id_usuario INTEGER, nombre_usuario VARCHAR, nombre_completo VARCHAR,
               rol VARCHAR, nivel SMALLINT, expira_en TIMESTAMPTZ)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
#variable_conflict use_column
DECLARE
    u         seguridad.usuario%ROWTYPE;
    v_token   TEXT;
    v_expira  TIMESTAMPTZ;
BEGIN
    SELECT us.* INTO u
      FROM seguridad.usuario us
     WHERE us.nombre_usuario = lower(btrim(COALESCE(p_usuario, '')))
       FOR UPDATE;

    IF NOT FOUND THEN
        -- Se hace el mismo trabajo de bcrypt para no revelar por el tiempo de respuesta si el usuario existe.
        PERFORM extensiones.crypt(COALESCE(p_clave, ''), extensiones.gen_salt('bf', 10));
        RETURN;
    END IF;

    IF NOT u.activo OR (u.bloqueado_hasta IS NOT NULL AND u.bloqueado_hasta > now()) THEN
        RETURN;                                           -- inactivo o bloqueado: no entra
    END IF;

    IF u.clave_hash <> extensiones.crypt(COALESCE(p_clave, ''), u.clave_hash) THEN
        UPDATE seguridad.usuario us
           SET intentos_fallidos = us.intentos_fallidos + 1,
               bloqueado_hasta   = CASE WHEN us.intentos_fallidos + 1 >= fn_parametro('INTENTOS_MAX')
                                        THEN now() + make_interval(mins => fn_parametro('MINUTOS_BLOQUEO')::INTEGER)
                                   END
         WHERE us.id_usuario = u.id_usuario;
        RETURN;                                           -- clave incorrecta: no entra
    END IF;

    -- Clave correcta: se reinician los intentos y se abre la sesión.
    UPDATE seguridad.usuario us
       SET intentos_fallidos = 0, bloqueado_hasta = NULL, ultimo_acceso = now()
     WHERE us.id_usuario = u.id_usuario;

    DELETE FROM seguridad.sesion s WHERE s.expira_en < now();        -- limpieza de sesiones vencidas

    v_token  := encode(extensiones.gen_random_bytes(32), 'hex');     -- 256 bits aleatorios
    v_expira := now() + make_interval(mins => (fn_parametro('HORAS_SESION') * 60)::INTEGER);
    INSERT INTO seguridad.sesion (token_hash, id_usuario, expira_en)
    VALUES (seguridad.fn_hash_token(v_token), u.id_usuario, v_expira);

    RETURN QUERY
    SELECT v_token, u.id_usuario, u.nombre_usuario, u.nombre_completo, u.rol, r.nivel, v_expira
      FROM seguridad.rol r
     WHERE r.codigo = u.rol;
END $$;
COMMENT ON FUNCTION seguridad.fn_iniciar_sesion(TEXT, TEXT) IS 'Compara la clave con el hash bcrypt dentro de la base. Si coincide crea una sesión y entrega un token aleatorio (guarda solo su SHA-256); si no, cuenta el intento fallido y bloquea la cuenta al llegar al máximo.';

-- Valida un token y el nivel mínimo. Es la función que decide el acceso en CADA petición.
--   RC401 = sin sesión válida    RC403 = el rol no alcanza el nivel pedido
-- Además deja anotado en la transacción quién es el usuario (app.id_usuario) para que el
-- trigger de auditoría lo registre.
CREATE FUNCTION seguridad.fn_usuario_de_sesion(p_token TEXT, p_nivel_minimo INTEGER DEFAULT 1)
RETURNS TABLE (id_usuario INTEGER, nombre_usuario VARCHAR, nombre_completo VARCHAR,
               rol VARCHAR, nivel SMALLINT, expira_en TIMESTAMPTZ)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
#variable_conflict use_column
DECLARE
    v RECORD;
BEGIN
    SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo, u.rol, r.nivel, s.expira_en
      INTO v
      FROM seguridad.sesion s
      JOIN seguridad.usuario u ON u.id_usuario = s.id_usuario
      JOIN seguridad.rol r     ON r.codigo = u.rol
     WHERE s.token_hash = seguridad.fn_hash_token(p_token)
       AND s.expira_en > now()
       AND u.activo;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Inicia sesión: la sesión no existe, ya venció o el usuario está inactivo.'
              USING ERRCODE = 'RC401';
    END IF;

    IF v.nivel < p_nivel_minimo THEN
        RAISE EXCEPTION 'El rol % (nivel %) no puede hacer esta acción: se requiere nivel % o superior.',
              v.rol, v.nivel, p_nivel_minimo USING ERRCODE = 'RC403';
    END IF;

    PERFORM set_config('app.id_usuario', v.id_usuario::TEXT, TRUE);   -- TRUE = solo durante esta transacción

    RETURN QUERY SELECT v.id_usuario, v.nombre_usuario, v.nombre_completo, v.rol, v.nivel, v.expira_en;
END $$;
COMMENT ON FUNCTION seguridad.fn_usuario_de_sesion(TEXT, INTEGER) IS 'Decide el acceso: busca la sesión por el hash del token, comprueba que no haya vencido y que el rol tenga el nivel mínimo. Responde RC401 o RC403, y anota el usuario para la auditoría.';

-- Cierre de sesión: borra la fila. El token deja de servir de inmediato.
CREATE FUNCTION seguridad.fn_cerrar_sesion(p_token TEXT) RETURNS BOOLEAN
LANGUAGE plpgsql SECURITY DEFINER SET search_path = seguridad, public, pg_temp AS $$
BEGIN
    DELETE FROM seguridad.sesion WHERE token_hash = seguridad.fn_hash_token(p_token);
    RETURN FOUND;
END $$;
COMMENT ON FUNCTION seguridad.fn_cerrar_sesion(TEXT) IS 'Cierra la sesión borrando su fila. Devuelve TRUE si la sesión existía.';
