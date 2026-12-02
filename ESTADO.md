# ESTADO del proyecto

Bitácora de trabajo por hitos. Cada hito anota **qué se ejecutó, qué resultado se vio, qué bloqueo hubo y cuál es el siguiente paso**. Lo más reciente va arriba. Aquí no se escribe nada que no se haya ejecutado de verdad.

- **Proyecto:** Proyecto Final de Bases de Datos, curso 2424, Universidad del Norte.
- **Tema:** automatización de la gestión de riesgo crediticio para empresas.
- **Carpeta local:** `D:\Mateo\UNINORTE2026-2\BASE_DE_DATOS\proyecto-final-riesgo-crediticio`
- **Nombre del producto:** «Fiel», elegido por el equipo el 2026-12-01 (hito 9). Está en un solo lugar: `app/marca.json`. Hasta el hito 8 el nombre de trabajo fue «Umbral».
- **Repositorio remoto:** https://github.com/Mateochang82/FIEL (público), rama `main`.
- **Copia en la nube, para practicar:** https://app-production-2c8dc5fc.up.railway.app (Railway, proyecto `fiel`; ver `despliegue/railway/README.md`).

## Resumen al 2026-12-01, 23:45

| Qué | Estado |
|-----|--------|
| Hitos 0 a 10 | Terminados y registrados abajo, cada uno con su commit en la rama `main` |
| Nombre e interfaz | «Fiel» y la interfaz de formulario preimpreso, elegidos por el equipo (hito 9) |
| Prueba de aceptación | 163 de 163 (`tests/resultados/aceptacion_20261201232150.md`). La repetición desde un clon limpio es del hito 8 (commit `30fd143`) y no se repitió después del rediseño |
| Recorrido web | 57 de 57, sin errores de consola ni recursos externos (`tests/resultados/web_20261201231747.md`) |
| Coherencia SQL, API, web y documentos | 20 de 20 (`tests/resultados/coherencia_20261201232617.md`) |
| Subido a GitHub | Sí: https://github.com/Mateochang82/FIEL, rama `main` (hito 10) |
| Publicado en la nube | Sí, por pedido del equipo: https://app-production-2c8dc5fc.up.railway.app. Prueba del sitio publicado: 15 de 15 (hito 10) |
| Arranque | `docker compose up -d --build` y abrir `http://127.0.0.1:8000/`. En este computador el puerto 8000 está ocupado por el proyecto anterior: mientras tanto, `$env:APP_PORT = "8010"` |

## Pendientes del equipo (preguntas de la sección 0, enviadas el 2026-12-01)

| # | Pregunta | Estado |
|---|----------|--------|
| 1 | Nombre del sistema (propuestas: Umbral, Rasero, Criba) | **Respondida el 2026-12-01:** el equipo pidió un nombre más creativo y eligió «Fiel» entre Fiel, Visto Bueno, Rasero y Pagaré |
| 2 | Qué es «ACM system» (enlace o descripción) | Sin respuesta |
| 3 | Enlace de la referencia de animación «MC Trading Edge» | Sin respuesta |
| 4 | Nombres de los 5 integrantes y orden de exposición | Sin respuesta |
| 5 | Repositorio nuevo o rama del anterior; URL; privado o público | **Respondida el 2026-12-01:** repositorio nuevo, https://github.com/Mateochang82/FIEL. Es público |
| 6 | Fecha y hora reales de entrega y sustentación | Sin respuesta |
| 7 | ¿Habrá video de bienvenida nuevo? | Sin respuesta |
| 8 | ¿Se puede detener el proyecto anterior para liberar el puerto 8000? | Sin respuesta |

## Diferencias con la guía oficial (constancia)

| Tema | Guía oficial | Lo que usa el equipo | Motivo |
|------|--------------|----------------------|--------|
| Integrantes | Equipos de 6 | 5 ponentes | Indicación del equipo en el encargo |
| Duración | 15–20 min + 5 min de preguntas | Unos 10 minutos | Indicación del equipo en el encargo |
| Fechas | Entrega y sustentación: 01/12/2026 | Pendiente de confirmar | El encargo pide preguntar la fecha y no suponerla |

---

## Hito 10 · Publicación: GitHub y Railway (2026-12-01, 23:45)

**Qué pidió el equipo.** Subir el proyecto a https://github.com/Mateochang82/FIEL y montarlo en Railway para que los compañeros puedan usarlo y practicar.

### GitHub

| Comando | Resultado visto |
|---------|-----------------|
| `git ls-remote https://github.com/Mateochang82/FIEL` | Sin referencias: el repositorio estaba vacío. La página responde 200 sin sesión: es público |
| `git remote add origin https://github.com/Mateochang82/FIEL.git` y `git push -u origin main` | `* [new branch] main -> main` |
| `git ls-remote origin main` contra `git rev-parse HEAD` | El mismo commit en los dos lados |

Los informes de `tests/resultados/` anteriores a la publicación citan identificadores de commit del repositorio local de ese momento. En GitHub esos commits equivalen a estos:

| Hito | Identificador en los informes anteriores | Identificador en GitHub |
|------|------------------------------------------|-------------------------|
| 0 | `3bb32ef` | `3985094` |
| 1 | `9a1683e` | `1ec7fd9` |
| 2 y 3 | `5fc6a1c` | `60c8deb` |
| Reparación de `ESTADO.md` | `54aa7b3` | `98673f4` |
| 4 y 5 | `18b5eda` | `52c1095` |
| 6 | `975f762` | `d0a89d5` |
| 7 | `30fd143` | `1a65827` |
| 8 | `0377dc8` | `0ae8266` |
| 9 | `0eb20c0` | `15c3830` |

### Railway

Proyecto nuevo `fiel`. Los otros dos proyectos de la cuenta (`equipa-prestamos` y `canchas-mallorquin-demo`) no se abrieron ni se modificaron. El procedimiento completo, con los comandos, está en `despliegue/railway/README.md`.

| Paso | Resultado visto |
|------|-----------------|
| `railway init --name fiel` | Proyecto creado y enlazado a la carpeta |
| Servicio `db` desde `despliegue/railway/db.Dockerfile`, con volumen en `/var/lib/postgresql/data` | Construcción correcta. En el registro: los `GRANT` de `07_roles.sql`, `PostgreSQL init process complete` y `database system is ready to accept connections`. Estado `SUCCESS` |
| Servicio `app` desde `app/Dockerfile`, conectado a `db` por la red privada | `Application startup complete`. Estado `SUCCESS` |
| `railway domain --service app --port 8000` | https://app-production-2c8dc5fc.up.railway.app |
| `railway domain list --service db` y `railway tcp-proxy list --service db` | Ninguna dirección pública ni proxy: la base no es alcanzable desde internet |

**Tropiezos.** Git Bash convirtió la ruta de `PGDATA` en una ruta de Windows al crear el servicio; se corrigió con `MSYS_NO_PATHCONV=1` antes del primer despliegue. `railway volume add` falló con el servicio sin enlazar; funcionó después de `railway service link db`.

**Prueba del sitio publicado** (peticiones HTTPS desde este computador, 15 de 15):

| Comprobación | Resultado |
|--------------|-----------|
| `/health` | 200, base conectada |
| Portada | 200 por HTTPS, con el titular y la cabecera CSP |
| `/api/publico` | nombre «Fiel»; 17 tablas, 13 vistas, 21 funciones, 5 procedimientos, 22 triggers |
| `/plataforma` sin sesión | 303 hacia `/ingresar` |
| API sin sesión, y con clave equivocada | 401 y 401 |
| Ingreso con el usuario de demostración `analista` | 200; cookie `HttpOnly; Secure; SameSite=strict` |
| Tablero y clientes con sesión | 3 créditos vigentes, 5 solicitudes por atender, 3 alertas; 10 clientes |
| `/api/usuarios` como analista | 403 |
| `/api/sistema/resumen` | la API se conecta como `creditos_api`, no superusuario |
| Cerrar sesión | la misma cookie responde 401 |
| `/docs` | 200 |

Además se abrió la portada y el tablero con un navegador (Chromium, 1440 px) contra la dirección pública: se ven igual que en local.

**Seguridad de la copia publicada.** Las claves de PostgreSQL se generaron al azar y están solo en las variables de Railway. Los usuarios de la plataforma son los de demostración de `sql/usuarios_demo.csv`, que está en el repositorio público: cualquiera con la dirección puede entrar y cambiar los datos de práctica (todos ficticios). Está explicado en `despliegue/railway/README.md`, con la forma de cambiar las claves.

**No comprobado en este hito.** La prueba de aceptación y el recorrido con Playwright no se corrieron contra la nube (necesitan `psql` dentro del contenedor). No se probó que los datos sobrevivan a un nuevo despliegue de `db` en Railway, ni el procedimiento de «volver a los datos iniciales» del README de despliegue. No se midió el costo: Railway cobra por uso.

**Siguiente paso (del equipo).** Nombres de los ponentes, lecciones aprendidas, ensayo cronometrado y decidir si se cambian las claves de demostración en la nube.

---

## Hito 9 · Nombre «Fiel» e interfaz de formulario preimpreso (2026-12-01, 23:30)

**Qué pidió el equipo.** Un nombre creativo y una interfaz «menos común». Se le presentaron cuatro nombres y tres direcciones visuales; eligió **Fiel** y **«Formulario sellado»**.

**El nombre.** Tres sentidos de la palabra: el fiel de la balanza (la aguja que marca el punto exacto: en la web es la marca negra sobre la escala de puntaje), «copia fiel» (cada pantalla muestra lo que hay en la base y trae la consulta para comprobarlo) y fiel a las reglas (las mismas para todos). `app/marca.json` ahora guarda también el titular de la portada y la explicación del nombre; `app/src/main.py` los inserta en las páginas con marcadores (`{{TITULAR}}`, `{{PORQUE_1_TITULO}}`…), de modo que ninguna página HTML escribe el nombre a mano.

**La interfaz.** Toda la web es un formulario preimpreso guardado en una carpeta de manila. Reemplaza al diseño del hito 5 (menú oscuro a la izquierda y tarjetas redondeadas).

| Decisión | Cómo se ve | Qué significa |
|----------|------------|---------------|
| Tres tintas | Azul de imprenta, negro de máquina y tintas de sello | Lo impreso (líneas, casillas, rótulos, bandas) es el esquema; lo escrito son los datos; verde, ámbar y rojo solo significan riesgo |
| Carpeta con pestañas | Las pantallas son pestañas de archivador sobre la hoja; al bajar, las pestañas se quedan arriba | Un rol solo ve sus pestañas. A menos de 1000 px se vuelven un índice que se abre con un botón |
| Casillas | Cada dato va en un recuadro con su rótulo arriba; los formularios son casillas pegadas | El rótulo es el nombre de la columna |
| Casilla con X | En la portada, en los filtros y en la columna «Aplica» de las reglas | «Marque con una X»: un valor verdadero |
| Sellos | Estados como sellos chicos y la decisión como sello grande que cae al evaluar | El estado de la fila; el sello grande lo pone la base |
| Desprendible «Copia fiel» | Recuadro de línea punteada al pie de cada pantalla | La consulta de `psql` que muestra lo mismo |
| Tipografía | La misma Archivo, ahora estrecha y pesada en títulos, rótulos, pestañas y sellos | Es la voz de un formulario impreso |

**Archivos.** `app/web/css/` (los cuatro archivos se reescribieron), `index.html`, `ingresar.html`, `plataforma.html`, `404.html`, `img/favicon.svg`, `js/plataforma/principal.js` (pestañas), `js/plataforma/ui.js` (bandas y «Copia fiel»), `js/plataforma/vistas/solicitudes.js` (casillas con X) y `js/ingresar.js`. No cambió ninguna ruta de la API, ningún objeto de la base ni la lógica de las pantallas. Los documentos usan la misma paleta (`docs/generadores/base.py`) y los títulos estrechos.

| Comando | Resultado visto | Informe |
|---------|-----------------|---------|
| `node tests/web/recorrido.cjs` (primer intento) | `56/57`: falló «sin recursos que no cargan» porque el navegador canceló la carga del ícono de la pestaña al cambiar de página (`net::ERR_ABORTED`). El archivo existe y responde 200 | No se conservó |
| `node tests/web/recorrido.cjs` (con el ajuste de abajo) | `Resumen: 57/57 comprobaciones correctas · 231 s`; 77 capturas nuevas | `tests/resultados/web_20261201231747.md` |
| `python tests/acceptance.py` | `Resumen: 163/163 comprobaciones correctas · 93 s` | `tests/resultados/aceptacion_20261201232150.md` |
| `docs/.venv/Scripts/python docs/generar.py` | 10 archivos generados; `informe.pdf: 5 páginas`; `presentacion.pptx: 13 diapositivas` | – |
| `BASE=http://127.0.0.1:8010 docs/.venv/Scripts/python tests/coherencia.py` | `Resumen: 20/20 comprobaciones correctas` las dos veces que se corrió (antes y después de escribir este hito), con el nombre «Fiel» en los documentos principales | `tests/resultados/coherencia_20261201232617.md` |

**Ajuste a la prueba web.** `tests/web/recorrido.cjs` ya no cuenta como problema una petición que el navegador cancela al navegar (`net::ERR_ABORTED`). Un archivo que falta se sigue detectando: responde 404 y deja un error en la consola, que la prueba vigila. También cambiaron tres rótulos de la prueba («menú» por «pestañas»).

**Revisión a la vista.** Portada, ingreso, 404 y las pantallas de la plataforma a 1440, 1024 y 390 px, el cajón de formulario, el diálogo de confirmación, los avisos, el detalle de auditoría y el índice móvil; además la primera página del informe, el diagrama ER y cuatro diapositivas exportadas con PowerPoint.

**No comprobado en este hito.** No se repitió la prueba desde un clon limpio (la última es del hito 8). No se hizo una auditoría formal de accesibilidad. `scripts/abrir_todo.ps1` sigue probado solo con `-Simular`. El archivo `docs/DICCIONARIO_DE_DATOS.md` dice «Filas al generar: 1» en la tabla `sesion` porque había una sesión abierta al generar.

**Bloqueo.** El mismo: sin URL del repositorio no se puede subir nada.

**Siguiente paso.** Que el equipo entregue la URL del repositorio, los nombres de los ponentes y las lecciones aprendidas.

---

## Hito 8 · Cierre: matriz, coherencia y clon limpio (2026-12-01, 20:02)

**Qué se hizo.** Verificación final con todo el código terminado, matriz de requisitos, comprobación de coherencia y repetición desde un clon limpio.

| Comando | Resultado visto | Informe |
|---------|-----------------|---------|
| `python tests/acceptance.py` | `Resumen: 163/163 comprobaciones correctas · 78 s` | `tests/resultados/aceptacion_20261201195431.md` |
| `node tests/web/recorrido.cjs` | `Resumen: 57/57 comprobaciones correctas · 200 s`; 77 capturas | `tests/resultados/web_20261201195551.md` |
| `docs/.venv/Scripts/python docs/generar.py` (con la base recién creada) | 11 archivos generados; `informe.pdf: 5 páginas`; `presentacion.pptx: 13 diapositivas` | – |
| `docs/.venv/Scripts/python tests/coherencia.py` | `Resumen: 20/20 comprobaciones correctas` | `tests/resultados/coherencia_20261201195948.md` |
| `git clone` a una carpeta vacía y `python tests/acceptance.py` desde el clon | Commit probado `30fd143`; `Resumen: 163/163 comprobaciones correctas · 78 s`; 0 bytes CR en `sql/`, `scripts/*.sh`, `scripts/objetos.sql`, `app/Dockerfile` y `docker-compose.yml` | `tests/resultados/aceptacion_clon_20261201200013.md` |

**Coherencia.** `tests/coherencia.py` lee la base y la API en ejecución y los compara con el código y con 12 documentos (Markdown, PDF, PowerPoint y Word): 73 objetos nombrados en los documentos y 40 en el código existen en la base; las 46 llamadas de la web y las 22 rutas citadas existen en la API; las 58 cifras coinciden; las 17 tablas están en la guía, el diccionario, el informe y el diagrama; las pantallas nombradas existen; los 52 archivos citados existen. En la primera pasada encontró dos errores reales, ya corregidos: las vistas `vw_creditos` y `vw_solicitudes` unen **6** tablas (los textos decían 5) y el README abreviaba mal la ruta de eliminar una regla.

**Matriz.** `docs/MATRIZ_REQUISITOS.md`: cada requisito de la guía y cada punto del encargo con su archivo, su prueba y su estado.

**Remoto.** No se pudo verificar ni subir: el repositorio no tiene remoto porque el equipo todavía no ha entregado la URL. Todos los commits están en el repositorio local, rama `main`.

**Lo que NO se comprobó (para no dar por hecho lo que no se vio).**

- `scripts/abrir_todo.ps1` solo se ejecutó con `-Simular`: no se abrieron ventanas.
- No se hizo ensayo cronometrado: los tiempos del guion son una propuesta.
- Accesibilidad: se comprobó foco visible, teclado y movimiento reducido; no se pasó una herramienta de auditoría.
- El proyecto corre en el puerto 8010 en este computador porque el 8000 lo ocupa el proyecto anterior, que no se tocó.

**Siguiente paso (del equipo).** Los siete pendientes de `docs/MATRIZ_REQUISITOS.md`, sección C. El primero: crear el repositorio en GitHub y entregar la URL.

---

## Hito 7 · Documentación y generadores (2026-12-01, 19:58)

**Qué se hizo.** Se escribió la documentación y los generadores que la producen a partir de la base en vivo.

| Documento | Cómo se produce |
|-----------|-----------------|
| `README.md`, `docs/GUIA_DE_ESTUDIO.md`, `docs/CHULETA_TERMINAL.md`, `docs/PREGUNTAS.md`, `docs/MATRIZ_REQUISITOS.md` | Escritos a mano |
| `docs/diagrama_er.png` y `docs/diagrama_er_resumen.png` | `docs/generadores/diagrama_er.py`: lee tablas, columnas, claves y cardinalidades del catálogo; falla si la base tiene una tabla sin posición |
| `docs/arquitectura.png` | `docs/generadores/arquitectura.py` |
| `docs/DICCIONARIO_DE_DATOS.md`, `docs/OBJETOS_DE_LA_BASE.md` | `docs/generadores/markdown_generado.py`: de los `COMMENT ON` de la base; falla si un objeto no tiene justificación |
| `docs/informe.pdf` | `docs/generadores/informe.py` (ReportLab); falla si pasa de 5 páginas |
| `docs/presentacion.pptx` | `docs/generadores/presentacion.py` (python-pptx); las cifras de pruebas se leen de `tests/resultados/` |
| `docs/Guia_de_estudio.docx`, `docs/Manual_de_uso.docx`, `docs/Guion_5_ponentes_10_minutos.docx` | `docs/generadores/word.py` (python-docx); el manual usa las capturas del recorrido web |

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `python -m venv docs/.venv` y `pip install -r docs/requirements.txt` | reportlab 4.2.5, python-pptx 1.0.2, python-docx 1.1.2, matplotlib 3.9.3, pillow 13.0.0 |
| `docs/.venv/Scripts/python docs/generar.py` | Los 11 archivos se escriben; `informe.pdf: 5 páginas`; `presentacion.pptx: 13 diapositivas` |
| Comandos de `docs/CHULETA_TERMINAL.md` §2 y §7 en PowerShell | `docker inspect` muestra `PG_VERSION=16.6`, `POSTGRES_DB=creditos`; puertos `{"5432/tcp":null}`; inicio de sesión, crear, consultar, eliminar, borrado impedido (409 con `sqlstate 23503`) y cierre de sesión responden lo esperado, con las tildes correctas |
| Revisión visual | El informe se convirtió a imágenes con PyMuPDF; las diapositivas se exportaron con PowerPoint y los Word con Word (guía 38 páginas, manual 16, guion 5) |

**Decisiones.**

- La fuente de los diagramas y del PDF es la misma de la web (Archivo), convertida a TTF en `docs/.cache/`. PowerPoint y Word usan Segoe UI porque no incrustan fuentes.
- Los nombres de los ponentes están como «Ponente N (nombre pendiente)» en un solo lugar: `docs/generadores/base.py`.
- Las lecciones aprendidas de la última diapositiva quedaron como pendiente del equipo: no se inventó ninguna.

**Correcciones durante el hito.** La fuente no tiene el carácter «→»: se quitó de los textos que van al PDF y a los diagramas. Una captura quedaba deformada en la diapositiva de la demo. El informe de recorrido web con nombre en hora UTC se renombró a hora local.

**Bloqueos.** Ninguno.

---

## Hito 6 · Scripts de demostración (2026-12-01, 19:30)

**Qué se hizo.** Se escribieron los scripts de `scripts/` y se probaron contra el entorno de desarrollo (puerto 8010).

| Script | Qué hace | Cómo se probó | Resultado |
|--------|----------|---------------|-----------|
| `scripts/objetos.sql` | Inventario completo de la base en 18 bloques, cada uno con su comando de psql (`\dn`, `\dx`, `\dt`, `\dv`, `\df`, `pg_trigger`, `\di`, `\ds`, `\du`, `\d`, `\dp`) | `docker compose exec -T db psql -U creditos_owner -d creditos -f /scripts/objetos.sql` | Código de salida 0, 438 líneas, ningún error. Conteo: 17 tablas, 13 vistas, 21 funciones, 5 procedimientos, 8 funciones de trigger, 22 triggers, 43 índices, 12 secuencias |
| `scripts/demo_crud.ps1` | «Agregar → ver en la base → eliminar → ver en la base» para cliente, regla y usuario; borrado impedido por clave foránea; 401, 403 y cierre de sesión | `powershell -File .\scripts\demo_crud.ps1 -Base http://127.0.0.1:8010` | Todos los pasos respondieron lo esperado (201, 200, 409 con `sqlstate=23503`, 403, 401); las tildes salen bien; al terminar quedan 0 sesiones abiertas |
| `scripts/demo_crud.sh` | Lo mismo con `curl`, para Git Bash | `BASE=http://127.0.0.1:8010 bash scripts/demo_crud.sh` | Igual resultado |
| `scripts/abrir_todo.ps1` | Abre Docker Desktop, levanta contenedores, comprueba `/health` y abre navegador, GitHub, documentos, VS Code y Windows Terminal (una pestaña ya dentro de psql) | `powershell -File .\scripts\abrir_todo.ps1 -Puerto 8010 -Simular` | **Probado solo en modo simulado**: detecta Docker, comprueba `/health` (200) y lista lo que abriría. La apertura real de ventanas **no se ejecutó** para no abrir programas en el computador sin avisar: el equipo debe correrlo una vez sin `-Simular` |

**Cambios de apoyo.**

- La carpeta `scripts/` se monta en el contenedor `db` (`./scripts:/scripts:ro`) para poder ejecutar `psql -f /scripts/objetos.sql`.
- Las respuestas JSON de la API ahora declaran `charset=utf-8`: sin eso, Windows PowerShell 5.1 muestra mal las tildes.
- Los `.ps1` se guardan en UTF-8 **con BOM**: sin BOM, PowerShell 5.1 los lee como ANSI y daña las tildes de los mensajes.

**Problemas encontrados y resueltos.**

1. En Git Bash, `curl` recibía el cuerpo JSON en otra codificación cuando tenía tildes (la API respondía 400). El script ahora envía el cuerpo por la entrada estándar (`--data-binary @-`).
2. En Git Bash, una ruta como `/scripts/objetos.sql` se convierte a ruta de Windows: hay que anteponer `MSYS_NO_PATHCONV=1` (en PowerShell no pasa).
3. En `psql`, `\echo` con una barra invertida necesita comillas simples y `\\`.

**Bloqueos.** Ninguno. **Siguiente paso.** Hito 7: documentación (guía de estudio, chuleta, diagramas, informe, presentación, manual y guion).

---

## Hitos 4 y 5 · Página web y recorrido con Playwright: 57 de 57 (2026-12-01, 19:20)

**Qué se hizo.** Se construyó la web completa en `app/web/` (HTML, CSS y JavaScript con módulos, sin framework y sin CDN) y el recorrido automático `tests/web/recorrido.cjs`.

| Parte | Archivos | Qué es |
|-------|----------|--------|
| Portada (pública) | `index.html`, `css/portada.css`, `js/portada.js` | Evaluador de ejemplo interactivo, recorrido de la solicitud ligado al scroll, cifras del esquema leídas en vivo, roles y diagrama de contenedores |
| Ingreso | `ingresar.html`, `css/ingresar.css`, `js/ingresar.js` | Formulario de inicio de sesión |
| Plataforma (con sesión) | `plataforma.html`, `css/plataforma.css`, `js/plataforma/` | 10 pantallas: tablero, solicitudes, clientes, cartera, alertas, reglas, productos y sectores, usuarios, auditoría y sistema |
| Compartido | `css/base.css`, `js/nucleo/util.js`, `js/nucleo/guilloche.js`, `img/iconos.svg`, `fonts/` | Colores, tipografía, rosetón animado, íconos y la fuente Archivo (licencia OFL) dentro del proyecto |

**Decisiones de diseño.** El color solo significa riesgo (verde, ámbar y rojo) sobre tinta verde botella y papel frío. Una sola familia tipográfica (Archivo variable): ancha en titulares, normal para leer, estrecha en tablas. La pieza central es un rosetón de líneas finas, como el grabado de seguridad de un billete, que cambia de color y se agita con el puntaje. No se usó nada de la paleta, la fuente ni el diseño del proyecto anterior. Falta el enlace de la referencia de animación «MC Trading Edge» (pendiente 3): el movimiento se diseñó sin ella.

**Comando ejecutado.** `NODE_PATH="D:/Mateo/YOUR iDEa/node_modules" node tests/web/recorrido.cjs`

**Resultado visto.** `Resumen: 57/57 comprobaciones correctas · 199 s`. Informe en `tests/resultados/web_20261201191458.md` (el archivo se había nombrado con hora UTC; se renombró a la hora local y el script ya usa hora local). 77 capturas en `docs/capturas/`.

| Bloque | Qué comprueba | Resultado |
|--------|---------------|-----------|
| 1. Páginas públicas | portada e ingreso a 1440, 1024 y 390 px; fuente local; evaluador interactivo; cifras del esquema desde la base; scroll; movimiento reducido; teclado | 18/18 |
| 2. Ingreso | `/plataforma` sin sesión → `/ingresar`; clave equivocada; cookie HttpOnly y SameSite=Strict; el JavaScript no puede leer el token; cierre de sesión | 5/5 |
| 3. Roles | cada rol ve exactamente su menú; rutas bloqueadas («Sin acceso»); botones que solo ve quien puede usarlos | 12/12 |
| 4. Flujo por la interfaz | crear cliente, radicar, evaluar (la pantalla coincide con la base), decidir, desembolsar, pagar, pago rechazado con rollback, corte de mora, cerrar alerta | 11/11 |
| 5. Agregar → ver → eliminar → ver | cliente, regla y usuario desde la web, comprobando cada paso con psql; y el caso en que la base impide eliminar (clave foránea) | 5/5 |
| 6. Todas las pantallas | 14 pantallas a los tres anchos sin desborde horizontal; menú móvil; `/docs` con 51 operaciones | 5/5 |
| 7. Consola | sin errores de consola ni de página, sin violaciones de CSP y sin ningún recurso externo | 1/1 |

Después de los ajustes se repitió también la prueba de aceptación: `163/163 · 85 s` (`tests/resultados/aceptacion_20261201191331.md`).

**Correcciones durante el hito (encontradas por el recorrido y las capturas).**

1. Los campos de dinero tenían `min=1` y `step=1000`: el navegador rechazaba valores como 20.000.000. Ahora aceptan cualquier valor.
2. La aguja de la escala de puntaje se salía de la página con puntajes altos (desborde horizontal de 696 px). Ahora se mueve con `left` dentro de la escala.
3. `hidden` no ocultaba elementos con `display` propio (enlace «volver», sello). Se agregó `[hidden] { display: none !important }`.
4. Las barras de «Mora por rango» no se veían (eran elementos en línea). Ahora son bloques.
5. La versión de Playwright pedía una revisión de Chromium que no está instalada: el script busca el Chromium que sí existe (`ms-playwright\chromium-1254`) o usa la variable `CHROME`.
6. Se agregó la función `fn_pesos` para que los mensajes de la base muestren el dinero legible (`$ 999.000.000`): ahora son **21 funciones (14 de negocio y 7 de seguridad)**.
7. **PowerShell 5.1 daña los archivos UTF-8 sin BOM** al reescribirlos con `Get-Content`/`Set-Content` (le pasó a este archivo y se reparó). Los archivos del proyecto se editan con el editor o con Python, no con esos comandos.

**Bloqueos.** Ninguno. **Siguiente paso.** Hito 6: scripts de demo (`demo_crud`, `abrir_todo`, `objetos.sql`).

---

## Hito 3 · Prueba de aceptación aislada: 163 de 163 (2026-12-01, 18:36)

**Qué se hizo.** Se escribió `tests/acceptance.py` (solo biblioteca estándar de Python). Levanta un proyecto Compose aislado (`creditos_prueba`, puerto 8099, volumen nuevo), prueba por HTTP y por SQL, y al terminar lo elimina. No toca el proyecto `creditos` de la demo.

**Comando ejecutado.** `python tests/acceptance.py`

**Resultado visto.** `Resumen: 163/163 comprobaciones correctas · 77 s`. Informe completo en `tests/resultados/aceptacion_20261201183507.md`.

| Bloque | Qué comprueba | Resultado |
|--------|---------------|-----------|
| 1. Salud y contenedores | `/health`, dos contenedores sanos, puerto de la base **no** publicado, app solo en `127.0.0.1`, `docker inspect` con las variables, PostgreSQL 16.6, zona horaria, la app no corre como root | 9/9 |
| 2. Esquema | 17 tablas, 13 vistas, 20 funciones (13 de negocio), 5 procedimientos, 8 funciones de trigger, 22 triggers, 22 FK, 3 índices únicos parciales, todas las columnas con descripción | 14/14 |
| 3. Seed | usuarios con bcrypt, solicitudes en todos los estados, créditos al día, en mora y pagado, alertas de triggers, puntaje = suma del detalle | 8/8 |
| 4. Seguridad | sin sesión → 401; token inventado → 401; cada rol → lo suyo y 403 en lo demás; cookie HttpOnly; la base guarda solo el SHA-256; 12 cosas que el rol de la API no puede hacer; bloqueo a los 5 intentos; desactivar corta la sesión; cerrar sesión | 57/57 |
| 5. CRUD con auditoría | cliente, producto, regla y usuario: crear → ver en la base → editar → eliminar → ver en la base, con INSERT, UPDATE y DELETE en la auditoría | 16/16 |
| 6. Borrado protegido | cliente con historial, regla usada, producto usado y solicitud evaluada → 409 con el nombre de la clave foránea; por psql, SQLSTATE 23503 | 6/6 |
| 7. Flujo completo | radicar, validaciones del trigger, evaluar BAJO/MEDIO/ALTO, cuatro ojos, decidir, desembolsar, pago exacto y pago repartido | 20/20 |
| 8. Mora y alertas | corte de mora, alertas por trigger, sin duplicados al repetir, cierre automático al pagar, cierre manual, cambio sospechoso, tablero | 9/9 |
| 9. Protecciones y rollback | pago mayor que la deuda no deja nada; 10 cosas que ni el dueño puede hacer por psql | 15/15 |
| 10. Concurrencia | 10 radicaciones, 10 evaluaciones y 10 desembolsos simultáneos → uno pasa y nueve reciben 409; 10 pagos simultáneos → se atienden en fila | 4/4 |
| 11. Persistencia | `down` + `up --force-recreate`: contenedores nuevos, mismos datos, misma sesión | 4/4 |

**Corrección durante el hito.** La consola de Windows usa cp1252 y no podía imprimir «→»: el script fuerza UTF-8 en la salida.

**Bloqueos.** Ninguno. **Siguiente paso.** Hito 4: página web (landing, ingreso y plataforma).

---

## Hito 2 · API con FastAPI y contenedor app (2026-12-01, 18:30)

**Qué se hizo.** Se escribió la API en `app/src/` y el `app/Dockerfile`; se construyeron los dos contenedores.

| Archivo | Contenido |
|---------|-----------|
| `app/src/main.py` | aplicación, errores → HTTP, cabeceras de seguridad (CSP), páginas y archivos estáticos |
| `app/src/db.py` | grupo de conexiones, **una transacción por petición**, validación de sesión contra la base, traducción de SQLSTATE a HTTP |
| `app/src/esquemas.py` | forma de los datos de entrada (Pydantic) |
| `app/src/rutas/*.py` | 6 archivos de rutas: sesión, clientes, catálogos, solicitudes, créditos y administración |
| `app/marca.json` | nombre del producto (único lugar) |
| `app/web/vendor/swagger-ui-5.36.0/` | Swagger UI dentro del proyecto: `/docs` funciona sin internet |
| `docker-compose.dev.yml` | solo para desarrollo: monta el código y recarga la API |

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `npm pack swagger-ui-dist@5` | Descargó `swagger-ui-dist-5.36.0.tgz` del registro oficial de npm; se copiaron `swagger-ui-bundle.js`, `swagger-ui.css` y la licencia Apache-2.0. |
| `APP_PORT=8010 docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build` | `creditos-db-1` y `creditos-app-1` arriba y `healthy`; puerto `127.0.0.1:8010->8000/tcp`; la base sin puerto publicado (`5432/tcp`). |
| `curl http://127.0.0.1:8010/health` | 200 `{"estado":"ok","api":"arriba","base_de_datos":"conectada","base":"creditos",…}` |
| `curl http://127.0.0.1:8010/api/publico` | nombre «Umbral» y conteo: 17 tablas, 13 vistas, 20 funciones, 5 procedimientos, 22 triggers. |
| `curl http://127.0.0.1:8010/api/clientes` (sin sesión) | 401 con `sqlstate RC401`. |
| `curl -D - http://127.0.0.1:8010/` | Cabeceras `Content-Security-Policy` (solo `'self'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. |
| `curl http://127.0.0.1:8010/plataforma` (sin sesión) | 303 hacia `/ingresar`. |
| `/docs`, `/openapi.json`, `swagger-ui-bundle.js` | 200 los tres; el OpenAPI declara 51 operaciones. |

**Se agregaron dos vistas** (`vw_diccionario_datos` y `vw_filas_por_tabla`): total 13.

**Bloqueos.** Ninguno. El proyecto corre en el puerto 8010 mientras el anterior ocupa el 8000 (pendiente 8 del equipo).

---

## Hito 1 · Base de datos completa y comprobada con psql (2026-12-01, 18:22)

**Qué se hizo.** Se escribieron los siete scripts de `sql/`, el `docker-compose.yml` y `.env.example`, y se levantó solo el contenedor `db` para probar la base antes de escribir la API.

| Archivo | Contenido |
|---------|-----------|
| `sql/01_schema.sql` | 3 esquemas (`public`, `seguridad`, `extensiones`), pgcrypto, 17 tablas, restricciones, índices y un comentario por tabla y por columna |
| `sql/02_functions.sql` | 13 funciones de negocio y 7 de seguridad |
| `sql/03_procedures.sql` | 5 procedimientos (`sp_evaluar_solicitud`, `sp_decidir_solicitud`, `sp_desembolsar_credito`, `sp_registrar_pago`, `sp_actualizar_mora`) |
| `sql/04_views.sql` | 11 vistas |
| `sql/05_triggers.sql` | 8 funciones de trigger y 22 triggers |
| `sql/06_seed.sql` + `sql/usuarios_demo.csv` | datos de prueba; los usuarios y sus claves de demostración están solo en el CSV |
| `sql/07_roles.sql` | rol de la API con permisos mínimos |

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `grep -lU $'\r' sql/*` | 0 archivos con CR: todos los scripts están con LF. |
| `docker compose config --quiet` | Sin errores. |
| `docker compose up -d db` | Contenedor `creditos-db-1` arriba y `healthy`. En el registro corrieron `01_schema.sql` … `07_roles.sql`; 0 líneas con «error» o «fatal». |
| `SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY …` | 3 esquemas, 1 extensión, **17 tablas, 11 vistas, 20 funciones, 5 procedimientos, 8 funciones de trigger, 22 triggers**, 43 índices, 12 secuencias, 17 PK, 22 FK, 9 UNIQUE, 55 CHECK y 2 roles de base. |
| `SELECT … FROM vw_solicitudes` | 10 solicitudes: 4 DESEMBOLSADAS, 1 RECHAZADA (105 puntos, ALTO), 1 EN_REVISION (30, MEDIO), 1 APROBADA y 3 RADICADAS cuyo puntaje preliminar es 0 (BAJO), 30 (MEDIO) y 115 (ALTO). |
| `SELECT … FROM vw_creditos` | 4 créditos: uno AL_DIA, uno PAGADO, uno EN_MORA con 73 días y uno EN_MORA con 6 días. |
| `SELECT … FROM vw_alertas` | 3 alertas creadas por triggers: 1 de SOBREENDEUDAMIENTO (41,11 % frente al tope de 40 %) y 2 de MORA. |
| Conteos | 10 clientes, 84 cuotas, 12 pagos y 105 filas de auditoría generadas por la carga inicial. |

**Pruebas como rol de la API (`creditos_api`, no superusuario).** Fallan con `permission denied`, como debe ser: leer `clave_hash`, hacer `SELECT *` de `usuario`, leer `sesion`, insertar un crédito a mano, borrar o editar `auditoria`, borrar un usuario, cambiar a mano el estado de una solicitud y llamar a pgcrypto. Funcionan: leer `usuario` sin la clave, iniciar sesión (token de 64 caracteres, vigencia 08:00:00), `fn_usuario_de_sesion` (deja `app.id_usuario`), y `CALL sp_evaluar_solicitud(8, 2)` → evaluación con 13 reglas de detalle y 3 filas de auditoría con `usuario_app = analista` y `usuario_bd = creditos_api`. Con sesión de analista y nivel 3 responde `RC403`; con un token inventado, `RC401`.

**Pruebas como dueño (`creditos_owner`).** Los triggers rechazan: editar o vaciar la auditoría, borrar un usuario, desactivar al único ADMIN, alterar una evaluación cerrada o su detalle, alterar el puntaje de una evaluación abierta, radicar con monto fuera de límites y radicar para un cliente desactivado. Las claves foráneas impiden borrar un cliente con historial y una regla ya usada. El índice único parcial impide dos solicitudes en trámite del mismo cliente y producto. `sp_registrar_pago` con un pago mayor que la deuda falla y deja los mismos 12 pagos, 13 repartos y 12 cuotas pagadas que había (rollback). El corte de mora con fecha de hoy marca 2 cuotas y crea 2 alertas; al pagar las cuotas vencidas las alertas se cierran solas; duplicar los ingresos de un cliente con solicitud en trámite crea la alerta de CAMBIO_SOSPECHOSO.

**Correcciones durante el hito.**

1. `fn_saldo_credito` devolvía capital más intereses futuros (mayor que el monto prestado). Se cambió a **saldo de capital**.
2. Los `id_cliente` no quedaban en el orden escrito en el seed (el `INSERT … SELECT … JOIN` no garantiza orden). Se agregó una columna `orden` y `ORDER BY`.
3. En PL/pgSQL los parámetros `INOUT` de un `CALL` deben recibir variables: el seed las declara.
4. Cada cambio de esquema se aplicó recreando la base con `docker compose down -v` y `up`, porque los scripts de inicialización no se vuelven a ejecutar sobre una base existente.

**Decisiones de diseño que hay que saber explicar.**

- Los estados y decisiones los cambian solo los procedimientos (`SECURITY DEFINER`); la API no tiene `UPDATE` sobre `solicitud_credito` ni `INSERT` sobre `credito`, `cuota`, `pago` o `evaluacion_riesgo`.
- No se guarda lo que se puede calcular: la mora, el saldo, si una regla aplicó y la decisión automática se calculan con funciones y vistas. Sí se guardan, como hecho histórico, el puntaje y el nivel de cada evaluación y la tasa de cada crédito, porque las reglas y las tasas pueden cambiar después.
- Errores propios `RC401`, `RC403`, `RC404`, `RC409` y `RC422`: los tres dígitos son el código HTTP con el que responderá la API.

**Bloqueos.** Ninguno.

**Siguiente paso.** Hito 2: API con FastAPI (`app/src/`), contenedor `app` y Swagger servido localmente.

---

## Hito 0 · Entorno comprobado y estructura creada (2026-12-01, 18:06 hora de Colombia)

**Qué se hizo.** Se leyó completo el encargo y la guía oficial (`Proyecto_Final_Bases_de_Datos (1).docx`), se enviaron las preguntas de la sección 0 y se comprobó el entorno.

**Comandos ejecutados y resultado visto.**

| Comando | Resultado |
|---------|-----------|
| `docker version` | Cliente 29.4.0 y servidor Docker Desktop 4.70.0 (motor 29.4.0, linux/amd64). Código de salida 0. |
| `docker compose version` | `Docker Compose version v5.1.2`. Código de salida 0. |
| `docker info` | Responde: 16 CPU, 12 172 066 816 bytes de memoria (≈11,3 GiB), 11 contenedores (2 encendidos), 14 imágenes. |
| `docker images` | Ya están en el computador `postgres:16.6-alpine` (394 MB) y `python:3.12-slim` (179 MB): no hay que descargarlas. |
| Crear, leer y borrar un archivo temporal en `BASE_DE_DATOS` | Escritura correcta. Disco D: con 584,1 GB libres. |
| `git --version` | `git version 2.52.0.windows.1`; `user.name` y `user.email` configurados. |
| `Get-Command gh` | `gh` **no** está instalado (coincide con el encargo): el repositorio lo crea el equipo en la web. |
| `python --version`, `node --version` | Python 3.12.10 y Node v24.15.0. |
| Librerías de Python del sistema | `reportlab` y `PIL` sí; `python-pptx`, `python-docx` y `matplotlib` no: los documentos se generan con un entorno virtual y `docs/requirements.txt`. |
| Playwright | Está en `D:\Mateo\YOUR iDEa\node_modules` (versión 1.65.0-alpha). La variable `CHROME` está **vacía** en esta sesión; hay Chromium de Playwright en `%LOCALAPPDATA%\ms-playwright\chromium-1254` y Chrome en `C:\Program Files\Google\Chrome\Application\chrome.exe`. |
| `git init -b main` en la carpeta nueva | Repositorio local creado. |

**Hallazgos que afectan el trabajo.**

1. **El puerto 8000 está ocupado** por el proyecto anterior, que sigue encendido (`proyecto-final-prestamos-app-1` y `proyecto-final-prestamos-db-1`, arriba hace 5 horas). No se tocó. Mientras el equipo decide, este proyecto se desarrolla en el puerto **8010** (variable `APP_PORT`). El puerto 5432 del computador está libre y así se queda: la base nunca se publica.
2. **La guía oficial fija entrega y sustentación para el 01/12/2026**, que es la fecha de hoy. Se preguntó al equipo la fecha real.
3. La variable `CHROME` no está definida: el recorrido web buscará el navegador en las rutas anteriores si la variable sigue vacía.

**Bloqueos.** Ninguno técnico. Faltan las respuestas del equipo (tabla de arriba); lo que no depende de ellas avanza.

**Siguiente paso.** Hito 1: base de datos (esquema, funciones, procedimientos, vistas, triggers, seed y rol de la API) y comprobación con `psql`.
