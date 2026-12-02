-- =====================================================================================
-- 04_views.sql · Vistas (13)
--
--   vw_creditos                 todos los créditos con cliente, producto, saldo y mora   (multitabla)
--   vw_cartera_vigente          solo los créditos VIGENTES                               (multitabla)
--   vw_mora_por_rango           cartera agrupada por rangos de días de mora
--   vw_solicitudes              todas las solicitudes con cliente, producto y evaluación  (multitabla)
--   vw_solicitudes_pendientes   solicitudes que esperan una acción, con su siguiente paso
--   vw_resumen_riesgo           evaluaciones agrupadas por nivel de riesgo
--   vw_detalle_evaluacion       regla por regla: valor, condición, si aplicó y puntos     (multitabla)
--   vw_alertas                  alertas con el cliente y el crédito afectados             (multitabla)
--   vw_indicadores              una fila con los indicadores del tablero
--   vw_objetos_esquema          inventario en vivo de los objetos de la base
--   vw_diccionario_datos        diccionario de datos en vivo: cada columna con tipo, claves y descripción
--   vw_filas_por_tabla          cuántas filas tiene cada tabla
--   seguridad.vw_auditoria      bitácora con el nombre del usuario
--
-- Una vista es una consulta guardada con nombre: no duplica datos. La API lee de aquí
-- para no repetir los JOIN en el código.
-- =====================================================================================
SET client_min_messages = warning;
SET search_path = public, seguridad;

-- -------------------------------------------------------------------------------------
-- Créditos con todo lo necesario para verlos en pantalla. Une 6 tablas (credito, solicitud_credito,
-- cliente, producto_credito, usuario y cuota) y usa 3 funciones.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_creditos AS
SELECT cr.id_credito,
       cr.id_solicitud,
       cl.id_cliente,
       cl.nombre                                                              AS cliente,
       cl.tipo_documento || ' ' || cl.numero_documento                        AS documento,
       p.nombre                                                               AS producto,
       s.monto_solicitado                                                     AS monto,
       s.plazo_meses,
       cr.tasa_mensual,
       cr.fecha_desembolso,
       cr.estado,
       fn_cuota_mensual(s.monto_solicitado, cr.tasa_mensual, s.plazo_meses)   AS cuota_mensual,
       q.cuotas_total,
       q.cuotas_pagadas,
       q.cuotas_vencidas,
       q.proximo_vencimiento,
       fn_saldo_credito(cr.id_credito)                                        AS saldo,
       fn_dias_mora(cr.id_credito)                                            AS dias_mora,
       CASE WHEN cr.estado = 'PAGADO'            THEN 'PAGADO'
            WHEN fn_dias_mora(cr.id_credito) > 0 THEN 'EN_MORA'
            ELSE 'AL_DIA' END                                                 AS situacion,
       u.nombre_usuario                                                       AS desembolsado_por
  FROM credito cr
  JOIN solicitud_credito s ON s.id_solicitud = cr.id_solicitud
  JOIN cliente cl          ON cl.id_cliente  = s.id_cliente
  JOIN producto_credito p  ON p.id_producto  = s.id_producto
  JOIN seguridad.usuario u ON u.id_usuario   = cr.id_usuario_desembolso
 CROSS JOIN LATERAL (
        SELECT count(*)                                              AS cuotas_total,
               count(*) FILTER (WHERE c.estado = 'PAGADA')           AS cuotas_pagadas,
               count(*) FILTER (WHERE c.estado = 'VENCIDA')          AS cuotas_vencidas,
               MIN(c.fecha_vencimiento) FILTER (WHERE c.estado <> 'PAGADA') AS proximo_vencimiento
          FROM cuota c
         WHERE c.id_credito = cr.id_credito) q;
COMMENT ON VIEW vw_creditos IS 'Todos los créditos con cliente, producto, cuota mensual, avance de cuotas, saldo de capital, días de mora y situación (AL_DIA, EN_MORA o PAGADO). Une 6 tablas.';

CREATE VIEW vw_cartera_vigente AS
SELECT * FROM vw_creditos WHERE estado = 'VIGENTE';
COMMENT ON VIEW vw_cartera_vigente IS 'Cartera vigente: créditos sin terminar de pagar, con cliente, saldo y días de mora. Es la vista multitabla principal del sistema.';

-- -------------------------------------------------------------------------------------
-- Mora por rangos. Siempre devuelve los 5 rangos, aunque alguno esté en cero.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_mora_por_rango AS
SELECT r.orden,
       r.rango,
       count(c.id_credito)        AS creditos,
       COALESCE(SUM(c.saldo), 0)  AS saldo
  FROM (VALUES (1, 'Al día',           0,     0),
               (2, '1 a 30 días',      1,    30),
               (3, '31 a 60 días',    31,    60),
               (4, '61 a 90 días',    61,    90),
               (5, 'Más de 90 días',  91, 99999)) AS r (orden, rango, desde, hasta)
  LEFT JOIN vw_cartera_vigente c ON c.dias_mora BETWEEN r.desde AND r.hasta
 GROUP BY r.orden, r.rango
 ORDER BY r.orden;
COMMENT ON VIEW vw_mora_por_rango IS 'Cartera vigente agrupada por rangos de días de mora (al día, 1-30, 31-60, 61-90 y más de 90): número de créditos y saldo de cada rango.';

-- -------------------------------------------------------------------------------------
-- Solicitudes con su evaluación (si ya la tienen) y su crédito (si ya se desembolsó).
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_solicitudes AS
SELECT s.id_solicitud,
       s.fecha_solicitud,
       s.estado,
       cl.id_cliente,
       cl.nombre                                                             AS cliente,
       cl.tipo_documento || ' ' || cl.numero_documento                       AS documento,
       cl.activo                                                             AS cliente_activo,
       p.id_producto,
       p.nombre                                                              AS producto,
       s.monto_solicitado,
       s.plazo_meses,
       p.tasa_mensual,
       fn_cuota_mensual(s.monto_solicitado, p.tasa_mensual, s.plazo_meses)   AS cuota_estimada,
       s.destino,
       ur.nombre_usuario                                                     AS radicada_por,
       e.id_evaluacion,
       e.puntaje,
       e.nivel,
       fn_decision_por_nivel(e.nivel)                                        AS decision_automatica,
       e.decision_final,
       (e.decision_final IS NOT NULL)                                        AS evaluacion_cerrada,
       e.evaluada_en,
       ue.nombre_usuario                                                     AS evaluada_por,
       e.decidida_en,
       ud.nombre_usuario                                                     AS decidida_por,
       e.observacion,
       cr.id_credito
  FROM solicitud_credito s
  JOIN cliente cl               ON cl.id_cliente  = s.id_cliente
  JOIN producto_credito p       ON p.id_producto  = s.id_producto
  JOIN seguridad.usuario ur     ON ur.id_usuario  = s.id_usuario_registro
  LEFT JOIN evaluacion_riesgo e ON e.id_solicitud = s.id_solicitud
  LEFT JOIN seguridad.usuario ue ON ue.id_usuario = e.id_usuario_evalua
  LEFT JOIN seguridad.usuario ud ON ud.id_usuario = e.id_usuario_decide
  LEFT JOIN credito cr          ON cr.id_solicitud = s.id_solicitud;
COMMENT ON VIEW vw_solicitudes IS 'Todas las solicitudes con cliente, producto, cuota estimada, evaluación (puntaje, nivel, decisión) y crédito generado. Une 6 tablas.';

CREATE VIEW vw_solicitudes_pendientes AS
SELECT v.id_solicitud,
       v.fecha_solicitud,
       v.estado,
       v.id_cliente,
       v.cliente,
       v.documento,
       v.producto,
       v.monto_solicitado,
       v.plazo_meses,
       v.cuota_estimada,
       v.radicada_por,
       -- Antes de evaluar se muestra el puntaje que daría hoy; después, el que quedó guardado.
       COALESCE(v.puntaje, fn_puntaje_riesgo(v.id_solicitud))                 AS puntaje,
       COALESCE(v.nivel, fn_nivel_riesgo(fn_puntaje_riesgo(v.id_solicitud)))  AS nivel,
       (v.id_evaluacion IS NULL)                                              AS puntaje_preliminar,
       (CURRENT_DATE - v.fecha_solicitud::DATE)                               AS dias_en_espera,
       CASE v.estado
            WHEN 'RADICADA'    THEN 'Evaluar'
            WHEN 'EN_REVISION' THEN 'Decidir'
            WHEN 'APROBADA'    THEN 'Desembolsar'
       END                                                                    AS siguiente_paso,
       CASE v.estado WHEN 'RADICADA' THEN 1 ELSE 2 END                        AS nivel_requerido
  FROM vw_solicitudes v
 WHERE v.estado IN ('RADICADA', 'EN_REVISION', 'APROBADA');
COMMENT ON VIEW vw_solicitudes_pendientes IS 'Solicitudes que esperan una acción: evaluar (RADICADA), decidir (EN_REVISION) o desembolsar (APROBADA), con su puntaje y el nivel de rol que puede atenderlas.';

-- -------------------------------------------------------------------------------------
-- Resumen de riesgo. Siempre devuelve los 3 niveles, aunque alguno esté en cero.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_resumen_riesgo AS
SELECT n.orden,
       n.nivel,
       count(e.id_evaluacion)                                           AS evaluaciones,
       COALESCE(round(AVG(e.puntaje), 1), 0)                            AS puntaje_promedio,
       count(*) FILTER (WHERE e.decision_final = 'APROBADA')            AS aprobadas,
       count(*) FILTER (WHERE e.decision_final = 'RECHAZADA')           AS rechazadas,
       count(e.id_evaluacion) FILTER (WHERE e.decision_final IS NULL)   AS en_revision
  FROM (VALUES (1, 'BAJO'), (2, 'MEDIO'), (3, 'ALTO')) AS n (orden, nivel)
  LEFT JOIN evaluacion_riesgo e ON e.nivel = n.nivel
 GROUP BY n.orden, n.nivel
 ORDER BY n.orden;
COMMENT ON VIEW vw_resumen_riesgo IS 'Evaluaciones agrupadas por nivel de riesgo: cuántas hay, su puntaje promedio y cuántas terminaron aprobadas, rechazadas o siguen en revisión.';

-- -------------------------------------------------------------------------------------
-- Detalle de una evaluación: muestra qué reglas aplicaron y cuántos puntos dio cada una.
-- «aplica» y «puntos_obtenidos» se CALCULAN con lo que quedó guardado; no se almacenan.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_detalle_evaluacion AS
SELECT d.id_evaluacion,
       e.id_solicitud,
       r.id_regla,
       r.codigo,
       r.nombre                                                    AS regla,
       r.variable,
       d.valor_observado,
       d.operador,
       d.umbral,
       fn_cumple_regla(d.valor_observado, d.operador, d.umbral)    AS aplica,
       d.puntos                                                    AS puntos_regla,
       CASE WHEN fn_cumple_regla(d.valor_observado, d.operador, d.umbral)
            THEN d.puntos::INTEGER ELSE 0 END                      AS puntos_obtenidos
  FROM evaluacion_detalle d
  JOIN evaluacion_riesgo e ON e.id_evaluacion = d.id_evaluacion
  JOIN regla_riesgo r      ON r.id_regla      = d.id_regla;
COMMENT ON VIEW vw_detalle_evaluacion IS 'Detalle de cada evaluación regla por regla: valor observado, condición usada, si la regla aplicó y cuántos puntos sumó.';

-- -------------------------------------------------------------------------------------
-- Alertas con el cliente resuelto: por la cuota (mora) o directamente (las demás).
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_alertas AS
SELECT a.id_alerta,
       a.tipo,
       CASE WHEN a.cerrada_en IS NULL THEN 'ABIERTA' ELSE 'CERRADA' END   AS estado,
       a.mensaje,
       a.creada_en,
       COALESCE(a.id_cliente, s.id_cliente)                               AS id_cliente,
       cl.nombre                                                          AS cliente,
       q.id_credito,
       a.id_cuota,
       q.numero                                                           AS numero_cuota,
       a.cerrada_en,
       u.nombre_usuario                                                   AS cerrada_por,
       a.nota_cierre
  FROM alerta a
  LEFT JOIN cuota q             ON q.id_cuota     = a.id_cuota
  LEFT JOIN credito cr          ON cr.id_credito  = q.id_credito
  LEFT JOIN solicitud_credito s ON s.id_solicitud = cr.id_solicitud
  JOIN cliente cl               ON cl.id_cliente  = COALESCE(a.id_cliente, s.id_cliente)
  LEFT JOIN seguridad.usuario u ON u.id_usuario   = a.id_usuario_cierre;
COMMENT ON VIEW vw_alertas IS 'Alertas con su estado (ABIERTA o CERRADA), el cliente afectado, el crédito y la cuota cuando aplica, y quién la cerró.';

-- -------------------------------------------------------------------------------------
-- Indicadores del tablero: una sola fila.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_indicadores AS
SELECT (SELECT count(*) FROM cliente WHERE activo)                                        AS clientes_activos,
       (SELECT count(*) FROM vw_solicitudes_pendientes)                                   AS solicitudes_pendientes,
       (SELECT count(*) FROM vw_cartera_vigente)                                          AS creditos_vigentes,
       (SELECT COALESCE(SUM(saldo), 0) FROM vw_cartera_vigente)                           AS cartera_total,
       (SELECT count(*) FROM vw_cartera_vigente WHERE dias_mora > 0)                      AS creditos_en_mora,
       (SELECT COALESCE(SUM(saldo), 0) FROM vw_cartera_vigente WHERE dias_mora > 0)       AS saldo_en_mora,
       (SELECT COALESCE(round(SUM(saldo) FILTER (WHERE dias_mora > 0) * 100
                              / NULLIF(SUM(saldo), 0), 1), 0) FROM vw_cartera_vigente)    AS indice_mora_pct,
       (SELECT count(*) FROM alerta WHERE cerrada_en IS NULL)                             AS alertas_abiertas,
       (SELECT count(*) FROM evaluacion_riesgo)                                           AS evaluaciones,
       (SELECT COALESCE(round(count(*) FILTER (WHERE decision_final = 'APROBADA') * 100.0
                              / NULLIF(count(*) FILTER (WHERE decision_final IS NOT NULL), 0), 1), 0)
          FROM evaluacion_riesgo)                                                         AS tasa_aprobacion_pct;
COMMENT ON VIEW vw_indicadores IS 'Indicadores del tablero en una fila: clientes, solicitudes pendientes, cartera, mora, alertas abiertas y tasa de aprobación.';

-- -------------------------------------------------------------------------------------
-- Inventario en vivo de los objetos de la base (lee el catálogo de PostgreSQL).
-- Lo usan la vista «Sistema» de la web y scripts/objetos.sql.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_objetos_esquema AS
-- Esquemas
SELECT 'ESQUEMA'::TEXT AS tipo, 1 AS orden, n.nspname::TEXT AS esquema, n.nspname::TEXT AS nombre,
       ''::TEXT AS detalle, COALESCE(obj_description(n.oid, 'pg_namespace'), '') AS descripcion
  FROM pg_namespace n
 WHERE n.nspname IN ('public', 'seguridad', 'extensiones')
UNION ALL
-- Extensiones
SELECT 'EXTENSION', 2, n.nspname, e.extname, 'versión ' || e.extversion,
       COALESCE(obj_description(e.oid, 'pg_extension'), '')
  FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace
 WHERE n.nspname IN ('public', 'seguridad', 'extensiones')
UNION ALL
-- Tablas, vistas, índices y secuencias
SELECT CASE c.relkind WHEN 'r' THEN 'TABLA' WHEN 'v' THEN 'VISTA' WHEN 'i' THEN 'INDICE' WHEN 'S' THEN 'SECUENCIA' END,
       CASE c.relkind WHEN 'r' THEN 3 WHEN 'v' THEN 4 WHEN 'i' THEN 9 WHEN 'S' THEN 10 END,
       n.nspname, c.relname,
       CASE c.relkind
            WHEN 'r' THEN (SELECT count(*) FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped) || ' columnas'
            WHEN 'i' THEN (SELECT 'sobre ' || t.relname
                                  || CASE WHEN i.indisprimary THEN ' · clave primaria' WHEN i.indisunique THEN ' · único' ELSE '' END
                                  || CASE WHEN i.indpred IS NOT NULL THEN ' · parcial' ELSE '' END
                             FROM pg_index i JOIN pg_class t ON t.oid = i.indrelid WHERE i.indexrelid = c.oid)
            ELSE '' END,
       COALESCE(obj_description(c.oid, 'pg_class'), '')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname IN ('public', 'seguridad') AND c.relkind IN ('r', 'v', 'i', 'S')
UNION ALL
-- Funciones, funciones de trigger y procedimientos
SELECT CASE WHEN p.prokind = 'p' THEN 'PROCEDIMIENTO'
            WHEN p.prorettype = 'trigger'::regtype THEN 'FUNCION_TRIGGER'
            ELSE 'FUNCION' END,
       CASE WHEN p.prokind = 'p' THEN 6 WHEN p.prorettype = 'trigger'::regtype THEN 7 ELSE 5 END,
       n.nspname, p.proname,
       '(' || pg_get_function_identity_arguments(p.oid) || ')'
           || CASE WHEN p.prokind = 'f' AND p.prorettype <> 'trigger'::regtype
                   THEN ' → ' || pg_get_function_result(p.oid) ELSE '' END
           || CASE WHEN p.prosecdef THEN ' · SECURITY DEFINER' ELSE '' END,
       COALESCE(obj_description(p.oid, 'pg_proc'), '')
  FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
 WHERE n.nspname IN ('public', 'seguridad')
UNION ALL
-- Triggers
SELECT 'TRIGGER', 8, n.nspname, t.tgname,
       CASE WHEN t.tgtype & 2 = 2 THEN 'BEFORE ' ELSE 'AFTER ' END
           || concat_ws(' OR ', CASE WHEN t.tgtype & 4  = 4  THEN 'INSERT'   END,
                                CASE WHEN t.tgtype & 8  = 8  THEN 'DELETE'   END,
                                CASE WHEN t.tgtype & 16 = 16 THEN 'UPDATE'   END,
                                CASE WHEN t.tgtype & 32 = 32 THEN 'TRUNCATE' END)
           || ' en ' || c.relname || ' → ' || p.proname || '()',
       COALESCE(obj_description(t.oid, 'pg_trigger'), '')
  FROM pg_trigger t
  JOIN pg_class c     ON c.oid = t.tgrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  JOIN pg_proc p      ON p.oid = t.tgfoid
 WHERE NOT t.tgisinternal AND n.nspname IN ('public', 'seguridad')
UNION ALL
-- Restricciones: PK, FK, UNIQUE y CHECK
SELECT CASE k.contype WHEN 'p' THEN 'CLAVE_PRIMARIA' WHEN 'f' THEN 'CLAVE_FORANEA' WHEN 'u' THEN 'UNICA' WHEN 'c' THEN 'CHECK' END,
       CASE k.contype WHEN 'p' THEN 11 WHEN 'f' THEN 12 WHEN 'u' THEN 13 WHEN 'c' THEN 14 END,
       n.nspname, k.conname,
       c.relname || ': ' || pg_get_constraintdef(k.oid),
       ''
  FROM pg_constraint k
  JOIN pg_class c     ON c.oid = k.conrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname IN ('public', 'seguridad') AND k.contype IN ('p', 'f', 'u', 'c')
UNION ALL
-- Roles de PostgreSQL (los internos pg_* no se muestran)
SELECT 'ROL_BD', 15, '', r.rolname,
       concat_ws(' · ', CASE WHEN r.rolsuper THEN 'superusuario' ELSE 'sin superusuario' END,
                        CASE WHEN r.rolcanlogin THEN 'puede conectarse' ELSE 'no se conecta' END),
       COALESCE(shobj_description(r.oid, 'pg_authid'), '')
  FROM pg_roles r
 WHERE r.rolname !~ '^pg_';
COMMENT ON VIEW vw_objetos_esquema IS 'Inventario en vivo de la base: esquemas, extensiones, tablas, vistas, funciones, procedimientos, triggers, índices, secuencias, restricciones y roles, leído del catálogo de PostgreSQL.';

-- -------------------------------------------------------------------------------------
-- Diccionario de datos en vivo: una fila por columna, leída del catálogo. Las descripciones
-- son los COMMENT ON COLUMN de 01_schema.sql, así que el diccionario nunca se desactualiza.
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_diccionario_datos AS
SELECT n.nspname::TEXT                                                     AS esquema,
       c.relname::TEXT                                                     AS tabla,
       a.attnum::INTEGER                                                   AS posicion,
       a.attname::TEXT                                                     AS columna,
       replace(replace(replace(upper(format_type(a.atttypid, a.atttypmod)),
               'CHARACTER VARYING', 'VARCHAR'), 'TIMESTAMP WITH TIME ZONE', 'TIMESTAMPTZ'), 'CHARACTER(', 'CHAR(') AS tipo,
       a.attnotnull                                                        AS obligatorio,
       concat_ws(', ',
           CASE WHEN EXISTS (SELECT 1 FROM pg_constraint k
                              WHERE k.conrelid = c.oid AND k.contype = 'p' AND a.attnum = ANY (k.conkey)) THEN 'PK' END,
           (SELECT string_agg('FK → ' || rc.relname, ', ')
              FROM pg_constraint k JOIN pg_class rc ON rc.oid = k.confrelid
             WHERE k.conrelid = c.oid AND k.contype = 'f' AND a.attnum = ANY (k.conkey)),
           CASE WHEN EXISTS (SELECT 1 FROM pg_constraint k
                              WHERE k.conrelid = c.oid AND k.contype = 'u' AND a.attnum = ANY (k.conkey)) THEN 'UK' END
       )                                                                   AS claves,
       COALESCE(pg_get_expr(d.adbin, d.adrelid),
                CASE WHEN a.attidentity <> '' THEN 'identidad autogenerada' END, '') AS valor_por_defecto,
       COALESCE(col_description(c.oid, a.attnum), '')                      AS descripcion,
       COALESCE(obj_description(c.oid, 'pg_class'), '')                    AS descripcion_tabla
  FROM pg_attribute a
  JOIN pg_class c      ON c.oid = a.attrelid
  JOIN pg_namespace n  ON n.oid = c.relnamespace
  LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
 WHERE c.relkind = 'r'
   AND n.nspname IN ('public', 'seguridad')
   AND a.attnum > 0
   AND NOT a.attisdropped;
COMMENT ON VIEW vw_diccionario_datos IS 'Diccionario de datos en vivo: cada columna de cada tabla con su tipo, si es obligatoria, sus claves (PK, FK, UK), su valor por defecto y su descripción.';

-- -------------------------------------------------------------------------------------
-- Cuántas filas tiene cada tabla. Sirve para ver en vivo que un INSERT o un DELETE
-- cambió la base (vista «Sistema» de la web y scripts/objetos.sql).
-- -------------------------------------------------------------------------------------
CREATE VIEW vw_filas_por_tabla AS
          SELECT 'public'::TEXT AS esquema, 'sector_economico'::TEXT AS tabla, count(*) AS filas FROM sector_economico
UNION ALL SELECT 'public',    'cliente',            count(*) FROM cliente
UNION ALL SELECT 'public',    'producto_credito',   count(*) FROM producto_credito
UNION ALL SELECT 'public',    'solicitud_credito',  count(*) FROM solicitud_credito
UNION ALL SELECT 'public',    'regla_riesgo',       count(*) FROM regla_riesgo
UNION ALL SELECT 'public',    'parametro',          count(*) FROM parametro
UNION ALL SELECT 'public',    'evaluacion_riesgo',  count(*) FROM evaluacion_riesgo
UNION ALL SELECT 'public',    'evaluacion_detalle', count(*) FROM evaluacion_detalle
UNION ALL SELECT 'public',    'credito',            count(*) FROM credito
UNION ALL SELECT 'public',    'cuota',              count(*) FROM cuota
UNION ALL SELECT 'public',    'pago',               count(*) FROM pago
UNION ALL SELECT 'public',    'pago_cuota',         count(*) FROM pago_cuota
UNION ALL SELECT 'public',    'alerta',             count(*) FROM alerta
UNION ALL SELECT 'seguridad', 'rol',                count(*) FROM seguridad.rol
UNION ALL SELECT 'seguridad', 'usuario',            count(*) FROM seguridad.usuario
UNION ALL SELECT 'seguridad', 'sesion',             count(*) FROM seguridad.sesion
UNION ALL SELECT 'seguridad', 'auditoria',          count(*) FROM seguridad.auditoria;
COMMENT ON VIEW vw_filas_por_tabla IS 'Número de filas de cada una de las 17 tablas.';

-- -------------------------------------------------------------------------------------
-- Bitácora de auditoría con el nombre del usuario de la aplicación.
-- -------------------------------------------------------------------------------------
CREATE VIEW seguridad.vw_auditoria AS
SELECT a.id_auditoria,
       a.fecha,
       a.tabla,
       a.operacion,
       a.id_registro,
       a.datos_antes,
       a.datos_despues,
       a.id_usuario,
       COALESCE(u.nombre_usuario, '(directo en la base)') AS usuario_app,
       a.usuario_bd
  FROM seguridad.auditoria a
  LEFT JOIN seguridad.usuario u ON u.id_usuario = a.id_usuario;
COMMENT ON VIEW seguridad.vw_auditoria IS 'Bitácora de auditoría con el nombre del usuario de la aplicación que hizo cada cambio.';
