# Objetos de la base de datos

> Este archivo lo escribe `docs/generar.py` leyendo la base de datos en vivo. No se edita a mano: para cambiarlo se cambia la base (o `docs/generadores/contenido.py`) y se regenera.

Base `creditos`, PostgreSQL 16.6. Generado el 01/12/2026.

| Tipo | Cantidad | Cómo listarlo en psql |
|------|----------|-----------------------|
| Esquemas | 3 | `\dn` |
| Extensiones | 1 | `\dx` |
| Tablas | 17 | `\dt public.*` y `\dt seguridad.*` |
| Vistas | 13 | `\dv public.*` y `\dv seguridad.*` |
| Funciones | 21 | `\df public.fn_*` y `\df seguridad.fn_*` |
| Procedimientos | 5 | `\df public.sp_*` |
| Funciones de trigger | 8 | `\df public.trg_fn_*` y `\df seguridad.trg_fn_*` |
| Triggers | 22 | consulta a `pg_trigger` |
| Índices | 43 | `\di public.*` |
| Secuencias | 12 | `\ds public.*` |
| Claves primarias | 17 | `\d tabla` |
| Claves foráneas | 22 | `\d tabla` |
| Restricciones únicas | 9 | `\d tabla` |
| Restricciones CHECK | 55 | `\d tabla` |
| Roles de la base | 2 | `\du` |

## Funciones (21)

Una función calcula y devuelve un valor. Las de `public` son del negocio; las de `seguridad`, del acceso.

### fn_capacidad_pago

`fn_capacidad_pago(p_id_cliente integer) devuelve numeric`

- **Qué hace:** Capacidad de pago mensual de un cliente: ingresos − gastos − cuotas de sus créditos vigentes.
- **Por qué existe:** Dice cuánto le queda libre al cliente. Se calcula en vez de guardarse para que nunca quede desactualizado.
- **Dónde se ve:** Pantalla Cliente; regla R03.

### fn_compromiso_mensual

`fn_compromiso_mensual(p_id_cliente integer) devuelve numeric`

- **Qué hace:** Suma de las cuotas mensuales de los créditos vigentes de un cliente.
- **Por qué existe:** Suma lo que el cliente ya paga cada mes; es la base de la capacidad de pago y del endeudamiento.
- **Dónde se ve:** Pantalla Cliente.

### fn_cumple_regla

`fn_cumple_regla(p_valor numeric, p_operador text, p_umbral numeric) devuelve boolean`

- **Qué hace:** Compara un valor con un umbral usando el operador de una regla y dice si la condición se cumple.
- **Por qué existe:** Aplica el operador de una regla. Hace que una regla sea configurable sin construir SQL a mano.
- **Dónde se ve:** Columna «Aplica» de la evaluación.

### fn_cuota_mensual

`fn_cuota_mensual(p_monto numeric, p_tasa_mensual numeric, p_plazo_meses integer) devuelve numeric`

- **Qué hace:** Cuota fija mensual de un crédito (sistema francés) a partir del monto, la tasa mensual en porcentaje y el plazo en meses.
- **Por qué existe:** Calcula la cuota fija en un solo lugar: la usan la evaluación, el plan de pagos y el endeudamiento, y así los tres coinciden.
- **Dónde se ve:** Pantallas Solicitud y Crédito.

### fn_decision_por_nivel

`fn_decision_por_nivel(p_nivel text) devuelve text`

- **Qué hace:** Decisión automática de cada nivel de riesgo: BAJO → APROBADA, MEDIO → EN_REVISION (decide un aprobador), ALTO → RECHAZADA.
- **Por qué existe:** Deja en un solo lugar la regla que va del nivel a la decisión, para no guardarla repetida en cada evaluación.
- **Dónde se ve:** Sello de la evaluación.

### fn_dias_mora

`fn_dias_mora(p_id_credito integer, p_fecha_corte date) devuelve integer`

- **Qué hace:** Días de mora de un crédito a una fecha de corte (hoy si no se indica): días transcurridos desde su cuota impaga más antigua. 0 = al día.
- **Por qué existe:** La mora depende de la fecha, así que no puede ser una columna: se calcula cuando se pregunta.
- **Dónde se ve:** Cartera, tablero y reglas R09 y R10.

### fn_endeudamiento

`fn_endeudamiento(p_id_cliente integer) devuelve numeric`

- **Qué hace:** Porcentaje de los ingresos de un cliente comprometido en cuotas de créditos vigentes.
- **Por qué existe:** Porcentaje del ingreso comprometido en cuotas. Es el dato que dispara la alerta de sobreendeudamiento.
- **Dónde se ve:** Pantalla Cliente; trigger de endeudamiento.

### fn_nivel_riesgo

`fn_nivel_riesgo(p_puntaje integer) devuelve text`

- **Qué hace:** Convierte un puntaje en nivel de riesgo (BAJO, MEDIO o ALTO) con los cortes PUNTAJE_MEDIO_DESDE y PUNTAJE_ALTO_DESDE.
- **Por qué existe:** Convierte el puntaje en BAJO, MEDIO o ALTO con cortes que el administrador puede cambiar.
- **Dónde se ve:** Evaluación y pantalla Reglas.

### fn_parametro

`fn_parametro(p_clave text) devuelve numeric`

- **Qué hace:** Devuelve el valor de un parámetro de la tabla parametro. La usan fn_nivel_riesgo, los triggers de alertas y el inicio de sesión.
- **Por qué existe:** Lee un umbral de la tabla parametro, para que cambiarlo no exija tocar el código.
- **Dónde se ve:** La usan fn_nivel_riesgo, los triggers de alertas y el inicio de sesión.

### fn_pesos

`fn_pesos(p_valor numeric) devuelve text`

- **Qué hace:** Devuelve un valor como texto de dinero legible ($ 1.234.567). La usan los mensajes de los procedimientos y de los triggers.
- **Por qué existe:** Da formato de dinero legible a los mensajes de error y de alerta.
- **Dónde se ve:** Mensajes de la base que muestra la web.

### fn_puntaje_riesgo

`fn_puntaje_riesgo(p_id_solicitud integer) devuelve integer`

- **Qué hace:** Puntaje de riesgo de una solicitud: suma de los puntos de las reglas activas que se cumplen. Más puntos = más riesgo.
- **Por qué existe:** Resume el riesgo de una solicitud en un número que siempre se obtiene igual con los mismos datos.
- **Dónde se ve:** sp_evaluar_solicitud y puntaje preliminar.

### fn_reglas_aplicadas

`fn_reglas_aplicadas(p_id_solicitud integer) devuelve TABLE(id_regla integer, codigo character varying, nombre character varying, variable character varying, operador character varying, umbral numeric, puntos smallint, valor_observado numeric, aplica boolean, puntos_obtenidos integer)`

- **Qué hace:** Aplica cada regla activa a una solicitud y devuelve, regla por regla, el valor observado, si la condición se cumple y los puntos que suma.
- **Por qué existe:** Explica el puntaje regla por regla: es la transparencia de la decisión.
- **Dónde se ve:** Tabla de reglas de la pantalla Solicitud.

### fn_saldo_credito

`fn_saldo_credito(p_id_credito integer) devuelve numeric`

- **Qué hace:** Saldo de capital de un crédito: capital de sus cuotas que aún no se ha pagado (cada pago cubre primero el interés de la cuota y luego su capital).
- **Por qué existe:** Obtiene el saldo de capital a partir de las cuotas y los pagos, sin guardar un saldo que pueda descuadrarse.
- **Dónde se ve:** Cartera y tablero.

### fn_valor_variable

`fn_valor_variable(p_id_solicitud integer, p_variable text) devuelve numeric`

- **Qué hace:** Calcula el valor de una variable de riesgo (cuota/ingreso, cobertura, endeudamiento, antigüedad, sector, mora, etc.) para una solicitud.
- **Por qué existe:** Traduce el nombre de una variable de riesgo al dato real del cliente. Es lo que permite que las reglas sean datos y no código.
- **Dónde se ve:** Columna «Valor del cliente» de la evaluación.

### seguridad.fn_cambiar_clave

`fn_cambiar_clave(p_id_usuario integer, p_clave_nueva text) devuelve void · SECURITY DEFINER`

- **Qué hace:** Reemplaza la clave de un usuario (bcrypt), quita el bloqueo y cierra sus sesiones abiertas.
- **Por qué existe:** Reemplaza el hash y cierra las sesiones abiertas del usuario.
- **Dónde se ve:** Pantalla Usuarios.

### seguridad.fn_cerrar_sesion

`fn_cerrar_sesion(p_token text) devuelve boolean · SECURITY DEFINER`

- **Qué hace:** Cierra la sesión borrando su fila. Devuelve TRUE si la sesión existía.
- **Por qué existe:** Borra la sesión: el token deja de servir de inmediato.
- **Dónde se ve:** Botón Cerrar sesión.

### seguridad.fn_crear_usuario

`fn_crear_usuario(p_nombre_usuario text, p_nombre_completo text, p_rol text, p_clave text) devuelve integer · SECURITY DEFINER`

- **Qué hace:** Crea un usuario con la clave cifrada en bcrypt (pgcrypto). Es la única forma en que la API puede crear usuarios.
- **Por qué existe:** Es la única vía para crear usuarios: cifra la clave con bcrypt dentro de la base.
- **Dónde se ve:** Pantalla Usuarios.

### seguridad.fn_hash_token

`fn_hash_token(p_token text) devuelve text`

- **Qué hace:** Devuelve el SHA-256 en hexadecimal de un token de sesión.
- **Por qué existe:** Calcula la huella SHA-256 del token: la base nunca guarda el token.
- **Dónde se ve:** Tabla sesion.

### seguridad.fn_iniciar_sesion

`fn_iniciar_sesion(p_usuario text, p_clave text) devuelve TABLE(token text, id_usuario integer, nombre_usuario character varying, nombre_completo character varying, rol character varying, nivel smallint, expira_en timestamp with time zone) · SECURITY DEFINER`

- **Qué hace:** Compara la clave con el hash bcrypt dentro de la base. Si coincide crea una sesión y entrega un token aleatorio (guarda solo su SHA-256); si no, cuenta el intento fallido y bloquea la cuenta al llegar al máximo.
- **Por qué existe:** Compara la clave dentro de la base, crea la sesión y cuenta los intentos fallidos.
- **Dónde se ve:** Página de ingreso.

### seguridad.fn_usuario_de_sesion

`fn_usuario_de_sesion(p_token text, p_nivel_minimo integer) devuelve TABLE(id_usuario integer, nombre_usuario character varying, nombre_completo character varying, rol character varying, nivel smallint, expira_en timestamp with time zone) · SECURITY DEFINER`

- **Qué hace:** Decide el acceso: busca la sesión por el hash del token, comprueba que no haya vencido y que el rol tenga el nivel mínimo. Responde RC401 o RC403, y anota el usuario para la auditoría.
- **Por qué existe:** Decide el acceso en cada petición (errores RC401 y RC403) y anota el usuario para la auditoría.
- **Dónde se ve:** Todas las rutas de la API.

### seguridad.fn_validar_clave

`fn_validar_clave(p_clave text) devuelve void`

- **Qué hace:** Comprueba la política de claves (8 caracteres o más, con letras y números).
- **Por qué existe:** Deja la política de claves en un solo lugar.
- **Dónde se ve:** Crear usuario y cambiar clave.

## Procedimientos almacenados (5)

Un procedimiento ejecuta una operación que cambia varias tablas. Se llama con `CALL` y es todo o nada.

### sp_actualizar_mora

`sp_actualizar_mora(IN p_fecha_corte date, INOUT p_cuotas_marcadas integer) · SECURITY DEFINER`

- **Qué hace:** Corte de mora: marca como VENCIDA cada cuota pendiente con fecha anterior al corte. El trigger trg_cuota_mora genera la alerta de cada una.
- **Por qué existe:** El paso del tiempo no dispara nada en la base: hace falta un proceso que marque las cuotas vencidas.
- **Dónde se ve:** Botón Corte de mora.

### sp_decidir_solicitud

`sp_decidir_solicitud(IN p_id_solicitud integer, IN p_id_usuario integer, IN p_aprobar boolean, IN p_observacion text, IN p_fecha timestamp with time zone) · SECURITY DEFINER`

- **Qué hace:** Decisión manual de una solicitud EN_REVISION: exige justificación, impide que decida quien la radicó, cierra la evaluación y actualiza la solicitud.
- **Por qué existe:** La decisión manual exige justificación y que no decida quien radicó; al cerrar la evaluación cambia también la solicitud.
- **Dónde se ve:** Botones Aprobar y Rechazar.

### sp_desembolsar_credito

`sp_desembolsar_credito(IN p_id_solicitud integer, IN p_id_usuario integer, INOUT p_id_credito integer, IN p_fecha_desembolso date) · SECURITY DEFINER`

- **Qué hace:** Desembolsa una solicitud APROBADA: crea el crédito, genera todas las cuotas (sistema francés) y deja la solicitud DESEMBOLSADA. Todo o nada.
- **Por qué existe:** Crear el crédito y todas sus cuotas es una sola operación: no puede quedar un crédito sin plan de pagos, ni dos créditos de una solicitud.
- **Dónde se ve:** Botón Desembolsar.

### sp_evaluar_solicitud

`sp_evaluar_solicitud(IN p_id_solicitud integer, IN p_id_usuario integer, INOUT p_id_evaluacion integer, INOUT p_puntaje integer, INOUT p_nivel text, INOUT p_decision text, IN p_fecha timestamp with time zone) · SECURITY DEFINER`

- **Qué hace:** Evalúa una solicitud RADICADA: calcula puntaje y nivel con las reglas, guarda la evaluación con su detalle y deja la solicitud APROBADA, RECHAZADA o EN_REVISION. Todo o nada.
- **Por qué existe:** Evaluar implica calcular, guardar la evaluación y su detalle, y cambiar el estado: varias tablas que deben cambiar juntas o no cambiar.
- **Dónde se ve:** Botón Evaluar riesgo.

### sp_registrar_pago

`sp_registrar_pago(IN p_id_credito integer, IN p_valor numeric, IN p_medio text, IN p_id_usuario integer, INOUT p_id_pago integer, IN p_fecha_pago date) · SECURITY DEFINER`

- **Qué hace:** Registra un pago y lo aplica a las cuotas más antiguas; marca las cuotas cubiertas y el crédito cuando queda pagado. Si el pago excede la deuda, se deshace todo.
- **Por qué existe:** Un pago toca pago, pago_cuota, cuota y crédito. Si el valor excede la deuda, todo se deshace.
- **Dónde se ve:** Botón Registrar pago.

## Vistas (13)

Una vista es una consulta guardada con nombre. No duplica datos.

### vw_alertas

- **Qué hace:** Alertas con su estado (ABIERTA o CERRADA), el cliente afectado, el crédito y la cuota cuando aplica, y quién la cerró.
- **Por qué existe:** Resuelve a qué cliente y crédito pertenece cada alerta, venga por la cuota o por el cliente.
- **Dónde se ve:** Pantalla Alertas y tablero.

### vw_cartera_vigente

- **Qué hace:** Cartera vigente: créditos sin terminar de pagar, con cliente, saldo y días de mora. Es la vista multitabla principal del sistema.
- **Por qué existe:** Vista multitabla principal: créditos sin terminar de pagar, con cliente, saldo y días de mora.
- **Dónde se ve:** Cartera y tablero.

### vw_creditos

- **Qué hace:** Todos los créditos con cliente, producto, cuota mensual, avance de cuotas, saldo de capital, días de mora y situación (AL_DIA, EN_MORA o PAGADO). Une 6 tablas.
- **Por qué existe:** Reúne en una consulta lo que se necesita para mostrar un crédito, con saldo y mora calculados.
- **Dónde se ve:** Pantallas Cartera y Crédito.

### vw_detalle_evaluacion

- **Qué hace:** Detalle de cada evaluación regla por regla: valor observado, condición usada, si la regla aplicó y cuántos puntos sumó.
- **Por qué existe:** Calcula, a partir de lo guardado, si cada regla aplicó y cuántos puntos sumó, sin almacenar ese resultado.
- **Dónde se ve:** Tabla de reglas de una evaluación.

### vw_diccionario_datos

- **Qué hace:** Diccionario de datos en vivo: cada columna de cada tabla con su tipo, si es obligatoria, sus claves (PK, FK, UK), su valor por defecto y su descripción.
- **Por qué existe:** Convierte los comentarios de las columnas en un diccionario de datos que nunca se desactualiza.
- **Dónde se ve:** Pantalla Sistema y documentos.

### vw_filas_por_tabla

- **Qué hace:** Número de filas de cada una de las 17 tablas.
- **Por qué existe:** Muestra cuántas filas tiene cada tabla: se ve en vivo el efecto de un INSERT o un DELETE.
- **Dónde se ve:** Pantalla Sistema.

### vw_indicadores

- **Qué hace:** Indicadores del tablero en una fila: clientes, solicitudes pendientes, cartera, mora, alertas abiertas y tasa de aprobación.
- **Por qué existe:** Entrega las cifras del tablero en una sola fila.
- **Dónde se ve:** Tablero.

### vw_mora_por_rango

- **Qué hace:** Cartera vigente agrupada por rangos de días de mora (al día, 1-30, 31-60, 61-90 y más de 90): número de créditos y saldo de cada rango.
- **Por qué existe:** Agrupa la cartera por días de atraso, como se analiza la mora en la práctica.
- **Dónde se ve:** Tablero.

### vw_objetos_esquema

- **Qué hace:** Inventario en vivo de la base: esquemas, extensiones, tablas, vistas, funciones, procedimientos, triggers, índices, secuencias, restricciones y roles, leído del catálogo de PostgreSQL.
- **Por qué existe:** Lee el catálogo de PostgreSQL para mostrar en vivo qué hay en la base.
- **Dónde se ve:** Pantalla Sistema y scripts/objetos.sql.

### vw_resumen_riesgo

- **Qué hace:** Evaluaciones agrupadas por nivel de riesgo: cuántas hay, su puntaje promedio y cuántas terminaron aprobadas, rechazadas o siguen en revisión.
- **Por qué existe:** Cuenta las evaluaciones por nivel y decisión.
- **Dónde se ve:** Semáforo de riesgo del tablero.

### vw_solicitudes

- **Qué hace:** Todas las solicitudes con cliente, producto, cuota estimada, evaluación (puntaje, nivel, decisión) y crédito generado. Une 6 tablas.
- **Por qué existe:** Une la solicitud con su cliente, su producto, su evaluación y su crédito.
- **Dónde se ve:** Pantallas Solicitudes y Solicitud.

### vw_solicitudes_pendientes

- **Qué hace:** Solicitudes que esperan una acción: evaluar (RADICADA), decidir (EN_REVISION) o desembolsar (APROBADA), con su puntaje y el nivel de rol que puede atenderlas.
- **Por qué existe:** Dice qué solicitudes esperan una acción, cuál es el siguiente paso y qué nivel puede darlo.
- **Dónde se ve:** Tablero.

### seguridad.vw_auditoria

- **Qué hace:** Bitácora de auditoría con el nombre del usuario de la aplicación que hizo cada cambio.
- **Por qué existe:** Muestra la bitácora con el nombre del usuario en vez de su número.
- **Dónde se ve:** Pantalla Auditoría.

## Funciones de trigger (8)

El código que ejecutan los triggers.

### trg_fn_cliente_cambios

- **Qué hace:** Vigila los cambios de ingresos y gastos de un cliente: alerta de CAMBIO_SOSPECHOSO si mejoran mucho con una solicitud en trámite y de SOBREENDEUDAMIENTO si supera el tope.
- **Por qué existe:** Detecta que mejoren los ingresos de un cliente justo antes de evaluarlo.
- **Dónde se ve:** Alerta de cambio sospechoso.

### trg_fn_credito_endeudamiento

- **Qué hace:** Al crear un crédito, calcula el endeudamiento del cliente con fn_endeudamiento y genera una alerta si supera ENDEUDAMIENTO_MAX_PCT.
- **Por qué existe:** Vigila cada desembolso sin que nadie lo pida.
- **Dónde se ve:** Alerta al desembolsar.

### trg_fn_cuota_mora

- **Qué hace:** Crea la alerta de MORA cuando una cuota pasa de PENDIENTE a VENCIDA y la cierra cuando la cuota vencida se paga.
- **Por qué existe:** La alerta de mora no puede depender de que alguien la cree; y al pagar, se cierra sola.
- **Dónde se ve:** Corte de mora y pagos.

### trg_fn_evaluacion_cerrada

- **Qué hace:** Impide cambiar o borrar una evaluación cerrada y su detalle; en una evaluación abierta solo permite registrar la decisión.
- **Por qué existe:** La evidencia de una decisión no se puede alterar después.
- **Dónde se ve:** UPDATE de una evaluación cerrada falla.

### trg_fn_solicitud_validar

- **Qué hace:** Valida una solicitud nueva: cliente y producto activos, monto dentro de los límites del producto y plazo no mayor al máximo.
- **Por qué existe:** Los límites del producto se cumplen en cualquier INSERT, venga de la API o de psql.
- **Dónde se ve:** Radicar una solicitud.

### seguridad.trg_fn_auditar

- **Qué hace:** Función genérica de auditoría: registra en seguridad.auditoria cada INSERT, UPDATE o DELETE con la fila de antes y de después en JSON, el usuario de la aplicación y el rol de la base.
- **Por qué existe:** La auditoría debe registrarse siempre, incluso si el cambio se hace directo en psql. Una sola función sirve para 12 tablas.
- **Dónde se ve:** Pantalla Auditoría.

### seguridad.trg_fn_auditoria_inmutable

- **Qué hace:** Rechaza cualquier UPDATE, DELETE o TRUNCATE sobre seguridad.auditoria.
- **Por qué existe:** Ni el dueño de la base debe poder editar o borrar la bitácora.
- **Dónde se ve:** DELETE FROM auditoria falla.

### seguridad.trg_fn_usuario_proteger

- **Qué hace:** Impide borrar usuarios y dejar el sistema sin ningún ADMIN activo.
- **Por qué existe:** Los usuarios no se borran, para conservar quién hizo cada cosa, y siempre debe quedar un administrador.
- **Dónde se ve:** Eliminar un usuario.

## Triggers (22)

Un trigger conecta una tabla con una función de trigger.

| Trigger | Cuándo y dónde | Para qué |
|---------|----------------|----------|
| `trg_auditoria_alerta` | AFTER INSERT OR DELETE OR UPDATE en alerta ejecuta trg_fn_auditar() | Auditoría de alerta. |
| `trg_auditoria_cliente` | AFTER INSERT OR DELETE OR UPDATE en cliente ejecuta trg_fn_auditar() | Auditoría de cliente. |
| `trg_auditoria_credito` | AFTER INSERT OR DELETE OR UPDATE en credito ejecuta trg_fn_auditar() | Auditoría de credito. |
| `trg_auditoria_evaluacion` | AFTER INSERT OR DELETE OR UPDATE en evaluacion_riesgo ejecuta trg_fn_auditar() | Auditoría de evaluacion_riesgo. |
| `trg_auditoria_pago` | AFTER INSERT OR DELETE OR UPDATE en pago ejecuta trg_fn_auditar() | Auditoría de pago. |
| `trg_auditoria_parametro` | AFTER INSERT OR DELETE OR UPDATE en parametro ejecuta trg_fn_auditar() | Auditoría de parametro. |
| `trg_auditoria_producto` | AFTER INSERT OR DELETE OR UPDATE en producto_credito ejecuta trg_fn_auditar() | Auditoría de producto_credito. |
| `trg_auditoria_regla` | AFTER INSERT OR DELETE OR UPDATE en regla_riesgo ejecuta trg_fn_auditar() | Auditoría de regla_riesgo. |
| `trg_auditoria_sector` | AFTER INSERT OR DELETE OR UPDATE en sector_economico ejecuta trg_fn_auditar() | Auditoría de sector_economico. |
| `trg_auditoria_solicitud` | AFTER INSERT OR DELETE OR UPDATE en solicitud_credito ejecuta trg_fn_auditar() | Auditoría de solicitud_credito. |
| `trg_cliente_cambios` | AFTER UPDATE en cliente ejecuta trg_fn_cliente_cambios() | Genera alertas por cambios sospechosos de ingresos o gastos. |
| `trg_credito_endeudamiento` | AFTER INSERT en credito ejecuta trg_fn_credito_endeudamiento() | Genera la alerta de sobreendeudamiento al desembolsar. |
| `trg_cuota_mora` | AFTER UPDATE en cuota ejecuta trg_fn_cuota_mora() | Genera la alerta de mora y la cierra al pagar la cuota. |
| `trg_detalle_cerrado` | BEFORE INSERT OR DELETE OR UPDATE en evaluacion_detalle ejecuta trg_fn_evaluacion_cerrada() | El detalle de una evaluación no se modifica. |
| `trg_evaluacion_cerrada` | BEFORE DELETE OR UPDATE en evaluacion_riesgo ejecuta trg_fn_evaluacion_cerrada() | Una evaluación cerrada no se modifica ni se borra. |
| `trg_solicitud_validar` | BEFORE INSERT OR UPDATE en solicitud_credito ejecuta trg_fn_solicitud_validar() | Valida límites del producto y que cliente y producto estén activos. |
| `trg_auditoria_inmutable` | BEFORE DELETE OR UPDATE en auditoria ejecuta trg_fn_auditoria_inmutable() | La bitácora no admite UPDATE ni DELETE. |
| `trg_auditoria_no_truncar` | BEFORE TRUNCATE en auditoria ejecuta trg_fn_auditoria_inmutable() | La bitácora no admite TRUNCATE. |
| `trg_auditoria_rol` | AFTER INSERT OR DELETE OR UPDATE en rol ejecuta trg_fn_auditar() | Auditoría de rol. |
| `trg_auditoria_usuario` | AFTER INSERT OR DELETE OR UPDATE en usuario ejecuta trg_fn_auditar() | Auditoría de usuario (sin la clave cifrada ni los contadores de acceso). |
| `trg_usuario_no_borrar` | BEFORE DELETE en usuario ejecuta trg_fn_usuario_proteger() | Los usuarios no se borran: se desactivan. |
| `trg_usuario_ultimo_admin` | AFTER UPDATE en usuario ejecuta trg_fn_usuario_proteger() | Siempre debe quedar un ADMIN activo. |

## Índices parciales

Índices con condición `WHERE`. Los que empiezan por `ux_` además son únicos.

| Índice | Tabla | Único | Para qué |
|--------|-------|-------|----------|
| `ix_cuota_por_cobrar` | cuota | No | Parcial: solo cuotas sin pagar, que son las que revisa el corte de mora. |
| `ux_alerta_cliente_abierta` | alerta | Sí | Único parcial: máximo una alerta abierta de cada tipo por cliente. |
| `ux_alerta_mora_abierta` | alerta | Sí | Único parcial: máximo una alerta de mora abierta por cuota (el corte de mora se puede repetir sin duplicar). |
| `ux_solicitud_en_tramite` | solicitud_credito | Sí | Único parcial: máximo una solicitud RADICADA o EN_REVISION por cliente y producto. |

## Claves foráneas

| Tabla | Columna | Apunta a | Al borrar |
|-------|---------|----------|-----------|
| alerta | `id_cuota` | cuota | RESTRICT |
| alerta | `id_cliente` | cliente | RESTRICT |
| alerta | `id_usuario_cierre` | usuario | RESTRICT |
| auditoria | `id_usuario` | usuario | RESTRICT |
| cliente | `id_sector` | sector_economico | RESTRICT |
| credito | `id_solicitud` | solicitud_credito | RESTRICT |
| credito | `id_usuario_desembolso` | usuario | RESTRICT |
| cuota | `id_credito` | credito | RESTRICT |
| evaluacion_detalle | `id_evaluacion` | evaluacion_riesgo | RESTRICT |
| evaluacion_detalle | `id_regla` | regla_riesgo | RESTRICT |
| evaluacion_riesgo | `id_solicitud` | solicitud_credito | RESTRICT |
| evaluacion_riesgo | `id_usuario_evalua` | usuario | RESTRICT |
| evaluacion_riesgo | `id_usuario_decide` | usuario | RESTRICT |
| pago | `id_credito` | credito | RESTRICT |
| pago | `id_usuario_registro` | usuario | RESTRICT |
| pago_cuota | `id_pago` | pago | RESTRICT |
| pago_cuota | `id_cuota` | cuota | RESTRICT |
| sesion | `id_usuario` | usuario | CASCADE |
| solicitud_credito | `id_cliente` | cliente | RESTRICT |
| solicitud_credito | `id_producto` | producto_credito | RESTRICT |
| solicitud_credito | `id_usuario_registro` | usuario | RESTRICT |
| usuario | `rol` | rol | RESTRICT |
