# Preguntas probables y respuestas cortas

Respuestas para decir en voz alta, en una o dos frases, y lo que hay que mostrar para demostrarlas. La explicación larga de cada tema está en `docs/GUIA_DE_ESTUDIO.md` y los comandos en `docs/CHULETA_TERMINAL.md`.

## Correcciones que les hicieron a otros grupos

### ¿Cuántos contenedores tienen, por qué cada uno y dónde están?

**Dos.** `db` es PostgreSQL 16 y guarda los datos y toda la lógica. `app` es la aplicación en Python: sirve la API y la página web. Están en este computador, dentro de Docker Desktop, en una red interna que crea Docker Compose. Hay además un **volumen**, que no es un contenedor: es donde quedan guardados los datos.

Mostrar: `docker compose ps` y la pestaña Containers de Docker Desktop.

### ¿Qué tecnología de base de datos escogieron y por qué?

**PostgreSQL 16, relacional.** Porque el proyecto necesita claves foráneas y restricciones que no se puedan romper, transacciones con bloqueo de fila, procedimientos con `CALL`, índices únicos parciales, permisos por columna y cifrado con `pgcrypto`. Es software libre y tiene imagen oficial para Docker.

### ¿Es relacional? ¿Por qué no NoSQL?

**Sí, es relacional.** Los datos de un crédito tienen relaciones fijas (cuota, crédito, solicitud, cliente) y un pago debe guardarse completo o no guardarse. Eso lo garantizan las claves foráneas y las transacciones. NoSQL conviene cuando la forma de los datos cambia mucho o cuando importa más escalar que la consistencia; aquí es al revés. Lo único con forma variable, el antes y el después de la auditoría, se guarda en una columna `JSONB` del mismo PostgreSQL.

### ¿Es MySQL?

**No. Es PostgreSQL.** Se ve en la imagen (`postgres:16.6-alpine`), en las variables del contenedor (`PG_VERSION=16.6`) y con `SELECT version();`.

Mostrar: `docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" creditos-db-1`

### ¿Qué backend y frontend usaron y dónde están?

**Backend:** Python 3.12 con FastAPI, en `app/src/`. **Frontend:** HTML, CSS y JavaScript sin framework, en `app/web/`. Los dos van en el mismo contenedor `app`: la API responde en `/api` y la web en las demás direcciones.

### ¿Tienen login, logout y sesiones? ¿Cómo funcionan?

**Sí.** La clave se compara dentro de la base contra su hash bcrypt. Si coincide, la base crea un token aleatorio y guarda solo su huella SHA-256, con vencimiento de 8 horas. El navegador recibe el token en una cookie que el JavaScript no puede leer. Cerrar sesión borra la fila y el token deja de servir. Sin sesión la API responde 401, y con un rol insuficiente, 403.

Mostrar: `SELECT left(token_hash, 16), id_usuario, expira_en FROM sesion;`

### ¿Dónde quedan guardados los usuarios y las contraseñas?

En la tabla `seguridad.usuario`. La contraseña no se guarda: se guarda su **hash bcrypt** en la columna `clave_hash`. Ni la aplicación puede leerla, porque su rol no tiene permiso sobre esa columna.

Mostrar: `SELECT nombre_usuario, rol, left(clave_hash, 29) FROM usuario;`

### Agreguen algo, revísenlo en la base, elimínenlo y revísenlo otra vez

Crear un cliente en la web, mostrarlo con `SELECT` en `psql`, eliminarlo en la web, repetir el `SELECT` y mostrar las dos filas de la auditoría. O ejecutar `.\scripts\demo_crud.ps1 -Pausa`.

### Muestren los objetos del esquema

En `psql`: `\dt`, `\dv`, `\df`, `\di`, `\ds`, `\dn`, `\du`, `\dx` y la consulta a `pg_trigger`. O todo junto con `\i /scripts/objetos.sql`. En la web: pantalla Sistema.

### Inspeccionen el contenedor de la base para ver sus variables

`docker inspect creditos-db-1` muestra todo. Solo las variables: `docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" creditos-db-1`. En Docker Desktop: pulsar el contenedor, pestaña Inspect.

### Prendan y apaguen los contenedores

Terminal: `docker compose stop` y `docker compose start`. Docker Desktop: pestaña Containers, botones de detener e iniciar del grupo `creditos`. Los datos no se pierden porque están en el volumen.

### Muestren el diagrama entidad-relación actualizado

`docs/diagrama_er.png`. Está actualizado porque **se genera leyendo la base en vivo**: si la base cambia y no se regenera, el generador falla.

## Clásicas de bases de datos

### ¿Por qué dicen que está en tercera forma normal?

Porque cada columna guarda un solo valor (1FN), en las tablas de clave compuesta todo depende de la clave completa (2FN) y ninguna columna depende de otra que no sea clave (3FN). Ejemplo: el cliente guarda `id_sector`, no el nombre ni el riesgo del sector.

### Guardan el puntaje y el nivel. ¿Eso no rompe la 3FN?

No, porque son **hechos históricos**, como el precio en una factura. Las reglas y los cortes pueden cambiar mañana, y la evaluación de hoy debe quedar como fue. Un trigger impide modificarlos.

### ¿Qué diferencia hay entre una función y un procedimiento?

Una **función** calcula y devuelve un valor; se usa dentro de un `SELECT`. Un **procedimiento** ejecuta una operación que modifica varias tablas; se llama con `CALL`. `fn_puntaje_riesgo` devuelve un número; `sp_evaluar_solicitud` guarda la evaluación y cambia el estado.

### ¿Qué diferencia hay entre un procedimiento y un trigger?

El **procedimiento** corre porque alguien lo llama. El **trigger** corre solo, porque una tabla cambió. Los procedimientos son operaciones del negocio; los triggers son reglas que se cumplen siempre, incluso si alguien entra directo por `psql`.

### ¿Dónde está la transacción en sus procedimientos?

Cada `CALL` es todo o nada: si un paso lanza un error, PostgreSQL deshace todo lo que el procedimiento alcanzó a hacer. La API además ejecuta cada petición dentro de una transacción.

### Muestren un rollback

```sql
SELECT count(*) FROM pago;
CALL sp_registrar_pago(1, 999000000, 'PSE', 2);
SELECT count(*) FROM pago;
```

El procedimiento alcanza a insertar el pago y a marcar cuotas, pero al final sobra dinero, lanza el error y el conteo queda igual.

### ¿Qué pasa si dos personas desembolsan la misma solicitud al mismo tiempo?

Solo una lo logra. El procedimiento bloquea la fila con `SELECT ... FOR UPDATE`; la segunda persona espera, y cuando continúa encuentra la solicitud ya desembolsada y recibe un error. Además `credito.id_solicitud` es `UNIQUE`. La prueba de aceptación lo comprueba con 10 peticiones simultáneas.

### ¿Qué es un índice único parcial y para qué lo usan?

Un `UNIQUE` con condición. `ux_solicitud_en_tramite` impide que un cliente tenga dos solicitudes **en trámite** del mismo producto, pero le permite tener varias ya decididas. MySQL no los tiene.

### ¿Qué es una vista y por qué las usan?

Una consulta guardada con nombre. No duplica datos. `vw_cartera_vigente` une seis tablas y usa tres funciones; la API la consulta como si fuera una tabla.

### ¿Los datos se pierden si apagan los contenedores?

No. Están en el volumen `creditos_pgdata`. Se pierden solo con `docker compose down -v`. La prueba de aceptación recrea los dos contenedores y comprueba que los datos siguen.

### ¿Por qué el puerto de la base no está publicado?

Para que nadie se conecte a la base saltándose la aplicación. Solo el contenedor `app` la alcanza, por la red interna. Para administrarla se entra con `docker compose exec db psql`.

## Seguridad

### ¿Quién decide si un usuario puede hacer algo?

**La base.** Cada petición llama a `seguridad.fn_usuario_de_sesion(token, nivel)`, que responde con el usuario o con el error RC401 o RC403. La interfaz esconde los botones, pero eso es comodidad.

### ¿Quién puede borrar la auditoría?

**Nadie.** La aplicación no tiene permiso. El dueño de la base tampoco puede: un trigger rechaza UPDATE, DELETE y TRUNCATE. Tendría que desactivar el trigger a propósito.

### ¿Qué puede hacer el usuario con el que se conecta la aplicación?

Lo mínimo. No es superusuario, no puede leer las claves ni las sesiones, no puede tocar la auditoría ni insertar a mano un crédito o un pago: solo llamando a los procedimientos.

### ¿Qué pasa si alguien prueba claves hasta acertar?

A los 5 intentos fallidos seguidos la cuenta se bloquea 5 minutos. Los dos números son parámetros de la tabla `parametro`.

### ¿Por qué no se pueden borrar los usuarios?

Porque sus operaciones los referencian: si se borraran, se perdería quién hizo cada cosa. Se desactivan.

### ¿Qué impide que quien radica una solicitud se la apruebe a sí mismo?

`sp_decidir_solicitud` compara el usuario que decide con el que radicó y, si es el mismo, lanza un error. Es la segregación de funciones.

### ¿Cómo sabe la auditoría qué usuario hizo el cambio?

Al validar la sesión, la base deja anotado el usuario en la transacción. El trigger de auditoría lo lee de ahí. Si el cambio se hace directo en `psql`, ese dato queda vacío y se ve el rol `creditos_owner`.

## Del sistema

### ¿Por qué dicen que la automatización es «construida»?

Porque no hay inteligencia artificial. Son reglas deterministas guardadas en una tabla: con los mismos datos, el mismo resultado. Y cada resultado se puede explicar regla por regla.

### ¿Cómo se calcula el puntaje?

Cada regla activa dice «si esta variable cumple esta condición, suma estos puntos». `fn_puntaje_riesgo` suma los puntos de las reglas que se cumplen. Menos de 30 es riesgo bajo, de 30 a 59 es medio y desde 60 es alto.

### ¿Qué pasa si cambian una regla?

Aplica desde la siguiente evaluación. Las evaluaciones cerradas no cambian, porque guardaron la regla tal como estaba ese día.

### ¿Cómo detecta el sistema la mora?

Los días de mora se calculan con `fn_dias_mora`. El corte de mora marca las cuotas vencidas y un trigger crea la alerta de cada una. Cuando la cuota se paga, el mismo trigger cierra la alerta.

### ¿Funciona sin internet?

Sí. No carga nada de fuera: la fuente, los íconos y la documentación de la API están dentro del proyecto. El recorrido automático comprueba que no se pide ningún recurso externo.
