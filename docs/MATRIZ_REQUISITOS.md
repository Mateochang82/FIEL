# Matriz de requisitos

Cada requisito de la guía del curso y cada punto del encargo, con el archivo donde está resuelto, la prueba que lo comprueba y su estado.

**Cómo leer la columna Prueba.** «Aceptación §N» es el bloque N de `tests/acceptance.py`; «Web §N» es el bloque N de `tests/web/recorrido.cjs`; «Coherencia» es `tests/coherencia.py`. Los informes de cada ejecución están en `tests/resultados/` y el resumen en `ESTADO.md`.

**Estados posibles.** Cumplido · Cumplido, falta un dato del equipo · Probado solo en modo simulado · Pendiente del equipo.

## A. Requisitos obligatorios de la guía del curso

| Requisito de la guía | Dónde está | Prueba | Estado |
|----------------------|------------|--------|--------|
| Tema libre con un problema claramente definido | `docs/GUIA_DE_ESTUDIO.md` §1; `docs/informe.pdf` §1 | Lectura | Cumplido |
| Diagrama ER o relacional | `docs/diagrama_er.png` (generado por `docs/generadores/diagrama_er.py`) | El generador falla si no coincide con la base | Cumplido |
| Mínimo 6 tablas relacionadas | `sql/01_schema.sql`: 17 tablas y 22 claves foráneas | Aceptación §2 | Cumplido |
| Normalización hasta 3FN | `sql/01_schema.sql`; explicación en `docs/GUIA_DE_ESTUDIO.md` §4 | Aceptación §3 (puntaje = suma del detalle; capital de las cuotas = monto) | Cumplido |
| Base de datos desplegada con Docker; docker-compose | `docker-compose.yml` | Aceptación §1 | Cumplido |
| Contenedor de aplicación y contenedor de base de datos en una red de Docker | `docker-compose.yml` (servicios `app` y `db`, red `backend`) | Aceptación §1 | Cumplido |
| El cliente solo habla con la aplicación, nunca con la base | `docker-compose.yml`: `db` sin `ports` | Aceptación §1 (puerto 5432 no publicado) | Cumplido |
| La aplicación usa `db` como host | `docker-compose.yml` (`DB_HOST: db`); `app/src/config.py` | Aceptación §1 | Cumplido |
| Lógica programable cargada con scripts de inicialización | `sql/01_schema.sql` a `sql/07_roles.sql`, montados en `/docker-entrypoint-initdb.d` | Aceptación §0 y §2 | Cumplido |
| Volumen persistente | `docker-compose.yml` (volumen `pgdata`) | Aceptación §11 | Cumplido |
| API REST con operaciones CRUD que consuma la lógica de la base | `app/src/rutas/` (51 operaciones) | Aceptación §5 y §7 | Cumplido |
| Mínimo 2 funciones | `sql/02_functions.sql`: 21 (14 de negocio y 7 de seguridad) | Aceptación §2 | Cumplido |
| Mínimo 2 procedimientos almacenados con manejo de transacciones | `sql/03_procedures.sql`: 5 | Aceptación §7, §9 y §10 | Cumplido |
| Mínimo 2 vistas, al menos una que combine varias tablas | `sql/04_views.sql`: 13; la multitabla es `vw_cartera_vigente` | Aceptación §2 y §7 | Cumplido |
| Mínimo 2 triggers con propósito justificado | `sql/05_triggers.sql`: 22 triggers y 8 funciones de trigger | Aceptación §5, §8 y §9 | Cumplido |
| Scripts de carga inicial con datos representativos | `sql/06_seed.sql`, `sql/usuarios_demo.csv` | Aceptación §3 | Cumplido |
| Repositorio en GitHub o GitLab | https://github.com/Mateochang82/FIEL (público), rama `main`, un commit por hito | `git ls-remote origin main` coincide con el commit local | Cumplido |
| README que explique cómo levantar el proyecto | `README.md` | Repetición desde un clon limpio (ver `ESTADO.md`) | Cumplido |
| Estructura sugerida del repositorio | `docker-compose.yml`, `README.md`, `app/Dockerfile`, `app/src/`, `sql/01…06`, `docs/diagrama_er.png` | Listado de archivos | Cumplido |
| Documento breve, máximo 5 páginas, con problema, modelo ER, diccionario de datos, arquitectura y justificación de cada objeto | `docs/informe.pdf` (generado por `docs/generadores/informe.py`) | El generador falla si pasa de 5 páginas; Coherencia | Cumplido, falta un dato del equipo (nombres) |
| Presentación y demostración en vivo | `docs/presentacion.pptx`; `docs/Guion_5_ponentes_10_minutos.docx` | Coherencia | Cumplido, falta un dato del equipo (nombres y lecciones) |
| Todos los integrantes participan | Reparto en el guion y en las notas de la presentación | Lectura | Cumplido, falta un dato del equipo |
| Motor permitido | PostgreSQL 16.6 | Aceptación §1 | Cumplido |
| Motor NoSQL adicional, si está bien justificado | No se agregó; la razón está en `docs/GUIA_DE_ESTUDIO.md` §3 | Lectura | No aplica |

## B. Puntos del encargo

### 0. Preguntas iniciales

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Hacer las preguntas una sola vez, todas juntas | `ESTADO.md`, tabla «Pendientes del equipo» | Enviadas el 2026-12-01 | Cumplido |
| Nombre del sistema: propuestas al equipo; cambiable en un solo lugar | `app/marca.json` («Fiel», elegido por el equipo el 2026-12-01) | Coherencia | Cumplido |
| Qué es «ACM system» | No se usó: sin respuesta se diseñó un sistema propio | – | Pendiente del equipo |
| Enlace de la referencia de animación | No se usó: el movimiento se diseñó sin ella | – | Pendiente del equipo |
| 5 ponentes y unos 10 minutos, con constancia de la diferencia | `README.md`; guion; `ESTADO.md` | Lectura | Cumplido |
| Repositorio nuevo o rama del anterior | Repositorio nuevo: https://github.com/Mateochang82/FIEL | – | Cumplido |
| Fecha de entrega y sustentación | No se supuso | – | Pendiente del equipo |

### 1. Reglas de trabajo

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Trabajo por hitos, con commit y registro en ESTADO.md | `ESTADO.md`; `git log` | Lectura | Cumplido |
| Un solo lugar para cada cosa | `sql/`, `app/src/`, `app/web/`, `docs/`, `tests/` | Coherencia | Cumplido |
| Un solo diagrama ER, sin versiones distintas | `docs/diagrama_er.png` y su vista resumida salen del mismo código y la misma lectura | El generador falla si no coincide con la base | Cumplido |
| Automatización con reglas deterministas en PostgreSQL, sin IA ni agentes | `sql/02_functions.sql` a `sql/05_triggers.sql`; tabla `regla_riesgo` | Aceptación §7 | Cumplido |
| Funciona en local y sin internet | Fuente, íconos y Swagger UI dentro de `app/web/` | Web §7 (ningún recurso externo) | Cumplido |
| Explicado en español claro | `docs/` y comentarios del código | Lectura | Cumplido |

### 3. Tema y modelo

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| `cliente` con CRUD completo (crear, editar, eliminar o desactivar) | `app/src/rutas/clientes.py`; `app/web/js/plataforma/vistas/clientes.js` | Aceptación §5; Web §4 y §5 | Cumplido |
| `sector_economico`, `producto_credito`, `solicitud_credito` | `sql/01_schema.sql` | Aceptación §2 | Cumplido |
| `regla_riesgo` parametrizable (variable, operador, umbral, puntos) | `sql/01_schema.sql`; pantalla Reglas | Aceptación §5; Web §5 | Cumplido |
| `evaluacion_riesgo` con puntaje, nivel, decisión y detalle de reglas | `evaluacion_riesgo`, `evaluacion_detalle`, `vw_detalle_evaluacion` | Aceptación §7; Web §4 | Cumplido |
| `credito`, `cuota`, `pago` | `sql/01_schema.sql` (más `pago_cuota`) | Aceptación §7 | Cumplido |
| `alerta` de mora, sobreendeudamiento y cambios sospechosos | `sql/05_triggers.sql` | Aceptación §3 y §8 | Cumplido |
| `usuario`, `rol` con nivel numérico y `sesion` | Esquema `seguridad` | Aceptación §4 | Cumplido |
| `auditoria` con antes y después en JSON, fecha, usuario de la aplicación y usuario de la base | `seguridad.auditoria`; `seguridad.trg_fn_auditar` | Aceptación §5 | Cumplido |
| `fn_puntaje_riesgo`, `fn_nivel_riesgo`, `fn_dias_mora`, `fn_capacidad_pago` | `sql/02_functions.sql` | Aceptación §7 y §8 | Cumplido |
| `sp_evaluar_solicitud`, `sp_desembolsar_credito`, `sp_registrar_pago`; si algo falla se deshace todo | `sql/03_procedures.sql` | Aceptación §7 y §9 | Cumplido |
| Trigger de auditoría genérico | `seguridad.trg_fn_auditar` en 12 tablas | Aceptación §5 | Cumplido |
| Trigger que genera alerta por mora o endeudamiento | `trg_cuota_mora`, `trg_credito_endeudamiento` | Aceptación §3 y §8 | Cumplido |
| Trigger que impide cambiar una evaluación cerrada | `trg_evaluacion_cerrada`, `trg_detalle_cerrado` | Aceptación §9 | Cumplido |
| `vw_cartera_vigente`, `vw_solicitudes_pendientes`, `vw_mora_por_rango`, `vw_resumen_riesgo` | `sql/04_views.sql` | Aceptación §7 y §8 | Cumplido |
| Concurrencia: dos evaluaciones o desembolsos simultáneos no se duplican | `FOR UPDATE` en los procedimientos; `UNIQUE`; índice único parcial | Aceptación §10 (10 peticiones simultáneas) | Cumplido |
| Seed con perfiles distintos, solicitudes en cada estado, crédito al día, en mora y pagado | `sql/06_seed.sql` | Aceptación §3 | Cumplido |
| Cada objeto participa en un flujo visible en web, API y base | `docs/OBJETOS_DE_LA_BASE.md` («Dónde se ve») | Coherencia | Cumplido |
| Funciones de negocio contadas aparte de las de trigger y seguridad | 14 de negocio, 7 de seguridad y 8 de trigger | Aceptación §2 | Cumplido |

### 4. Tecnología

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| PostgreSQL 16 justificado con lo que el proyecto usa | `docs/GUIA_DE_ESTUDIO.md` §3 | Aceptación §1 | Cumplido |
| Por qué relacional y no NoSQL | `docs/GUIA_DE_ESTUDIO.md` §3; `docs/PREGUNTAS.md` | Lectura | Cumplido |
| Python 3.12, FastAPI, Uvicorn, psycopg 3, consultas parametrizadas, una transacción por petición | `app/src/db.py` | Aceptación §9 (rollback) | Cumplido |
| Swagger en `/docs` servido localmente | `app/web/docs.html`; `app/web/vendor/swagger-ui-5.36.0/` | Aceptación §4; Web §6 | Cumplido |
| Frontend sin framework y sin CDN; librerías y fuentes dentro del proyecto | `app/web/` | Web §7 | Cumplido |
| Docker y Docker Compose | `docker-compose.yml` | Aceptación §1 | Cumplido |
| Documentos con generadores reproducibles; entorno virtual y `docs/requirements.txt` | `docs/generar.py`; `docs/generadores/`; `docs/requirements.txt` | Ejecución registrada en `ESTADO.md` | Cumplido |

### 5. Seguridad

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Inicio de sesión obligatorio; la portada es pública y la plataforma no | `app/src/main.py` (`/plataforma`) | Aceptación §4; Web §2 | Cumplido |
| Cierre de sesión | `seguridad.fn_cerrar_sesion` | Aceptación §4; Web §2 | Cumplido |
| Claves solo como hash bcrypt, con pgcrypto en un esquema aparte | `seguridad.fn_crear_usuario`; esquema `extensiones` | Aceptación §2 y §3 | Cumplido |
| Sesiones con token aleatorio; la base guarda solo el SHA-256; vencimiento de 8 horas | `seguridad.fn_iniciar_sesion`; tabla `seguridad.sesion` | Aceptación §4 | Cumplido |
| Niveles por rol (analista 1, aprobador 2, admin 3) | `seguridad.rol` | Aceptación §4 (16 combinaciones) | Cumplido |
| La base decide: `fn_usuario_de_sesion(token, nivel)` con SQLSTATE propios | `sql/02_functions.sql` (RC401 y RC403) | Aceptación §4 | Cumplido |
| La interfaz esconde lo que el rol no puede usar y bloquea las rutas | `app/web/js/plataforma/principal.js` | Web §3 | Cumplido |
| Usuarios de demostración con claves en un solo archivo | `sql/usuarios_demo.csv` | Lo leen el seed, las dos pruebas y los scripts | Cumplido |
| Usuarios que no se borran: se desactivan | `seguridad.trg_fn_usuario_proteger`; sin permiso `DELETE` para la API | Aceptación §4; Web §5 | Cumplido |
| Cada operación importante guarda qué usuario la hizo | Columnas `id_usuario_…`; `auditoria.id_usuario` | Aceptación §5 | Cumplido |
| Rol de la API sin superusuario, sin leer `clave_hash` ni `sesion`, sin tocar la auditoría | `sql/07_roles.sql` | Aceptación §4 (12 operaciones denegadas) | Cumplido |
| CSP estricta | `app/src/main.py` | Aceptación §4; Web §7 | Cumplido |
| Puerto de la base no publicado | `docker-compose.yml` | Aceptación §1 | Cumplido |
| Además: bloqueo por intentos fallidos y segregación de funciones | `seguridad.fn_iniciar_sesion`; `sp_decidir_solicitud` | Aceptación §4 y §7 | Cumplido |

### 6. Agregar, ver en la base, eliminar, ver en la base

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Desde la web, para cliente, regla y usuario | Pantallas Clientes, Reglas y Usuarios | Web §5 | Cumplido |
| Desde la API con PowerShell | `docs/CHULETA_TERMINAL.md` §7; `scripts/demo_crud.ps1` | Ejecutados (ver `ESTADO.md`) | Cumplido |
| Desde la API con curl | `docs/CHULETA_TERMINAL.md` §8; `scripts/demo_crud.sh` | Ejecutado (ver `ESTADO.md`) | Cumplido |
| En la base con psql: SELECT antes y después, y la fila de auditoría | Los dos scripts; bloque «Ver esto mismo en la base» de la web | Aceptación §5 | Cumplido |
| Caso en que la base impide eliminar (clave foránea RESTRICT), en la web y en psql | Aviso de la web; `demo_crud` paso D | Aceptación §6; Web §5 | Cumplido |
| `scripts/demo_crud.ps1` y su equivalente `.sh` | `scripts/` | Ejecutados | Cumplido |

### 7. Contenedores y entorno local

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Cuántos contenedores, por qué cada uno y dónde están | `docs/GUIA_DE_ESTUDIO.md` §2; `docs/PREGUNTAS.md` | Lectura | Cumplido |
| Imagen fijada, scripts montados, volumen, red, healthchecks, `depends_on`, `restart`, zona horaria, solo el puerto de la app | `docker-compose.yml` | Aceptación §1 | Cumplido |
| Credenciales de demostración y plantilla `.env.example`; solo aplican al crear el volumen | `docker-compose.yml`; `.env.example` | Lectura | Cumplido |
| `docker inspect` y la versión que muestra solo las variables | `docs/CHULETA_TERMINAL.md` §2 | Ejecutado | Cumplido |
| `ps`, `logs`, `stop`, `start`, `exec`; Docker Desktop; qué pasa con los datos | `docs/CHULETA_TERMINAL.md` §1 | Aceptación §11 | Cumplido |
| Local, GitHub y nube | `README.md`; `docs/GUIA_DE_ESTUDIO.md` §2 | Lectura | Cumplido |
| Publicar en la nube solo si el equipo lo pide; no tocar otros proyectos | El equipo lo pidió el 2026-12-01: proyecto nuevo `fiel` en Railway (`despliegue/railway/README.md`). Los otros proyectos de la cuenta no se tocaron | Prueba del sitio publicado: 15 de 15 (`ESTADO.md`, hito 10) | Cumplido |
| Comando para volver a los datos iniciales, con advertencia | `README.md`; `docs/CHULETA_TERMINAL.md` §1 | Aceptación §0 | Cumplido |
| `scripts/abrir_todo.ps1` | `scripts/abrir_todo.ps1` | Solo con `-Simular` | Probado solo en modo simulado |

### 8 a 10. Mapa, diseño y objetos del esquema

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Mapa de carpetas y tabla pantalla, botón, ruta, objeto, tabla | `README.md`; `docs/GUIA_DE_ESTUDIO.md` §7 | Coherencia | Cumplido |
| Portada y plataforma con nombre, paleta y tipografía nuevos | `app/web/`; decisiones en `ESTADO.md`, hito 9 (formulario preimpreso) | Web §1 y §6 (capturas) | Cumplido |
| Transiciones, entradas escalonadas, scroll, cifras y gráficas animadas, microinteracciones, estados de carga | `app/web/css/`, `app/web/js/` | Web §1 | Cumplido sin la referencia del equipo |
| Respeta `prefers-reduced-motion` | `app/web/css/base.css`; `guilloche.js` | Web §1 | Cumplido |
| Indicadores de cartera y mora; semáforo de riesgo | Pantalla Tablero | Web §6 | Cumplido |
| Detalle de la evaluación con reglas y puntos | Pantalla Solicitud | Web §4 | Cumplido |
| Bitácora de auditoría | Pantalla Auditoría | Web §5 | Cumplido |
| Vista «Sistema» con los objetos del esquema en vivo | Pantalla Sistema; `vw_objetos_esquema` | Aceptación §11; Web §6 | Cumplido |
| Responsive a 390, 1024 y 1440 px | `app/web/css/` | Web §1 y §6 (sin desborde horizontal) | Cumplido |
| Accesible | Foco visible, navegación con teclado, etiquetas en formularios, movimiento reducido | Web §1 (teclado y movimiento). No se hizo una auditoría formal con herramienta | Cumplido en lo comprobado |
| Sin errores de consola y sin recursos externos | – | Web §7 | Cumplido |
| Video de bienvenida | No se reutilizó el anterior; la portada no tiene video | – | Pendiente del equipo |
| Comando de psql para cada tipo de objeto | `docs/CHULETA_TERMINAL.md` §4 | Ejecutados | Cumplido |
| `scripts/objetos.sql` | `scripts/objetos.sql` | Ejecutado: 438 líneas, sin errores | Cumplido |
| Cada objeto con qué hace, por qué existe y en qué flujo se ve | `docs/OBJETOS_DE_LA_BASE.md` | El generador falla si falta alguno | Cumplido |

### 11. Pruebas

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Prueba de aceptación en un proyecto Compose aislado, con volumen nuevo | `tests/acceptance.py` | 163 de 163 | Cumplido |
| Salud, esquema, seed, seguridad, CRUD, flujo completo, auditoría, borrado protegido, rollback, concurrencia y persistencia | `tests/acceptance.py` §1 a §11 | Informe en `tests/resultados/` | Cumplido |
| Recorrido web con Playwright: tres anchos, ingreso y cierre de sesión, cada rol, sin errores de consola | `tests/web/recorrido.cjs` | 57 de 57 | Cumplido |
| Repetición desde un clon limpio | Ver `ESTADO.md`, hito 8 | Aceptación ejecutada desde el clon | Cumplido |
| Resultados guardados y resumen en ESTADO.md | `tests/resultados/`; `ESTADO.md` | – | Cumplido |

### 12. Documentación

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Guía de estudio y su versión en Word | `docs/GUIA_DE_ESTUDIO.md`; `docs/Guia_de_estudio.docx` | Coherencia | Cumplido |
| Chuleta de terminal | `docs/CHULETA_TERMINAL.md` | Comandos ejecutados | Cumplido |
| Diagrama ER generado desde la base, con el script, y diagrama de arquitectura | `docs/diagrama_er.png`; `docs/arquitectura.png`; `docs/generadores/` | Generación registrada | Cumplido |
| Informe de máximo 5 páginas | `docs/informe.pdf` | 5 páginas | Cumplido, falta un dato del equipo |
| Presentación coherente con la demo y con 5 ponentes | `docs/presentacion.pptx` | Coherencia | Cumplido, falta un dato del equipo |
| Manual de uso en Word, con capturas reales | `docs/Manual_de_uso.docx` | Capturas del recorrido web | Cumplido |
| Guion en Word para 5 ponentes y unos 10 minutos, con dos columnas, dos roles, frases de paso y plan B | `docs/Guion_5_ponentes_10_minutos.docx` | Lectura | Cumplido, falta un dato del equipo y el ensayo cronometrado |
| Preguntas y respuestas | `docs/PREGUNTAS.md` | Coherencia | Cumplido |
| README con arranque, usuarios, mapa, apertura y acceso al repositorio | `README.md` | Clon limpio | Cumplido |

### 13. Correcciones hechas a otros grupos

| Pregunta | Dónde está la respuesta | Cómo se demuestra | Estado |
|----------|-------------------------|-------------------|--------|
| Cuántos contenedores, por qué y dónde | `docs/PREGUNTAS.md` | `docker compose ps` | Cumplido |
| Qué base de datos y por qué; relacional; por qué no NoSQL | `docs/PREGUNTAS.md`; guía §3 | `SELECT version();` | Cumplido |
| Qué backend y frontend, y dónde están | `docs/PREGUNTAS.md`; `README.md` | Mapa de carpetas | Cumplido |
| Login, logout, sesiones y seguridad | `docs/PREGUNTAS.md`; guía §6 | Web y `SELECT … FROM sesion` | Cumplido |
| Agregar, revisar en la base, eliminar, revisar en la base | Guía §11; `scripts/demo_crud.ps1` | En vivo | Cumplido |
| Objetos del esquema en la base | `docs/CHULETA_TERMINAL.md` §4; `scripts/objetos.sql` | psql y pantalla Sistema | Cumplido |
| Inspeccionar el contenedor de la base; el motor es PostgreSQL, no MySQL | `docs/CHULETA_TERMINAL.md` §2 | `docker inspect` | Cumplido |
| Dónde quedan los usuarios y las contraseñas cifradas | `docs/PREGUNTAS.md` | `SELECT … clave_hash FROM usuario` | Cumplido |
| Prender y apagar contenedores desde Docker Desktop y la terminal | `docs/CHULETA_TERMINAL.md` §1 | En vivo | Cumplido |
| Diagrama entidad-relación actualizado | `docs/diagrama_er.png` | Se genera desde la base | Cumplido |

### 14 a 16. Problemas conocidos, proyecto anterior y cierre

| Punto | Dónde está | Prueba | Estado |
|-------|------------|--------|--------|
| Docker Desktop que no arranca: solución documentada, nunca «Reset to factory defaults» | `README.md`; `docs/CHULETA_TERMINAL.md` §10; `scripts/abrir_todo.ps1` | Lectura | Cumplido |
| Saltos de línea: `.gitattributes` con LF y comprobación | `.gitattributes` | `grep -lU $'\r' sql/*` da 0; clon limpio | Cumplido |
| Rutas en Git Bash (`MSYS_NO_PATHCONV=1`) | `docs/CHULETA_TERMINAL.md` §4 | Ejecutado | Cumplido |
| Los scripts de inicialización no se repiten en una base creada | `README.md`; guía §2 | – | Cumplido |
| Extensiones en su propio esquema | Esquema `extensiones` | Aceptación §2 | Cumplido |
| Del proyecto anterior solo se tomaron patrones; no su nombre, diseño ni contenido | Código nuevo | Lectura | Cumplido |
| Matriz requisito, archivo, prueba, estado | Este archivo | – | Cumplido |
| Coherencia de nombres entre SQL, API, web, diagrama, informe, presentación y Word | `tests/coherencia.py` | Ver `ESTADO.md`, hito 8 | Cumplido |
| GitHub tiene el último commit | `origin/main` | `git ls-remote origin main` coincide con `git rev-parse HEAD` | Cumplido |

## C. Pendientes concretos del equipo

1. Responder las preguntas que siguen abiertas al comienzo de `ESTADO.md`.
2. Decidir si se cambian las claves de demostración en la copia de la nube: el repositorio es público y las trae en `sql/usuarios_demo.csv` (ver `despliegue/railway/README.md`).
3. Escribir los nombres de los integrantes en `docs/generadores/base.py` (lista `PONENTES`) y regenerar con `docs/generar.py`.
4. Escribir las lecciones aprendidas en la última diapositiva.
5. Ejecutar una vez `.\scripts\abrir_todo.ps1` sin `-Simular`.
6. Hacer un ensayo cronometrado con el guion.
7. Decidir si habrá video de bienvenida.
