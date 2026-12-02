# Fiel · Gestión de riesgo crediticio

Proyecto Final de Bases de Datos, curso 2424, Universidad del Norte.

Fiel es un sistema para una empresa que otorga créditos: **recibe solicitudes, evalúa el riesgo con reglas automáticas, decide, desembolsa, registra pagos y detecta la mora**, dejando constancia de cada paso. La lógica vive en la base de datos (PostgreSQL 16): funciones, procedimientos, vistas y triggers. La aplicación no decide nada; le pregunta a la base.

> El nombre «Fiel» lo eligió el equipo el 1 de diciembre de 2026. Está en un solo lugar: `app/marca.json`, junto con el titular de la portada y la explicación del nombre. Las páginas lo toman de ahí.

**Por qué Fiel.** El fiel es la aguja de la balanza, la que marca el punto exacto: aquí es la marca negra que señala el puntaje sobre la escala de riesgo. También es «copia fiel»: lo que muestra cada pantalla es lo que hay en la base, y todas traen la consulta para comprobarlo en `psql`. Y fiel a las reglas: las mismas para todos los clientes.

**Cómo se ve.** Toda la interfaz es un formulario preimpreso guardado en una carpeta de manila, con pestañas de archivador. Lo impreso en azul (líneas, casillas, rótulos y bandas) es la estructura, es decir, el esquema; lo escrito en negro son los datos. Una casilla con X significa «sí», los estados son sellos, y el verde, el ámbar y el rojo solo significan riesgo.

| Dónde | Enlace |
|-------|--------|
| Repositorio | https://github.com/Mateochang82/FIEL |
| Copia en la nube, para practicar | https://app-production-2c8dc5fc.up.railway.app |

## Qué hay aquí

| Parte | Tecnología | Dónde está |
|-------|------------|------------|
| Base de datos | PostgreSQL 16.6 (contenedor `db`) | `sql/` |
| API REST (backend) | Python 3.12, FastAPI, Uvicorn, psycopg 3 (contenedor `app`) | `app/src/` |
| Página web (frontend) | HTML, CSS y JavaScript con módulos, sin framework y sin CDN | `app/web/` |
| Orquestación | Docker y Docker Compose | `docker-compose.yml`, `app/Dockerfile` |
| Pruebas | Python (aceptación) y Playwright (recorrido web) | `tests/` |
| Documentación | Markdown, PDF, PowerPoint y Word, con sus generadores | `docs/` |
| Scripts de demostración | PowerShell, Bash y SQL | `scripts/` |

Cifras del esquema, leídas de la base: **17 tablas** en tercera forma normal, **21 funciones** (14 de negocio y 7 de seguridad), **5 procedimientos**, **13 vistas**, **22 triggers** (8 funciones de trigger), 43 índices (3 de ellos únicos parciales) y 22 claves foráneas.

## Cómo levantarlo desde cero

Requisitos: Docker Desktop encendido. No se necesita nada más (ni Python ni Node instalados).

```powershell
git clone <URL-del-repositorio>
cd <carpeta-del-repositorio>
docker compose up -d --build
```

La primera vez tarda uno o dos minutos: se descargan las imágenes base y se cargan los scripts de `sql/`. Cuando termina:

| Qué | Dirección |
|-----|-----------|
| Portada (pública) | http://127.0.0.1:8000/ |
| Ingreso | http://127.0.0.1:8000/ingresar |
| Plataforma (pide sesión) | http://127.0.0.1:8000/plataforma |
| Documentación de la API (Swagger) | http://127.0.0.1:8000/docs |
| Salud | http://127.0.0.1:8000/health |

Comprobar que todo quedó bien:

```powershell
docker compose ps
```

Deben aparecer `creditos-app-1` y `creditos-db-1` con estado `healthy`.

Si el puerto 8000 está ocupado, se usa otro: `$env:APP_PORT = "8010"; docker compose up -d --build` (en Git Bash: `APP_PORT=8010 docker compose up -d --build`).

### Apagar, encender y volver a los datos iniciales

```powershell
docker compose stop          # apaga los contenedores; los datos se conservan
docker compose start         # los enciende otra vez
docker compose down          # elimina los contenedores; los datos se conservan (están en el volumen)
docker compose down -v       # ¡BORRA LOS DATOS! elimina también el volumen
docker compose up -d --build # vuelve a crear todo; si no había volumen, carga los datos iniciales
```

Los scripts de `sql/` solo se ejecutan cuando el volumen se crea. Para volver a los datos iniciales hay que borrar el volumen con `docker compose down -v`.

## Usuarios de demostración

Hay un administrador y uno de cada rol. Sus claves de prueba están en **un solo archivo**: [`sql/usuarios_demo.csv`](sql/usuarios_demo.csv). El script `sql/06_seed.sql` lo lee y guarda cada clave cifrada con bcrypt.

| Usuario | Rol | Nivel | Qué puede hacer |
|---------|-----|-------|-----------------|
| `analista` | ANALISTA | 1 | Registrar clientes y solicitudes, evaluar el riesgo y registrar pagos |
| `aprobador` | APROBADOR | 2 | Lo anterior, y decidir solicitudes en revisión, desembolsar, hacer el corte de mora, cerrar alertas y eliminar clientes |
| `admin` | ADMIN | 3 | Lo anterior, y administrar usuarios, productos, reglas y parámetros, y consultar la auditoría |

Son claves de demostración: fuera de la demo hay que cambiarlas (pantalla Usuarios, botón del candado).

## Mapa de carpetas

```
docker-compose.yml          dos servicios (app y db), red interna y volumen
docker-compose.dev.yml      solo para desarrollo: monta el código y recarga la API
.env.example                plantilla de variables (credenciales y puerto)
ESTADO.md                   bitácora de trabajo por hitos, con comandos y resultados reales
sql/
  01_schema.sql             esquemas, extensión pgcrypto, 17 tablas, restricciones, índices, comentarios
  02_functions.sql          14 funciones de negocio y 7 de seguridad
  03_procedures.sql         5 procedimientos almacenados
  04_views.sql              13 vistas
  05_triggers.sql           8 funciones de trigger y 22 triggers
  06_seed.sql               datos de prueba (usa los mismos procedimientos que la API)
  07_roles.sql              rol de la API con permisos mínimos
  usuarios_demo.csv         usuarios y claves de demostración (único lugar)
app/
  Dockerfile                imagen del contenedor app
  requirements.txt          dependencias de Python con versión fija
  marca.json                nombre del producto (único lugar)
  src/
    main.py                 aplicación, errores, cabeceras de seguridad, páginas
    db.py                   conexión, una transacción por petición, errores de la base → HTTP
    config.py               variables de entorno
    esquemas.py             forma de los datos de entrada
    rutas/sesion.py         /api/sesion
    rutas/clientes.py       /api/clientes
    rutas/catalogos.py      /api/sectores, /api/productos, /api/reglas, /api/parametros
    rutas/solicitudes.py    /api/solicitudes (radicar, evaluar, decidir, desembolsar)
    rutas/creditos.py       /api/creditos, /api/mora/corte, /api/alertas
    rutas/administracion.py /api/tablero, /api/usuarios, /api/auditoria, /api/sistema, /api/publico
  web/
    index.html              portada pública
    ingresar.html           inicio de sesión
    plataforma.html         plataforma (el servidor solo la entrega con sesión válida)
    css/                    base.css, portada.css, ingresar.css, plataforma.css
    js/portada.js, js/ingresar.js
    js/nucleo/              util.js (formatos y DOM) y guilloche.js (rosetón de seguridad animado)
    js/plataforma/          principal.js (pestañas y rutas), api.js, ui.js y una pantalla por archivo en vistas/
    fonts/, img/, vendor/   fuente Archivo, íconos y Swagger UI: todo dentro del proyecto
despliegue/
  railway/                  cómo se publicó en Railway y el Dockerfile de la base para la nube
scripts/
  abrir_todo.ps1            deja todo abierto antes de exponer
  demo_crud.ps1 y .sh       recorrido agregar → ver en la base → eliminar → ver en la base
  objetos.sql               inventario de la base con el comando de psql de cada tipo
tests/
  acceptance.py             prueba de aceptación en un proyecto Compose aislado
  web/recorrido.cjs         recorrido de la web con Playwright
  resultados/               informes de cada ejecución
docs/                       guía de estudio, chuleta, diagramas, informe, presentación, manual y guion
```

## Qué pantalla usa qué ruta y qué objeto de la base

| Pantalla | Botón o momento | Ruta de la API | Objeto de la base | Tablas |
|----------|-----------------|----------------|-------------------|--------|
| Ingreso | Ingresar | `POST /api/sesion` | `seguridad.fn_iniciar_sesion` | usuario, sesion |
| Plataforma | Al abrir cualquier pantalla | `GET /api/sesion` | `seguridad.fn_usuario_de_sesion` | sesion, usuario, rol |
| Plataforma | Cerrar sesión | `DELETE /api/sesion` | `seguridad.fn_cerrar_sesion` | sesion |
| Tablero | Al abrir | `GET /api/tablero` | `vw_indicadores`, `vw_resumen_riesgo`, `vw_mora_por_rango`, `vw_solicitudes_pendientes`, `vw_alertas` | varias |
| Clientes | Nuevo cliente | `POST /api/clientes` | `INSERT`; `trg_auditoria_cliente` | cliente, auditoria |
| Cliente | Editar o desactivar | `PUT /api/clientes/{id}` | `UPDATE`; `trg_cliente_cambios` | cliente, alerta, auditoria |
| Cliente | Eliminar | `DELETE /api/clientes/{id}` | `DELETE`; clave foránea `RESTRICT` | cliente |
| Solicitudes | Nueva solicitud | `POST /api/solicitudes` | `INSERT`; `trg_solicitud_validar`; índice `ux_solicitud_en_tramite` | solicitud_credito |
| Solicitud | Evaluar riesgo | `POST /api/solicitudes/{id}/evaluacion` | `sp_evaluar_solicitud` (usa `fn_puntaje_riesgo`, `fn_nivel_riesgo`, `fn_reglas_aplicadas`) | evaluacion_riesgo, evaluacion_detalle, solicitud_credito |
| Solicitud | Aprobar o rechazar | `POST /api/solicitudes/{id}/decision` | `sp_decidir_solicitud` | evaluacion_riesgo, solicitud_credito |
| Solicitud | Desembolsar | `POST /api/solicitudes/{id}/desembolso` | `sp_desembolsar_credito`; `trg_credito_endeudamiento` | credito, cuota, alerta |
| Crédito | Registrar pago | `POST /api/creditos/{id}/pagos` | `sp_registrar_pago`; `trg_cuota_mora` | pago, pago_cuota, cuota, credito, alerta |
| Cartera | Corte de mora | `POST /api/mora/corte` | `sp_actualizar_mora`; `trg_cuota_mora` | cuota, alerta |
| Cartera | Al abrir | `GET /api/creditos` | `vw_creditos` (usa `fn_saldo_credito`, `fn_dias_mora`) | credito, solicitud_credito, cliente, producto_credito, cuota, usuario |
| Alertas | Cerrar | `POST /api/alertas/{id}/cierre` | `UPDATE` de las columnas de cierre | alerta |
| Reglas de riesgo | Nueva, editar, eliminar | `POST /api/reglas`; `PUT` y `DELETE /api/reglas/{id}` | `INSERT`, `UPDATE`, `DELETE` | regla_riesgo |
| Reglas de riesgo | Cambiar un parámetro | `PUT /api/parametros/{clave}` | `UPDATE` de `valor` | parametro |
| Productos y sectores | Nuevo, editar, eliminar | `/api/productos`, `/api/sectores` | `INSERT`, `UPDATE`, `DELETE` | producto_credito, sector_economico |
| Usuarios | Nuevo usuario | `POST /api/usuarios` | `seguridad.fn_crear_usuario` | usuario |
| Usuarios | Cambiar clave | `POST /api/usuarios/{id}/clave` | `seguridad.fn_cambiar_clave` | usuario, sesion |
| Usuarios | Eliminar | `DELETE /api/usuarios/{id}` | `UPDATE activo = false` (no se borra) | usuario |
| Auditoría | Al abrir | `GET /api/auditoria` | `seguridad.vw_auditoria` | auditoria |
| Sistema | Al abrir | `GET /api/sistema/...` | `vw_objetos_esquema`, `vw_diccionario_datos`, `vw_filas_por_tabla` | catálogo de PostgreSQL |

## Cómo abrir todo antes de exponer

```powershell
.\scripts\abrir_todo.ps1
```

Abre Docker Desktop si hace falta, levanta los contenedores, comprueba `/health` y abre el navegador, los documentos, VS Code y una terminal con una pestaña ya dentro de `psql`. Con `-Simular` solo muestra lo que abriría.

Entrar a `psql` a mano:

```powershell
docker compose exec db psql -U creditos_owner -d creditos
```

La demostración «agregar → ver en la base → eliminar → ver en la base» se hace sola con:

```powershell
.\scripts\demo_crud.ps1 -Pausa
```

## Pruebas

```powershell
python tests/acceptance.py
$env:NODE_PATH = "D:\Mateo\YOUR iDEa\node_modules"; node tests/web/recorrido.cjs
```

Las dos crean su propio proyecto Compose aislado (`creditos_prueba` y `creditos_web`), con volumen nuevo, y lo eliminan al terminar. No tocan los datos de la demostración. Los informes quedan en `tests/resultados/`.

## Documentación

| Documento | Para qué |
|-----------|----------|
| [`docs/GUIA_DE_ESTUDIO.md`](docs/GUIA_DE_ESTUDIO.md) | Lo más importante: explica todo el sistema para la sustentación |
| [`docs/CHULETA_TERMINAL.md`](docs/CHULETA_TERMINAL.md) | Todos los comandos, listos para copiar |
| [`docs/PREGUNTAS.md`](docs/PREGUNTAS.md) | Respuestas cortas a las preguntas probables |
| [`docs/diagrama_er.png`](docs/diagrama_er.png) | Diagrama entidad-relación, generado desde la base en vivo |
| [`docs/arquitectura.png`](docs/arquitectura.png) | Diagrama de arquitectura |
| `docs/informe.pdf` | Informe de máximo 5 páginas que pide la guía del curso |
| `docs/presentacion.pptx` | Presentación para la sustentación |
| `docs/` (archivos Word) | Guía de estudio, manual de uso y guion de la exposición |
| [`docs/MATRIZ_REQUISITOS.md`](docs/MATRIZ_REQUISITOS.md) | Cada requisito con su archivo, su prueba y su estado |

Regenerar los diagramas y documentos (con los contenedores encendidos):

```powershell
python -m venv docs\.venv
docs\.venv\Scripts\python -m pip install -r docs\requirements.txt
docs\.venv\Scripts\python docs\generar.py
```

## Local, GitHub y nube

- **Local** es el computador donde se ejecuta `docker compose up`. Ahí viven los contenedores y los datos (en el volumen `creditos_pgdata`).
- **GitHub** guarda solo el código. No guarda los datos ni las imágenes.
- **Cada integrante** que clone el repositorio y lo levante tiene su propia base de datos, con los datos iniciales.
- **Nube:** hay una copia publicada en Railway para practicar: https://app-production-2c8dc5fc.up.railway.app. Tiene su propia base de datos, con los datos iniciales: lo que se haga ahí no cambia la base de ningún computador, ni al revés. Cómo se publicó, cómo reiniciarla y qué cuidados tiene: [`despliegue/railway/README.md`](despliegue/railway/README.md). El proyecto sigue funcionando completo en local y sin internet.

## Acceso al repositorio

El repositorio es público: https://github.com/Mateochang82/FIEL. El docente y los integrantes lo abren con el enlace. Para que otra persona pueda subir cambios, o si el repositorio se vuelve privado, en GitHub: abrir el repositorio, ir a **Settings → Collaborators → Add people**, escribir el usuario o correo de GitHub del docente y de cada integrante, y enviar la invitación. La persona debe aceptarla desde su correo o desde https://github.com/notifications.

## Problemas conocidos de este computador

| Problema | Solución |
|----------|----------|
| Docker Desktop no arranca: «The file cannot be accessed by the system» | Cerrar Docker Desktop, **renombrar** las carpetas `%LOCALAPPDATA%\Docker\run` y `%LOCALAPPDATA%\docker-secrets-engine`, y abrirlo otra vez. **Nunca** usar «Reset to factory defaults»: borra imágenes y volúmenes. |
| El puerto 8000 está ocupado | Usar otro con la variable `APP_PORT`, o detener lo que lo ocupa (`docker ps`). |
| Un cambio en `sql/` no se ve | Los scripts de inicialización solo corren al crear el volumen: `docker compose down -v` y `docker compose up -d --build`. |
| En Git Bash, `/scripts/objetos.sql` se convierte en una ruta de Windows | Anteponer `MSYS_NO_PATHCONV=1` al comando. |
| Los `.sh` o `.sql` fallan dentro del contenedor con saltos de línea de Windows | `.gitattributes` los fija en LF. Comprobar con `grep -lU $'\r' sql/*`. |
| PowerShell 5.1 daña las tildes de un archivo al reescribirlo con `Get-Content` y `Set-Content` | Editar los archivos con un editor, no con esos comandos. |

## Diferencias con la guía oficial

La guía habla de equipos de 6 integrantes y de una sustentación de 15 a 20 minutos más 5 de preguntas. Este equipo expone con **5 ponentes en unos 10 minutos**, según lo indicado por el propio equipo. El resto de requisitos de la guía se cumple y está detallado en `docs/MATRIZ_REQUISITOS.md`.
