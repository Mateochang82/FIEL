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
