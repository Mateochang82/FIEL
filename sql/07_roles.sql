-- =====================================================================================
-- 07_roles.sql · Rol de base de datos de la API, con permisos mínimos
--
-- En la base hay DOS roles que se conectan:
--   · el dueño del esquema (POSTGRES_USER): crea los objetos; solo lo usa una persona
--     por psql para administrar o inspeccionar. La API NO lo usa.
--   · el rol de la API (API_DB_USER): es con el que se conecta el contenedor app.
--     No es superusuario, no es dueño de nada y solo puede:
--       - leer las tablas y vistas del negocio;
--       - insertar, editar y borrar en los catálogos y en cliente (el CRUD);
--       - radicar y eliminar solicitudes, cambiar el valor de un parámetro y cerrar alertas;
--       - ejecutar las funciones y los procedimientos.
--     Y NO puede:
--       - insertar a mano evaluaciones, créditos, cuotas ni pagos (solo por procedimiento);
--       - leer usuario.clave_hash ni la tabla sesion;
--       - insertar, editar ni borrar la auditoría; ni borrar usuarios.
--
-- El nombre y la clave del rol llegan por variables de entorno del contenedor db
-- (docker-compose.yml). \getenv las lee desde psql.
-- =====================================================================================
SET client_min_messages = warning;

\getenv api_user API_DB_USER
\getenv api_pass API_DB_PASSWORD
\if :{?api_user}
\else
    \set api_user creditos_api
\endif
\if :{?api_pass}
\else
    \set api_pass api_demo_cambiar
\endif

CREATE ROLE :"api_user" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'api_pass';
COMMENT ON ROLE :"api_user" IS 'Rol con el que se conecta la API: permisos mínimos, sin acceso a claves, sesiones ni escritura de auditoría.';

-- Nadie recibe permisos «por defecto»: todo lo que el rol puede hacer está escrito abajo.
REVOKE ALL ON SCHEMA public, seguridad, extensiones FROM PUBLIC;
REVOKE ALL ON ALL TABLES    IN SCHEMA public, seguridad FROM PUBLIC;
REVOKE ALL ON ALL ROUTINES  IN SCHEMA public, seguridad, extensiones FROM PUBLIC;

GRANT CONNECT ON DATABASE :"DBNAME" TO :"api_user";
GRANT USAGE ON SCHEMA public, seguridad TO :"api_user";
-- (Sin USAGE sobre «extensiones»: la API no puede llamar a pgcrypto directamente.)

-- ---------------------------------------------------------------------------------
-- Negocio (esquema public)
-- ---------------------------------------------------------------------------------
-- Lectura de todas las tablas y vistas.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO :"api_user";
-- CRUD directo: clientes y catálogos.
GRANT INSERT, UPDATE, DELETE ON cliente, sector_economico, producto_credito, regla_riesgo TO :"api_user";
-- Solicitudes: radicar y eliminar. El estado solo lo cambian los procedimientos.
GRANT INSERT, DELETE ON solicitud_credito TO :"api_user";
-- Parámetros: solo cambiar el valor (no crear ni borrar parámetros).
GRANT UPDATE (valor) ON parametro TO :"api_user";
-- Alertas: solo cerrarlas (las crean los triggers).
GRANT UPDATE (cerrada_en, id_usuario_cierre, nota_cierre) ON alerta TO :"api_user";
-- Funciones y procedimientos del negocio.
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA public TO :"api_user";

-- ---------------------------------------------------------------------------------
-- Seguridad (esquema seguridad)
-- ---------------------------------------------------------------------------------
GRANT SELECT ON seguridad.rol TO :"api_user";
-- Permisos POR COLUMNA: todas las columnas de usuario MENOS clave_hash.
GRANT SELECT (id_usuario, nombre_usuario, nombre_completo, rol, activo, intentos_fallidos,
              bloqueado_hasta, creado_en, ultimo_acceso)
      ON seguridad.usuario TO :"api_user";
-- Editar datos, cambiar el rol, activar o desactivar y desbloquear. Sin INSERT ni DELETE.
GRANT UPDATE (nombre_completo, rol, activo, intentos_fallidos, bloqueado_hasta)
      ON seguridad.usuario TO :"api_user";
-- Auditoría: solo lectura.
GRANT SELECT ON seguridad.auditoria, seguridad.vw_auditoria TO :"api_user";
-- Tabla sesion: ningún permiso. Solo se llega a ella por estas funciones SECURITY DEFINER.
GRANT EXECUTE ON FUNCTION seguridad.fn_iniciar_sesion(TEXT, TEXT),
                          seguridad.fn_usuario_de_sesion(TEXT, INTEGER),
                          seguridad.fn_cerrar_sesion(TEXT),
                          seguridad.fn_crear_usuario(TEXT, TEXT, TEXT, TEXT),
                          seguridad.fn_cambiar_clave(INTEGER, TEXT)
      TO :"api_user";
