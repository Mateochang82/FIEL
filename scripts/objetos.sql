-- =====================================================================================
-- objetos.sql · Inventario completo de la base, con el comando de psql de cada tipo
--
-- Como ejecutarlo (los contenedores deben estar encendidos):
--   PowerShell:   docker compose exec db psql -U creditos_owner -d creditos -f /scripts/objetos.sql
--   Git Bash:     MSYS_NO_PATHCONV=1 docker compose exec db psql -U creditos_owner -d creditos -f /scripts/objetos.sql
--   Dentro de psql:   \i /scripts/objetos.sql
--
-- Solo CONSULTA: no cambia nada. Cada bloque dice que comando lo produce, para poder
-- repetirlo a mano en la sustentacion.
-- =====================================================================================
\pset pager off
\pset footer off

\echo
\echo '============================================================'
\echo ' 1. MOTOR Y CONEXION          SELECT version();'
\echo '============================================================'
SELECT split_part(version(), ' on ', 1) AS motor, current_database() AS base, current_user AS usuario,
       current_setting('TimeZone') AS zona_horaria, current_setting('server_encoding') AS codificacion;

\echo
\echo '============================================================'
\echo ' 2. ESQUEMAS                  \\dn'
\echo '============================================================'
\dn

\echo
\echo '============================================================'
\echo ' 3. EXTENSIONES               \\dx'
\echo '============================================================'
\dx

\echo
\echo '============================================================'
\echo ' 4. TABLAS                    \\dt public.*   y   \\dt seguridad.*'
\echo '============================================================'
\dt public.*
\dt seguridad.*

\echo
\echo '============================================================'
\echo ' 5. VISTAS                    \\dv public.*   y   \\dv seguridad.*'
\echo '============================================================'
\dv public.*
\dv seguridad.*

\echo
\echo '============================================================'
\echo ' 6. FUNCIONES DE NEGOCIO      \\df public.fn_*'
\echo '============================================================'
\df public.fn_*

\echo
\echo '============================================================'
\echo ' 7. FUNCIONES DE SEGURIDAD    \\df seguridad.fn_*'
\echo '============================================================'
\df seguridad.fn_*

\echo
\echo '============================================================'
\echo ' 8. PROCEDIMIENTOS            \\df public.sp_*'
\echo '============================================================'
\df public.sp_*

\echo
\echo '============================================================'
\echo ' 9. FUNCIONES DE TRIGGER      \\df public.trg_fn_*   y   \\df seguridad.trg_fn_*'
\echo '============================================================'
\df public.trg_fn_*
\df seguridad.trg_fn_*

\echo
\echo '============================================================'
\echo '10. TRIGGERS                  consulta a pg_trigger'
\echo '============================================================'
SELECT t.tgname                      AS trigger,
       t.tgrelid::regclass           AS tabla,
       CASE WHEN t.tgtype & 2 = 2 THEN 'BEFORE' ELSE 'AFTER' END AS momento,
       concat_ws(' OR ', CASE WHEN t.tgtype & 4  = 4  THEN 'INSERT'   END,
                         CASE WHEN t.tgtype & 16 = 16 THEN 'UPDATE'   END,
                         CASE WHEN t.tgtype & 8  = 8  THEN 'DELETE'   END,
                         CASE WHEN t.tgtype & 32 = 32 THEN 'TRUNCATE' END) AS evento,
       t.tgfoid::regproc             AS funcion
  FROM pg_trigger t
 WHERE NOT t.tgisinternal
 ORDER BY 2, 1;

\echo
\echo '============================================================'
\echo '11. INDICES                   \\di public.*   y   \\di seguridad.*'
\echo '============================================================'
\di public.*
\di seguridad.*

\echo
\echo '    Indices PARCIALES (con condicion WHERE; los ux_ ademas son unicos):'
SELECT c.relname AS indice, t.relname AS tabla, pg_get_expr(i.indpred, i.indrelid) AS condicion
  FROM pg_index i
  JOIN pg_class c ON c.oid = i.indexrelid
  JOIN pg_class t ON t.oid = i.indrelid
 WHERE i.indpred IS NOT NULL AND c.relnamespace IN ('public'::regnamespace, 'seguridad'::regnamespace)
 ORDER BY 1;

\echo
\echo '============================================================'
\echo '12. SECUENCIAS                \\ds public.*   y   \\ds seguridad.*'
\echo '============================================================'
\ds public.*
\ds seguridad.*

\echo
\echo '============================================================'
\echo '13. ROLES DE LA BASE          \\du'
\echo '============================================================'
\du

\echo
\echo '============================================================'
\echo '14. CLAVES FORANEAS           (tambien se ven con \\d nombre_tabla)'
\echo '============================================================'
SELECT c.conrelid::regclass  AS tabla,
       c.conname             AS clave_foranea,
       c.confrelid::regclass AS referencia_a,
       CASE c.confdeltype WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' WHEN 'a' THEN 'NO ACTION' WHEN 'n' THEN 'SET NULL' END AS al_borrar
  FROM pg_constraint c
 WHERE c.contype = 'f' AND c.connamespace IN ('public'::regnamespace, 'seguridad'::regnamespace)
 ORDER BY 1, 2;

\echo
\echo '============================================================'
\echo '15. RESTRICCIONES DE UNA TABLA   \\d cliente'
\echo '============================================================'
\d cliente

\echo
\echo '============================================================'
\echo '16. PERMISOS DEL ROL DE LA API   \\dp   (ejemplo: usuario, sesion y auditoria)'
\echo '============================================================'
\dp seguridad.usuario
\dp seguridad.sesion
\dp seguridad.auditoria

\echo
\echo '============================================================'
\echo '17. CONTEO DE OBJETOS         SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY ...'
\echo '============================================================'
SELECT tipo, count(*) AS cantidad FROM vw_objetos_esquema GROUP BY tipo, orden ORDER BY orden;

\echo
\echo '============================================================'
\echo '18. FILAS POR TABLA           SELECT * FROM vw_filas_por_tabla;'
\echo '============================================================'
SELECT * FROM vw_filas_por_tabla;
