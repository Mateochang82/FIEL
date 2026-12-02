"""Prueba de aceptación de extremo a extremo (solo biblioteca estándar de Python 3.10+).

Levanta un proyecto Compose AISLADO (nombre «creditos_prueba», volumen propio, puerto 8099),
construye app y db desde cero y comprueba por HTTP y por SQL:

   1. salud y contenedores            7. flujo completo: evaluar → decidir → desembolsar → pagar
   2. esquema y conteo de objetos     8. mora y alertas
   3. datos de prueba (seed)          9. protecciones de la base y rollback
   4. seguridad: 401, 403 y roles    10. concurrencia
   5. CRUD con auditoría             11. persistencia al recrear los contenedores
   6. borrado protegido (FK)

No toca el proyecto «creditos» que se usa para la demo.

Uso (desde la raíz del repositorio):
    python tests/acceptance.py            # crea, prueba y elimina el proyecto de prueba
    python tests/acceptance.py --keep     # deja el proyecto de prueba levantado
Resultado: imprime cada comprobación y guarda el informe en tests/resultados/aceptacion_<fecha>.md
"""
import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request

# La consola de Windows no siempre usa UTF-8: se fuerza para poder imprimir tildes y flechas.
for _flujo in (sys.stdout, sys.stderr):
    _flujo.reconfigure(encoding="utf-8", errors="replace")

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROYECTO = "creditos_prueba"
PUERTO = os.getenv("TEST_APP_PORT", "8099")
BASE = f"http://127.0.0.1:{PUERTO}"
EJECUCION = dt.datetime.now().strftime("%Y%m%d%H%M%S")      # identificador distinto por ejecución
ENTORNO = {**os.environ, "APP_PORT": PUERTO, "COMPOSE_PROJECT_NAME": PROYECTO}

BD = os.getenv("POSTGRES_DB", "creditos")
DUENO = os.getenv("POSTGRES_USER", "creditos_owner")
ROL_API = os.getenv("API_DB_USER", "creditos_api")
CLAVE_API = os.getenv("API_DB_PASSWORD", "api_demo_cambiar")

# Usuarios de demostración: se leen del ÚNICO archivo donde están sus claves.
with open(os.path.join(RAIZ, "sql", "usuarios_demo.csv"), encoding="utf-8", newline="") as _f:
    DEMO = {fila["rol"]: fila for fila in csv.DictReader(_f)}

lineas, resultados = [], []


def log(mensaje=""):
    print(mensaje, flush=True)
    lineas.append(mensaje)


def compose(*args, check=True):
    orden = ["docker", "compose", "-p", PROYECTO, *args]
    p = subprocess.run(orden, cwd=RAIZ, env=ENTORNO, text=True, encoding="utf-8", capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(orden)} -> {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p


def psql(sql, rol=None):
    """Ejecuta SQL como dueño del esquema (o como el rol de la API) y devuelve la salida."""
    if rol is None:
        p = compose("exec", "-T", "db", "psql", "-U", DUENO, "-d", BD, "-v", "ON_ERROR_STOP=1", "-At", "-c", sql)
    else:
        p = compose("exec", "-T", "-e", f"PGPASSWORD={CLAVE_API}", "db", "psql", "-h", "127.0.0.1", "-U", rol,
                    "-d", BD, "-v", "ON_ERROR_STOP=1", "-At", "-c", sql)
    return p.stdout.strip()


def psql_error(sql, rol=None):
    """Ejecuta SQL que DEBE fallar y devuelve el mensaje de error (o '' si no falló)."""
    base = ["exec", "-T"] + (["-e", f"PGPASSWORD={CLAVE_API}"] if rol else []) + ["db", "psql"]
    base += (["-h", "127.0.0.1", "-U", rol] if rol else ["-U", DUENO])
    p = compose(*base, "-d", BD, "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose", "-At", "-c", sql, check=False)
    return p.stderr.strip() if p.returncode != 0 else ""


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


_abridor = urllib.request.build_opener(_SinRedireccion)


def http(metodo, ruta, cuerpo=None, token=None, cookie=None):
    """Devuelve (código, cuerpo JSON o texto, cabeceras)."""
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    cabeceras = {"Content-Type": "application/json"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    if cookie:
        cabeceras["Cookie"] = cookie
    peticion = urllib.request.Request(BASE + ruta, data=datos, method=metodo, headers=cabeceras)
    try:
        with _abridor.open(peticion, timeout=30) as r:
            codigo, crudo, cab = r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        codigo, crudo, cab = e.code, e.read().decode(), e.headers
    try:
        return codigo, json.loads(crudo) if crudo else None, cab
    except json.JSONDecodeError:
        return codigo, crudo, cab


def ok(nombre, condicion, evidencia=""):
    resultados.append((nombre, bool(condicion)))
    log(f"[{'OK ' if condicion else 'FALLA'}] {nombre}" + (f"  ->  {evidencia}" if evidencia != "" else ""))
    return bool(condicion)


def esperar_http(segundos=150):
    inicio = time.time()
    while time.time() - inicio < segundos:
        try:
            codigo, cuerpo, _ = http("GET", "/health")
            if codigo == 200:
                return cuerpo
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("La aplicación no respondió en /health")


def entrar(rol):
    u = DEMO[rol]
    codigo, cuerpo, _ = http("POST", "/api/sesion", {"usuario": u["nombre_usuario"], "clave": u["clave"]})
    assert codigo == 200, f"no se pudo iniciar sesión como {rol}: {codigo} {cuerpo}"
    return cuerpo["token"]


def detalle(cuerpo):
    return cuerpo.get("detail") if isinstance(cuerpo, dict) else cuerpo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="no eliminar el proyecto de prueba al terminar")
    args = parser.parse_args()
    inicio = time.time()

    log(f"# Prueba de aceptación · {dt.datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"- Proyecto Compose aislado: `{PROYECTO}` · puerto {PUERTO} · volumen `{PROYECTO}_pgdata`")
    log(f"- Sistema: {platform.system()} {platform.release()} · Python {platform.python_version()}")
    log(f"- {subprocess.run(['docker', '--version'], capture_output=True, text=True).stdout.strip()}")
    log(f"- {subprocess.run(['docker', 'compose', 'version'], capture_output=True, text=True).stdout.strip()}")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    sucio = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    log(f"- Commit probado: `{commit or 'sin commits'}`" + (" (con cambios sin confirmar)" if sucio else ""))

    log("\n## 0. Arranque desde cero (volumen nuevo)")
    compose("down", "-v", "--remove-orphans", check=False)
    compose("up", "-d", "--build", "--wait")
    salud = esperar_http()
    log(f"`docker compose -p {PROYECTO} up -d --build --wait` terminó; /health = {salud}")

    # ---------------------------------------------------------------------------------
    log("\n## 1. Salud y contenedores")
    codigo, cuerpo, cab = http("GET", "/health")
    ok("GET /health responde 200 y la base está conectada", codigo == 200 and cuerpo["base_de_datos"] == "conectada", cuerpo)
    estado = compose("ps", "--format", "{{.Service}}={{.Health}}").stdout.split()
    ok("Hay dos contenedores (app y db) y ambos están sanos", sorted(estado) == ["app=healthy", "db=healthy"], estado)
    id_db = compose("ps", "-q", "db").stdout.strip()
    id_app = compose("ps", "-q", "app").stdout.strip()
    puertos_db = subprocess.run(["docker", "inspect", "-f", "{{json .NetworkSettings.Ports}}", id_db],
                                capture_output=True, text=True).stdout.strip()
    puertos_app = subprocess.run(["docker", "inspect", "-f", "{{json .NetworkSettings.Ports}}", id_app],
                                 capture_output=True, text=True).stdout.strip()
    ok("El puerto de la base NO está publicado hacia el computador", json.loads(puertos_db) == {"5432/tcp": None}, puertos_db)
    ok("Solo se publica el puerto de la app, y solo en 127.0.0.1",
       json.loads(puertos_app) == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": PUERTO}]}, puertos_app)
    variables = subprocess.run(["docker", "inspect", "-f", "{{range .Config.Env}}{{println .}}{{end}}", id_db],
                               capture_output=True, text=True).stdout
    ok("docker inspect muestra las variables del contenedor db",
       f"POSTGRES_DB={BD}" in variables and f"POSTGRES_USER={DUENO}" in variables and "TZ=America/Bogota" in variables)
    variables_app = subprocess.run(["docker", "inspect", "-f", "{{range .Config.Env}}{{println .}}{{end}}", id_app],
                                   capture_output=True, text=True).stdout
    ok("La app se conecta al host «db» con el rol de la API (no con el dueño)",
       "DB_HOST=db" in variables_app and f"DB_USER={ROL_API}" in variables_app)
    ok("El motor es PostgreSQL 16.6", psql("SHOW server_version").startswith("16.6"), psql("SELECT version()")[:60])
    ok("Zona horaria America/Bogota", psql("SHOW timezone") == "America/Bogota")
    usuario_app = subprocess.run(["docker", "exec", id_app, "whoami"], capture_output=True, text=True).stdout.strip()
    ok("El proceso de la app no corre como root", usuario_app not in ("", "root"), usuario_app)

    # ---------------------------------------------------------------------------------
    log("\n## 2. Esquema y conteo de objetos")
    conteo = dict(f.split("|") for f in psql(
        "SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY tipo").splitlines())
    esperado = {"ESQUEMA": 3, "EXTENSION": 1, "TABLA": 17, "VISTA": 13, "FUNCION": 21, "PROCEDIMIENTO": 5,
                "FUNCION_TRIGGER": 8, "TRIGGER": 22}
    for tipo, n in esperado.items():
        ok(f"{tipo}: {n}", conteo.get(tipo) == str(n), conteo.get(tipo))
    ok("Requisito de la guía: al menos 6 tablas, 2 funciones, 2 procedimientos, 2 vistas y 2 triggers",
       int(conteo["TABLA"]) >= 6 and int(conteo["FUNCION"]) >= 2 and int(conteo["PROCEDIMIENTO"]) >= 2
       and int(conteo["VISTA"]) >= 2 and int(conteo["TRIGGER"]) >= 2)
    negocio = psql("SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND prokind = 'f' "
                   "AND prorettype <> 'trigger'::regtype")
    ok("Funciones de negocio en public (sin contar las de trigger ni las de seguridad): 14", negocio == "14", negocio)
    ok("pgcrypto está en su propio esquema «extensiones»",
       psql("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE extname = 'pgcrypto'") == "extensiones")
    ok("22 claves foráneas, todas ON DELETE RESTRICT salvo la de sesion",
       psql("SELECT count(*) || '/' || count(*) FILTER (WHERE confdeltype = 'r') FROM pg_constraint WHERE contype = 'f' "
            "AND connamespace IN ('public'::regnamespace, 'seguridad'::regnamespace)") == "22/21")
    ok("3 índices únicos parciales",
       psql("SELECT count(*) FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "WHERE i.indisunique AND i.indpred IS NOT NULL AND c.relnamespace = 'public'::regnamespace") == "3")
    sin_comentario = psql("SELECT count(*) FROM vw_diccionario_datos WHERE descripcion = ''")
    ok("Todas las columnas tienen descripción (diccionario de datos en vivo)", sin_comentario == "0", sin_comentario)

    # ---------------------------------------------------------------------------------
    log("\n## 3. Datos de prueba (seed)")
    ok("3 roles y 3 usuarios de demostración", psql("SELECT (SELECT count(*) FROM rol) || '/' || (SELECT count(*) FROM usuario)") == "3/3")
    ok("Las claves están cifradas con bcrypt y ninguna en texto plano",
       psql("SELECT bool_and(clave_hash LIKE '$2a$10$%' AND length(clave_hash) = 60) FROM usuario") == "t"
       and all(u["clave"] not in psql("SELECT string_agg(clave_hash, ' ') FROM usuario") for u in DEMO.values()))
    ok("10 clientes, 9 sectores, 4 productos, 14 reglas y 7 parámetros",
       psql("SELECT concat_ws('/', (SELECT count(*) FROM cliente), (SELECT count(*) FROM sector_economico), "
            "(SELECT count(*) FROM producto_credito), (SELECT count(*) FROM regla_riesgo), (SELECT count(*) FROM parametro))")
       == "10/9/4/14/7")
    estados = psql("SELECT string_agg(estado || '=' || n, ' ' ORDER BY estado) FROM (SELECT estado, count(*) n FROM solicitud_credito GROUP BY 1) x")
    ok("Solicitudes en todos los estados", estados == "APROBADA=1 DESEMBOLSADA=4 EN_REVISION=1 RADICADA=3 RECHAZADA=1", estados)
    situaciones = psql("SELECT string_agg(situacion || '=' || n, ' ' ORDER BY situacion) FROM (SELECT situacion, count(*) n FROM vw_creditos GROUP BY 1) x")
    ok("Un crédito al día, créditos en mora y uno pagado", situaciones == "AL_DIA=1 EN_MORA=2 PAGADO=1", situaciones)
    ok("El seed dejó alertas generadas por los triggers (2 de mora y 1 de sobreendeudamiento)",
       psql("SELECT string_agg(tipo || '=' || n, ' ' ORDER BY tipo) FROM (SELECT tipo, count(*) n FROM alerta GROUP BY 1) x")
       == "MORA=2 SOBREENDEUDAMIENTO=1")
    ok("El puntaje guardado de cada evaluación es la suma de su detalle",
       psql("SELECT bool_and(e.puntaje = GREATEST(0, (SELECT COALESCE(SUM(puntos_obtenidos), 0) FROM vw_detalle_evaluacion d "
            "WHERE d.id_evaluacion = e.id_evaluacion))) FROM evaluacion_riesgo e") == "t")
    ok("En cada crédito la suma del capital de las cuotas es el monto prestado",
       psql("SELECT bool_and(v.monto = (SELECT SUM(capital) FROM cuota q WHERE q.id_credito = v.id_credito)) FROM vw_creditos v") == "t")

    # ---------------------------------------------------------------------------------
    log("\n## 4. Seguridad: sesiones, 401, 403 y roles")
    for metodo, ruta in (("GET", "/api/clientes"), ("GET", "/api/tablero"), ("POST", "/api/mora/corte"), ("GET", "/api/auditoria")):
        codigo, cuerpo, _ = http(metodo, ruta)
        ok(f"Sin sesión, {metodo} {ruta} → 401", codigo == 401 and cuerpo.get("sqlstate") == "RC401", f"{codigo} {detalle(cuerpo)}")
    codigo, cuerpo, _ = http("GET", "/api/clientes", token="a" * 64)
    ok("Con un token inventado → 401", codigo == 401, codigo)
    codigo, cuerpo, _ = http("POST", "/api/sesion", {"usuario": "analista", "clave": "clave-incorrecta"})
    ok("Clave incorrecta → 401 y no se entrega token", codigo == 401 and "token" not in cuerpo, detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", "/api/sesion", {"usuario": "no.existe", "clave": "Cualquiera.2026"})
    ok("Usuario inexistente → 401 (mismo mensaje: no revela si el usuario existe)", codigo == 401, detalle(cuerpo))
    psql("UPDATE usuario SET intentos_fallidos = 0 WHERE nombre_usuario = 'analista'")

    u = DEMO["ANALISTA"]
    codigo, cuerpo, cab = http("POST", "/api/sesion", {"usuario": u["nombre_usuario"], "clave": u["clave"]})
    t_analista = cuerpo["token"]
    galleta = cab.get("Set-Cookie", "")
    ok("Inicio de sesión correcto → 200 con token de 64 caracteres, rol y nivel",
       codigo == 200 and len(t_analista) == 64 and cuerpo["usuario"]["rol"] == "ANALISTA" and cuerpo["usuario"]["nivel"] == 1,
       {k: cuerpo["usuario"][k] for k in ("nombre_usuario", "rol", "nivel")})
    ok("La cookie de sesión es HttpOnly y SameSite=strict",
       "sesion=" in galleta and "HttpOnly" in galleta and "samesite=strict" in galleta.lower(), galleta.split(";", 1)[1].strip())
    huella = hashlib.sha256(t_analista.encode()).hexdigest()
    ok("La base guarda el SHA-256 del token, no el token",
       psql(f"SELECT count(*) FROM sesion WHERE token_hash = '{huella}'") == "1"
       and psql(f"SELECT count(*) FROM sesion WHERE token_hash = '{t_analista}'") == "0")
    ok("La sesión vence a las 8 horas", psql(f"SELECT round(extract(epoch FROM expira_en - creada_en) / 3600) FROM sesion WHERE token_hash = '{huella}'") == "8")
    t_aprobador, t_admin = entrar("APROBADOR"), entrar("ADMIN")
    codigo, cuerpo, _ = http("GET", "/api/sesion", token=t_aprobador)
    ok("GET /api/sesion dice quién soy", codigo == 200 and cuerpo["rol"] == "APROBADOR" and cuerpo["nivel"] == 2, cuerpo.get("rol"))

    codigo, _, _ = http("GET", "/plataforma")
    ok("La página /plataforma sin sesión no se entrega: redirige a /ingresar (303)", codigo == 303, codigo)
    codigo, _, _ = http("GET", "/plataforma", cookie=f"sesion={t_analista}")
    ok("La página /plataforma con sesión válida → 200", codigo == 200, codigo)
    codigo, _, cab = http("GET", "/")
    ok("La portada es pública (200) y lleva política de seguridad de contenido estricta",
       codigo == 200 and "script-src 'self'" in cab.get("Content-Security-Policy", "") and cab.get("X-Frame-Options") == "DENY")
    codigo, pagina, _ = http("GET", "/docs")
    ok("/docs (Swagger) se sirve localmente: no menciona ningún CDN ni dirección externa",
       codigo == 200 and "http://" not in pagina and "https://" not in pagina and "/vendor/swagger-ui" in pagina)

    permisos = [
        ("ANALISTA", t_analista, "GET", "/api/clientes", None, 200),
        ("ANALISTA", t_analista, "GET", "/api/solicitudes/pendientes", None, 200),
        ("ANALISTA", t_analista, "GET", "/api/usuarios", None, 403),
        ("ANALISTA", t_analista, "GET", "/api/auditoria", None, 403),
        ("ANALISTA", t_analista, "POST", "/api/mora/corte", None, 403),
        ("ANALISTA", t_analista, "POST", "/api/solicitudes/7/desembolso", None, 403),
        ("ANALISTA", t_analista, "POST", "/api/solicitudes/6/decision", {"aprobar": True, "observacion": "No debería poder decidir"}, 403),
        ("ANALISTA", t_analista, "DELETE", "/api/clientes/10", None, 403),
        ("ANALISTA", t_analista, "POST", "/api/reglas", {"codigo": "X1", "nombre": "x", "variable": "PLAZO_MESES", "operador": ">", "umbral": 1, "puntos": 1}, 403),
        ("APROBADOR", t_aprobador, "GET", "/api/creditos", None, 200),
        ("APROBADOR", t_aprobador, "GET", "/api/usuarios", None, 403),
        ("APROBADOR", t_aprobador, "GET", "/api/auditoria", None, 403),
        ("APROBADOR", t_aprobador, "PUT", "/api/parametros/PUNTAJE_ALTO_DESDE", {"valor": 10}, 403),
        ("ADMIN", t_admin, "GET", "/api/usuarios", None, 200),
        ("ADMIN", t_admin, "GET", "/api/auditoria", None, 200),
        ("ADMIN", t_admin, "GET", "/api/sistema/objetos", None, 200),
    ]
    for rol, tok, metodo, ruta, cuerpo_in, esperado_http in permisos:
        codigo, cuerpo, _ = http(metodo, ruta, cuerpo_in, token=tok)
        extra = f" (sqlstate {cuerpo.get('sqlstate')})" if codigo == 403 and isinstance(cuerpo, dict) else ""
        ok(f"{rol}: {metodo} {ruta} → {esperado_http}", codigo == esperado_http, f"{codigo}{extra}")
    ok("Las acciones negadas no cambiaron nada (solicitudes 6 y 7 siguen igual, cliente 10 existe)",
       psql("SELECT concat_ws('/', (SELECT estado FROM solicitud_credito WHERE id_solicitud = 6), "
            "(SELECT estado FROM solicitud_credito WHERE id_solicitud = 7), (SELECT count(*) FROM cliente WHERE id_cliente = 10))")
       == "EN_REVISION/APROBADA/1")

    log("\n### Rol de base de datos de la API (permisos mínimos)")
    ok(f"«{ROL_API}» no es superusuario ni puede crear roles o bases",
       psql(f"SELECT rolsuper::int + rolcreaterole::int + rolcreatedb::int + rolbypassrls::int FROM pg_roles WHERE rolname = '{ROL_API}'") == "0")
    for nombre, sql in (("leer usuario.clave_hash", "SELECT clave_hash FROM seguridad.usuario"),
                        ("hacer SELECT * de usuario", "SELECT * FROM seguridad.usuario"),
                        ("leer la tabla sesion", "SELECT * FROM seguridad.sesion"),
                        ("borrar la auditoría", "DELETE FROM seguridad.auditoria"),
                        ("editar la auditoría", "UPDATE seguridad.auditoria SET tabla = 'x'"),
                        ("borrar usuarios", "DELETE FROM seguridad.usuario"),
                        ("insertar un crédito a mano", "INSERT INTO credito (id_solicitud, tasa_mensual, id_usuario_desembolso) VALUES (7, 1, 1)"),
                        ("insertar un pago a mano", "INSERT INTO pago (id_credito, valor, medio, id_usuario_registro) VALUES (1, 1, 'PSE', 1)"),
                        ("cambiar a mano el estado de una solicitud", "UPDATE solicitud_credito SET estado = 'APROBADA' WHERE id_solicitud = 10"),
                        ("crear o borrar parámetros", "DELETE FROM parametro"),
                        ("llamar a pgcrypto directamente", "SELECT extensiones.gen_salt('bf')"),
                        ("crear tablas", "CREATE TABLE public.intruso (x int)")):
        error = psql_error(sql, rol=ROL_API)
        ok(f"El rol de la API NO puede {nombre}", "permission denied" in error, error.splitlines()[0] if error else "NO FALLÓ")
    ok("El rol de la API sí puede leer usuario sin la clave",
       psql("SELECT count(*) FROM seguridad.usuario WHERE nombre_usuario IS NOT NULL", rol=ROL_API) == "3")

    log("\n### Bloqueo por intentos fallidos, desactivación y cierre de sesión")
    temporal = f"temporal.{EJECUCION[-6:]}"
    codigo, creado, _ = http("POST", "/api/usuarios", {"nombre_usuario": temporal, "nombre_completo": "Usuario temporal de prueba",
                                                       "rol": "ANALISTA", "clave": "Temporal.2026"}, token=t_admin)
    id_temporal = creado["id_usuario"]
    ok("ADMIN crea un usuario → 201 y la respuesta no trae la clave", codigo == 201 and "clave" not in json.dumps(creado), creado.get("nombre_usuario"))
    codigo, cuerpo, _ = http("POST", "/api/usuarios", {"nombre_usuario": temporal + "x", "nombre_completo": "x", "rol": "ANALISTA", "clave": "corta"}, token=t_admin)
    ok("Clave débil → 422 (lo decide la base: RC422)", codigo == 422 and cuerpo.get("sqlstate") == "RC422", detalle(cuerpo))
    for _ in range(5):
        http("POST", "/api/sesion", {"usuario": temporal, "clave": "mala"})
    ok("5 claves erradas dejan la cuenta bloqueada en la base",
       psql(f"SELECT intentos_fallidos || '/' || (bloqueado_hasta > now()) FROM usuario WHERE id_usuario = {id_temporal}") == "5/true")
    codigo, _, _ = http("POST", "/api/sesion", {"usuario": temporal, "clave": "Temporal.2026"})
    ok("Cuenta bloqueada: ni con la clave correcta entra → 401", codigo == 401, codigo)
    http("POST", f"/api/usuarios/{id_temporal}/desbloqueo", token=t_admin)
    codigo, cuerpo, _ = http("POST", "/api/sesion", {"usuario": temporal, "clave": "Temporal.2026"})
    t_temporal = cuerpo.get("token")
    ok("ADMIN desbloquea y el usuario vuelve a entrar → 200", codigo == 200 and t_temporal, codigo)
    codigo, cuerpo, _ = http("POST", f"/api/usuarios/{id_temporal}/clave", {"clave": "Renovada.2026"}, token=t_admin)
    codigo2, _, _ = http("GET", "/api/sesion", token=t_temporal)
    ok("Al cambiarle la clave se cierran sus sesiones → 401 con el token anterior", codigo == 200 and codigo2 == 401, f"{codigo}/{codigo2}")
    _, cuerpo, _ = http("POST", "/api/sesion", {"usuario": temporal, "clave": "Renovada.2026"})
    t_temporal = cuerpo["token"]
    codigo, cuerpo, _ = http("DELETE", f"/api/usuarios/{id_temporal}", token=t_admin)
    ok("«Eliminar» un usuario lo desactiva: la fila sigue en la base con activo = false",
       codigo == 200 and cuerpo["desactivado"] and psql(f"SELECT activo FROM usuario WHERE id_usuario = {id_temporal}") == "f", detalle(cuerpo) or cuerpo.get("mensaje"))
    codigo, _, _ = http("GET", "/api/clientes", token=t_temporal)
    ok("El token de un usuario desactivado deja de servir en el acto → 401", codigo == 401, codigo)
    error = psql_error(f"DELETE FROM usuario WHERE id_usuario = {id_temporal}")
    ok("Ni el dueño puede borrar un usuario por psql (trigger)", "RC409" in error, error.splitlines()[0] if error else "NO FALLÓ")
    aud = psql(f"SELECT string_agg(operacion, ',' ORDER BY id_auditoria) || '|' || bool_or(datos_despues ? 'clave_hash')::text || '|' "
               f"|| bool_or(COALESCE((datos_despues ->> 'clave_cambiada')::boolean, false))::text "
               f"FROM auditoria WHERE tabla = 'usuario' AND id_registro = '{id_temporal}'")
    ok("Auditoría de usuario: INSERT y UPDATE, sin la clave cifrada y con la marca «clave_cambiada»", aud == "INSERT,UPDATE,UPDATE|false|true", aud)
    t_cierre = entrar("ANALISTA")
    codigo, cuerpo, _ = http("DELETE", "/api/sesion", token=t_cierre)
    codigo2, _, _ = http("GET", "/api/sesion", token=t_cierre)
    ok("Cerrar sesión borra la sesión: el mismo token → 401", codigo == 200 and cuerpo["cerrada"] and codigo2 == 401, f"{codigo}/{codigo2}")

    # ---------------------------------------------------------------------------------
    log("\n## 5. CRUD con verificación en la base y auditoría")
    sectores = {s["nombre"]: s["id_sector"] for s in http("GET", "/api/sectores", token=t_analista)[1]}
    productos = {p["nombre"]: p["id_producto"] for p in http("GET", "/api/productos", token=t_analista)[1]}

    def cliente(sufijo, sector, ingresos, gastos, meses, nombre=None):
        inicio_act = (dt.date.today() - dt.timedelta(days=int(meses * 30.5))).isoformat()
        return {"tipo_persona": "NATURAL", "tipo_documento": "CC", "numero_documento": f"{EJECUCION[-8:]}{sufijo}",
                "nombre": nombre or f"Cliente de prueba {sufijo}", "id_sector": sectores[sector], "ingresos_mensuales": ingresos,
                "gastos_mensuales": gastos, "fecha_inicio_actividad": inicio_act, "correo": f"prueba{sufijo}@correo.example",
                "telefono": "300 000 0000", "ciudad": "Barranquilla"}

    log("### Cliente: agregar → ver en la base → editar → eliminar → ver en la base")
    antes = psql("SELECT count(*) FROM cliente")
    codigo, c1, _ = http("POST", "/api/clientes", cliente("01", "Educación", 5000000, 2000000, 80), token=t_analista)
    id_c1 = c1["id_cliente"]
    ok("POST /api/clientes → 201", codigo == 201, f"id_cliente={id_c1}")
    ok("La fila está en la base (SELECT por psql)",
       psql(f"SELECT nombre FROM cliente WHERE id_cliente = {id_c1}") == "Cliente de prueba 01" and psql("SELECT count(*) FROM cliente") == str(int(antes) + 1))
    codigo, lista, _ = http("GET", "/api/clientes?buscar=Cliente%20de%20prueba%2001", token=t_analista)
    ok("GET /api/clientes la devuelve", codigo == 200 and [x["id_cliente"] for x in lista] == [id_c1])
    codigo, cuerpo, _ = http("POST", "/api/clientes", cliente("01", "Educación", 5000000, 2000000, 80), token=t_analista)
    ok("Documento repetido → 409 (restricción única)", codigo == 409 and cuerpo["restriccion"] == "uq_cliente_documento", detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", "/api/clientes", cliente("02", "Educación", -5, 2000000, 80), token=t_analista)
    ok("Ingresos negativos → 422 (CHECK de la base)", codigo == 422 and cuerpo.get("sqlstate") == "23514", detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", "/api/clientes", {"nombre": "incompleto"}, token=t_analista)
    ok("Faltan campos → 422", codigo == 422, detalle(cuerpo))
    codigo, cuerpo, _ = http("PUT", f"/api/clientes/{id_c1}", cliente("01", "Educación", 5000000, 2000000, 80, "Cliente de prueba EDITADO"), token=t_analista)
    ok("PUT /api/clientes/{id} → 200 y la base refleja el cambio",
       codigo == 200 and psql(f"SELECT nombre FROM cliente WHERE id_cliente = {id_c1}") == "Cliente de prueba EDITADO")
    codigo, cuerpo, _ = http("DELETE", f"/api/clientes/{id_c1}", token=t_aprobador)
    ok("DELETE /api/clientes/{id} (APROBADOR) → 200 y la fila ya no está en la base",
       codigo == 200 and psql(f"SELECT count(*) FROM cliente WHERE id_cliente = {id_c1}") == "0" and psql("SELECT count(*) FROM cliente") == antes)
    aud = psql(f"SELECT string_agg(operacion || ':' || usuario_app || ':' || usuario_bd, ' ' ORDER BY id_auditoria) "
               f"FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '{id_c1}'")
    ok("La auditoría tiene INSERT, UPDATE y DELETE con el usuario de la aplicación y el rol de la base",
       aud == f"INSERT:analista:{ROL_API} UPDATE:analista:{ROL_API} DELETE:aprobador:{ROL_API}", aud)
    aud = psql(f"SELECT (datos_antes ->> 'nombre') || ' => ' || (datos_despues ->> 'nombre') FROM auditoria "
               f"WHERE tabla = 'cliente' AND id_registro = '{id_c1}' AND operacion = 'UPDATE'")
    ok("El UPDATE guardó los datos de antes y de después en JSON", aud == "Cliente de prueba 01 => Cliente de prueba EDITADO", aud)
    codigo, lista, _ = http("GET", f"/api/auditoria?tabla=cliente&id_registro={id_c1}", token=t_admin)
    ok("GET /api/auditoria (ADMIN) muestra las tres filas", codigo == 200 and [x["operacion"] for x in lista] == ["DELETE", "UPDATE", "INSERT"])

    log("### Producto y regla (ADMIN)")
    prod = {"nombre": f"Producto de prueba {EJECUCION}", "descripcion": "temporal", "tasa_mensual": 2.1, "plazo_max_meses": 12,
            "monto_min": 100000, "monto_max": 900000}
    codigo, p1, _ = http("POST", "/api/productos", prod, token=t_admin)
    id_p1 = p1["id_producto"]
    codigo2, _, _ = http("PUT", f"/api/productos/{id_p1}", {**prod, "tasa_mensual": 2.3}, token=t_admin)
    en_bd = psql(f"SELECT tasa_mensual FROM producto_credito WHERE id_producto = {id_p1}")
    codigo3, _, _ = http("DELETE", f"/api/productos/{id_p1}", token=t_admin)
    ok("Producto: crear (201) → editar (200, la base muestra 2.30) → eliminar (200, ya no está)",
       (codigo, codigo2, codigo3, en_bd) == (201, 200, 200, "2.30") and psql(f"SELECT count(*) FROM producto_credito WHERE id_producto = {id_p1}") == "0",
       f"{codigo}/{codigo2}/{codigo3} tasa={en_bd}")
    codigo, cuerpo, _ = http("POST", "/api/productos", {**prod, "tasa_mensual": 9}, token=t_admin)
    ok("Producto con tasa fuera de rango → 422 (CHECK)", codigo == 422, detalle(cuerpo))
    regla = {"codigo": f"T{EJECUCION[-5:]}", "nombre": "Regla temporal de prueba", "variable": "PLAZO_MESES", "operador": ">", "umbral": 100, "puntos": 5}
    codigo, r1, _ = http("POST", "/api/reglas", regla, token=t_admin)
    id_r1 = r1["id_regla"]
    codigo2, _, _ = http("PUT", f"/api/reglas/{id_r1}", {**regla, "activa": False}, token=t_admin)
    en_bd = psql(f"SELECT activa FROM regla_riesgo WHERE id_regla = {id_r1}")
    codigo3, _, _ = http("DELETE", f"/api/reglas/{id_r1}", token=t_admin)
    ok("Regla: crear (201) → desactivar (200, la base muestra f) → eliminar (200)", (codigo, codigo2, codigo3, en_bd) == (201, 200, 200, "f"),
       f"{codigo}/{codigo2}/{codigo3} activa={en_bd}")
    codigo, cuerpo, _ = http("POST", "/api/reglas", {**regla, "variable": "NO_EXISTE"}, token=t_admin)
    ok("Regla con variable desconocida → 422 (CHECK)", codigo == 422, detalle(cuerpo))
    ok("Auditoría de producto y regla: INSERT, UPDATE y DELETE de cada uno",
       psql(f"SELECT count(*) FROM auditoria WHERE (tabla = 'producto_credito' AND id_registro = '{id_p1}') OR (tabla = 'regla_riesgo' AND id_registro = '{id_r1}')") == "6")

    # ---------------------------------------------------------------------------------
    log("\n## 6. Borrado protegido por clave foránea (ON DELETE RESTRICT)")
    codigo, cuerpo, _ = http("DELETE", "/api/clientes/1", token=t_admin)
    ok("Eliminar un cliente con historial → 409 y nombra la clave foránea",
       codigo == 409 and cuerpo["sqlstate"] == "23503" and cuerpo["restriccion"] == "solicitud_credito_id_cliente_fkey", detalle(cuerpo))
    error = psql_error("DELETE FROM cliente WHERE id_cliente = 1")
    ok("El mismo DELETE por psql falla con SQLSTATE 23503", "23503" in error, error.splitlines()[0] if error else "NO FALLÓ")
    codigo, cuerpo, _ = http("DELETE", "/api/reglas/1", token=t_admin)
    ok("Eliminar una regla ya usada en evaluaciones → 409", codigo == 409 and cuerpo["restriccion"] == "evaluacion_detalle_id_regla_fkey", cuerpo.get("restriccion"))
    codigo, cuerpo, _ = http("DELETE", f"/api/productos/{productos['Libre inversión']}", token=t_admin)
    ok("Eliminar un producto con solicitudes → 409", codigo == 409 and cuerpo["restriccion"] == "solicitud_credito_id_producto_fkey", cuerpo.get("restriccion"))
    codigo, cuerpo, _ = http("DELETE", "/api/solicitudes/1", token=t_analista)
    ok("Eliminar una solicitud ya evaluada → 409", codigo == 409 and cuerpo["sqlstate"] == "23503", cuerpo.get("restriccion"))
    ok("Nada se borró", psql("SELECT concat_ws('/', (SELECT count(*) FROM cliente WHERE id_cliente = 1), (SELECT count(*) FROM regla_riesgo WHERE id_regla = 1), "
                             "(SELECT count(*) FROM solicitud_credito WHERE id_solicitud = 1))") == "1/1/1")

    # ---------------------------------------------------------------------------------
    log("\n## 7. Flujo completo: radicar → evaluar → decidir → desembolsar → pagar")
    _, bajo, _ = http("POST", "/api/clientes", cliente("11", "Salud y servicios médicos", 9000000, 3000000, 140), token=t_analista)
    _, medio, _ = http("POST", "/api/clientes", cliente("12", "Construcción", 20000000, 8000000, 6), token=t_analista)
    _, alto, _ = http("POST", "/api/clientes", cliente("13", "Restaurantes y turismo", 2000000, 1800000, 3), token=t_analista)
    libre = productos["Libre inversión"]

    def solicitud(id_cliente, monto, plazo, tok=None):
        return http("POST", "/api/solicitudes", {"id_cliente": id_cliente, "id_producto": libre, "monto_solicitado": monto,
                                                 "plazo_meses": plazo, "destino": "Prueba de aceptación"}, token=tok or t_analista)

    codigo, s_bajo, _ = solicitud(bajo["id_cliente"], 6000000, 12)
    id_sb = s_bajo["id_solicitud"]
    ok("Radicar → 201, estado RADICADA y puntaje preliminar calculado por la base",
       codigo == 201 and s_bajo["estado"] == "RADICADA" and s_bajo["reglas_preliminares"] and s_bajo["puntaje_preliminar"]["nivel"] == "BAJO",
       s_bajo.get("puntaje_preliminar"))
    codigo, cuerpo, _ = solicitud(bajo["id_cliente"], 6000000, 12)
    ok("Segunda solicitud en trámite del mismo cliente y producto → 409 (índice único parcial)",
       codigo == 409 and cuerpo["restriccion"] == "ux_solicitud_en_tramite", detalle(cuerpo))
    codigo, cuerpo, _ = solicitud(medio["id_cliente"], 999000000, 12)
    ok("Monto fuera de los límites del producto → 422 (trigger trg_solicitud_validar)", codigo == 422 and cuerpo["sqlstate"] == "RC422", detalle(cuerpo))
    codigo, cuerpo, _ = solicitud(medio["id_cliente"], 5000000, 100)
    ok("Plazo mayor al máximo del producto → 422 (trigger)", codigo == 422 and cuerpo["sqlstate"] == "RC422", detalle(cuerpo))
    codigo, cuerpo, _ = solicitud(9, 5000000, 12)
    ok("Cliente desactivado no puede radicar → 422 (trigger)", codigo == 422, detalle(cuerpo))

    codigo, ev, _ = http("POST", f"/api/solicitudes/{id_sb}/evaluacion", token=t_analista)
    reglas_activas = int(psql("SELECT count(*) FROM regla_riesgo WHERE activa"))
    ok("Evaluar (riesgo BAJO) → 200, decisión automática APROBADA y evaluación cerrada",
       codigo == 200 and ev["nivel"] == "BAJO" and ev["decision"] == "APROBADA" and ev["solicitud"]["estado"] == "APROBADA"
       and ev["solicitud"]["evaluacion_cerrada"], f"puntaje={ev.get('puntaje')} nivel={ev.get('nivel')}")
    ok("El detalle trae una fila por cada regla activa, con su valor, si aplicó y sus puntos",
       len(ev["solicitud"]["reglas"]) == reglas_activas
       and ev["puntaje"] == max(0, sum(r["puntos_obtenidos"] for r in ev["solicitud"]["reglas"])),
       f"{len(ev['solicitud']['reglas'])} reglas; aplicaron: {[r['codigo'] for r in ev['solicitud']['reglas'] if r['aplica']]}")
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sb}/evaluacion", token=t_analista)
    ok("Evaluar por segunda vez → 409", codigo == 409 and cuerpo["sqlstate"] == "RC409", detalle(cuerpo))

    _, s_alto, _ = solicitud(alto["id_cliente"], 20000000, 12)
    codigo, ev, _ = http("POST", f"/api/solicitudes/{s_alto['id_solicitud']}/evaluacion", token=t_analista)
    ok("Evaluar (riesgo ALTO) → rechazo automático", codigo == 200 and ev["nivel"] == "ALTO" and ev["decision"] == "RECHAZADA",
       f"puntaje={ev.get('puntaje')} aplicaron={[r['codigo'] for r in ev['solicitud']['reglas'] if r['aplica']]}")
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{s_alto['id_solicitud']}/desembolso", token=t_aprobador)
    ok("Desembolsar una solicitud RECHAZADA → 409", codigo == 409, detalle(cuerpo))

    _, s_medio, _ = solicitud(medio["id_cliente"], 10000000, 12, tok=t_aprobador)      # la radica el APROBADOR
    id_sm = s_medio["id_solicitud"]
    codigo, ev, _ = http("POST", f"/api/solicitudes/{id_sm}/evaluacion", token=t_analista)
    ok("Evaluar (riesgo MEDIO) → queda EN_REVISION y la evaluación abierta",
       codigo == 200 and ev["nivel"] == "MEDIO" and ev["decision"] == "EN_REVISION" and not ev["solicitud"]["evaluacion_cerrada"],
       f"puntaje={ev.get('puntaje')}")
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sm}/desembolso", token=t_aprobador)
    ok("Desembolsar una solicitud EN_REVISION → 409", codigo == 409, detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sm}/decision", {"aprobar": True, "observacion": "corta"}, token=t_admin)
    ok("Decidir sin justificación suficiente → 422", codigo == 422, detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sm}/decision",
                             {"aprobar": True, "observacion": "Intento de aprobar la solicitud que yo mismo radiqué"}, token=t_aprobador)
    ok("Quien radicó la solicitud no puede decidirla → 403 (segregación de funciones)", codigo == 403 and cuerpo["sqlstate"] == "RC403", detalle(cuerpo))
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sm}/decision",
                             {"aprobar": True, "observacion": "Garantía real verificada; se aprueba en comité."}, token=t_admin)
    ok("Otro usuario con nivel suficiente la decide → 200, APROBADA, con quién y por qué",
       codigo == 200 and cuerpo["estado"] == "APROBADA" and cuerpo["decidida_por"] == "admin" and cuerpo["evaluacion_cerrada"],
       f"decidida_por={cuerpo.get('decidida_por')}")

    codigo, cred, _ = http("POST", f"/api/solicitudes/{id_sb}/desembolso", token=t_aprobador)
    id_cr = cred["id_credito"]
    en_bd = psql(f"SELECT count(*) || '/' || SUM(capital) FROM cuota WHERE id_credito = {id_cr}")
    ok("Desembolsar → 201; el crédito y sus 12 cuotas quedan en la base y el capital suma el monto",
       codigo == 201 and en_bd == "12/6000000.00" and cred["situacion"] == "AL_DIA", en_bd)
    codigo, cuerpo, _ = http("POST", f"/api/solicitudes/{id_sb}/desembolso", token=t_aprobador)
    ok("Desembolsar por segunda vez → 409 y sigue habiendo un solo crédito",
       codigo == 409 and psql(f"SELECT count(*) FROM credito WHERE id_solicitud = {id_sb}") == "1", detalle(cuerpo))
    ok("El crédito aparece en la vista multitabla vw_cartera_vigente",
       psql(f"SELECT cliente || '|' || saldo FROM vw_cartera_vigente WHERE id_credito = {id_cr}") == "Cliente de prueba 11|6000000.00")

    cuota = float(cred["cuota_mensual"])
    codigo, pg, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": cuota, "medio": "PSE"}, token=t_analista)
    ok("Pagar el valor exacto de una cuota → 201 y la cuota 1 queda PAGADA",
       codigo == 201 and pg["credito"]["cuotas"][0]["estado"] == "PAGADA" and pg["credito"]["cuotas_pagadas"] == 1,
       f"cuota={cuota}")
    codigo, pg, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": round(cuota * 1.5, 2), "medio": "EFECTIVO"}, token=t_analista)
    c2, c3 = pg["credito"]["cuotas"][1], pg["credito"]["cuotas"][2]
    ok("Un pago de cuota y media se reparte: cuota 2 PAGADA y abono parcial a la cuota 3 (tabla pago_cuota)",
       codigo == 201 and c2["estado"] == "PAGADA" and c3["estado"] == "PENDIENTE" and 0 < float(c3["pagado"]) < float(c3["valor"])
       and psql(f"SELECT count(*) FROM pago_cuota WHERE id_pago = {pg['id_pago']}") == "2", f"cuota 3: pagado {c3['pagado']} de {c3['valor']}")

    # ---------------------------------------------------------------------------------
    log("\n## 8. Mora y alertas")
    _, moroso, _ = http("POST", "/api/clientes", cliente("14", "Tecnología y software", 8000000, 3000000, 90), token=t_analista)
    _, s_mora, _ = solicitud(moroso["id_cliente"], 4000000, 12)
    http("POST", f"/api/solicitudes/{s_mora['id_solicitud']}/evaluacion", token=t_analista)
    # Desembolso con fecha de hace 70 días (solo se puede por SQL: la API siempre desembolsa con fecha de hoy).
    id_aprobador = psql("SELECT id_usuario FROM usuario WHERE nombre_usuario = 'aprobador'")
    psql(f"CALL sp_desembolsar_credito({s_mora['id_solicitud']}, {id_aprobador}, NULL, CURRENT_DATE - 70)")
    id_cm = psql(f"SELECT id_credito FROM credito WHERE id_solicitud = {s_mora['id_solicitud']}")
    atrasadas = int(psql("SELECT count(*) FROM cuota WHERE estado = 'PENDIENTE' AND fecha_vencimiento < CURRENT_DATE"))
    alertas_antes = int(psql("SELECT count(*) FROM alerta WHERE tipo = 'MORA'"))
    codigo, corte, _ = http("POST", "/api/mora/corte", token=t_aprobador)
    ok("Corte de mora (APROBADOR) → 200 y marca todas las cuotas atrasadas", codigo == 200 and corte["cuotas_marcadas"] == atrasadas and atrasadas >= 4,
       f"cuotas_marcadas={corte.get('cuotas_marcadas')}")
    ok("El trigger trg_cuota_mora creó una alerta por cada cuota marcada",
       int(psql("SELECT count(*) FROM alerta WHERE tipo = 'MORA'")) == alertas_antes + atrasadas
       and psql(f"SELECT count(*) FROM vw_alertas WHERE id_credito = {id_cm} AND tipo = 'MORA' AND estado = 'ABIERTA'") == "2")
    codigo, corte, _ = http("POST", "/api/mora/corte", token=t_aprobador)
    ok("Repetir el corte no marca nada ni duplica alertas", codigo == 200 and corte["cuotas_marcadas"] == 0
       and int(psql("SELECT count(*) FROM alerta WHERE tipo = 'MORA'")) == alertas_antes + atrasadas)
    dias = psql(f"SELECT dias_mora || '/' || situacion || '/' || fn_dias_mora({id_cm}) FROM vw_creditos WHERE id_credito = {id_cm}")
    ok("fn_dias_mora y la vista muestran el crédito EN_MORA", dias.split("/")[1] == "EN_MORA" and int(dias.split("/")[0]) >= 38, dias)
    ok("vw_mora_por_rango lo cuenta en el rango de 31 a 60 días",
       int(psql("SELECT creditos FROM vw_mora_por_rango WHERE orden = 3")) >= 1, psql("SELECT string_agg(rango || '=' || creditos, ', ' ORDER BY orden) FROM vw_mora_por_rango"))
    _, vista, _ = http("GET", f"/api/creditos/{id_cm}", token=t_analista)
    codigo, pg, _ = http("POST", f"/api/creditos/{id_cm}/pagos", {"valor": float(vista["cuotas"][0]["valor"]), "medio": "TRANSFERENCIA"}, token=t_analista)
    ok("Al pagar una cuota vencida, su alerta se cierra sola (trigger)",
       codigo == 201 and psql(f"SELECT string_agg(estado, ',' ORDER BY numero_cuota) FROM vw_alertas WHERE id_credito = {id_cm}") == "CERRADA,ABIERTA")
    id_alerta = psql(f"SELECT id_alerta FROM vw_alertas WHERE id_credito = {id_cm} AND estado = 'ABIERTA'")
    codigo, _, _ = http("POST", f"/api/alertas/{id_alerta}/cierre", {"nota": "Se acordó fecha de pago con el cliente."}, token=t_analista)
    codigo2, cuerpo, _ = http("POST", f"/api/alertas/{id_alerta}/cierre", {"nota": "Se acordó fecha de pago con el cliente."}, token=t_aprobador)
    codigo3, _, _ = http("POST", f"/api/alertas/{id_alerta}/cierre", {"nota": "Se acordó fecha de pago con el cliente."}, token=t_aprobador)
    ok("Cerrar una alerta: ANALISTA 403, APROBADOR 200 (queda quién y la nota), repetir 409",
       (codigo, codigo2, codigo3) == (403, 200, 409) and cuerpo["cerrada_por"] == "aprobador", f"{codigo}/{codigo2}/{codigo3}")
    # Cambio sospechoso: el cliente de riesgo ALTO radica otra vez y le duplican los ingresos.
    prod2 = productos["Microcrédito productivo"]
    http("POST", "/api/solicitudes", {"id_cliente": alto["id_cliente"], "id_producto": prod2, "monto_solicitado": 1000000, "plazo_meses": 6,
                                      "destino": "Prueba de cambio sospechoso"}, token=t_analista)
    http("PUT", f"/api/clientes/{alto['id_cliente']}", {**cliente("13", "Restaurantes y turismo", 4000000, 1800000, 3)}, token=t_analista)
    ok("Duplicar los ingresos de un cliente con solicitud en trámite genera la alerta CAMBIO_SOSPECHOSO (trigger)",
       psql(f"SELECT count(*) FROM alerta WHERE tipo = 'CAMBIO_SOSPECHOSO' AND id_cliente = {alto['id_cliente']}") == "1")
    _, tab, _ = http("GET", "/api/tablero", token=t_analista)
    ok("El tablero refleja la base (créditos en mora y alertas abiertas)",
       tab["indicadores"]["creditos_en_mora"] == int(psql("SELECT count(*) FROM vw_cartera_vigente WHERE dias_mora > 0"))
       and tab["indicadores"]["alertas_abiertas"] == int(psql("SELECT count(*) FROM alerta WHERE cerrada_en IS NULL")),
       {k: tab["indicadores"][k] for k in ("creditos_en_mora", "alertas_abiertas", "indice_mora_pct")})

    # ---------------------------------------------------------------------------------
    log("\n## 9. Protecciones de la base y rollback")
    foto = "SELECT concat_ws('/', (SELECT count(*) FROM pago), (SELECT count(*) FROM pago_cuota), (SELECT count(*) FROM cuota WHERE estado = 'PAGADA'))"
    antes = psql(foto)
    codigo, cuerpo, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": 999000000, "medio": "PSE"}, token=t_analista)
    ok("Un pago mayor que toda la deuda → 422 y NO queda nada registrado (rollback de todo el procedimiento)",
       codigo == 422 and cuerpo["sqlstate"] == "RC422" and psql(foto) == antes, f"antes={antes} después={psql(foto)} · {detalle(cuerpo)}")
    error = psql_error(f"CALL sp_registrar_pago({id_cr}, 999000000, 'PSE', 1)")
    ok("El mismo CALL por psql falla con RC422 y tampoco deja nada", "RC422" in error and psql(foto) == antes, error.splitlines()[0] if error else "NO FALLÓ")
    codigo, cuerpo, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": -10, "medio": "PSE"}, token=t_analista)
    ok("Pago con valor negativo → 422", codigo == 422, detalle(cuerpo))
    for nombre, sql, esperado_sql in (
            ("alterar una evaluación cerrada", f"UPDATE evaluacion_riesgo SET puntaje = 99 WHERE id_solicitud = {id_sb}", "RC409"),
            ("borrar una evaluación", f"DELETE FROM evaluacion_riesgo WHERE id_solicitud = {id_sb}", "RC409"),
            ("alterar el detalle de una evaluación", f"UPDATE evaluacion_detalle SET puntos = 0 WHERE id_evaluacion = (SELECT id_evaluacion FROM evaluacion_riesgo WHERE id_solicitud = {id_sb})", "RC409"),
            ("alterar el puntaje de una evaluación abierta", "UPDATE evaluacion_riesgo SET puntaje = 0 WHERE id_solicitud = 6", "RC409"),
            ("editar la bitácora de auditoría", "UPDATE auditoria SET tabla = 'x' WHERE id_auditoria = 1", "RC403"),
            ("borrar la bitácora de auditoría", "DELETE FROM auditoria", "RC403"),
            ("vaciar la bitácora con TRUNCATE", "TRUNCATE auditoria", "RC403"),
            ("desactivar al único ADMIN", "UPDATE usuario SET activo = FALSE WHERE rol = 'ADMIN'", "RC409"),
            ("desembolsar con fecha futura", "CALL sp_desembolsar_credito(7, 3, NULL, CURRENT_DATE + 1)", "RC422"),
            ("hacer el corte de mora con fecha futura", "CALL sp_actualizar_mora(CURRENT_DATE + 1)", "RC422")):
        error = psql_error(sql)
        ok(f"Ni el dueño del esquema puede {nombre} (por psql)", esperado_sql in error, error.splitlines()[0][:150] if error else "NO FALLÓ")
    resto = float(psql(f"SELECT SUM(q.capital + q.interes) - COALESCE((SELECT SUM(pc.valor_aplicado) FROM pago_cuota pc JOIN cuota x ON x.id_cuota = pc.id_cuota "
                       f"WHERE x.id_credito = {id_cr}), 0) FROM cuota q WHERE q.id_credito = {id_cr}"))
    codigo, pg, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": resto, "medio": "TRANSFERENCIA"}, token=t_analista)
    ok("Pagar todo lo que falta → el crédito queda PAGADO con saldo 0",
       codigo == 201 and pg["credito"]["estado"] == "PAGADO" and float(pg["credito"]["saldo"]) == 0 and pg["credito"]["cuotas_pagadas"] == 12, f"pagó {resto}")
    codigo, cuerpo, _ = http("POST", f"/api/creditos/{id_cr}/pagos", {"valor": 1000, "medio": "PSE"}, token=t_analista)
    ok("Pagar un crédito ya PAGADO → 409", codigo == 409, detalle(cuerpo))

    # ---------------------------------------------------------------------------------
    log("\n## 10. Concurrencia (10 peticiones simultáneas)")
    _, cc, _ = http("POST", "/api/clientes", cliente("15", "Educación", 7000000, 2500000, 100), token=t_analista)
    carga = {"id_cliente": cc["id_cliente"], "id_producto": libre, "monto_solicitado": 3000000, "plazo_meses": 12, "destino": "Concurrencia"}
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        codigos = sorted(f.result()[0] for f in [ex.submit(http, "POST", "/api/solicitudes", carga, t_analista) for _ in range(10)])
    id_sc = psql(f"SELECT id_solicitud FROM solicitud_credito WHERE id_cliente = {cc['id_cliente']}")
    ok("10 radicaciones simultáneas de la misma solicitud: una 201 y nueve 409 (índice único parcial)",
       codigos.count(201) == 1 and codigos.count(409) == 9 and id_sc.isdigit(), codigos)
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        codigos = sorted(f.result()[0] for f in [ex.submit(http, "POST", f"/api/solicitudes/{id_sc}/evaluacion", None, t_analista) for _ in range(10)])
    ok("10 evaluaciones simultáneas de la misma solicitud: una 200, nueve 409 y una sola evaluación (FOR UPDATE)",
       codigos.count(200) == 1 and codigos.count(409) == 9 and psql(f"SELECT count(*) FROM evaluacion_riesgo WHERE id_solicitud = {id_sc}") == "1", codigos)
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        codigos = sorted(f.result()[0] for f in [ex.submit(http, "POST", f"/api/solicitudes/{id_sc}/desembolso", None, t_aprobador) for _ in range(10)])
    ok("10 desembolsos simultáneos de la misma solicitud: uno 201, nueve 409, un solo crédito y 12 cuotas",
       codigos.count(201) == 1 and codigos.count(409) == 9
       and psql(f"SELECT count(DISTINCT c.id_credito) || '/' || count(q.id_cuota) FROM credito c JOIN cuota q USING (id_credito) WHERE c.id_solicitud = {id_sc}") == "1/12", codigos)
    id_cc = psql(f"SELECT id_credito FROM credito WHERE id_solicitud = {id_sc}")
    valor_cuota = float(psql(f"SELECT capital + interes FROM cuota WHERE id_credito = {id_cc} AND numero = 1"))
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        codigos = sorted(f.result()[0] for f in [ex.submit(http, "POST", f"/api/creditos/{id_cc}/pagos", {"valor": valor_cuota, "medio": "PSE"}, t_analista) for _ in range(10)])
    ok("10 pagos simultáneos de una cuota: los 10 se registran en fila y quedan exactamente 10 cuotas pagadas",
       codigos == [201] * 10 and psql(f"SELECT count(*) FROM cuota WHERE id_credito = {id_cc} AND estado = 'PAGADA'") == "10"
       and psql(f"SELECT count(*) FROM pago WHERE id_credito = {id_cc}") == "10", codigos)

    # ---------------------------------------------------------------------------------
    log("\n## 11. Persistencia: recrear los dos contenedores conservando el volumen")
    marca = f"Persistente {EJECUCION}"
    _, cp, _ = http("POST", "/api/clientes", cliente("16", "Educación", 3000000, 1000000, 50, marca), token=t_analista)
    antes_filas = psql("SELECT string_agg(tabla || '=' || filas, ',' ORDER BY tabla) FROM vw_filas_por_tabla WHERE tabla <> 'sesion'")
    ids_antes = compose("ps", "-q").stdout.split()
    compose("down")                                        # sin -v: el volumen se conserva
    compose("up", "-d", "--force-recreate", "--wait")
    esperar_http()
    ids_despues = compose("ps", "-q").stdout.split()
    codigo, cuerpo, _ = http("GET", f"/api/clientes/{cp['id_cliente']}", token=t_analista)
    ok("Los contenedores son nuevos (otros identificadores)", set(ids_antes).isdisjoint(ids_despues), f"{[i[:8] for i in ids_antes]} → {[i[:8] for i in ids_despues]}")
    ok("El cliente creado antes sigue ahí y la sesión anterior sigue siendo válida (todo estaba en el volumen)",
       codigo == 200 and cuerpo["nombre"] == marca, f"{codigo} {cuerpo.get('nombre') if isinstance(cuerpo, dict) else cuerpo}")
    ok("Todas las tablas conservan el mismo número de filas",
       psql("SELECT string_agg(tabla || '=' || filas, ',' ORDER BY tabla) FROM vw_filas_por_tabla WHERE tabla <> 'sesion'") == antes_filas, antes_filas)
    codigo, objetos, _ = http("GET", "/api/sistema/objetos", token=t_analista)
    ok("La vista «Sistema» (GET /api/sistema/objetos) coincide con el catálogo de la base",
       codigo == 200 and len(objetos) == int(psql("SELECT count(*) FROM vw_objetos_esquema")), f"{len(objetos)} objetos")

    bien = sum(1 for _, r in resultados if r)
    log(f"\n## Resumen: {bien}/{len(resultados)} comprobaciones correctas · {time.time() - inicio:.0f} s")
    for nombre, r in resultados:
        if not r:
            log(f"- FALLA: {nombre}")
    if not args.keep:
        compose("down", "-v")
        log(f"Proyecto de prueba eliminado (`docker compose -p {PROYECTO} down -v`).")
    os.makedirs(os.path.join(RAIZ, "tests", "resultados"), exist_ok=True)
    salida = os.path.join(RAIZ, "tests", "resultados", f"aceptacion_{EJECUCION}.md")
    with open(salida, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")
    print(f"Informe: {salida}")
    return 0 if bien == len(resultados) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:      # deja constancia del fallo
        log(f"\nERROR: {exc!r}")
        sys.exit(2)
