# ESTADO del proyecto

Bitácora de trabajo por hitos. Cada hito anota **qué se ejecutó, qué resultado se vio, qué bloqueo hubo y cuál es el siguiente paso**. Lo más reciente va arriba. Aquí no se escribe nada que no se haya ejecutado de verdad.

- **Proyecto:** Proyecto Final de Bases de Datos, curso 2424, Universidad del Norte.
- **Tema:** automatización de la gestión de riesgo crediticio para empresas.
- **Carpeta local:** `D:\Mateo\UNINORTE2026-2\BASE_DE_DATOS\proyecto-final-riesgo-crediticio`
- **Nombre del producto:** pendiente de respuesta del equipo. Nombre de trabajo: «Umbral» (se cambia en un solo lugar: `app/marca.json`).
- **Repositorio remoto:** pendiente (lo crea el equipo en GitHub y entrega la URL).

## Pendientes del equipo (preguntas de la sección 0, enviadas el 2026-12-01)

| # | Pregunta | Estado |
|---|----------|--------|
| 1 | Nombre del sistema (propuestas: Umbral, Rasero, Criba) | Sin respuesta |
| 2 | Qué es «ACM system» (enlace o descripción) | Sin respuesta |
| 3 | Enlace de la referencia de animación «MC Trading Edge» | Sin respuesta |
| 4 | Nombres de los 5 integrantes y orden de exposición | Sin respuesta |
| 5 | Repositorio nuevo o rama del anterior; URL; privado o público | Sin respuesta |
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

## Hito 1 · Base de datos completa y comprobada con psql (2026-12-01, 18:35)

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
