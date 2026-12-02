# Chuleta de terminal

Todos los comandos que se pueden necesitar en la sustentación, listos para copiar. Los de esta chuleta se ejecutaron tal cual están (ver `ESTADO.md`). Salvo que se diga otra cosa, son para **PowerShell**, desde la carpeta del proyecto.

Si la aplicación corre en otro puerto, cambiar `8000` por ese puerto.

## 0. Ir a la carpeta del proyecto

```powershell
cd "D:\Mateo\UNINORTE2026-2\BASE_DE_DATOS\proyecto-final-riesgo-crediticio"
```

Abrir todo de una vez (Docker, contenedores, navegador, documentos, editor y terminal):

```powershell
.\scripts\abrir_todo.ps1
```

## 1. Docker: encender, ver y apagar

```powershell
docker version
docker compose version
```

Levantar los dos contenedores (la primera vez construye la imagen y carga la base):

```powershell
docker compose up -d --build
```

Ver los contenedores, su estado y sus puertos:

```powershell
docker compose ps
```

Debe mostrar `creditos-app-1` con `127.0.0.1:8000->8000/tcp` y `creditos-db-1` con `5432/tcp` sin puerto publicado, los dos `healthy`.

Ver el registro de cada contenedor:

```powershell
docker compose logs app --tail 30
docker compose logs db --tail 30
```

Apagar y encender sin perder nada:

```powershell
docker compose stop
docker compose start
```

Apagar solo uno (por ejemplo, para mostrar que sin la base la aplicación deja de estar sana):

```powershell
docker compose stop db
curl.exe -s -i http://127.0.0.1:8000/health
docker compose start db
```

Eliminar los contenedores conservando los datos, y volver a crearlos:

```powershell
docker compose down
docker compose up -d
```

**Volver a los datos iniciales. Esto BORRA todo lo guardado:**

```powershell
docker compose down -v
docker compose up -d --build
```

### Desde Docker Desktop

Pestaña **Containers**: aparece el grupo `creditos` con `app-1` y `db-1`. El botón de pausa o de detener apaga; el de reproducir enciende. Al pulsar un contenedor se ven sus pestañas **Logs**, **Inspect** (variables y montajes), **Exec** (una terminal dentro del contenedor) y **Files**. Pestaña **Volumes**: aparece `creditos_pgdata`, donde viven los datos.

## 2. Inspeccionar los contenedores

Todo lo que Docker sabe del contenedor de la base (sale un JSON largo):

```powershell
docker inspect creditos-db-1
```

Solo las variables de entorno:

```powershell
docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" creditos-db-1
```

Ahí se ve el motor y la base: `POSTGRES_DB=creditos`, `POSTGRES_USER=creditos_owner`, `PG_VERSION=16.6`. Es PostgreSQL, no MySQL.

Las variables de la aplicación (se conecta al host `db` con el rol `creditos_api`):

```powershell
docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" creditos-app-1
```

Los puertos publicados de cada uno:

```powershell
docker inspect -f "{{json .NetworkSettings.Ports}}" creditos-db-1
docker inspect -f "{{json .NetworkSettings.Ports}}" creditos-app-1
```

El de la base responde `{"5432/tcp":null}`: el puerto existe dentro de la red de Docker pero no está publicado.

Dónde se guardan los datos (el volumen) y qué carpetas están montadas:

```powershell
docker inspect -f "{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}" creditos-db-1
docker volume inspect creditos_pgdata
```

La red interna y qué contenedores están en ella:

```powershell
docker network inspect creditos_backend -f "{{range .Containers}}{{println .Name .IPv4Address}}{{end}}"
```

La imagen de cada contenedor:

```powershell
docker compose images
```

Con qué usuario corre la aplicación dentro del contenedor (no es root):

```powershell
docker compose exec app whoami
```

## 3. Entrar a la base con psql

Como dueño del esquema (para ver todo):

```powershell
docker compose exec db psql -U creditos_owner -d creditos
```

Para salir: `\q`. Para ver una fila larga en vertical: `\x` (se vuelve a quitar con `\x`).

Como el rol de la API, para demostrar lo que **no** puede hacer (pide la clave `API_DB_PASSWORD` del `docker-compose.yml`):

```powershell
docker compose exec db psql -h 127.0.0.1 -U creditos_api -d creditos
```

Ejecutar una sola consulta sin entrar:

```powershell
docker compose exec db psql -U creditos_owner -d creditos -c "SELECT count(*) FROM cliente;"
```

## 4. Ver los objetos del esquema

Dentro de `psql`:

| Qué | Comando |
|-----|---------|
| Motor y versión | `SELECT version();` |
| Esquemas | `\dn` |
| Extensiones | `\dx` |
| Tablas | `\dt public.*` y `\dt seguridad.*` |
| Vistas | `\dv public.*` y `\dv seguridad.*` |
| Funciones de negocio | `\df public.fn_*` |
| Procedimientos | `\df public.sp_*` |
| Funciones de seguridad | `\df seguridad.fn_*` |
| Funciones de trigger | `\df public.trg_fn_*` y `\df seguridad.trg_fn_*` |
| Índices | `\di public.*` |
| Secuencias | `\ds public.*` |
| Roles de la base | `\du` |
| Columnas, claves y restricciones de una tabla | `\d cliente` |
| Lo mismo, con las descripciones | `\d+ cliente` |
| Permisos de una tabla | `\dp seguridad.usuario` |
| Código de una función | `\sf fn_puntaje_riesgo` |
| Código de un procedimiento | `\sf sp_evaluar_solicitud` |
| Definición de una vista | `\d+ vw_cartera_vigente` |

Triggers (no tienen comando corto):

```sql
SELECT tgname AS trigger, tgrelid::regclass AS tabla, tgfoid::regproc AS funcion
  FROM pg_trigger WHERE NOT tgisinternal ORDER BY 2, 1;
```

Conteo de todo y filas por tabla:

```sql
SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY tipo, orden ORDER BY orden;
SELECT * FROM vw_filas_por_tabla;
```

Inventario completo, con el comando de cada tipo, en una sola pasada:

```powershell
docker compose exec db psql -U creditos_owner -d creditos -f /scripts/objetos.sql
```

En Git Bash hay que anteponer `MSYS_NO_PATHCONV=1` a ese comando.

## 5. Consultas para la sustentación

Usuarios y claves cifradas (dónde quedan guardados):

```sql
SELECT id_usuario, nombre_usuario, rol, activo, left(clave_hash, 29) || '...' AS clave_hash FROM usuario;
```

Sesiones abiertas (solo la huella del token):

```sql
SELECT left(token_hash, 16) || '...' AS token_hash, id_usuario, creada_en, expira_en FROM sesion;
```

Roles de la aplicación y sus niveles:

```sql
SELECT * FROM rol ORDER BY nivel;
```

Cartera (vista multitabla), mora y riesgo:

```sql
SELECT id_credito, cliente, monto, saldo, dias_mora, situacion FROM vw_cartera_vigente;
SELECT * FROM vw_mora_por_rango;
SELECT * FROM vw_resumen_riesgo;
SELECT * FROM vw_solicitudes_pendientes;
```

Qué reglas aplicaron en una evaluación y cuántos puntos dio cada una:

```sql
SELECT codigo, regla, valor_observado, operador, umbral, aplica, puntos_obtenidos
  FROM vw_detalle_evaluacion WHERE id_solicitud = 5 ORDER BY codigo;
```

Las funciones, llamadas a mano:

```sql
SELECT fn_puntaje_riesgo(10), fn_nivel_riesgo(fn_puntaje_riesgo(10));
SELECT * FROM fn_reglas_aplicadas(10);
SELECT fn_dias_mora(3), fn_saldo_credito(3);
SELECT fn_capacidad_pago(3), fn_endeudamiento(3);
SELECT fn_cuota_mensual(10000000, 1.9, 12);
```

Últimos cambios en la auditoría:

```sql
SELECT id_auditoria, fecha, tabla, operacion, id_registro, usuario_app, usuario_bd
  FROM seguridad.vw_auditoria ORDER BY id_auditoria DESC LIMIT 10;
```

El antes y el después del último cambio:

```sql
\x
SELECT tabla, operacion, datos_antes, datos_despues FROM auditoria ORDER BY id_auditoria DESC LIMIT 1;
\x
```

## 6. Demostrar las protecciones

Como dueño (`creditos_owner`). Cada una debe fallar:

```sql
DELETE FROM cliente WHERE id_cliente = 1;                      -- clave foránea RESTRICT (23503)
DELETE FROM regla_riesgo WHERE codigo = 'R01';                 -- clave foránea RESTRICT
DELETE FROM usuario WHERE nombre_usuario = 'analista';         -- trigger: los usuarios no se borran
DELETE FROM auditoria;                                         -- trigger: la bitácora no se borra
UPDATE evaluacion_riesgo SET puntaje = 0 WHERE id_evaluacion = 1;   -- trigger: evaluación cerrada
CALL sp_evaluar_solicitud(1, 2);                               -- RC409: ya fue evaluada
```

Rollback: un pago mayor que la deuda no deja nada.

```sql
SELECT count(*) FROM pago;
CALL sp_registrar_pago(1, 999000000, 'PSE', 2);
SELECT count(*) FROM pago;
```

Como el rol de la API (`creditos_api`). Cada una debe responder `permission denied`:

```sql
SELECT clave_hash FROM seguridad.usuario;
SELECT * FROM seguridad.sesion;
DELETE FROM seguridad.auditoria;
INSERT INTO credito (id_solicitud, tasa_mensual, id_usuario_desembolso) VALUES (7, 1.45, 1);
```

Y esta sí funciona, porque no incluye la columna de la clave:

```sql
SELECT id_usuario, nombre_usuario, rol FROM seguridad.usuario;
```

## 7. La API con PowerShell: iniciar sesión y CRUD

Las claves de demostración están en `sql\usuarios_demo.csv`. Estos comandos la leen de ahí.

```powershell
$base = "http://127.0.0.1:8000"
$demo = Import-Csv sql\usuarios_demo.csv | Where-Object rol -eq "ADMIN"
$cuerpo = @{ usuario = $demo.nombre_usuario; clave = $demo.clave } | ConvertTo-Json
$sesion = Invoke-RestMethod -Method Post -Uri "$base/api/sesion" -ContentType "application/json" -Body $cuerpo
$sesion.usuario
$h = @{ Authorization = "Bearer $($sesion.token)" }
```

Sin sesión la API responde 401:

```powershell
curl.exe -s -i "$base/api/clientes"
```

Agregar un cliente:

```powershell
$nuevo = @{
  tipo_persona = "NATURAL"; tipo_documento = "CC"; numero_documento = "1020304050"; nombre = "Cliente Demo"
  id_sector = 1; ingresos_mensuales = 4000000; gastos_mensuales = 1500000
  fecha_inicio_actividad = "2020-01-15"; ciudad = "Barranquilla"
} | ConvertTo-Json
$cliente = Invoke-RestMethod -Method Post -Uri "$base/api/clientes" -Headers $h -ContentType "application/json; charset=utf-8" -Body $nuevo
$cliente | Select-Object id_cliente, nombre, activo
```

Verlo en la base:

```powershell
docker compose exec db psql -U creditos_owner -d creditos -c "SELECT id_cliente, nombre, activo FROM cliente WHERE id_cliente = $($cliente.id_cliente);"
```

Consultarlo por la API:

```powershell
Invoke-RestMethod -Uri "$base/api/clientes/$($cliente.id_cliente)" -Headers $h | Select-Object id_cliente, nombre, sector, capacidad_pago
```

Eliminarlo:

```powershell
Invoke-RestMethod -Method Delete -Uri "$base/api/clientes/$($cliente.id_cliente)" -Headers $h
```

Ver en la base que ya no está y que la auditoría guardó las dos operaciones:

```powershell
docker compose exec db psql -U creditos_owner -d creditos -c "SELECT count(*) FROM cliente WHERE id_cliente = $($cliente.id_cliente);"
docker compose exec db psql -U creditos_owner -d creditos -c "SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '$($cliente.id_cliente)' ORDER BY id_auditoria;"
```

El caso en que la base impide eliminar (el cliente 1 tiene historial). PowerShell muestra el error de la API:

```powershell
try { Invoke-RestMethod -Method Delete -Uri "$base/api/clientes/1" -Headers $h } catch { $_.ErrorDetails.Message }
```

Evaluar una solicitud y ver el resultado:

```powershell
$r = Invoke-RestMethod -Method Post -Uri "$base/api/solicitudes/8/evaluacion" -Headers $h
$r | Select-Object puntaje, nivel, decision
$r.solicitud.reglas | Format-Table codigo, regla, valor_observado, aplica, puntos_obtenidos
```

Cerrar la sesión y comprobar que el token ya no sirve:

```powershell
Invoke-RestMethod -Method Delete -Uri "$base/api/sesion" -Headers $h
try { Invoke-RestMethod -Uri "$base/api/sesion" -Headers $h } catch { $_.ErrorDetails.Message }
```

Todo el recorrido, paso a paso y sin escribir:

```powershell
.\scripts\demo_crud.ps1 -Pausa
```

## 8. La API con curl (Git Bash)

```bash
BASE=http://127.0.0.1:8000
CLAVE=$(awk -F, '$3 == "ADMIN" { print $4 }' sql/usuarios_demo.csv | tr -d '\r')
TOKEN=$(curl -s -X POST $BASE/api/sesion -H 'Content-Type: application/json' \
        -d "{\"usuario\":\"admin\",\"clave\":\"$CLAVE\"}" | sed -n 's/.*"token":"\([^"]*\)".*/\1/p')
echo "${TOKEN:0:12}..."
```

Agregar, consultar y eliminar:

```bash
curl -s -X POST $BASE/api/clientes -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"tipo_persona":"NATURAL","tipo_documento":"CC","numero_documento":"1020304051","nombre":"Cliente Demo curl","id_sector":1,"ingresos_mensuales":4000000,"gastos_mensuales":1500000,"fecha_inicio_actividad":"2020-01-15","ciudad":"Barranquilla"}'

curl -s "$BASE/api/clientes?buscar=curl" -H "Authorization: Bearer $TOKEN"

curl -s -X DELETE $BASE/api/clientes/ID -H "Authorization: Bearer $TOKEN"
```

Reemplazar `ID` por el `id_cliente` que devolvió la primera orden. Borrado impedido y cierre de sesión:

```bash
curl -s -i -X DELETE $BASE/api/clientes/1 -H "Authorization: Bearer $TOKEN"
curl -s -X DELETE $BASE/api/sesion -H "Authorization: Bearer $TOKEN"
curl -s -i $BASE/api/sesion -H "Authorization: Bearer $TOKEN"
```

Si el cuerpo lleva tildes, en Git Bash hay que enviarlo por la entrada estándar (`printf '%s' "$CUERPO" | curl ... --data-binary @-`), como hace `scripts/demo_crud.sh`.

## 9. Pruebas

```powershell
python tests/acceptance.py
$env:NODE_PATH = "D:\Mateo\YOUR iDEa\node_modules"; node tests/web/recorrido.cjs
```

Cada una crea un proyecto Compose aislado y lo elimina al terminar. No tocan los datos de la demostración.

## 10. Si algo falla

| Síntoma | Qué hacer |
|---------|-----------|
| Docker Desktop no abre: «The file cannot be accessed by the system» | Cerrar Docker Desktop; **renombrar** `%LOCALAPPDATA%\Docker\run` y `%LOCALAPPDATA%\docker-secrets-engine`; abrirlo otra vez. **Nunca** «Reset to factory defaults» |
| `docker compose ps` no muestra nada | `docker compose up -d` |
| La página no abre | `docker compose ps` y `docker compose logs app --tail 30` |
| `port is already allocated` | Otro programa usa el 8000: `docker ps` para ver cuál, o `$env:APP_PORT = "8010"; docker compose up -d` |
| Un usuario quedó bloqueado por claves erradas | Esperar 5 minutos, o como admin en Usuarios pulsar Desbloquear, o en psql: `UPDATE usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL;` |
| Se dañaron los datos ensayando | `docker compose down -v` y `docker compose up -d --build` (vuelve a los datos iniciales) |
| Cambié un archivo de `sql/` y no se ve | Los scripts solo corren al crear el volumen: `docker compose down -v` y `up` |
| No hay internet | No hace falta: todo es local. Solo las páginas de GitHub necesitan red |

## 11. Apagar al terminar

```powershell
docker compose stop
```
