# Guía de estudio de Fiel

Esta guía explica el sistema completo para la sustentación. Está escrita para leerla con el proyecto encendido al lado: cada afirmación se puede comprobar en la web, en la API o en `psql`. Los comandos están en `docs/CHULETA_TERMINAL.md` y las respuestas cortas en `docs/PREGUNTAS.md`.

Si solo hay tiempo para una idea, es esta: **la lógica vive en la base de datos, no en la aplicación.** La aplicación recibe la petición, le pregunta a la base quién es el usuario y qué puede hacer, llama a una función o a un procedimiento y devuelve lo que la base respondió.

## 1. El problema

Una empresa que presta dinero necesita decidir rápido y siempre con el mismo criterio. Cuando la decisión depende de quién atiende, aparecen tres problemas: dos solicitudes iguales reciben respuestas distintas, nadie puede explicar después por qué se aprobó un crédito y la mora se descubre tarde.

Fiel resuelve eso con seis pasos, y en cada uno actúa un objeto de la base:

| Paso | Qué pasa | Objeto de la base |
|------|----------|-------------------|
| 1. Radicar | Se registra la solicitud de un cliente para un producto | Trigger `trg_solicitud_validar` |
| 2. Evaluar | Las reglas de riesgo suman puntos y dan un puntaje | Procedimiento `sp_evaluar_solicitud` |
| 3. Decidir | Riesgo bajo se aprueba, alto se rechaza, medio lo decide una persona | Procedimiento `sp_decidir_solicitud` |
| 4. Desembolsar | Se crea el crédito con su plan de cuotas | Procedimiento `sp_desembolsar_credito` |
| 5. Cobrar | Cada pago se reparte entre las cuotas | Procedimiento `sp_registrar_pago` |
| 6. Vigilar | El corte de mora marca cuotas vencidas y la base crea alertas | Procedimiento `sp_actualizar_mora` y trigger `trg_cuota_mora` |

**Alcance.** El sistema cubre el ciclo de un crédito desde la solicitud hasta el último pago. No calcula intereses de mora, no se conecta con centrales de riesgo ni con bancos, y los datos de los clientes son ficticios.

**Por qué «automatización construida».** No hay inteligencia artificial ni agentes. Las reglas son deterministas: con los mismos datos, la base da siempre el mismo puntaje. Y son datos, no código: están en la tabla `regla_riesgo` y un administrador las cambia desde la web.

## 2. Arquitectura: dos contenedores

El diagrama está en `docs/arquitectura.png`.

| Contenedor | Imagen | Qué hace | Por qué existe |
|------------|--------|----------|----------------|
| `creditos-db-1` (servicio `db`) | `postgres:16.6-alpine`, imagen oficial con la versión fija | Guarda los datos y toda la lógica: tablas, funciones, procedimientos, vistas y triggers | La guía pide un contenedor de base de datos separado. Así la base se puede reemplazar, respaldar o inspeccionar sin tocar la aplicación |
| `creditos-app-1` (servicio `app`) | Construida con `app/Dockerfile` sobre `python:3.12-slim` | Sirve la API REST y la página web en el puerto 8000 | Es lo único que el navegador puede ver. Nadie llega a la base sin pasar por aquí |

**Dónde están.** En este computador, dentro de Docker Desktop. Se ven en la pestaña Containers, agrupados bajo el proyecto `creditos`, o con `docker compose ps`.

**Cómo se comunican.** Docker Compose crea una red interna (`creditos_backend`). Dentro de esa red, el contenedor `app` encuentra a la base por el nombre del servicio: se conecta al host `db`, puerto 5432. Ese nombre solo existe dentro de la red.

**Qué puertos se publican.** Solo uno: el 8000 del contenedor `app`, y únicamente hacia `127.0.0.1` (este computador). El puerto 5432 de la base **no se publica**: desde Windows no se puede abrir una conexión a PostgreSQL; hay que entrar al contenedor con `docker compose exec`.

**Dónde quedan los datos.** En un volumen de Docker llamado `creditos_pgdata`, montado en `/var/lib/postgresql/data`. El volumen no es parte del contenedor: si el contenedor se apaga, se elimina o se vuelve a crear, los datos siguen ahí. Solo se pierden con `docker compose down -v`.

**Cómo se carga la base.** La carpeta `sql/` está montada en `/docker-entrypoint-initdb.d`. La imagen oficial de PostgreSQL ejecuta esos archivos en orden alfabético **una sola vez**, cuando el volumen está vacío. Por eso un cambio en `sql/` no se ve hasta recrear el volumen.

**Otros detalles que conviene saber.**

- `healthcheck`: Docker pregunta cada pocos segundos si cada contenedor está sano. El de la base usa `pg_isready`; el de la aplicación llama a `/health`, que solo responde 200 si logra consultar la base.
- `depends_on: service_healthy`: la aplicación no arranca hasta que la base está sana.
- `restart: unless-stopped`: si un contenedor se cae, Docker lo levanta de nuevo.
- Zona horaria `America/Bogota` en los dos contenedores.
- Las credenciales de `docker-compose.yml` son de demostración y **solo se aplican al crear el volumen**. Cambiarlas después no cambia las claves de una base que ya existe.

**Local, GitHub y nube.** Local es este computador: aquí están los contenedores y los datos. GitHub guarda solo el código. Cada integrante que clone el repositorio y lo levante tiene su propia base, con los datos iniciales. Además hay una copia publicada en Railway para practicar (el enlace está en el `README.md`): tiene su propia base, separada de la de cada computador. El proyecto funciona igual en local y sin internet.

## 3. Tecnología y por qué

### Base de datos: PostgreSQL 16, relacional

No se llama MySQL: es **PostgreSQL**. Se eligió por cosas que el proyecto usa de verdad:

| Lo que usa el proyecto | Dónde verlo |
|------------------------|-------------|
| Claves foráneas, `CHECK` y `UNIQUE`: reglas que no se pueden romper | `\d cliente`, `\d solicitud_credito` |
| Transacciones ACID y bloqueo de fila con `SELECT ... FOR UPDATE` | `sql/03_procedures.sql` |
| `CREATE PROCEDURE` y `CALL` con parámetros `INOUT` | `CALL sp_evaluar_solicitud(8, 2);` |
| Errores con código propio (`SQLSTATE` RC401, RC403, RC404, RC409, RC422) | `USING ERRCODE` en funciones y procedimientos |
| Índices únicos parciales (MySQL no los tiene) | `ux_solicitud_en_tramite`, `ux_alerta_mora_abierta` |
| Roles con permisos mínimos y permisos por columna | `sql/07_roles.sql`, `\dp seguridad.usuario` |
| Funciones `SECURITY DEFINER` | `seguridad.fn_iniciar_sesion` |
| `pgcrypto` para bcrypt y bytes aleatorios | `\dx` |
| `JSONB` para guardar el antes y el después en la auditoría | `seguridad.auditoria` |
| `TIMESTAMPTZ`: fechas con zona horaria | Todas las columnas de fecha y hora |
| Software libre con imagen oficial liviana para Docker | `postgres:16.6-alpine` |

### Por qué relacional y no NoSQL

Los datos de un crédito tienen relaciones fijas y reglas que nunca se pueden romper: una cuota pertenece a un crédito, un crédito a una solicitud y una solicitud a un cliente. Un pago y su reparto entre cuotas deben guardarse juntos o no guardarse. Eso es exactamente lo que da un motor relacional: claves foráneas, restricciones y transacciones.

Un motor NoSQL de documentos sirve cuando la forma de los datos cambia mucho o cuando importa más escalar que garantizar consistencia. Aquí pasa lo contrario: la forma es estable y la consistencia es obligatoria. La guía valora un motor NoSQL adicional solo si está bien justificado; en este proyecto no habría sido una decisión justificada, así que no se agregó. Lo único con forma variable es el antes y el después de la auditoría, y PostgreSQL lo resuelve con una columna `JSONB` sin salir del motor.

### Backend y frontend

- **Backend:** Python 3.12 con FastAPI y Uvicorn. Se conecta a la base con psycopg 3, siempre con consultas parametrizadas (los valores viajan aparte del texto SQL) y una transacción por petición. Está en `app/src/`.
- **Frontend:** HTML, CSS y JavaScript con módulos, sin framework y sin CDN. La fuente, los íconos y Swagger UI están dentro del proyecto. Está en `app/web/` y lo sirve el mismo contenedor `app`.
- **Documentación de la API:** Swagger en `/docs`, servido con archivos locales. Funciona sin internet.

## 4. El modelo de datos

El diagrama completo está en `docs/diagrama_er.png` y se genera desde la base en vivo. El diccionario con cada columna está en `docs/DICCIONARIO_DE_DATOS.md`.

Son **17 tablas** en tres esquemas:

| Esquema | Para qué | Tablas |
|---------|----------|--------|
| `public` | El negocio | 13 |
| `seguridad` | Acceso y trazabilidad | 4 |
| `extensiones` | `pgcrypto`, separado para no mezclar sus funciones con las del negocio | 0 |

### Las tablas y por qué existe cada una

| Tabla | Qué guarda | Por qué existe |
|-------|------------|----------------|
| `sector_economico` | Sectores y su nivel de riesgo (1 a 5) | Para no repetir el nombre y el riesgo del sector en cada cliente |
| `cliente` | Personas y empresas que piden crédito | Es el sujeto de todo lo demás |
| `producto_credito` | Líneas de crédito con tasa, plazo y montos | Las condiciones son del producto, no de cada solicitud |
| `solicitud_credito` | Cada solicitud de un cliente para un producto | Es el expediente que se evalúa y se decide |
| `regla_riesgo` | Reglas: variable, operador, umbral y puntos | Las reglas son datos que el administrador puede cambiar |
| `parametro` | Umbrales generales (cortes de nivel, tope de endeudamiento, duración de la sesión) | Para cambiarlos sin tocar el código |
| `evaluacion_riesgo` | Puntaje, nivel y decisión de cada solicitud | Deja constancia de la decisión |
| `evaluacion_detalle` | Una fila por regla revisada en cada evaluación | Resuelve la relación de muchos a muchos entre evaluación y regla, y explica el puntaje |
| `credito` | Créditos desembolsados | Nace de una solicitud aprobada |
| `cuota` | Plan de pagos de cada crédito | Un crédito tiene muchas cuotas |
| `pago` | Dinero recibido | Un crédito recibe muchos pagos |
| `pago_cuota` | Cuánto de cada pago se aplicó a cada cuota | Resuelve la relación de muchos a muchos entre pago y cuota |
| `alerta` | Avisos de mora, sobreendeudamiento y cambios sospechosos | Las crean los triggers, no las personas |
| `seguridad.rol` | Roles y su nivel numérico | Define qué puede hacer cada usuario |
| `seguridad.usuario` | Quién opera el sistema, con su clave cifrada | Para saber quién hizo cada cosa |
| `seguridad.sesion` | Sesiones abiertas (solo la huella del token) | Para validar cada petición |
| `seguridad.auditoria` | Cada cambio, con el antes y el después | Trazabilidad |

### Tercera forma normal, con ejemplos del sistema

- **Primera forma normal:** cada columna guarda un solo valor y no hay grupos repetidos. Las cuotas de un crédito no son columnas `cuota1`, `cuota2`…; son filas de la tabla `cuota`. Las reglas que aplicaron en una evaluación no están en un texto separado por comas; son filas de `evaluacion_detalle`.
- **Segunda forma normal:** en las tablas con clave compuesta, todo depende de la clave completa. En `pago_cuota` la clave es (`id_pago`, `id_cuota`) y `valor_aplicado` depende de las dos: es lo que ese pago aportó a esa cuota. La fecha del pago no está ahí, porque depende solo del pago: está en `pago`.
- **Tercera forma normal:** ninguna columna depende de otra que no sea clave. El cliente guarda `id_sector`, no el nombre ni el riesgo del sector: esos dependen del sector y están en `sector_economico`. La solicitud guarda `id_producto`, no la tasa.

### Lo que se calcula no se guarda

Guardar algo que se puede calcular es repetirlo, y lo repetido termina desactualizado. Por eso varias cosas no son columnas:

| Dato | Cómo se obtiene |
|------|-----------------|
| Días de mora de un crédito | `fn_dias_mora(id_credito)` |
| Saldo de capital de un crédito | `fn_saldo_credito(id_credito)` |
| Si un crédito está al día o en mora | Vista `vw_creditos`, columna `situacion` |
| Antigüedad del cliente | Se calcula con `fecha_inicio_actividad` |
| Si una regla aplicó y cuántos puntos sumó | Vista `vw_detalle_evaluacion` |
| Decisión automática de un nivel de riesgo | `fn_decision_por_nivel(nivel)` |
| Si una alerta está abierta | `cerrada_en IS NULL` |
| Monto y plazo de un crédito | Son los de su solicitud; se leen con un JOIN |

### Lo que sí se guarda aunque parezca calculable

Hay cuatro datos que se guardan a propósito. No rompen la tercera forma normal porque son **hechos históricos**: describen lo que pasó ese día, y lo que los produjo puede cambiar después. Es el mismo caso del precio en una factura.

| Dato guardado | Por qué |
|---------------|---------|
| `evaluacion_riesgo.puntaje` y `nivel` | Las reglas y los cortes pueden cambiar mañana; la evaluación de hoy debe quedar como fue. Un trigger impide modificarlos |
| `evaluacion_detalle.operador`, `umbral` y `puntos` | Es la regla tal como estaba el día de la evaluación |
| `credito.tasa_mensual` | Es la tasa pactada; la tasa del producto puede cambiar después |
| `cuota.estado` | `VENCIDA` es un hecho: el corte de mora la marcó y eso disparó la alerta |

## 5. Los objetos de la base

La lista completa, con la descripción de cada uno, está en `docs/OBJETOS_DE_LA_BASE.md` y se ve en vivo en la pantalla Sistema de la web. Aquí están los que hay que saber explicar.

### Funciones de negocio (14)

Una función recibe datos, calcula y **devuelve un valor**. Se usa dentro de un `SELECT`.

| Función | Qué devuelve | Dónde se ve |
|---------|--------------|-------------|
| `fn_puntaje_riesgo(id_solicitud)` | El puntaje: suma de los puntos de las reglas que se cumplen | Pantalla Solicitud; `sp_evaluar_solicitud` |
| `fn_nivel_riesgo(puntaje)` | BAJO, MEDIO o ALTO, según los cortes de `parametro` | Evaluación; pantalla Reglas |
| `fn_reglas_aplicadas(id_solicitud)` | Una fila por regla: valor observado, si aplica y puntos | Tabla de reglas de la pantalla Solicitud |
| `fn_valor_variable(id_solicitud, variable)` | El valor de una variable de riesgo para esa solicitud | Columna «Valor del cliente» |
| `fn_cumple_regla(valor, operador, umbral)` | Verdadero o falso | Columna «Aplica» |
| `fn_decision_por_nivel(nivel)` | APROBADA, EN_REVISION o RECHAZADA | Sello de la evaluación |
| `fn_capacidad_pago(id_cliente)` | Ingresos menos gastos menos cuotas vigentes | Pantalla Cliente |
| `fn_endeudamiento(id_cliente)` | Porcentaje de los ingresos comprometido en cuotas | Pantalla Cliente; alerta de sobreendeudamiento |
| `fn_compromiso_mensual(id_cliente)` | Suma de las cuotas de los créditos vigentes | Pantalla Cliente |
| `fn_dias_mora(id_credito, fecha_corte)` | Días desde la cuota impaga más antigua | Cartera; tablero |
| `fn_saldo_credito(id_credito)` | Capital que falta por pagar | Cartera; tablero |
| `fn_cuota_mensual(monto, tasa, plazo)` | La cuota fija (sistema francés) | Solicitud; plan de pagos |
| `fn_parametro(clave)` | El valor de un parámetro | Lo usan otras funciones y los triggers |
| `fn_pesos(valor)` | El valor como texto de dinero (`$ 1.234.567`) | Mensajes de error y de alerta |

Probar en `psql`: `SELECT fn_puntaje_riesgo(10), fn_nivel_riesgo(fn_puntaje_riesgo(10));` devuelve 115 y ALTO con los datos iniciales.

### Funciones de seguridad (7)

Están en el esquema `seguridad`: `fn_iniciar_sesion`, `fn_usuario_de_sesion`, `fn_cerrar_sesion`, `fn_crear_usuario`, `fn_cambiar_clave`, `fn_hash_token` y `fn_validar_clave`. Se explican en la sección 6.

### Procedimientos almacenados (5)

Un procedimiento **hace cosas**: modifica varias tablas en un orden. Se ejecuta con `CALL`. Todos son «todo o nada»: si un paso falla, se deshace lo que el procedimiento alcanzó a hacer.

| Procedimiento | Qué hace, paso a paso |
|---------------|-----------------------|
| `sp_evaluar_solicitud` | Bloquea la solicitud; comprueba que esté RADICADA; calcula puntaje, nivel y decisión con las funciones; guarda la evaluación y su detalle; comprueba que el puntaje sea la suma del detalle; cierra la evaluación si la decisión es automática; cambia el estado de la solicitud |
| `sp_decidir_solicitud` | Bloquea la solicitud; comprueba que esté EN_REVISION; exige una justificación; impide que decida quien la radicó; cierra la evaluación con el usuario y la razón; cambia el estado |
| `sp_desembolsar_credito` | Bloquea la solicitud; comprueba que esté APROBADA; crea el crédito con la tasa del producto; genera todas las cuotas; deja la solicitud DESEMBOLSADA |
| `sp_registrar_pago` | Bloquea el crédito; registra el pago; lo reparte entre las cuotas más antiguas; marca las cuotas cubiertas; si sobra dinero, lanza un error y se deshace todo; si no quedan cuotas, deja el crédito PAGADO |
| `sp_actualizar_mora` | Marca como VENCIDA cada cuota pendiente con fecha anterior al corte; el trigger crea las alertas |

### Vistas (13)

Una vista es una consulta guardada con nombre. No duplica datos: cada vez que se consulta, lee las tablas.

| Vista | Qué muestra | Tablas que une |
|-------|-------------|----------------|
| `vw_cartera_vigente` | Créditos sin terminar de pagar, con cliente, saldo y días de mora | credito, solicitud_credito, cliente, producto_credito, cuota, usuario |
| `vw_creditos` | Lo mismo, incluyendo los ya pagados | Las mismas |
| `vw_solicitudes` | Solicitudes con cliente, producto, evaluación y crédito | solicitud_credito, cliente, producto_credito, evaluacion_riesgo, credito, usuario |
| `vw_solicitudes_pendientes` | Las que esperan una acción y cuál es el siguiente paso | Se apoya en `vw_solicitudes` |
| `vw_mora_por_rango` | Cartera agrupada por días de atraso | Se apoya en `vw_cartera_vigente` |
| `vw_resumen_riesgo` | Evaluaciones por nivel | evaluacion_riesgo |
| `vw_detalle_evaluacion` | Regla por regla, con si aplicó y sus puntos | evaluacion_detalle, evaluacion_riesgo, regla_riesgo |
| `vw_alertas` | Alertas con el cliente y el crédito | alerta, cuota, credito, solicitud_credito, cliente, usuario |
| `vw_indicadores` | Las cifras del tablero en una fila | Varias |
| `vw_objetos_esquema` | Inventario de la base | Catálogo de PostgreSQL |
| `vw_diccionario_datos` | Cada columna con tipo, claves y descripción | Catálogo de PostgreSQL |
| `vw_filas_por_tabla` | Número de filas de cada tabla | Las 17 |
| `seguridad.vw_auditoria` | Bitácora con el nombre del usuario | auditoria, usuario |

La vista multitabla que pide la guía es `vw_cartera_vigente`.

### Triggers (22 triggers, 8 funciones de trigger)

Un trigger es código que la base ejecuta **sola** cuando una tabla cambia. Sirve para lo que no puede depender de que la aplicación se acuerde de hacerlo.

| Función de trigger | Cuándo se dispara | Qué hace | Por qué un trigger |
|--------------------|-------------------|----------|--------------------|
| `seguridad.trg_fn_auditar` | Después de INSERT, UPDATE o DELETE en 12 tablas | Guarda en `auditoria` la fila de antes y la de después, el usuario y el rol de la base | La auditoría debe registrarse aunque el cambio se haga directo en `psql` |
| `seguridad.trg_fn_auditoria_inmutable` | Antes de UPDATE, DELETE o TRUNCATE en `auditoria` | Rechaza el cambio | Ni el dueño de la base debe poder alterar la bitácora |
| `trg_fn_cuota_mora` | Después de cambiar el estado de una cuota | Crea la alerta de mora; la cierra cuando la cuota se paga | La alerta no puede depender de que alguien la cree |
| `trg_fn_credito_endeudamiento` | Después de crear un crédito | Crea una alerta si el cliente supera el tope de endeudamiento | Vigila cada desembolso sin que nadie lo pida |
| `trg_fn_cliente_cambios` | Después de cambiar ingresos o gastos de un cliente | Crea una alerta si mejoran mucho con una solicitud en trámite | Detecta intentos de mejorar el puntaje antes de evaluar |
| `trg_fn_evaluacion_cerrada` | Antes de cambiar o borrar una evaluación o su detalle | Rechaza el cambio si la evaluación está cerrada | La evidencia de una decisión no se toca |
| `trg_fn_solicitud_validar` | Antes de insertar una solicitud | Comprueba límites del producto y que cliente y producto estén activos | Vale para cualquier INSERT, venga de donde venga |
| `seguridad.trg_fn_usuario_proteger` | Antes de borrar un usuario; después de cambiar su rol o estado | Impide borrar usuarios y dejar el sistema sin administrador | Los usuarios se desactivan para conservar la trazabilidad |

### Procedimiento frente a trigger

Un **procedimiento** se ejecuta porque alguien lo llama con `CALL`: es una operación del negocio (evaluar, desembolsar, pagar). Un **trigger** se ejecuta solo, porque una tabla cambió: es una regla que se cumple siempre (auditar, alertar, proteger). En este sistema los procedimientos cambian los datos y los triggers reaccionan: `sp_actualizar_mora` marca la cuota como vencida y `trg_cuota_mora` crea la alerta.

### Índices únicos parciales

Un índice único parcial es un `UNIQUE` con condición. Expresa reglas que un `UNIQUE` normal no puede:

| Índice | Regla que impone |
|--------|------------------|
| `ux_solicitud_en_tramite` | Un cliente no puede tener dos solicitudes en trámite del mismo producto. Sí puede tener varias ya decididas |
| `ux_alerta_mora_abierta` | Una cuota tiene como máximo una alerta de mora abierta. Por eso repetir el corte no duplica alertas |
| `ux_alerta_cliente_abierta` | Un cliente tiene como máximo una alerta abierta de cada tipo |

## 6. Seguridad

Todo lo de esta sección vive en la base y se puede mostrar con `psql`.

### Inicio de sesión

1. La página de ingreso envía usuario y clave a `POST /api/sesion`.
2. La API llama a `seguridad.fn_iniciar_sesion(usuario, clave)`.
3. La función busca al usuario y compara la clave con su **hash bcrypt**, usando `pgcrypto`. La clave en texto nunca se guardó: no hay con qué compararla, salvo volviendo a cifrar lo que escribió el usuario.
4. Si coincide, la función genera un **token aleatorio de 256 bits**, guarda en la tabla `sesion` solo su **huella SHA-256** con la hora de vencimiento (8 horas, parámetro `HORAS_SESION`) y devuelve el token.
5. La API entrega el token al navegador en una cookie `HttpOnly` y `SameSite=Strict`: el JavaScript de la página no puede leerla.

Si la clave es incorrecta, la función cuenta el intento. A los 5 intentos seguidos (parámetro `INTENTOS_MAX`) la cuenta queda bloqueada 5 minutos. Un administrador la desbloquea desde la pantalla Usuarios.

Un detalle fino: cuando la clave es incorrecta, la función **no lanza un error**; devuelve cero filas. Si lanzara un error, la transacción se desharía y con ella el conteo del intento fallido.

### Qué se guarda y qué no

| Dato | ¿Se guarda? | Cómo verlo |
|------|-------------|------------|
| La clave en texto | No, nunca | No existe en ninguna tabla |
| El hash bcrypt de la clave | Sí, en `usuario.clave_hash` | `SELECT nombre_usuario, left(clave_hash, 29) FROM usuario;` |
| El token de sesión | No | Solo lo tiene el navegador |
| La huella SHA-256 del token | Sí, en `sesion.token_hash` | `SELECT left(token_hash, 16), id_usuario, expira_en FROM sesion;` |

Con la huella no se puede reconstruir el token. Si alguien copiara la tabla `sesion`, no podría entrar.

### Niveles por rol

| Rol | Nivel | Puede |
|-----|-------|-------|
| ANALISTA | 1 | Registrar clientes y solicitudes, evaluar y registrar pagos |
| APROBADOR | 2 | Lo anterior, y decidir en revisión, desembolsar, hacer el corte de mora, cerrar alertas y eliminar clientes |
| ADMIN | 3 | Lo anterior, y administrar usuarios, productos, reglas y parámetros, y ver la auditoría |

**Quién decide el acceso: la base.** En cada petición, lo primero que hace la API es llamar a `seguridad.fn_usuario_de_sesion(token, nivel_minimo)`. La función responde con el usuario o lanza:

- `RC401` si la sesión no existe, venció o el usuario está inactivo. La API responde **401**.
- `RC403` si el rol no alcanza el nivel pedido. La API responde **403**.

La interfaz además esconde lo que el rol no puede usar y bloquea las rutas, pero eso es comodidad. Aunque alguien escriba la dirección a mano o llame a la API con `curl`, la base rechaza la consulta.

### Segregación de funciones

En una solicitud de riesgo medio, **quien la radicó no puede decidirla**. Lo impide `sp_decidir_solicitud` con el error `RC403`. Es el principio de los «cuatro ojos»: una decisión manual siempre pasa por dos personas.

### Rol de base de datos de la API

En PostgreSQL hay dos roles que se conectan:

| Rol | Quién lo usa | Qué puede |
|-----|--------------|-----------|
| `creditos_owner` | Una persona, por `psql`, para administrar | Es el dueño del esquema |
| `creditos_api` | El contenedor `app` | Solo lo que dice `sql/07_roles.sql` |

`creditos_api` no es superusuario y **no puede**:

- leer `usuario.clave_hash` (tiene permiso por columna sobre todas las demás);
- leer la tabla `sesion` (solo llega a ella por las funciones `SECURITY DEFINER`);
- insertar, editar ni borrar la auditoría;
- borrar usuarios;
- insertar a mano un crédito, una cuota, un pago o una evaluación (solo llamando al procedimiento);
- cambiar a mano el estado de una solicitud;
- llamar a `pgcrypto` directamente.

`SECURITY DEFINER` significa que la función se ejecuta con los permisos de su dueño, no de quien la llama. Así la API puede iniciar sesión sin tener permiso para leer las claves.

### Auditoría

La tabla `seguridad.auditoria` registra cada INSERT, UPDATE y DELETE de 12 tablas. Cada fila tiene: fecha, tabla, operación, identificador del registro, la fila de antes y la de después en JSON, el usuario de la aplicación y el rol de la base.

- **Usuario de la aplicación:** al validar la sesión, `fn_usuario_de_sesion` deja anotado el usuario en la transacción (`set_config('app.id_usuario', ...)`). El trigger de auditoría lo lee de ahí.
- **Rol de la base:** `creditos_api` si el cambio llegó por la aplicación; `creditos_owner` si alguien lo hizo directo en `psql`. En ese caso el usuario de la aplicación queda vacío y la web muestra «(directo en la base)».
- **La clave cifrada nunca entra a la auditoría.** Cuando cambia, queda la marca `clave_cambiada`.
- **Nadie puede borrar la auditoría.** La API no tiene permiso. El dueño tampoco puede: un trigger rechaza UPDATE, DELETE y TRUNCATE. Para hacerlo tendría que desactivar el trigger a propósito.

### Usuarios que no se borran

Un usuario con historial no puede desaparecer, porque sus operaciones lo referencian. Por eso «eliminar» un usuario lo **desactiva**: la fila sigue, con `activo = false`, no puede iniciar sesión y sus sesiones abiertas dejan de servir en el acto. Un trigger impide el `DELETE` incluso por `psql`.

### Endurecimiento

- **Puerto de la base no publicado:** desde el computador no hay forma de conectarse a PostgreSQL sin entrar al contenedor.
- **Política de seguridad de contenido (CSP) estricta:** la página solo puede cargar scripts, estilos, fuentes e imágenes del propio sitio. No hay scripts ni estilos en línea.
- **La aplicación no corre como root** dentro de su contenedor.
- **Consultas parametrizadas:** no hay inyección de SQL posible.

## 7. Backend y frontend: dónde está cada cosa

El mapa de carpetas y la tabla «pantalla, botón, ruta, objeto de la base» están en el `README.md`. Aquí va lo que hay que saber decir.

### Backend (`app/src/`)

| Archivo | Qué hay |
|---------|---------|
| `main.py` | Crea la aplicación, registra las rutas, traduce errores, agrega las cabeceras de seguridad y sirve la web |
| `db.py` | El grupo de conexiones, la función `transaccion()` y la traducción de errores de PostgreSQL a HTTP |
| `esquemas.py` | La forma de los datos que recibe cada ruta |
| `rutas/` | Seis archivos, uno por grupo de rutas |

Las tres ideas del backend, que se repiten en todas las rutas:

1. **Una transacción por petición.** Cada ruta abre `with transaccion(token, nivel) as t:`. Si el bloque termina bien, se hace COMMIT; si algo falla, ROLLBACK.
2. **La base decide el acceso.** Lo primero que hace la transacción es llamar a `fn_usuario_de_sesion`.
3. **Los errores de la base se traducen.** `RC409` se vuelve 409; una clave foránea violada (`23503`) se vuelve 409 con el nombre de la restricción; un `CHECK` violado (`23514`) se vuelve 422.

### Frontend (`app/web/`)

| Archivo | Qué hay |
|---------|---------|
| `index.html`, `css/portada.css`, `js/portada.js` | La portada pública |
| `ingresar.html`, `js/ingresar.js` | El inicio de sesión |
| `plataforma.html`, `js/plataforma/principal.js` | La plataforma: pestañas, rutas y control por rol |
| `js/plataforma/api.js` | La única función que llama a la API |
| `js/plataforma/ui.js` | Avisos, diálogos, formularios y tablas |
| `js/plataforma/vistas/` | Una pantalla por archivo |

La plataforma está protegida dos veces: el servidor no entrega `plataforma.html` sin una sesión válida, y cada llamada a la API vuelve a validar la sesión en la base.

**Cómo se lee la interfaz.** Toda la web es un formulario preimpreso guardado en una carpeta de manila. Sirve para explicar la base de datos con lo que se ve:

| Lo que se ve | Qué es en la base |
|--------------|-------------------|
| Pestañas de la carpeta | Las pantallas. Un rol solo ve las pestañas que puede usar |
| Líneas, casillas, rótulos y bandas en azul (tinta de imprenta) | El esquema: lo que es igual para todas las filas. El rótulo de una casilla es el nombre de una columna |
| Lo escrito en negro (tinta de máquina) | Los datos: el contenido de una fila |
| Casilla con X | Un valor verdadero: la regla aplica, la opción está elegida |
| Sellos (APROBADA, VENCIDA, RIESGO ALTO) | El estado de una fila. El sello grande de la solicitud lo pone la base al evaluar |
| Verde, ámbar y rojo | Solo riesgo: bajo, medio y alto |
| El desprendible «Copia fiel» al pie de cada pantalla | La consulta de `psql` que muestra lo mismo que la pantalla |
| La marca negra sobre la escala de puntaje | El fiel: señala el puntaje exacto y en qué zona cae |

**Por qué se llama Fiel.** Por tres sentidos de la palabra: el fiel de la balanza (la aguja que marca el punto exacto), «copia fiel» (la pantalla muestra lo que hay en la base) y fiel a las reglas (las mismas para todos los clientes).

## 8. Qué pasa por dentro al pulsar cada botón

### Ingresar

1. `js/ingresar.js` envía `POST /api/sesion` con usuario y clave.
2. `rutas/sesion.py` ejecuta `SELECT * FROM seguridad.fn_iniciar_sesion(...)`.
3. La base compara el hash, crea la fila en `sesion` y devuelve el token.
4. La API pone el token en una cookie `HttpOnly` y el navegador va a `/plataforma`.
5. `main.py` valida la cookie contra la base antes de entregar la página.

### Nuevo cliente

1. `vistas/clientes.js` envía `POST /api/clientes`.
2. La API valida la sesión (nivel 1) y ejecuta un `INSERT` en `cliente`.
3. Las restricciones `CHECK` y `UNIQUE` revisan los datos. Un documento repetido devuelve 409.
4. `trg_auditoria_cliente` guarda el INSERT en `auditoria` con el usuario.
5. La web muestra el aviso con el `SELECT` para verlo en `psql`.

### Evaluar riesgo

1. `vistas/solicitudes.js` envía `POST /api/solicitudes/{id}/evaluacion`.
2. La API ejecuta `CALL sp_evaluar_solicitud(id, id_usuario)`.
3. El procedimiento bloquea la solicitud con `FOR UPDATE` y comprueba que esté RADICADA.
4. `fn_puntaje_riesgo` recorre las reglas activas: para cada una, `fn_valor_variable` calcula el valor del cliente y `fn_cumple_regla` lo compara con el umbral.
5. `fn_nivel_riesgo` convierte el puntaje en BAJO, MEDIO o ALTO, y `fn_decision_por_nivel` en la decisión.
6. Se guardan la evaluación y una fila de detalle por regla.
7. El estado de la solicitud cambia. La web revela las reglas una por una y pone el sello.

Ejemplo real de los datos iniciales, solicitud 5 (Inversiones Punto Fijo): la cuota es el 37,88 % del ingreso (regla R01, +20), la capacidad de pago cubre 0,55 veces la cuota (R03, +40, y R04, +15), tiene 6 meses de actividad (R06, +15) y su sector tiene riesgo 5 (R08, +15). Total: **105 puntos, riesgo ALTO, rechazada automáticamente.**

### Aprobar o rechazar (riesgo medio)

1. Solo aparece para nivel 2 o más, y no para quien radicó la solicitud.
2. La web pide la justificación y envía `POST /api/solicitudes/{id}/decision`.
3. `sp_decidir_solicitud` valida, cierra la evaluación y cambia el estado.
4. Desde ese momento, `trg_evaluacion_cerrada` impide cualquier cambio.

### Desembolsar

1. La web envía `POST /api/solicitudes/{id}/desembolso`.
2. `sp_desembolsar_credito` bloquea la solicitud, crea el crédito y genera las cuotas con `fn_cuota_mensual`. Cada mes: interés = saldo × tasa; capital = cuota − interés. La última cuota se lleva el saldo exacto.
3. `trg_credito_endeudamiento` calcula el endeudamiento del cliente y crea la alerta si supera el tope.
4. Si dos personas pulsan a la vez, la segunda recibe 409 y no se duplica nada.

### Registrar pago

1. La web envía `POST /api/creditos/{id}/pagos` con el valor y el medio.
2. `sp_registrar_pago` bloquea el crédito, inserta el pago y lo reparte entre las cuotas más antiguas, dejando una fila en `pago_cuota` por cada cuota tocada.
3. Si una cuota vencida queda pagada, `trg_cuota_mora` cierra su alerta.
4. Si sobra dinero, el procedimiento lanza `RC422` y **no queda nada registrado**.

### Corte de mora

1. La web envía `POST /api/mora/corte` (nivel 2).
2. `sp_actualizar_mora` pasa a VENCIDA cada cuota pendiente con fecha anterior a hoy.
3. Por cada cuota, `trg_cuota_mora` crea una alerta. El índice único parcial evita duplicados si el corte se repite.

En los datos iniciales quedan a propósito dos cuotas atrasadas sin marcar, para que el corte haga algo visible en la demostración.

### Eliminar cliente

1. Solo aparece para nivel 2 o más. La web envía `DELETE /api/clientes/{id}`.
2. Si el cliente no tiene solicitudes, la fila se borra y la auditoría guarda el DELETE con los datos que tenía.
3. Si tiene solicitudes, PostgreSQL rechaza el borrado: la clave foránea `solicitud_credito_id_cliente_fkey` es `ON DELETE RESTRICT`. La API responde 409 y la web muestra que la base lo impidió. En ese caso el cliente se desactiva.

### Cerrar sesión

1. La web envía `DELETE /api/sesion`.
2. `seguridad.fn_cerrar_sesion` borra la fila de `sesion`. El token deja de servir de inmediato.

## 9. Transacciones, rollback y concurrencia

**Transacción.** Un grupo de cambios que se aplican todos o ninguno. Cada petición a la API es una transacción.

**Rollback.** Si algo falla a mitad de una transacción, la base deshace todo lo que alcanzó a hacer. Se demuestra con un pago mayor que la deuda:

```sql
SELECT count(*) FROM pago;                          -- por ejemplo 12
CALL sp_registrar_pago(1, 999000000, 'PSE', 2);     -- ERROR RC422
SELECT count(*) FROM pago;                          -- sigue en 12
```

El procedimiento alcanzó a insertar el pago y a marcar cuotas como pagadas, pero al final sobró dinero, lanzó el error y nada quedó.

**Concurrencia.** Dos personas evalúan la misma solicitud al mismo tiempo. Sin control, quedarían dos evaluaciones. Aquí no pasa:

1. La primera transacción ejecuta `SELECT ... FOR UPDATE` y bloquea la fila de la solicitud.
2. La segunda intenta lo mismo y se queda esperando.
3. La primera termina: la solicitud ya no está RADICADA.
4. La segunda continúa, ve el estado nuevo y recibe `RC409`.

Como segunda barrera, `evaluacion_riesgo.id_solicitud` y `credito.id_solicitud` son `UNIQUE`. La prueba de aceptación lanza 10 peticiones simultáneas y comprueba que una pasa y nueve reciben 409.

## 10. Cómo verlo todo en psql

Entrar: `docker compose exec db psql -U creditos_owner -d creditos`

| Qué | Comando |
|-----|---------|
| Tablas | `\dt public.*` y `\dt seguridad.*` |
| Vistas | `\dv public.*` y `\dv seguridad.*` |
| Funciones y procedimientos | `\df public.fn_*`, `\df public.sp_*`, `\df seguridad.fn_*` |
| Triggers | `SELECT tgname, tgrelid::regclass FROM pg_trigger WHERE NOT tgisinternal;` |
| Índices | `\di public.*` |
| Secuencias | `\ds public.*` |
| Esquemas | `\dn` |
| Roles | `\du` |
| Extensiones | `\dx` |
| Restricciones de una tabla | `\d cliente` |
| Permisos de una tabla | `\dp seguridad.usuario` |
| Código de una función | `\sf fn_puntaje_riesgo` |
| Todo junto | `\i /scripts/objetos.sql` |

En la web, la pantalla **Sistema** muestra lo mismo en vivo, y casi todas las pantallas tienen al final el bloque «Ver esto mismo en la base de datos» con el comando correspondiente.

## 11. La demostración: agregar, ver en la base, eliminar, ver en la base

Así prueban a los grupos. Se puede hacer de tres formas y hay que dominar las tres.

**Desde la web (como admin):**

1. Clientes, Nuevo cliente, llenar y crear. El aviso muestra el `SELECT`.
2. En `psql`: `SELECT id_cliente, nombre, activo FROM cliente ORDER BY id_cliente DESC LIMIT 3;`
3. En la ficha del cliente, Eliminar.
4. En `psql`, el mismo `SELECT`: ya no está.
5. `SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'cliente' ORDER BY id_auditoria DESC LIMIT 2;` muestra el INSERT y el DELETE.

**Desde la API:** está paso a paso en `docs/CHULETA_TERMINAL.md`, con PowerShell y con `curl`.

**Con el script:** `.\scripts\demo_crud.ps1 -Pausa` hace el recorrido completo para cliente, regla y usuario, mostrando cada paso.

**El caso en que la base impide eliminar:** intentar eliminar el cliente 1, que tiene historial. En la web aparece el aviso «La base de datos no permitió eliminarlo», con el nombre de la clave foránea. En `psql`:

```sql
DELETE FROM cliente WHERE id_cliente = 1;
-- ERROR: update or delete on table "cliente" violates foreign key constraint
--        "solicitud_credito_id_cliente_fkey" on table "solicitud_credito"
```

## 12. Pruebas

| Prueba | Qué comprueba | Resultado |
|--------|---------------|-----------|
| `tests/acceptance.py` | Contenedores, esquema, datos iniciales, seguridad, CRUD con auditoría, borrado protegido, flujo completo, mora, rollback, concurrencia y persistencia | 163 de 163 |
| `tests/web/recorrido.cjs` | La web a 390, 1024 y 1440 px, ingreso y cierre de sesión, cada rol, flujo por la interfaz, sin errores de consola ni recursos externos | 57 de 57 |

Las dos levantan un proyecto Compose aislado, con volumen nuevo, y lo eliminan al terminar. Los informes están en `tests/resultados/`.

## 13. Diferencias con la guía oficial y pendientes

- La guía habla de equipos de 6 y de 15 a 20 minutos. El equipo expone con 5 ponentes en unos 10 minutos.
- El nombre «Fiel» lo eligió el equipo el 1 de diciembre de 2026. Está en `app/marca.json`, junto con el titular de la portada y la explicación del nombre.
- Faltan los nombres de los integrantes en la presentación y en el guion.
- Los pendientes del equipo están al comienzo de `ESTADO.md`.
