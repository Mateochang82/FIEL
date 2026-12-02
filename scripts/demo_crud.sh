#!/usr/bin/env bash
# =====================================================================================
# demo_crud.sh · Recorrido «agregar -> ver en la base -> eliminar -> ver en la base»
#
# Equivalente de scripts/demo_crud.ps1 para Git Bash, Linux o macOS: usa curl para la API
# y psql (dentro del contenedor db) para comprobar cada paso en la base.
#
#   A. CLIENTE   crear, ver, eliminar
#   B. REGLA     crear, ver, eliminar
#   C. USUARIO   crear, «eliminar» (queda desactivado: los usuarios no se borran)
#   D. el caso en que LA BASE IMPIDE eliminar (clave foránea ON DELETE RESTRICT)
#   E. sin sesión (401), rol insuficiente (403) y cierre de sesión
#
# Uso (desde la raíz del repositorio, con los contenedores encendidos):
#   bash scripts/demo_crud.sh                       # http://127.0.0.1:8000
#   BASE=http://127.0.0.1:8010 bash scripts/demo_crud.sh
#   PAUSA=1 bash scripts/demo_crud.sh               # espera Enter antes de cada paso
#
# Los usuarios de demostración se leen de sql/usuarios_demo.csv (único lugar con las claves).
# =====================================================================================
set -u
cd "$(dirname "$0")/.."
BASE="${BASE:-http://127.0.0.1:8000}"
PAUSA="${PAUSA:-0}"
MARCA="$(date +%H%M%S)"

# usuario y clave de un rol, leídos del CSV: nombre_usuario,nombre_completo,rol,clave
usuario_de() { awk -F, -v rol="$1" '$3 == rol { print $1 }' sql/usuarios_demo.csv | tr -d '\r'; }
clave_de()   { awk -F, -v rol="$1" '$3 == rol { print $4 }' sql/usuarios_demo.csv | tr -d '\r'; }

paso() {
  printf '\n========================================================================================\n  %s\n========================================================================================\n' "$1"
  if [ "$PAUSA" = "1" ]; then read -r -p "  (Enter para continuar) " _; fi
}

# api MÉTODO RUTA [CUERPO_JSON] [TOKEN]  ->  deja el código HTTP en $CODIGO y el cuerpo en $CUERPO
api() {
  local metodo="$1" ruta="$2" cuerpo="${3:-}" token="${4:-}" visible
  local args=(-s -w '\n%{http_code}' -X "$metodo" "$BASE$ruta" -H 'Accept: application/json')
  [ -n "$token" ] && args+=(-H "Authorization: Bearer $token")
  # El cuerpo viaja por la entrada estándar (@-): así llega en UTF-8 exacto. Si se pasara como
  # argumento, Git Bash en Windows lo convertiría a otra codificación y las tildes dañarían el JSON.
  [ -n "$cuerpo" ] && args+=(-H 'Content-Type: application/json; charset=utf-8' --data-binary @-)
  visible="$(printf '%s' "$cuerpo" | sed 's/"clave":"[^"]*"/"clave":"(oculta)"/')"
  printf '  API  > %s %s   %s\n' "$metodo" "$ruta" "$visible"
  local salida
  salida="$(printf '%s' "$cuerpo" | curl "${args[@]}")"
  CODIGO="$(printf '%s' "$salida" | tail -n 1)"
  CUERPO="$(printf '%s' "$salida" | sed '$d')"
  if [ "$CODIGO" -ge 400 ]; then
    printf '  API  < %s  %s\n' "$CODIGO" "$(campo detail)"
  else
    printf '  API  < %s\n' "$CODIGO"
  fi
}

# campo NOMBRE -> valor de un campo de texto o numérico del JSON guardado en $CUERPO (sin depender de jq)
campo() {
  printf '%s' "$CUERPO" | sed -n "s/.*\"$1\":\"\([^\"]*\)\".*/\1/p; t; s/.*\"$1\":\([0-9][0-9]*\).*/\1/p" | head -n 1
}

# exigir VALOR QUÉ -> detiene el recorrido si la API no devolvió el identificador esperado
exigir() { [ -n "$1" ] || { echo "       No se obtuvo $2: el recorrido se detiene aquí."; exit 1; }; }

# sql CONSULTA -> la ejecuta con psql dentro del contenedor db, como dueño del esquema
sql() {
  printf '  psql > %s\n' "$1"
  docker compose exec -T db psql -U creditos_owner -d creditos -P pager=off -c "$1" 2>&1 | sed 's/^/         /'
}

paso "0. La aplicación responde y la base está conectada"
api GET /health
[ "$CODIGO" = "200" ] || { echo "La aplicación no está sana. Revisa: docker compose ps"; exit 1; }
printf '       %s\n' "$CUERPO"

paso "1. Sin sesión la API no entrega nada (401). Lo decide la base: seguridad.fn_usuario_de_sesion"
api GET /api/clientes

paso "2. Iniciar sesión como ADMIN. La base compara la clave con su hash bcrypt y entrega un token"
api POST /api/sesion "{\"usuario\":\"$(usuario_de ADMIN)\",\"clave\":\"$(clave_de ADMIN)\"}"
ADMIN="$(campo token)"
exigir "$ADMIN" "el token de sesión"
printf '       token=%s... (64 caracteres)\n' "${ADMIN:0:12}"
echo "       En la base NO está el token: solo su huella SHA-256, con la hora de vencimiento."
sql "SELECT left(token_hash, 16) || '...' AS token_hash, id_usuario, creada_en, expira_en FROM seguridad.sesion ORDER BY creada_en DESC LIMIT 1;"

# ------------------------------------------------------------------------------------- A. CLIENTE
paso "A1. CLIENTE · Antes: cuántos clientes hay en la base"
sql "SELECT count(*) AS clientes FROM cliente;"

paso "A2. CLIENTE · AGREGAR por la API (INSERT en la tabla cliente)"
api GET /api/sectores "" "$ADMIN"
SECTOR="$(campo id_sector)"
api POST /api/clientes "{\"tipo_persona\":\"NATURAL\",\"tipo_documento\":\"CC\",\"numero_documento\":\"8$MARCA\",\"nombre\":\"Cliente de la Demostración $MARCA\",\"id_sector\":$SECTOR,\"ingresos_mensuales\":4500000,\"gastos_mensuales\":1800000,\"fecha_inicio_actividad\":\"2019-05-20\",\"correo\":\"demo$MARCA@correo.example\",\"telefono\":\"300 000 0000\",\"ciudad\":\"Barranquilla\"}" "$ADMIN"
ID_CLIENTE="$(campo id_cliente)"
exigir "$ID_CLIENTE" "el id del cliente"
echo "       La API respondió id_cliente = $ID_CLIENTE"

paso "A3. CLIENTE · VER EN LA BASE la fila recién creada"
sql "SELECT id_cliente, nombre, numero_documento, ingresos_mensuales, activo FROM cliente WHERE id_cliente = $ID_CLIENTE;"

paso "A4. CLIENTE · La auditoría ya tiene el INSERT: quién (usuario de la aplicación) y con qué rol de la base"
sql "SELECT fecha, operacion, id_registro, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '$ID_CLIENTE';"

paso "A5. CLIENTE · ELIMINAR por la API (DELETE). No tiene solicitudes: la base lo permite"
api DELETE "/api/clientes/$ID_CLIENTE" "" "$ADMIN"

paso "A6. CLIENTE · VER EN LA BASE que ya no está"
sql "SELECT count(*) AS filas_con_ese_id FROM cliente WHERE id_cliente = $ID_CLIENTE;"

paso "A7. CLIENTE · La auditoría conserva el antes y el después de cada cambio"
sql "SELECT operacion, datos_antes ->> 'nombre' AS antes, datos_despues ->> 'nombre' AS despues, usuario_app FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '$ID_CLIENTE' ORDER BY id_auditoria;"

# ------------------------------------------------------------------------------------- B. REGLA
paso "B1. REGLA · AGREGAR una regla de riesgo por la API"
api POST /api/reglas "{\"codigo\":\"S$MARCA\",\"nombre\":\"Regla de la demostración: plazo mayor a 100 meses\",\"variable\":\"PLAZO_MESES\",\"operador\":\">\",\"umbral\":100,\"puntos\":5,\"activa\":true}" "$ADMIN"
ID_REGLA="$(campo id_regla)"
exigir "$ID_REGLA" "el id de la regla"

paso "B2. REGLA · VER EN LA BASE"
sql "SELECT id_regla, codigo, variable, operador, umbral, puntos, activa FROM regla_riesgo WHERE id_regla = $ID_REGLA;"

paso "B3. REGLA · ELIMINAR por la API"
api DELETE "/api/reglas/$ID_REGLA" "" "$ADMIN"

paso "B4. REGLA · VER EN LA BASE que ya no está, y su rastro en la auditoría"
sql "SELECT count(*) AS filas_con_ese_id FROM regla_riesgo WHERE id_regla = $ID_REGLA;"
sql "SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'regla_riesgo' AND id_registro = '$ID_REGLA' ORDER BY id_auditoria;"

# ------------------------------------------------------------------------------------- C. USUARIO
paso "C1. USUARIO · AGREGAR por la API. La base cifra la clave con bcrypt (seguridad.fn_crear_usuario)"
api POST /api/usuarios "{\"nombre_usuario\":\"demo.s$MARCA\",\"nombre_completo\":\"Usuario de la demostración\",\"rol\":\"ANALISTA\",\"clave\":\"Demostracion.2026\"}" "$ADMIN"
ID_USUARIO="$(campo id_usuario)"
exigir "$ID_USUARIO" "el id del usuario"

paso "C2. USUARIO · VER EN LA BASE: la clave no está, solo su hash"
sql "SELECT id_usuario, nombre_usuario, rol, activo, left(clave_hash, 29) || '...' AS clave_hash FROM seguridad.usuario WHERE id_usuario = $ID_USUARIO;"

paso "C3. USUARIO · ELIMINAR por la API. Los usuarios no se borran: quedan desactivados"
api DELETE "/api/usuarios/$ID_USUARIO" "" "$ADMIN"
printf '       %s\n' "$(campo mensaje)"

paso "C4. USUARIO · VER EN LA BASE: la fila sigue, con activo = f"
sql "SELECT id_usuario, nombre_usuario, activo FROM seguridad.usuario WHERE id_usuario = $ID_USUARIO;"

paso "C5. USUARIO · Ni siquiera el dueño de la base puede borrarlo por psql: un trigger lo impide"
sql "DELETE FROM seguridad.usuario WHERE id_usuario = $ID_USUARIO;"

# ------------------------------------------------------------------------------------- D. LA BASE IMPIDE ELIMINAR
paso "D1. BORRADO IMPEDIDO · El cliente 1 tiene solicitudes y créditos"
sql "SELECT c.id_cliente, c.nombre, count(s.id_solicitud) AS solicitudes FROM cliente c LEFT JOIN solicitud_credito s USING (id_cliente) WHERE c.id_cliente = 1 GROUP BY 1, 2;"

paso "D2. BORRADO IMPEDIDO · Por la API: 409. La base lo impide con una clave foránea ON DELETE RESTRICT"
api DELETE /api/clientes/1 "" "$ADMIN"
printf '       sqlstate=%s  restricción=%s\n' "$(campo sqlstate)" "$(campo restriccion)"

paso "D3. BORRADO IMPEDIDO · El mismo DELETE por psql: el error lo da PostgreSQL"
sql "DELETE FROM cliente WHERE id_cliente = 1;"

paso "D4. BORRADO IMPEDIDO · El cliente sigue ahí"
sql "SELECT id_cliente, nombre, activo FROM cliente WHERE id_cliente = 1;"

# ------------------------------------------------------------------------------------- E. ROLES
paso "E1. ROLES · Iniciar sesión como ANALISTA (nivel 1)"
api POST /api/sesion "{\"usuario\":\"$(usuario_de ANALISTA)\",\"clave\":\"$(clave_de ANALISTA)\"}"
ANALISTA="$(campo token)"

paso "E2. ROLES · El analista puede consultar clientes (200) pero no ver usuarios ni la auditoría (403)"
api GET "/api/clientes?buscar=Jorge" "" "$ANALISTA"
api GET /api/usuarios "" "$ANALISTA"
api GET /api/auditoria "" "$ANALISTA"

paso "F. CERRAR SESIÓN · La base borra la sesión y el mismo token deja de servir (401)"
api DELETE /api/sesion "" "$ANALISTA"
api GET /api/sesion "" "$ANALISTA"
api DELETE /api/sesion "" "$ADMIN"
sql "SELECT count(*) AS sesiones_abiertas FROM seguridad.sesion;"

printf '\nRecorrido terminado. Todo lo creado quedó eliminado o desactivado.\n'
