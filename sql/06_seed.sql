-- =====================================================================================
-- 06_seed.sql · Datos de prueba representativos
--
-- TODOS los datos son ficticios: personas, empresas y documentos inventados para la demo.
--
-- El seed NO inserta a mano evaluaciones, créditos, cuotas ni pagos: llama a los mismos
-- procedimientos que usa la API. Así los datos de prueba pasan por las reglas, los
-- triggers y la auditoría, igual que una operación real.
--
-- Las fechas son RELATIVAS a hoy (CURRENT_DATE): el crédito en mora sigue en mora
-- sin importar el día en que se cree la base.
--
-- Qué deja cargado:
--   3 roles · 3 usuarios de demostración · 7 parámetros · 9 sectores · 4 productos · 14 reglas
--   10 clientes con perfiles de riesgo distintos (uno desactivado y uno sin historial)
--   10 solicitudes: 3 RADICADAS, 1 EN_REVISION, 1 APROBADA, 1 RECHAZADA y 4 DESEMBOLSADAS
--   4 créditos: uno al día, uno recién atrasado, uno en mora de más de 60 días y uno PAGADO
--   alertas generadas por los triggers (mora y sobreendeudamiento)
-- =====================================================================================
SET client_min_messages = warning;
SET search_path = public, seguridad;

-- -------------------------------------------------------------------------------------
-- 1. Roles de la aplicación
-- -------------------------------------------------------------------------------------
INSERT INTO seguridad.rol (codigo, nivel, descripcion) VALUES
 ('ANALISTA',  1, 'Registra clientes y solicitudes, ejecuta la evaluación de riesgo y registra pagos.'),
 ('APROBADOR', 2, 'Todo lo del analista; además decide las solicitudes en revisión, desembolsa, hace el corte de mora, cierra alertas y elimina clientes.'),
 ('ADMIN',     3, 'Todo lo anterior; además administra usuarios, productos, reglas, sectores y parámetros, y consulta la auditoría.');

-- -------------------------------------------------------------------------------------
-- 2. Parámetros generales
-- -------------------------------------------------------------------------------------
INSERT INTO parametro (clave, valor, descripcion) VALUES
 ('PUNTAJE_MEDIO_DESDE',      30, 'Puntaje desde el cual el riesgo es MEDIO (la solicitud pasa a revisión manual).'),
 ('PUNTAJE_ALTO_DESDE',       60, 'Puntaje desde el cual el riesgo es ALTO (la solicitud se rechaza automáticamente).'),
 ('ENDEUDAMIENTO_MAX_PCT',    40, 'Porcentaje máximo de los ingresos que un cliente puede comprometer en cuotas antes de generar alerta.'),
 ('VARIACION_SOSPECHOSA_PCT', 30, 'Variación de ingresos o gastos (en %) que genera alerta si el cliente tiene una solicitud en trámite.'),
 ('HORAS_SESION',              8, 'Horas que dura una sesión antes de vencer.'),
 ('INTENTOS_MAX',              5, 'Claves erradas seguidas que bloquean la cuenta.'),
 ('MINUTOS_BLOQUEO',           5, 'Minutos que dura el bloqueo de una cuenta por intentos fallidos.');

-- -------------------------------------------------------------------------------------
-- 3. Usuarios de demostración
--    Las claves de prueba están en UN solo archivo: sql/usuarios_demo.csv.
--    Aquí se leen y se cifran con bcrypt mediante seguridad.fn_crear_usuario.
-- -------------------------------------------------------------------------------------
CREATE TEMP TABLE tmp_usuarios_demo (
    orden            INTEGER GENERATED ALWAYS AS IDENTITY,
    nombre_usuario   TEXT,
    nombre_completo  TEXT,
    rol              TEXT,
    clave            TEXT
);
\copy tmp_usuarios_demo (nombre_usuario, nombre_completo, rol, clave) FROM '/docker-entrypoint-initdb.d/usuarios_demo.csv' WITH (FORMAT csv, HEADER true)

DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN SELECT * FROM tmp_usuarios_demo ORDER BY orden LOOP
        PERFORM seguridad.fn_crear_usuario(r.nombre_usuario, r.nombre_completo, r.rol, r.clave);
    END LOOP;
END $$;
DROP TABLE tmp_usuarios_demo;

-- -------------------------------------------------------------------------------------
-- 4. Catálogos del negocio
-- -------------------------------------------------------------------------------------
INSERT INTO sector_economico (nombre, riesgo_sector) VALUES
 ('Salud y servicios médicos',   1),
 ('Educación',                   1),
 ('Tecnología y software',       2),
 ('Servicios profesionales',     2),
 ('Comercio al por menor',       3),
 ('Transporte y logística',      3),
 ('Agricultura y ganadería',     4),
 ('Construcción',                4),
 ('Restaurantes y turismo',      5);

INSERT INTO producto_credito (nombre, descripcion, tasa_mensual, plazo_max_meses, monto_min, monto_max) VALUES
 ('Libre inversión',            'Crédito de consumo para personas, sin destino específico.',         1.90, 60,  1000000,  50000000),
 ('Microcrédito productivo',    'Capital para negocios pequeños y trabajadores independientes.',     2.40, 36,   500000,  25000000),
 ('Capital de trabajo pyme',    'Liquidez para inventario, nómina y operación de empresas.',         1.60, 48, 10000000, 300000000),
 ('Compra de equipos',          'Financiación de maquinaria, equipos y vehículos de trabajo.',       1.45, 72, 20000000, 500000000);

-- Reglas de riesgo: «si VARIABLE OPERADOR UMBRAL, suma PUNTOS». Más puntos = más riesgo.
INSERT INTO regla_riesgo (codigo, nombre, variable, operador, umbral, puntos, activa) VALUES
 ('R01', 'La cuota supera el 30 % del ingreso',                       'CUOTA_INGRESO_PCT',   '>',  30,   20, TRUE),
 ('R02', 'La cuota supera el 45 % del ingreso',                       'CUOTA_INGRESO_PCT',   '>',  45,   20, TRUE),
 ('R03', 'La capacidad de pago no alcanza para la cuota',             'COBERTURA_CUOTA',     '<',   1,   40, TRUE),
 ('R04', 'La capacidad de pago cubre la cuota con poco margen',       'COBERTURA_CUOTA',     '<', 1.5,   15, TRUE),
 ('R05', 'Endeudamiento total mayor al 50 % del ingreso',             'ENDEUDAMIENTO_PCT',   '>',  50,   15, TRUE),
 ('R06', 'Menos de un año de actividad',                              'ANTIGUEDAD_MESES',    '<',  12,   15, TRUE),
 ('R07', 'Cinco años o más de actividad (resta riesgo)',              'ANTIGUEDAD_MESES',    '>=', 60,  -10, TRUE),
 ('R08', 'Sector económico de riesgo alto',                           'RIESGO_SECTOR',       '>=',  4,   15, TRUE),
 ('R09', 'Tiene cuotas en mora',                                      'DIAS_MORA_MAX',       '>',   0,   20, TRUE),
 ('R10', 'Mora mayor a 30 días',                                      'DIAS_MORA_MAX',       '>',  30,   30, TRUE),
 ('R11', 'Dos o más solicitudes rechazadas en el último año',         'RECHAZOS_12M',        '>=',  2,   10, TRUE),
 ('R12', 'Pide más de 12 veces su ingreso mensual',                   'MONTO_INGRESO_VECES', '>',  12,   10, TRUE),
 ('R13', 'Ya tiene dos o más créditos vigentes',                      'CREDITOS_VIGENTES',   '>=',  2,   10, TRUE),
 ('R14', 'Plazo mayor a cuatro años',                                 'PLAZO_MESES',         '>',  48,    5, FALSE);

-- -------------------------------------------------------------------------------------
-- 5. Clientes (ficticios), con perfiles de riesgo distintos
--    La antigüedad se carga como «meses de actividad» contados hacia atrás desde hoy,
--    para que el perfil de riesgo de cada cliente no cambie con el paso del tiempo.
-- -------------------------------------------------------------------------------------
INSERT INTO cliente (tipo_persona, tipo_documento, numero_documento, nombre, id_sector,
                     ingresos_mensuales, gastos_mensuales, fecha_inicio_actividad, correo, telefono, ciudad, activo, creado_en)
SELECT v.tipo_persona, v.tipo_documento, v.numero_documento, v.nombre, s.id_sector,
       v.ingresos, v.gastos, (CURRENT_DATE - make_interval(months => v.meses_actividad))::DATE, v.correo, v.telefono, v.ciudad, v.activo, now() - v.hace::INTERVAL
  FROM (VALUES
   ( 1, 'NATURAL',  'CC',  '1045678912',  'María Fernanda Ospina Rueda',           'Salud y servicios médicos',  6800000,  2900000, 129, 'mf.ospina@correo.example',      '300 555 0101', 'Barranquilla',    TRUE,  '8 months'),
   ( 2, 'JURIDICA', 'NIT', '900123456-7', 'Ferretería El Tornillo Dorado S.A.S.',  'Comercio al por menor',     48000000, 31000000, 172, 'gerencia@tornillodorado.example', '605 555 0102', 'Soledad',         TRUE,  '8 months'),
   ( 3, 'NATURAL',  'CC',  '72345678',    'Jorge Luis Barrios Cantillo',           'Transporte y logística',     3200000,  1700000,  90, 'jl.barrios@correo.example',     '301 555 0103', 'Barranquilla',    TRUE,  '6 months'),
   ( 4, 'NATURAL',  'CC',  '1140987654',  'Yuleidis Paola Mercado Torres',         'Restaurantes y turismo',     4200000,  2000000,  46, 'yp.mercado@correo.example',     '302 555 0104', 'Puerto Colombia', TRUE,  '3 months'),
   ( 5, 'JURIDICA', 'NIT', '901456789-2', 'Inversiones Punto Fijo S.A.S.',         'Restaurantes y turismo',    12000000,  9500000,   6, 'contacto@puntofijo.example',    '605 555 0105', 'Barranquilla',    TRUE,  '45 days'),
   ( 6, 'JURIDICA', 'NIT', '901789123-4', 'Constructora Brisas del Río S.A.S.',    'Construcción',              40000000, 24000000,   9, 'proyectos@brisasdelrio.example', '605 555 0106', 'Barranquilla',    TRUE,  '5 days'),
   ( 7, 'JURIDICA', 'NIT', '900654321-8', 'Clínica Veterinaria Patitas S.A.S.',    'Salud y servicios médicos', 22000000, 13500000, 106, 'admin@patitas.example',         '605 555 0107', 'Barranquilla',    TRUE,  '2 days'),
   ( 8, 'NATURAL',  'CC',  '1002345987',  'Carlos Andrés Polo Herrera',            'Agricultura y ganadería',    2800000,  1900000,  10, 'ca.polo@correo.example',        '303 555 0108', 'Sabanalarga',     TRUE,  '2 days'),
   ( 9, 'JURIDICA', 'NIT', '800987654-3', 'Textiles del Caribe Ltda.',             'Comercio al por menor',     30000000, 26000000, 205, 'ventas@textilescaribe.example', '605 555 0109', 'Barranquilla',    FALSE, '7 months'),
   (10, 'NATURAL',  'CE',  '587412',      'Laura Sofía Camargo Pérez',             'Educación',                  5100000,  2300000,  75, 'ls.camargo@correo.example',     '304 555 0110', 'Barranquilla',    TRUE,  '1 day')
  ) AS v (orden, tipo_persona, tipo_documento, numero_documento, nombre, sector, ingresos, gastos, meses_actividad, correo, telefono, ciudad, activo, hace)
  JOIN sector_economico s ON s.nombre = v.sector
 ORDER BY v.orden;      -- los id_cliente quedan en el orden en que están escritos

-- -------------------------------------------------------------------------------------
-- 6. Historia de crédito, construida con los procedimientos almacenados
-- -------------------------------------------------------------------------------------
DO $$
DECLARE
    hoy          DATE := CURRENT_DATE;
    u_analista   INTEGER := (SELECT id_usuario FROM seguridad.usuario WHERE nombre_usuario = 'analista');
    u_aprobador  INTEGER := (SELECT id_usuario FROM seguridad.usuario WHERE nombre_usuario = 'aprobador');
    v_sol        INTEGER;
    v_cre        INTEGER;
    v_fecha      DATE;
    v_cuota      NUMERIC;
    k            INTEGER;
    -- Variables que reciben los parámetros INOUT de los procedimientos.
    v_eva        INTEGER;
    v_puntaje    INTEGER;
    v_nivel      TEXT;
    v_decision   TEXT;
    v_pago       INTEGER;
    v_marcadas   INTEGER;
BEGIN
    ---------------------------------------------------------------------------------
    -- A. María Fernanda · riesgo BAJO · aprobación automática · crédito AL DÍA
    ---------------------------------------------------------------------------------
    PERFORM set_config('app.id_usuario', u_analista::TEXT, FALSE);
    v_fecha := (hoy - INTERVAL '3 months 14 days')::DATE;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 18000000, 36, 'Remodelación de consultorio', v_fecha + TIME '09:10', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '1045678912' AND p.nombre = 'Libre inversión'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '09:25');

    PERFORM set_config('app.id_usuario', u_aprobador::TEXT, FALSE);
    v_fecha := (hoy - INTERVAL '3 months 10 days')::DATE;
    v_cre := NULL;
    CALL sp_desembolsar_credito(v_sol, u_aprobador, v_cre, v_fecha);

    PERFORM set_config('app.id_usuario', u_analista::TEXT, FALSE);
    FOR k IN 1 .. 3 LOOP                      -- paga cumplidamente las 3 cuotas que ya vencieron
        SELECT capital + interes, fecha_vencimiento - 1 INTO v_cuota, v_fecha
          FROM cuota WHERE id_credito = v_cre AND numero = k;
        CALL sp_registrar_pago(v_cre, v_cuota, 'PSE', u_analista, v_pago, v_fecha);
    END LOOP;

    ---------------------------------------------------------------------------------
    -- B. Ferretería El Tornillo Dorado · riesgo BAJO · crédito de 6 meses ya PAGADO
    ---------------------------------------------------------------------------------
    v_fecha := (hoy - INTERVAL '7 months 15 days')::DATE;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 24000000, 6, 'Inventario para temporada de fin de año', v_fecha + TIME '10:05', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '900123456-7' AND p.nombre = 'Capital de trabajo pyme'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '10:20');

    PERFORM set_config('app.id_usuario', u_aprobador::TEXT, FALSE);
    v_fecha := (hoy - INTERVAL '7 months 10 days')::DATE;
    v_cre := NULL;
    CALL sp_desembolsar_credito(v_sol, u_aprobador, v_cre, v_fecha);

    PERFORM set_config('app.id_usuario', u_analista::TEXT, FALSE);
    FOR k IN 1 .. 6 LOOP                      -- paga las 6 cuotas: el crédito queda PAGADO
        SELECT capital + interes, fecha_vencimiento - 2 INTO v_cuota, v_fecha
          FROM cuota WHERE id_credito = v_cre AND numero = k;
        CALL sp_registrar_pago(v_cre, v_cuota, 'TRANSFERENCIA', u_analista, v_pago, v_fecha);
    END LOOP;

    ---------------------------------------------------------------------------------
    -- C. Jorge Luis · riesgo BAJO al evaluar · después dejó de pagar · crédito EN MORA
    ---------------------------------------------------------------------------------
    v_fecha := (hoy - INTERVAL '5 months 18 days')::DATE;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 9000000, 24, 'Reparación de vehículo de carga', v_fecha + TIME '14:40', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '72345678' AND p.nombre = 'Libre inversión'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '14:55');

    PERFORM set_config('app.id_usuario', u_aprobador::TEXT, FALSE);
    v_fecha := (hoy - INTERVAL '5 months 12 days')::DATE;
    v_cre := NULL;
    CALL sp_desembolsar_credito(v_sol, u_aprobador, v_cre, v_fecha);

    PERFORM set_config('app.id_usuario', u_analista::TEXT, FALSE);
    -- Pagó la cuota 1 completa…
    SELECT capital + interes, fecha_vencimiento INTO v_cuota, v_fecha FROM cuota WHERE id_credito = v_cre AND numero = 1;
    CALL sp_registrar_pago(v_cre, v_cuota, 'EFECTIVO', u_analista, v_pago, v_fecha);
    -- …y después hizo un solo pago de 600.000: cubre la cuota 2 y abona una parte de la 3.
    -- (Un pago repartido en dos cuotas: por eso existe la tabla pago_cuota.)
    SELECT fecha_vencimiento + 3 INTO v_fecha FROM cuota WHERE id_credito = v_cre AND numero = 2;
    CALL sp_registrar_pago(v_cre, 600000, 'CONSIGNACION', u_analista, v_pago, v_fecha);
    -- Desde entonces no ha pagado: las cuotas 3, 4 y 5 ya vencieron.

    ---------------------------------------------------------------------------------
    -- D. Yuleidis Paola · riesgo MEDIO · revisión manual · aprobada por el aprobador
    --    Al desembolsar, el trigger genera la alerta de SOBREENDEUDAMIENTO.
    ---------------------------------------------------------------------------------
    v_fecha := (hoy - INTERVAL '2 months 9 days')::DATE;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 25000000, 18, 'Ampliación de restaurante frente al malecón', v_fecha + TIME '11:15', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '1140987654' AND p.nombre = 'Microcrédito productivo'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '11:30');

    PERFORM set_config('app.id_usuario', u_aprobador::TEXT, FALSE);
    v_fecha := (hoy - INTERVAL '2 months 7 days')::DATE;
    CALL sp_decidir_solicitud(v_sol, u_aprobador, TRUE,
         'Presenta contratos de suministro vigentes con dos hoteles; se aprueba con seguimiento mensual.',
         v_fecha + TIME '16:05');
    v_fecha := (hoy - INTERVAL '2 months 6 days')::DATE;
    v_cre := NULL;
    CALL sp_desembolsar_credito(v_sol, u_aprobador, v_cre, v_fecha);

    PERFORM set_config('app.id_usuario', u_analista::TEXT, FALSE);
    SELECT capital + interes, fecha_vencimiento INTO v_cuota, v_fecha FROM cuota WHERE id_credito = v_cre AND numero = 1;
    CALL sp_registrar_pago(v_cre, v_cuota, 'TRANSFERENCIA', u_analista, v_pago, v_fecha);
    -- La cuota 2 venció hace 6 días y sigue sin pagar: el próximo corte de mora la marcará.

    ---------------------------------------------------------------------------------
    -- E. Inversiones Punto Fijo · riesgo ALTO · rechazo automático
    ---------------------------------------------------------------------------------
    v_fecha := hoy - 40;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 90000000, 24, 'Apertura de segunda sede', v_fecha + TIME '08:50', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '901456789-2' AND p.nombre = 'Capital de trabajo pyme'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '09:05');

    ---------------------------------------------------------------------------------
    -- F. Constructora Brisas del Río · riesgo MEDIO · queda EN_REVISION (para decidir en la demo)
    ---------------------------------------------------------------------------------
    v_fecha := hoy - 3;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 80000000, 24, 'Compra de materiales para obra en curso', v_fecha + TIME '15:20', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '901789123-4' AND p.nombre = 'Capital de trabajo pyme'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '15:35');

    ---------------------------------------------------------------------------------
    -- G. Ferretería El Tornillo Dorado (segunda solicitud) · APROBADA, lista para desembolsar
    ---------------------------------------------------------------------------------
    v_fecha := hoy - 2;
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 120000000, 48, 'Montacargas y estantería industrial', v_fecha + TIME '10:30', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '900123456-7' AND p.nombre = 'Compra de equipos'
    RETURNING id_solicitud INTO v_sol;
    CALL sp_evaluar_solicitud(v_sol, u_analista, v_eva, v_puntaje, v_nivel, v_decision, v_fecha + TIME '10:45');

    ---------------------------------------------------------------------------------
    -- H. Tres solicitudes RADICADAS (sin evaluar), para evaluar en vivo en la demo.
    --    Con las reglas iniciales dan BAJO, MEDIO y ALTO, en ese orden.
    ---------------------------------------------------------------------------------
    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 45000000, 36, 'Equipo de rayos X digital', (hoy - 1) + TIME '09:40', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '900654321-8' AND p.nombre = 'Compra de equipos';

    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 15000000, 36, 'Sistema de riego para cultivo de yuca', (hoy - 1) + TIME '11:10', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '1002345987' AND p.nombre = 'Libre inversión';

    INSERT INTO solicitud_credito (id_cliente, id_producto, monto_solicitado, plazo_meses, destino, fecha_solicitud, id_usuario_registro)
    SELECT c.id_cliente, p.id_producto, 20000000, 24, 'Compra de un segundo vehículo', (hoy - 1) + TIME '16:25', u_analista
      FROM cliente c, producto_credito p
     WHERE c.numero_documento = '72345678' AND p.nombre = 'Libre inversión';

    ---------------------------------------------------------------------------------
    -- I. Corte de mora con fecha de hace 20 días: marca las cuotas 3 y 4 de Jorge Luis y
    --    el trigger trg_cuota_mora crea sus alertas. Las cuotas que vencieron en los
    --    últimos 20 días quedan PENDIENTES a propósito: en la demo, al pulsar «Corte de
    --    mora», la base las marca y genera las alertas en vivo.
    ---------------------------------------------------------------------------------
    PERFORM set_config('app.id_usuario', u_aprobador::TEXT, FALSE);
    CALL sp_actualizar_mora(hoy - 20, v_marcadas);

    PERFORM set_config('app.id_usuario', '', FALSE);
END $$;
