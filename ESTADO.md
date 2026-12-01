# ESTADO del proyecto

BitÃ¡cora de trabajo por hitos. Cada hito anota **quÃ© se ejecutÃ³, quÃ© resultado se vio, quÃ© bloqueo hubo y cuÃ¡l es el siguiente paso**. Lo mÃ¡s reciente va arriba. AquÃ­ no se escribe nada que no se haya ejecutado de verdad.

- **Proyecto:** Proyecto Final de Bases de Datos, curso 2424, Universidad del Norte.
- **Tema:** automatizaciÃ³n de la gestiÃ³n de riesgo crediticio para empresas.
- **Carpeta local:** `D:\Mateo\UNINORTE2026-2\BASE_DE_DATOS\proyecto-final-riesgo-crediticio`
- **Nombre del producto:** pendiente de respuesta del equipo. Nombre de trabajo: Â«UmbralÂ» (se cambia en un solo lugar: `app/marca.json`).
- **Repositorio remoto:** pendiente (lo crea el equipo en GitHub y entrega la URL).

## Pendientes del equipo (preguntas de la secciÃ³n 0, enviadas el 2026-12-01)

| # | Pregunta | Estado |
|---|----------|--------|
| 1 | Nombre del sistema (propuestas: Umbral, Rasero, Criba) | Sin respuesta |
| 2 | QuÃ© es Â«ACM systemÂ» (enlace o descripciÃ³n) | Sin respuesta |
| 3 | Enlace de la referencia de animaciÃ³n Â«MC Trading EdgeÂ» | Sin respuesta |
| 4 | Nombres de los 5 integrantes y orden de exposiciÃ³n | Sin respuesta |
| 5 | Repositorio nuevo o rama del anterior; URL; privado o pÃºblico | Sin respuesta |
| 6 | Fecha y hora reales de entrega y sustentaciÃ³n | Sin respuesta |
| 7 | Â¿HabrÃ¡ video de bienvenida nuevo? | Sin respuesta |
| 8 | Â¿Se puede detener el proyecto anterior para liberar el puerto 8000? | Sin respuesta |

## Diferencias con la guÃ­a oficial (constancia)

| Tema | GuÃ­a oficial | Lo que usa el equipo | Motivo |
|------|--------------|----------------------|--------|
| Integrantes | Equipos de 6 | 5 ponentes | IndicaciÃ³n del equipo en el encargo |
| DuraciÃ³n | 15â€“20 min + 5 min de preguntas | Unos 10 minutos | IndicaciÃ³n del equipo en el encargo |
| Fechas | Entrega y sustentaciÃ³n: 01/12/2026 | Pendiente de confirmar | El encargo pide preguntar la fecha y no suponerla |

---

## Hito 3 Â· Prueba de aceptaciÃ³n aislada: 163 de 163 (2026-12-01, 18:36)

**QuÃ© se hizo.** Se escribiÃ³ `tests/acceptance.py` (solo biblioteca estÃ¡ndar de Python). Levanta un proyecto Compose aislado (`creditos_prueba`, puerto 8099, volumen nuevo), prueba por HTTP y por SQL, y al terminar lo elimina. No toca el proyecto `creditos` de la demo.

**Comando ejecutado.** `python tests/acceptance.py`

**Resultado visto.** `Resumen: 163/163 comprobaciones correctas Â· 77 s`. Informe completo en `tests/resultados/aceptacion_20261201183507.md`.

| Bloque | QuÃ© comprueba | Resultado |
|--------|---------------|-----------|
| 1. Salud y contenedores | `/health`, dos contenedores sanos, puerto de la base **no** publicado, app solo en `127.0.0.1`, `docker inspect` con las variables, PostgreSQL 16.6, zona horaria, la app no corre como root | 9/9 |
| 2. Esquema | 17 tablas, 13 vistas, 20 funciones (13 de negocio), 5 procedimientos, 8 funciones de trigger, 22 triggers, 22 FK, 3 Ã­ndices Ãºnicos parciales, todas las columnas con descripciÃ³n | 14/14 |
| 3. Seed | usuarios con bcrypt, solicitudes en todos los estados, crÃ©ditos al dÃ­a, en mora y pagado, alertas de triggers, puntaje = suma del detalle | 8/8 |
| 4. Seguridad | sin sesiÃ³n â†’ 401; token inventado â†’ 401; cada rol â†’ lo suyo y 403 en lo demÃ¡s; cookie HttpOnly; la base guarda solo el SHA-256; 12 cosas que el rol de la API no puede hacer; bloqueo a los 5 intentos; desactivar corta la sesiÃ³n; cerrar sesiÃ³n | 57/57 |
| 5. CRUD con auditorÃ­a | cliente, producto, regla y usuario: crear â†’ ver en la base â†’ editar â†’ eliminar â†’ ver en la base, con INSERT, UPDATE y DELETE en la auditorÃ­a | 16/16 |
| 6. Borrado protegido | cliente con historial, regla usada, producto usado y solicitud evaluada â†’ 409 con el nombre de la clave forÃ¡nea; por psql, SQLSTATE 23503 | 6/6 |
| 7. Flujo completo | radicar, validaciones del trigger, evaluar BAJO/MEDIO/ALTO, cuatro ojos, decidir, desembolsar, pago exacto y pago repartido | 20/20 |
| 8. Mora y alertas | corte de mora, alertas por trigger, sin duplicados al repetir, cierre automÃ¡tico al pagar, cierre manual, cambio sospechoso, tablero | 9/9 |
| 9. Protecciones y rollback | pago mayor que la deuda no deja nada; 10 cosas que ni el dueÃ±o puede hacer por psql | 15/15 |
| 10. Concurrencia | 10 radicaciones, 10 evaluaciones y 10 desembolsos simultÃ¡neos â†’ uno pasa y nueve reciben 409; 10 pagos simultÃ¡neos â†’ se atienden en fila | 4/4 |
| 11. Persistencia | `down` + `up --force-recreate`: contenedores nuevos, mismos datos, misma sesiÃ³n | 4/4 |

**CorrecciÃ³n durante el hito.** La consola de Windows usa cp1252 y no podÃ­a imprimir Â«â†’Â»: el script fuerza UTF-8 en la salida.

**Bloqueos.** Ninguno. **Siguiente paso.** Hito 4: pÃ¡gina web (landing, ingreso y plataforma).

---

## Hito 2 Â· API con FastAPI y contenedor app (2026-12-01, 18:30)

**QuÃ© se hizo.** Se escribiÃ³ la API en `app/src/` y el `app/Dockerfile`; se construyeron los dos contenedores.

| Archivo | Contenido |
|---------|-----------|
| `app/src/main.py` | aplicaciÃ³n, errores â†’ HTTP, cabeceras de seguridad (CSP), pÃ¡ginas y archivos estÃ¡ticos |
| `app/src/db.py` | grupo de conexiones, **una transacciÃ³n por peticiÃ³n**, validaciÃ³n de sesiÃ³n contra la base, traducciÃ³n de SQLSTATE a HTTP |
| `app/src/esquemas.py` | forma de los datos de entrada (Pydantic) |
| `app/src/rutas/*.py` | 6 archivos de rutas: sesiÃ³n, clientes, catÃ¡logos, solicitudes, crÃ©ditos y administraciÃ³n |
| `app/marca.json` | nombre del producto (Ãºnico lugar) |
| `app/web/vendor/swagger-ui-5.36.0/` | Swagger UI dentro del proyecto: `/docs` funciona sin internet |
| `docker-compose.dev.yml` | solo para desarrollo: monta el cÃ³digo y recarga la API |

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `npm pack swagger-ui-dist@5` | DescargÃ³ `swagger-ui-dist-5.36.0.tgz` del registro oficial de npm; se copiaron `swagger-ui-bundle.js`, `swagger-ui.css` y la licencia Apache-2.0. |
| `APP_PORT=8010 docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build` | `creditos-db-1` y `creditos-app-1` arriba y `healthy`; puerto `127.0.0.1:8010->8000/tcp`; la base sin puerto publicado (`5432/tcp`). |
| `curl http://127.0.0.1:8010/health` | 200 `{"estado":"ok","api":"arriba","base_de_datos":"conectada","base":"creditos",â€¦}` |
| `curl http://127.0.0.1:8010/api/publico` | nombre Â«UmbralÂ» y conteo: 17 tablas, 13 vistas, 20 funciones, 5 procedimientos, 22 triggers. |
| `curl http://127.0.0.1:8010/api/clientes` (sin sesiÃ³n) | 401 con `sqlstate RC401`. |
| `curl -D - http://127.0.0.1:8010/` | Cabeceras `Content-Security-Policy` (solo `'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. |
| `curl http://127.0.0.1:8010/plataforma` (sin sesiÃ³n) | 303 hacia `/ingresar`. |
| `/docs`, `/openapi.json`, `swagger-ui-bundle.js` | 200 los tres; el OpenAPI declara 51 operaciones. |

**Se agregaron dos vistas** (`vw_diccionario_datos` y `vw_filas_por_tabla`): total 13.

**Bloqueos.** Ninguno. El proyecto corre en el puerto 8010 mientras el anterior ocupa el 8000 (pendiente 8 del equipo).

---

## Hito 1 Â· Base de datos completa y comprobada con psql (2026-12-01, 18:35)

**QuÃ© se hizo.** Se escribieron los siete scripts de `sql/`, el `docker-compose.yml` y `.env.example`, y se levantÃ³ solo el contenedor `db` para probar la base antes de escribir la API.

| Archivo | Contenido |
|---------|-----------|
| `sql/01_schema.sql` | 3 esquemas (`public`, `seguridad`, `extensiones`), pgcrypto, 17 tablas, restricciones, Ã­ndices y un comentario por tabla y por columna |
| `sql/02_functions.sql` | 13 funciones de negocio y 7 de seguridad |
| `sql/03_procedures.sql` | 5 procedimientos (`sp_evaluar_solicitud`, `sp_decidir_solicitud`, `sp_desembolsar_credito`, `sp_registrar_pago`, `sp_actualizar_mora`) |
| `sql/04_views.sql` | 11 vistas |
| `sql/05_triggers.sql` | 8 funciones de trigger y 22 triggers |
| `sql/06_seed.sql` + `sql/usuarios_demo.csv` | datos de prueba; los usuarios y sus claves de demostraciÃ³n estÃ¡n solo en el CSV |
| `sql/07_roles.sql` | rol de la API con permisos mÃ­nimos |

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `grep -lU $'\r' sql/*` | 0 archivos con CR: todos los scripts estÃ¡n con LF. |
| `docker compose config --quiet` | Sin errores. |
| `docker compose up -d db` | Contenedor `creditos-db-1` arriba y `healthy`. En el registro corrieron `01_schema.sql` â€¦ `07_roles.sql`; 0 lÃ­neas con Â«errorÂ» o Â«fatalÂ». |
| `SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY â€¦` | 3 esquemas, 1 extensiÃ³n, **17 tablas, 11 vistas, 20 funciones, 5 procedimientos, 8 funciones de trigger, 22 triggers**, 43 Ã­ndices, 12 secuencias, 17 PK, 22 FK, 9 UNIQUE, 55 CHECK y 2 roles de base. |
| `SELECT â€¦ FROM vw_solicitudes` | 10 solicitudes: 4 DESEMBOLSADAS, 1 RECHAZADA (105 puntos, ALTO), 1 EN_REVISION (30, MEDIO), 1 APROBADA y 3 RADICADAS cuyo puntaje preliminar es 0 (BAJO), 30 (MEDIO) y 115 (ALTO). |
| `SELECT â€¦ FROM vw_creditos` | 4 crÃ©ditos: uno AL_DIA, uno PAGADO, uno EN_MORA con 73 dÃ­as y uno EN_MORA con 6 dÃ­as. |
| `SELECT â€¦ FROM vw_alertas` | 3 alertas creadas por triggers: 1 de SOBREENDEUDAMIENTO (41,11 % frente al tope de 40 %) y 2 de MORA. |
| Conteos | 10 clientes, 84 cuotas, 12 pagos y 105 filas de auditorÃ­a generadas por la carga inicial. |

**Pruebas como rol de la API (`creditos_api`, no superusuario).** Fallan con `permission denied`, como debe ser: leer `clave_hash`, hacer `SELECT *` de `usuario`, leer `sesion`, insertar un crÃ©dito a mano, borrar o editar `auditoria`, borrar un usuario, cambiar a mano el estado de una solicitud y llamar a pgcrypto. Funcionan: leer `usuario` sin la clave, iniciar sesiÃ³n (token de 64 caracteres, vigencia 08:00:00), `fn_usuario_de_sesion` (deja `app.id_usuario`), y `CALL sp_evaluar_solicitud(8, 2)` â†’ evaluaciÃ³n con 13 reglas de detalle y 3 filas de auditorÃ­a con `usuario_app = analista` y `usuario_bd = creditos_api`. Con sesiÃ³n de analista y nivel 3 responde `RC403`; con un token inventado, `RC401`.

**Pruebas como dueÃ±o (`creditos_owner`).** Los triggers rechazan: editar o vaciar la auditorÃ­a, borrar un usuario, desactivar al Ãºnico ADMIN, alterar una evaluaciÃ³n cerrada o su detalle, alterar el puntaje de una evaluaciÃ³n abierta, radicar con monto fuera de lÃ­mites y radicar para un cliente desactivado. Las claves forÃ¡neas impiden borrar un cliente con historial y una regla ya usada. El Ã­ndice Ãºnico parcial impide dos solicitudes en trÃ¡mite del mismo cliente y producto. `sp_registrar_pago` con un pago mayor que la deuda falla y deja los mismos 12 pagos, 13 repartos y 12 cuotas pagadas que habÃ­a (rollback). El corte de mora con fecha de hoy marca 2 cuotas y crea 2 alertas; al pagar las cuotas vencidas las alertas se cierran solas; duplicar los ingresos de un cliente con solicitud en trÃ¡mite crea la alerta de CAMBIO_SOSPECHOSO.

**Correcciones durante el hito.**

1. `fn_saldo_credito` devolvÃ­a capital mÃ¡s intereses futuros (mayor que el monto prestado). Se cambiÃ³ a **saldo de capital**.
2. Los `id_cliente` no quedaban en el orden escrito en el seed (el `INSERT â€¦ SELECT â€¦ JOIN` no garantiza orden). Se agregÃ³ una columna `orden` y `ORDER BY`.
3. En PL/pgSQL los parÃ¡metros `INOUT` de un `CALL` deben recibir variables: el seed las declara.
4. Cada cambio de esquema se aplicÃ³ recreando la base con `docker compose down -v` y `up`, porque los scripts de inicializaciÃ³n no se vuelven a ejecutar sobre una base existente.

**Decisiones de diseÃ±o que hay que saber explicar.**

- Los estados y decisiones los cambian solo los procedimientos (`SECURITY DEFINER`); la API no tiene `UPDATE` sobre `solicitud_credito` ni `INSERT` sobre `credito`, `cuota`, `pago` o `evaluacion_riesgo`.
- No se guarda lo que se puede calcular: la mora, el saldo, si una regla aplicÃ³ y la decisiÃ³n automÃ¡tica se calculan con funciones y vistas. SÃ­ se guardan, como hecho histÃ³rico, el puntaje y el nivel de cada evaluaciÃ³n y la tasa de cada crÃ©dito, porque las reglas y las tasas pueden cambiar despuÃ©s.
- Errores propios `RC401`, `RC403`, `RC404`, `RC409` y `RC422`: los tres dÃ­gitos son el cÃ³digo HTTP con el que responderÃ¡ la API.

**Bloqueos.** Ninguno.

**Siguiente paso.** Hito 2: API con FastAPI (`app/src/`), contenedor `app` y Swagger servido localmente.

---

## Hito 0 Â· Entorno comprobado y estructura creada (2026-12-01, 18:06 hora de Colombia)

**QuÃ© se hizo.** Se leyÃ³ completo el encargo y la guÃ­a oficial (`Proyecto_Final_Bases_de_Datos (1).docx`), se enviaron las preguntas de la secciÃ³n 0 y se comprobÃ³ el entorno.

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `docker version` | Cliente 29.4.0 y servidor Docker Desktop 4.70.0 (motor 29.4.0, linux/amd64). CÃ³digo de salida 0. |
| `docker compose version` | `Docker Compose version v5.1.2`. CÃ³digo de salida 0. |
| `docker info` | Responde: 16 CPU, 12 172 066 816 bytes de memoria (â‰ˆ11,3 GiB), 11 contenedores (2 encendidos), 14 imÃ¡genes. |
| `docker images` | Ya estÃ¡n en el computador `postgres:16.6-alpine` (394 MB) y `python:3.12-slim` (179 MB): no hay que descargarlas. |
| Crear, leer y borrar un archivo temporal en `BASE_DE_DATOS` | Escritura correcta. Disco D: con 584,1 GB libres. |
| `git --version` | `git version 2.52.0.windows.1`; `user.name` y `user.email` configurados. |
| `Get-Command gh` | `gh` **no** estÃ¡ instalado (coincide con el encargo): el repositorio lo crea el equipo en la web. |
| `python --version`, `node --version` | Python 3.12.10 y Node v24.15.0. |
| LibrerÃ­as de Python del sistema | `reportlab` y `PIL` sÃ­; `python-pptx`, `python-docx` y `matplotlib` no: los documentos se generan con un entorno virtual y `docs/requirements.txt`. |
| Playwright | EstÃ¡ en `D:\Mateo\YOUR iDEa\node_modules` (versiÃ³n 1.65.0-alpha). La variable `CHROME` estÃ¡ **vacÃ­a** en esta sesiÃ³n; hay Chromium de Playwright en `%LOCALAPPDATA%\ms-playwright\chromium-1254` y Chrome en `C:\Program Files\Google\Chrome\Application\chrome.exe`. |
| `git init -b main` en la carpeta nueva | Repositorio local creado. |

**Hallazgos que afectan el trabajo.**

1. **El puerto 8000 estÃ¡ ocupado** por el proyecto anterior, que sigue encendido (`proyecto-final-prestamos-app-1` y `proyecto-final-prestamos-db-1`, arriba hace 5 horas). No se tocÃ³. Mientras el equipo decide, este proyecto se desarrolla en el puerto **8010** (variable `APP_PORT`). El puerto 5432 del computador estÃ¡ libre y asÃ­ se queda: la base nunca se publica.
2. **La guÃ­a oficial fija entrega y sustentaciÃ³n para el 01/12/2026**, que es la fecha de hoy. Se preguntÃ³ al equipo la fecha real.
3. La variable `CHROME` no estÃ¡ definida: el recorrido web buscarÃ¡ el navegador en las rutas anteriores si la variable sigue vacÃ­a.

**Bloqueos.** Ninguno tÃ©cnico. Faltan las respuestas del equipo (tabla de arriba); lo que no depende de ellas avanza.

**Siguiente paso.** Hito 1: base de datos (esquema, funciones, procedimientos, vistas, triggers, seed y rol de la API) y comprobaciÃ³n con `psql`.
