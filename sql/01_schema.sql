-- =====================================================================================
-- 01_schema.sql · Esquemas, extensión, tablas, restricciones, índices y comentarios
--
-- Se ejecuta una sola vez, cuando el contenedor db crea el volumen (primer arranque).
-- Motor: PostgreSQL 16.
--
-- Tres esquemas, cada uno con un propósito:
--   public       negocio: clientes, productos, solicitudes, evaluaciones, créditos, pagos, alertas
--   seguridad    acceso y trazabilidad: rol, usuario, sesion y auditoria
--   extensiones  pgcrypto (bcrypt y bytes aleatorios), separado para que sus funciones
--                no se mezclen con las del negocio al listar con \df
--
-- Total: 17 tablas (13 de negocio y 4 de seguridad), todas en tercera forma normal.
-- =====================================================================================
SET client_min_messages = warning;

CREATE SCHEMA seguridad;
CREATE SCHEMA extensiones;
CREATE EXTENSION pgcrypto SCHEMA extensiones;

COMMENT ON SCHEMA public      IS 'Negocio: gestión de riesgo crediticio (clientes, solicitudes, evaluaciones, créditos, pagos y alertas).';
COMMENT ON SCHEMA seguridad   IS 'Acceso y trazabilidad: roles, usuarios, sesiones y bitácora de auditoría.';
COMMENT ON SCHEMA extensiones IS 'Extensiones de PostgreSQL (pgcrypto), separadas del negocio.';

-- Las sesiones nuevas buscan primero en public y luego en seguridad: así \dt, \dv y \df
-- muestran los dos esquemas y se puede escribir «usuario» sin anteponer «seguridad.».
ALTER DATABASE :"DBNAME" SET search_path = public, seguridad;
ALTER DATABASE :"DBNAME" SET timezone = 'America/Bogota';
SET search_path = public, seguridad;

-- =====================================================================================
-- ESQUEMA seguridad
-- =====================================================================================

CREATE TABLE seguridad.rol (
    codigo       VARCHAR(12)   PRIMARY KEY CHECK (codigo ~ '^[A-Z_]{3,12}$'),
    nivel        SMALLINT      NOT NULL UNIQUE CHECK (nivel BETWEEN 1 AND 9),
    descripcion  VARCHAR(200)  NOT NULL
);
COMMENT ON TABLE  seguridad.rol             IS 'Roles de la aplicación. El nivel numérico decide qué puede hacer cada uno: un nivel mayor incluye lo del menor.';
COMMENT ON COLUMN seguridad.rol.codigo      IS 'Clave primaria natural del rol: ANALISTA, APROBADOR o ADMIN.';
COMMENT ON COLUMN seguridad.rol.nivel       IS 'Nivel de acceso (1 a 9), único. Las funciones de sesión comparan este número con el nivel mínimo de cada acción.';
COMMENT ON COLUMN seguridad.rol.descripcion IS 'Qué puede hacer el rol, en lenguaje claro.';

CREATE TABLE seguridad.usuario (
    id_usuario         INTEGER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre_usuario     VARCHAR(30)   NOT NULL UNIQUE
                       CHECK (nombre_usuario ~ '^[a-z0-9._-]{3,30}$'),   -- minúsculas, sin espacios
    nombre_completo    VARCHAR(120)  NOT NULL CHECK (btrim(nombre_completo) <> ''),
    rol                VARCHAR(12)   NOT NULL
                       REFERENCES seguridad.rol (codigo) ON UPDATE CASCADE ON DELETE RESTRICT,
    clave_hash         TEXT          NOT NULL CHECK (clave_hash LIKE '$2%'),  -- solo bcrypt, nunca texto plano
    activo             BOOLEAN       NOT NULL DEFAULT TRUE,
    intentos_fallidos  SMALLINT      NOT NULL DEFAULT 0 CHECK (intentos_fallidos >= 0),
    bloqueado_hasta    TIMESTAMPTZ,
    creado_en          TIMESTAMPTZ   NOT NULL DEFAULT now(),
    ultimo_acceso      TIMESTAMPTZ
);
COMMENT ON TABLE  seguridad.usuario                   IS 'Personas que operan la plataforma. No se borran: se desactivan, para conservar la trazabilidad.';
COMMENT ON COLUMN seguridad.usuario.id_usuario        IS 'Clave primaria (identidad autogenerada).';
COMMENT ON COLUMN seguridad.usuario.nombre_usuario    IS 'Nombre para iniciar sesión: único, en minúsculas y sin espacios.';
COMMENT ON COLUMN seguridad.usuario.nombre_completo   IS 'Nombre de la persona.';
COMMENT ON COLUMN seguridad.usuario.rol               IS 'Rol asignado. Clave foránea a seguridad.rol.';
COMMENT ON COLUMN seguridad.usuario.clave_hash        IS 'Hash bcrypt de la clave (pgcrypto). La clave en texto plano no se guarda. El rol de la API no puede leer esta columna.';
COMMENT ON COLUMN seguridad.usuario.activo            IS 'FALSE = usuario desactivado: no puede iniciar sesión y sus sesiones dejan de valer.';
COMMENT ON COLUMN seguridad.usuario.intentos_fallidos IS 'Claves erradas seguidas. Vuelve a 0 al entrar bien.';
COMMENT ON COLUMN seguridad.usuario.bloqueado_hasta   IS 'Si tiene fecha futura, la cuenta está bloqueada por demasiados intentos fallidos.';
COMMENT ON COLUMN seguridad.usuario.creado_en         IS 'Fecha y hora de creación.';
COMMENT ON COLUMN seguridad.usuario.ultimo_acceso     IS 'Último inicio de sesión correcto.';

CREATE TABLE seguridad.sesion (
    token_hash  CHAR(64)     PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),  -- SHA-256 en hexadecimal
    id_usuario  INTEGER      NOT NULL REFERENCES seguridad.usuario (id_usuario) ON DELETE CASCADE,
    creada_en   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    expira_en   TIMESTAMPTZ  NOT NULL,
    CONSTRAINT ck_sesion_vigencia CHECK (expira_en > creada_en)
);
COMMENT ON TABLE  seguridad.sesion            IS 'Sesiones abiertas. Solo se guarda el hash SHA-256 del token; el token lo tiene únicamente el navegador o el cliente de la API.';
COMMENT ON COLUMN seguridad.sesion.token_hash IS 'SHA-256 (hexadecimal) del token aleatorio de 256 bits. Con el hash no se puede reconstruir el token.';
COMMENT ON COLUMN seguridad.sesion.id_usuario IS 'Usuario dueño de la sesión.';
COMMENT ON COLUMN seguridad.sesion.creada_en  IS 'Momento del inicio de sesión.';
COMMENT ON COLUMN seguridad.sesion.expira_en  IS 'Vencimiento (parámetro HORAS_SESION). Después de esta hora el token deja de servir.';

CREATE TABLE seguridad.auditoria (
    id_auditoria   BIGINT       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fecha          TIMESTAMPTZ  NOT NULL DEFAULT clock_timestamp(),
    tabla          VARCHAR(60)  NOT NULL,
    operacion      VARCHAR(6)   NOT NULL CHECK (operacion IN ('INSERT', 'UPDATE', 'DELETE')),
    id_registro    VARCHAR(60)  NOT NULL,
    datos_antes    JSONB,
    datos_despues  JSONB,
    id_usuario     INTEGER      REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT,
    usuario_bd     NAME         NOT NULL DEFAULT session_user,
    CONSTRAINT ck_auditoria_datos CHECK (
           (operacion = 'INSERT' AND datos_antes IS NULL     AND datos_despues IS NOT NULL)
        OR (operacion = 'UPDATE' AND datos_antes IS NOT NULL AND datos_despues IS NOT NULL)
        OR (operacion = 'DELETE' AND datos_antes IS NOT NULL AND datos_despues IS NULL))
);
COMMENT ON TABLE  seguridad.auditoria               IS 'Bitácora: una fila por cada INSERT, UPDATE o DELETE en las tablas importantes. Solo se le agregan filas; un trigger impide modificarla o borrarla.';
COMMENT ON COLUMN seguridad.auditoria.id_auditoria  IS 'Clave primaria (identidad autogenerada).';
COMMENT ON COLUMN seguridad.auditoria.fecha         IS 'Fecha y hora exactas del cambio.';
COMMENT ON COLUMN seguridad.auditoria.tabla         IS 'Tabla que cambió.';
COMMENT ON COLUMN seguridad.auditoria.operacion     IS 'INSERT, UPDATE o DELETE.';
COMMENT ON COLUMN seguridad.auditoria.id_registro   IS 'Valor de la clave primaria de la fila que cambió.';
COMMENT ON COLUMN seguridad.auditoria.datos_antes   IS 'La fila antes del cambio, en JSON (vacío en un INSERT).';
COMMENT ON COLUMN seguridad.auditoria.datos_despues IS 'La fila después del cambio, en JSON (vacío en un DELETE).';
COMMENT ON COLUMN seguridad.auditoria.id_usuario    IS 'Usuario de la aplicación que hizo el cambio. Vacío si el cambio se hizo directamente en la base.';
COMMENT ON COLUMN seguridad.auditoria.usuario_bd    IS 'Rol de PostgreSQL con el que se abrió la conexión (el de la API o el dueño del esquema).';

-- =====================================================================================
-- ESQUEMA public (negocio)
-- =====================================================================================

CREATE TABLE sector_economico (
    id_sector      INTEGER      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre         VARCHAR(80)  NOT NULL UNIQUE CHECK (btrim(nombre) <> ''),
    riesgo_sector  SMALLINT     NOT NULL CHECK (riesgo_sector BETWEEN 1 AND 5),
    activo         BOOLEAN      NOT NULL DEFAULT TRUE
);
COMMENT ON TABLE  sector_economico               IS 'Sectores económicos de los clientes, con su nivel de riesgo. Evita repetir el nombre del sector en cada cliente.';
COMMENT ON COLUMN sector_economico.id_sector     IS 'Clave primaria.';
COMMENT ON COLUMN sector_economico.nombre        IS 'Nombre del sector, único.';
COMMENT ON COLUMN sector_economico.riesgo_sector IS 'Riesgo propio del sector: 1 = muy estable, 5 = muy volátil. Lo usa la regla RIESGO_SECTOR.';
COMMENT ON COLUMN sector_economico.activo        IS 'FALSE = ya no se ofrece para clientes nuevos.';

CREATE TABLE cliente (
    id_cliente              INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo_persona            VARCHAR(8)     NOT NULL CHECK (tipo_persona IN ('NATURAL', 'JURIDICA')),
    tipo_documento          VARCHAR(3)     NOT NULL CHECK (tipo_documento IN ('CC', 'CE', 'NIT', 'PAS')),
    numero_documento        VARCHAR(20)    NOT NULL CHECK (numero_documento ~ '^[0-9A-Za-z-]{4,20}$'),
    nombre                  VARCHAR(120)   NOT NULL CHECK (btrim(nombre) <> ''),
    id_sector               INTEGER        NOT NULL REFERENCES sector_economico (id_sector) ON DELETE RESTRICT,
    ingresos_mensuales      NUMERIC(14,2)  NOT NULL CHECK (ingresos_mensuales > 0),
    gastos_mensuales        NUMERIC(14,2)  NOT NULL CHECK (gastos_mensuales >= 0),
    fecha_inicio_actividad  DATE           NOT NULL,
    correo                  VARCHAR(120)   CHECK (correo IS NULL OR correo ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    telefono                VARCHAR(20)    CHECK (telefono IS NULL OR telefono ~ '^[0-9+ ()-]{7,20}$'),
    ciudad                  VARCHAR(60)    NOT NULL CHECK (btrim(ciudad) <> ''),
    activo                  BOOLEAN        NOT NULL DEFAULT TRUE,
    creado_en               TIMESTAMPTZ    NOT NULL DEFAULT now(),
    CONSTRAINT uq_cliente_documento UNIQUE (tipo_documento, numero_documento)
);
COMMENT ON TABLE  cliente                        IS 'Persona natural o empresa que solicita crédito. Se puede eliminar solo si no tiene historial; si lo tiene, se desactiva.';
COMMENT ON COLUMN cliente.id_cliente             IS 'Clave primaria.';
COMMENT ON COLUMN cliente.tipo_persona           IS 'NATURAL (persona) o JURIDICA (empresa).';
COMMENT ON COLUMN cliente.tipo_documento         IS 'CC, CE, NIT o PAS.';
COMMENT ON COLUMN cliente.numero_documento       IS 'Número del documento. Junto con el tipo es único (clave alternativa).';
COMMENT ON COLUMN cliente.nombre                 IS 'Nombre completo o razón social.';
COMMENT ON COLUMN cliente.id_sector              IS 'Sector económico. Clave foránea a sector_economico.';
COMMENT ON COLUMN cliente.ingresos_mensuales     IS 'Ingresos mensuales declarados, en pesos. Mayor que cero.';
COMMENT ON COLUMN cliente.gastos_mensuales       IS 'Gastos mensuales declarados, en pesos (sin contar las cuotas de créditos de este sistema).';
COMMENT ON COLUMN cliente.fecha_inicio_actividad IS 'Desde cuándo trabaja o existe la empresa. La antigüedad se calcula, no se guarda.';
COMMENT ON COLUMN cliente.correo                 IS 'Correo de contacto (opcional).';
COMMENT ON COLUMN cliente.telefono               IS 'Teléfono de contacto (opcional).';
COMMENT ON COLUMN cliente.ciudad                 IS 'Ciudad de residencia o domicilio.';
COMMENT ON COLUMN cliente.activo                 IS 'FALSE = cliente desactivado: conserva su historial pero no puede radicar solicitudes.';
COMMENT ON COLUMN cliente.creado_en              IS 'Fecha y hora de registro.';

CREATE TABLE producto_credito (
    id_producto      INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre           VARCHAR(80)    NOT NULL UNIQUE CHECK (btrim(nombre) <> ''),
    descripcion      VARCHAR(200),
    tasa_mensual     NUMERIC(5,2)   NOT NULL CHECK (tasa_mensual > 0 AND tasa_mensual <= 5),
    plazo_max_meses  SMALLINT       NOT NULL CHECK (plazo_max_meses BETWEEN 1 AND 120),
    monto_min        NUMERIC(14,2)  NOT NULL CHECK (monto_min > 0),
    monto_max        NUMERIC(14,2)  NOT NULL,
    activo           BOOLEAN        NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_producto_montos CHECK (monto_max >= monto_min)
);
COMMENT ON TABLE  producto_credito                 IS 'Líneas de crédito que ofrece la empresa, con sus condiciones.';
COMMENT ON COLUMN producto_credito.id_producto     IS 'Clave primaria.';
COMMENT ON COLUMN producto_credito.nombre          IS 'Nombre de la línea de crédito, único.';
COMMENT ON COLUMN producto_credito.descripcion     IS 'Para qué sirve el producto (opcional).';
COMMENT ON COLUMN producto_credito.tasa_mensual    IS 'Tasa de interés en porcentaje mes vencido (por ejemplo 1.80).';
COMMENT ON COLUMN producto_credito.plazo_max_meses IS 'Plazo máximo permitido, en meses.';
COMMENT ON COLUMN producto_credito.monto_min       IS 'Monto mínimo que se puede solicitar.';
COMMENT ON COLUMN producto_credito.monto_max       IS 'Monto máximo que se puede solicitar.';
COMMENT ON COLUMN producto_credito.activo          IS 'FALSE = ya no se ofrece.';

CREATE TABLE solicitud_credito (
    id_solicitud         INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_cliente           INTEGER        NOT NULL REFERENCES cliente (id_cliente) ON DELETE RESTRICT,
    id_producto          INTEGER        NOT NULL REFERENCES producto_credito (id_producto) ON DELETE RESTRICT,
    monto_solicitado     NUMERIC(14,2)  NOT NULL CHECK (monto_solicitado > 0),
    plazo_meses          SMALLINT       NOT NULL CHECK (plazo_meses BETWEEN 1 AND 120),
    destino              VARCHAR(200)   NOT NULL CHECK (btrim(destino) <> ''),
    estado               VARCHAR(12)    NOT NULL DEFAULT 'RADICADA'
                         CHECK (estado IN ('RADICADA', 'EN_REVISION', 'APROBADA', 'RECHAZADA', 'DESEMBOLSADA')),
    fecha_solicitud      TIMESTAMPTZ    NOT NULL DEFAULT now(),
    id_usuario_registro  INTEGER        NOT NULL REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT
);
COMMENT ON TABLE  solicitud_credito                     IS 'Solicitud de crédito de un cliente para un producto. Su estado solo cambia por los procedimientos almacenados.';
COMMENT ON COLUMN solicitud_credito.id_solicitud        IS 'Clave primaria.';
COMMENT ON COLUMN solicitud_credito.id_cliente          IS 'Cliente que solicita. Clave foránea a cliente.';
COMMENT ON COLUMN solicitud_credito.id_producto         IS 'Producto solicitado. Clave foránea a producto_credito.';
COMMENT ON COLUMN solicitud_credito.monto_solicitado    IS 'Monto pedido, en pesos. Un trigger comprueba que esté dentro de los límites del producto.';
COMMENT ON COLUMN solicitud_credito.plazo_meses         IS 'Plazo pedido, en meses. Un trigger comprueba que no pase del máximo del producto.';
COMMENT ON COLUMN solicitud_credito.destino             IS 'Para qué se usará el dinero.';
COMMENT ON COLUMN solicitud_credito.estado              IS 'RADICADA → (evaluación) → APROBADA, EN_REVISION o RECHAZADA → DESEMBOLSADA.';
COMMENT ON COLUMN solicitud_credito.fecha_solicitud     IS 'Fecha y hora de radicación.';
COMMENT ON COLUMN solicitud_credito.id_usuario_registro IS 'Usuario que radicó la solicitud. No puede ser quien la apruebe en revisión manual.';

CREATE TABLE regla_riesgo (
    id_regla  INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo    VARCHAR(10)    NOT NULL UNIQUE CHECK (codigo ~ '^[A-Z0-9_-]{2,10}$'),
    nombre    VARCHAR(120)   NOT NULL CHECK (btrim(nombre) <> ''),
    variable  VARCHAR(24)    NOT NULL
              CHECK (variable IN ('CUOTA_INGRESO_PCT', 'COBERTURA_CUOTA', 'ENDEUDAMIENTO_PCT', 'ANTIGUEDAD_MESES',
                                  'RIESGO_SECTOR', 'DIAS_MORA_MAX', 'CREDITOS_VIGENTES', 'RECHAZOS_12M',
                                  'MONTO_INGRESO_VECES', 'PLAZO_MESES')),
    operador  VARCHAR(2)     NOT NULL CHECK (operador IN ('<', '<=', '>', '>=', '=', '<>')),
    umbral    NUMERIC(14,2)  NOT NULL,
    puntos    SMALLINT       NOT NULL CHECK (puntos BETWEEN -100 AND 100 AND puntos <> 0),
    activa    BOOLEAN        NOT NULL DEFAULT TRUE
);
COMMENT ON TABLE  regla_riesgo          IS 'Reglas de riesgo parametrizables: «si VARIABLE OPERADOR UMBRAL, entonces suma PUNTOS». El administrador las cambia sin tocar el código.';
COMMENT ON COLUMN regla_riesgo.id_regla IS 'Clave primaria.';
COMMENT ON COLUMN regla_riesgo.codigo   IS 'Código corto y único de la regla (por ejemplo R01).';
COMMENT ON COLUMN regla_riesgo.nombre   IS 'Qué mide la regla, en lenguaje claro.';
COMMENT ON COLUMN regla_riesgo.variable IS 'Dato que se mide. Lo calcula fn_valor_variable para cada solicitud.';
COMMENT ON COLUMN regla_riesgo.operador IS 'Comparación: <, <=, >, >=, = o <>.';
COMMENT ON COLUMN regla_riesgo.umbral   IS 'Valor contra el que se compara la variable.';
COMMENT ON COLUMN regla_riesgo.puntos   IS 'Puntos de riesgo que suma la regla cuando se cumple. Negativo = la regla resta riesgo.';
COMMENT ON COLUMN regla_riesgo.activa   IS 'FALSE = la regla no se aplica en evaluaciones nuevas.';

CREATE TABLE parametro (
    clave        VARCHAR(40)    PRIMARY KEY CHECK (clave ~ '^[A-Z0-9_]{3,40}$'),
    valor        NUMERIC(14,2)  NOT NULL CHECK (valor >= 0),
    descripcion  VARCHAR(200)   NOT NULL
);
COMMENT ON TABLE  parametro             IS 'Umbrales generales del sistema (cortes de nivel de riesgo, endeudamiento máximo, duración de la sesión). Se cambian sin tocar el código.';
COMMENT ON COLUMN parametro.clave       IS 'Clave primaria natural del parámetro.';
COMMENT ON COLUMN parametro.valor       IS 'Valor numérico vigente.';
COMMENT ON COLUMN parametro.descripcion IS 'Qué controla el parámetro.';

CREATE TABLE evaluacion_riesgo (
    id_evaluacion      INTEGER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_solicitud       INTEGER       NOT NULL UNIQUE REFERENCES solicitud_credito (id_solicitud) ON DELETE RESTRICT,
    puntaje            SMALLINT      NOT NULL CHECK (puntaje >= 0),
    nivel              VARCHAR(5)    NOT NULL CHECK (nivel IN ('BAJO', 'MEDIO', 'ALTO')),
    id_usuario_evalua  INTEGER       NOT NULL REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT,
    evaluada_en        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    decision_final     VARCHAR(9)    CHECK (decision_final IN ('APROBADA', 'RECHAZADA')),
    decidida_en        TIMESTAMPTZ,
    id_usuario_decide  INTEGER       REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT,
    observacion        VARCHAR(300),
    CONSTRAINT ck_evaluacion_cierre CHECK ((decision_final IS NULL) = (decidida_en IS NULL)),
    CONSTRAINT ck_evaluacion_decisor CHECK (id_usuario_decide IS NULL OR decision_final IS NOT NULL)
);
COMMENT ON TABLE  evaluacion_riesgo                   IS 'Resultado de aplicar las reglas a una solicitud: una evaluación por solicitud. Cuando tiene decisión final queda cerrada y un trigger impide cambiarla.';
COMMENT ON COLUMN evaluacion_riesgo.id_evaluacion     IS 'Clave primaria.';
COMMENT ON COLUMN evaluacion_riesgo.id_solicitud      IS 'Solicitud evaluada. Única: impide dos evaluaciones de la misma solicitud.';
COMMENT ON COLUMN evaluacion_riesgo.puntaje           IS 'Puntos de riesgo obtenidos el día de la evaluación (suma del detalle, mínimo 0). Hecho histórico: no se recalcula.';
COMMENT ON COLUMN evaluacion_riesgo.nivel             IS 'BAJO, MEDIO o ALTO según los cortes vigentes ese día (tabla parametro).';
COMMENT ON COLUMN evaluacion_riesgo.id_usuario_evalua IS 'Usuario que ejecutó la evaluación.';
COMMENT ON COLUMN evaluacion_riesgo.evaluada_en       IS 'Fecha y hora de la evaluación.';
COMMENT ON COLUMN evaluacion_riesgo.decision_final    IS 'APROBADA o RECHAZADA. Vacía mientras la solicitud está en revisión manual.';
COMMENT ON COLUMN evaluacion_riesgo.decidida_en       IS 'Fecha y hora del cierre de la evaluación.';
COMMENT ON COLUMN evaluacion_riesgo.id_usuario_decide IS 'Aprobador que decidió en revisión manual. Vacío cuando la decisión fue automática.';
COMMENT ON COLUMN evaluacion_riesgo.observacion       IS 'Justificación de la decisión manual.';

CREATE TABLE evaluacion_detalle (
    id_evaluacion    INTEGER        NOT NULL REFERENCES evaluacion_riesgo (id_evaluacion) ON DELETE RESTRICT,
    id_regla         INTEGER        NOT NULL REFERENCES regla_riesgo (id_regla) ON DELETE RESTRICT,
    valor_observado  NUMERIC(14,2)  NOT NULL,
    operador         VARCHAR(2)     NOT NULL CHECK (operador IN ('<', '<=', '>', '>=', '=', '<>')),
    umbral           NUMERIC(14,2)  NOT NULL,
    puntos           SMALLINT       NOT NULL,
    PRIMARY KEY (id_evaluacion, id_regla)
);
COMMENT ON TABLE  evaluacion_detalle                 IS 'Una fila por cada regla revisada en una evaluación: qué valor tenía el cliente y con qué condición se comparó. Resuelve la relación N:M entre evaluación y regla.';
COMMENT ON COLUMN evaluacion_detalle.id_evaluacion   IS 'Evaluación a la que pertenece. Parte de la clave primaria.';
COMMENT ON COLUMN evaluacion_detalle.id_regla        IS 'Regla revisada. Parte de la clave primaria. Por esta clave foránea una regla usada no se puede borrar.';
COMMENT ON COLUMN evaluacion_detalle.valor_observado IS 'Valor de la variable para esa solicitud en el momento de evaluar.';
COMMENT ON COLUMN evaluacion_detalle.operador        IS 'Operador de la regla ese día (copia histórica: la regla puede cambiar después).';
COMMENT ON COLUMN evaluacion_detalle.umbral          IS 'Umbral de la regla ese día (copia histórica).';
COMMENT ON COLUMN evaluacion_detalle.puntos          IS 'Puntos que valía la regla ese día (copia histórica). Solo cuentan si la condición se cumplió.';

CREATE TABLE credito (
    id_credito             INTEGER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_solicitud           INTEGER       NOT NULL UNIQUE REFERENCES solicitud_credito (id_solicitud) ON DELETE RESTRICT,
    tasa_mensual           NUMERIC(5,2)  NOT NULL CHECK (tasa_mensual > 0),
    fecha_desembolso       DATE          NOT NULL DEFAULT CURRENT_DATE,
    estado                 VARCHAR(8)    NOT NULL DEFAULT 'VIGENTE' CHECK (estado IN ('VIGENTE', 'PAGADO')),
    id_usuario_desembolso  INTEGER       NOT NULL REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT
);
COMMENT ON TABLE  credito                       IS 'Crédito desembolsado a partir de una solicitud aprobada. El monto y el plazo son los de la solicitud y no se repiten aquí.';
COMMENT ON COLUMN credito.id_credito            IS 'Clave primaria.';
COMMENT ON COLUMN credito.id_solicitud          IS 'Solicitud que originó el crédito. Única: impide dos desembolsos de la misma solicitud.';
COMMENT ON COLUMN credito.tasa_mensual          IS 'Tasa pactada (porcentaje mes vencido). Copia histórica: la tasa del producto puede cambiar después.';
COMMENT ON COLUMN credito.fecha_desembolso      IS 'Fecha del desembolso. Las cuotas vencen cada mes a partir de esta fecha.';
COMMENT ON COLUMN credito.estado                IS 'VIGENTE o PAGADO. La mora no se guarda: se calcula con las cuotas y la fecha.';
COMMENT ON COLUMN credito.id_usuario_desembolso IS 'Usuario que desembolsó.';

CREATE TABLE cuota (
    id_cuota           INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_credito         INTEGER        NOT NULL REFERENCES credito (id_credito) ON DELETE RESTRICT,
    numero             SMALLINT       NOT NULL CHECK (numero >= 1),
    fecha_vencimiento  DATE           NOT NULL,
    capital            NUMERIC(14,2)  NOT NULL CHECK (capital >= 0),
    interes            NUMERIC(14,2)  NOT NULL CHECK (interes >= 0),
    estado             VARCHAR(9)     NOT NULL DEFAULT 'PENDIENTE' CHECK (estado IN ('PENDIENTE', 'VENCIDA', 'PAGADA')),
    CONSTRAINT uq_cuota_numero UNIQUE (id_credito, numero)
);
COMMENT ON TABLE  cuota                   IS 'Plan de pagos de un crédito: una fila por cuota mensual. Las genera sp_desembolsar_credito.';
COMMENT ON COLUMN cuota.id_cuota          IS 'Clave primaria.';
COMMENT ON COLUMN cuota.id_credito        IS 'Crédito al que pertenece.';
COMMENT ON COLUMN cuota.numero            IS 'Número de la cuota dentro del crédito (1, 2, 3…). Único por crédito.';
COMMENT ON COLUMN cuota.fecha_vencimiento IS 'Fecha límite de pago.';
COMMENT ON COLUMN cuota.capital           IS 'Parte de la cuota que abona al capital.';
COMMENT ON COLUMN cuota.interes           IS 'Parte de la cuota que corresponde a intereses.';
COMMENT ON COLUMN cuota.estado            IS 'PENDIENTE, VENCIDA (la marcó el corte de mora) o PAGADA.';

CREATE TABLE pago (
    id_pago              INTEGER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_credito           INTEGER        NOT NULL REFERENCES credito (id_credito) ON DELETE RESTRICT,
    valor                NUMERIC(14,2)  NOT NULL CHECK (valor > 0),
    fecha_pago           DATE           NOT NULL DEFAULT CURRENT_DATE,
    medio                VARCHAR(13)    NOT NULL CHECK (medio IN ('EFECTIVO', 'TRANSFERENCIA', 'PSE', 'CONSIGNACION')),
    registrado_en        TIMESTAMPTZ    NOT NULL DEFAULT now(),
    id_usuario_registro  INTEGER        NOT NULL REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT
);
COMMENT ON TABLE  pago                     IS 'Dinero recibido para un crédito. Un pago puede cubrir varias cuotas; el reparto queda en pago_cuota.';
COMMENT ON COLUMN pago.id_pago             IS 'Clave primaria.';
COMMENT ON COLUMN pago.id_credito          IS 'Crédito que se está pagando.';
COMMENT ON COLUMN pago.valor               IS 'Valor recibido, en pesos.';
COMMENT ON COLUMN pago.fecha_pago          IS 'Fecha en que el cliente pagó.';
COMMENT ON COLUMN pago.medio               IS 'EFECTIVO, TRANSFERENCIA, PSE o CONSIGNACION.';
COMMENT ON COLUMN pago.registrado_en       IS 'Fecha y hora en que se registró en el sistema.';
COMMENT ON COLUMN pago.id_usuario_registro IS 'Usuario que registró el pago.';

CREATE TABLE pago_cuota (
    id_pago         INTEGER        NOT NULL REFERENCES pago (id_pago) ON DELETE RESTRICT,
    id_cuota        INTEGER        NOT NULL REFERENCES cuota (id_cuota) ON DELETE RESTRICT,
    valor_aplicado  NUMERIC(14,2)  NOT NULL CHECK (valor_aplicado > 0),
    PRIMARY KEY (id_pago, id_cuota)
);
COMMENT ON TABLE  pago_cuota                IS 'Cuánto de cada pago se aplicó a cada cuota. Resuelve la relación N:M entre pago y cuota.';
COMMENT ON COLUMN pago_cuota.id_pago        IS 'Pago del que sale el dinero. Parte de la clave primaria.';
COMMENT ON COLUMN pago_cuota.id_cuota       IS 'Cuota que recibe el dinero. Parte de la clave primaria.';
COMMENT ON COLUMN pago_cuota.valor_aplicado IS 'Valor del pago aplicado a esa cuota.';

CREATE TABLE alerta (
    id_alerta          INTEGER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tipo               VARCHAR(18)   NOT NULL CHECK (tipo IN ('MORA', 'SOBREENDEUDAMIENTO', 'CAMBIO_SOSPECHOSO')),
    id_cuota           INTEGER       REFERENCES cuota (id_cuota) ON DELETE RESTRICT,
    id_cliente         INTEGER       REFERENCES cliente (id_cliente) ON DELETE RESTRICT,
    mensaje            VARCHAR(300)  NOT NULL,
    creada_en          TIMESTAMPTZ   NOT NULL DEFAULT now(),
    cerrada_en         TIMESTAMPTZ,
    id_usuario_cierre  INTEGER       REFERENCES seguridad.usuario (id_usuario) ON DELETE RESTRICT,
    nota_cierre        VARCHAR(300),
    -- Una alerta apunta a una sola cosa: la de mora a una cuota; las demás a un cliente.
    CONSTRAINT ck_alerta_destino CHECK (
           (tipo =  'MORA' AND id_cuota IS NOT NULL AND id_cliente IS NULL)
        OR (tipo <> 'MORA' AND id_cuota IS NULL     AND id_cliente IS NOT NULL)),
    CONSTRAINT ck_alerta_cierre CHECK (cerrada_en IS NOT NULL OR (id_usuario_cierre IS NULL AND nota_cierre IS NULL))
);
COMMENT ON TABLE  alerta                   IS 'Avisos que la base genera sola con triggers: cuota en mora, cliente sobreendeudado o cambio sospechoso de datos.';
COMMENT ON COLUMN alerta.id_alerta         IS 'Clave primaria.';
COMMENT ON COLUMN alerta.tipo              IS 'MORA, SOBREENDEUDAMIENTO o CAMBIO_SOSPECHOSO.';
COMMENT ON COLUMN alerta.id_cuota          IS 'Cuota en mora (solo en alertas de tipo MORA).';
COMMENT ON COLUMN alerta.id_cliente        IS 'Cliente afectado (en alertas que no son de mora).';
COMMENT ON COLUMN alerta.mensaje           IS 'Explicación de la alerta, escrita por el trigger.';
COMMENT ON COLUMN alerta.creada_en         IS 'Fecha y hora en que se generó.';
COMMENT ON COLUMN alerta.cerrada_en        IS 'Fecha y hora de cierre. Vacía = la alerta sigue abierta.';
COMMENT ON COLUMN alerta.id_usuario_cierre IS 'Usuario que la cerró. Vacío si la cerró el sistema (por ejemplo, al pagarse la cuota).';
COMMENT ON COLUMN alerta.nota_cierre       IS 'Qué se hizo para atender la alerta.';

-- =====================================================================================
-- ÍNDICES
-- =====================================================================================

-- Índices únicos PARCIALES: reglas de negocio que un UNIQUE normal no puede expresar.
-- (1) Un cliente no puede tener dos solicitudes en trámite del mismo producto.
CREATE UNIQUE INDEX ux_solicitud_en_tramite ON solicitud_credito (id_cliente, id_producto)
    WHERE estado IN ('RADICADA', 'EN_REVISION');
-- (2) Una cuota tiene como máximo una alerta de mora abierta.
CREATE UNIQUE INDEX ux_alerta_mora_abierta ON alerta (id_cuota)
    WHERE cerrada_en IS NULL AND id_cuota IS NOT NULL;
-- (3) Un cliente tiene como máximo una alerta abierta de cada tipo.
CREATE UNIQUE INDEX ux_alerta_cliente_abierta ON alerta (id_cliente, tipo)
    WHERE cerrada_en IS NULL AND id_cliente IS NOT NULL;

COMMENT ON INDEX ux_solicitud_en_tramite   IS 'Único parcial: máximo una solicitud RADICADA o EN_REVISION por cliente y producto.';
COMMENT ON INDEX ux_alerta_mora_abierta    IS 'Único parcial: máximo una alerta de mora abierta por cuota (el corte de mora se puede repetir sin duplicar).';
COMMENT ON INDEX ux_alerta_cliente_abierta IS 'Único parcial: máximo una alerta abierta de cada tipo por cliente.';

-- Índices para las claves foráneas y las búsquedas frecuentes.
CREATE INDEX ix_usuario_rol            ON seguridad.usuario (rol);
CREATE INDEX ix_sesion_usuario         ON seguridad.sesion (id_usuario);
CREATE INDEX ix_sesion_expira          ON seguridad.sesion (expira_en);
CREATE INDEX ix_auditoria_registro     ON seguridad.auditoria (tabla, id_registro);
CREATE INDEX ix_auditoria_fecha        ON seguridad.auditoria (fecha DESC);
CREATE INDEX ix_cliente_sector         ON cliente (id_sector);
CREATE INDEX ix_cliente_nombre         ON cliente (nombre);
CREATE INDEX ix_solicitud_cliente      ON solicitud_credito (id_cliente);
CREATE INDEX ix_solicitud_producto     ON solicitud_credito (id_producto);
CREATE INDEX ix_solicitud_estado       ON solicitud_credito (estado);
CREATE INDEX ix_detalle_regla          ON evaluacion_detalle (id_regla);
CREATE INDEX ix_pago_credito           ON pago (id_credito);
CREATE INDEX ix_pago_cuota_cuota       ON pago_cuota (id_cuota);
-- Parcial (no único): el corte de mora solo mira cuotas sin pagar.
CREATE INDEX ix_cuota_por_cobrar       ON cuota (fecha_vencimiento) WHERE estado <> 'PAGADA';
COMMENT ON INDEX ix_cuota_por_cobrar IS 'Parcial: solo cuotas sin pagar, que son las que revisa el corte de mora.';
