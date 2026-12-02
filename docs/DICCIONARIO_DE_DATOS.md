# Diccionario de datos

> Este archivo lo escribe `docs/generar.py` leyendo la base de datos en vivo. No se edita a mano: para cambiarlo se cambia la base (o `docs/generadores/contenido.py`) y se regenera.

Base `creditos`, PostgreSQL 16.6. Generado el 01/12/2026.

Claves: **PK** clave primaria, **FK** clave foránea (con la tabla a la que apunta), **UK** clave alternativa (única).

## Esquema public: el negocio

### alerta

Avisos que la base genera sola con triggers: cuota en mora, cliente sobreendeudado o cambio sospechoso de datos.

Filas al generar: 3.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_alerta` | INTEGER | PK | Sí | Clave primaria. |
| `tipo` | VARCHAR(18) | – | Sí | MORA, SOBREENDEUDAMIENTO o CAMBIO_SOSPECHOSO. |
| `id_cuota` | INTEGER | FK a cuota | No | Cuota en mora (solo en alertas de tipo MORA). |
| `id_cliente` | INTEGER | FK a cliente | No | Cliente afectado (en alertas que no son de mora). |
| `mensaje` | VARCHAR(300) | – | Sí | Explicación de la alerta, escrita por el trigger. |
| `creada_en` | TIMESTAMPTZ | – | Sí | Fecha y hora en que se generó. |
| `cerrada_en` | TIMESTAMPTZ | – | No | Fecha y hora de cierre. Vacía = la alerta sigue abierta. |
| `id_usuario_cierre` | INTEGER | FK a usuario | No | Usuario que la cerró. Vacío si la cerró el sistema (por ejemplo, al pagarse la cuota). |
| `nota_cierre` | VARCHAR(300) | – | No | Qué se hizo para atender la alerta. |

### cliente

Persona natural o empresa que solicita crédito. Se puede eliminar solo si no tiene historial; si lo tiene, se desactiva.

Filas al generar: 10.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_cliente` | INTEGER | PK | Sí | Clave primaria. |
| `tipo_persona` | VARCHAR(8) | – | Sí | NATURAL (persona) o JURIDICA (empresa). |
| `tipo_documento` | VARCHAR(3) | UK | Sí | CC, CE, NIT o PAS. |
| `numero_documento` | VARCHAR(20) | UK | Sí | Número del documento. Junto con el tipo es único (clave alternativa). |
| `nombre` | VARCHAR(120) | – | Sí | Nombre completo o razón social. |
| `id_sector` | INTEGER | FK a sector_economico | Sí | Sector económico. Clave foránea a sector_economico. |
| `ingresos_mensuales` | NUMERIC(14,2) | – | Sí | Ingresos mensuales declarados, en pesos. Mayor que cero. |
| `gastos_mensuales` | NUMERIC(14,2) | – | Sí | Gastos mensuales declarados, en pesos (sin contar las cuotas de créditos de este sistema). |
| `fecha_inicio_actividad` | DATE | – | Sí | Desde cuándo trabaja o existe la empresa. La antigüedad se calcula, no se guarda. |
| `correo` | VARCHAR(120) | – | No | Correo de contacto (opcional). |
| `telefono` | VARCHAR(20) | – | No | Teléfono de contacto (opcional). |
| `ciudad` | VARCHAR(60) | – | Sí | Ciudad de residencia o domicilio. |
| `activo` | BOOLEAN | – | Sí | FALSE = cliente desactivado: conserva su historial pero no puede radicar solicitudes. |
| `creado_en` | TIMESTAMPTZ | – | Sí | Fecha y hora de registro. |

### credito

Crédito desembolsado a partir de una solicitud aprobada. El monto y el plazo son los de la solicitud y no se repiten aquí.

Filas al generar: 4.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_credito` | INTEGER | PK | Sí | Clave primaria. |
| `id_solicitud` | INTEGER | FK a solicitud_credito, UK | Sí | Solicitud que originó el crédito. Única: impide dos desembolsos de la misma solicitud. |
| `tasa_mensual` | NUMERIC(5,2) | – | Sí | Tasa pactada (porcentaje mes vencido). Copia histórica: la tasa del producto puede cambiar después. |
| `fecha_desembolso` | DATE | – | Sí | Fecha del desembolso. Las cuotas vencen cada mes a partir de esta fecha. |
| `estado` | VARCHAR(8) | – | Sí | VIGENTE o PAGADO. La mora no se guarda: se calcula con las cuotas y la fecha. |
| `id_usuario_desembolso` | INTEGER | FK a usuario | Sí | Usuario que desembolsó. |

### cuota

Plan de pagos de un crédito: una fila por cuota mensual. Las genera sp_desembolsar_credito.

Filas al generar: 84.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_cuota` | INTEGER | PK | Sí | Clave primaria. |
| `id_credito` | INTEGER | FK a credito, UK | Sí | Crédito al que pertenece. |
| `numero` | SMALLINT | UK | Sí | Número de la cuota dentro del crédito (1, 2, 3…). Único por crédito. |
| `fecha_vencimiento` | DATE | – | Sí | Fecha límite de pago. |
| `capital` | NUMERIC(14,2) | – | Sí | Parte de la cuota que abona al capital. |
| `interes` | NUMERIC(14,2) | – | Sí | Parte de la cuota que corresponde a intereses. |
| `estado` | VARCHAR(9) | – | Sí | PENDIENTE, VENCIDA (la marcó el corte de mora) o PAGADA. |

### evaluacion_detalle

Una fila por cada regla revisada en una evaluación: qué valor tenía el cliente y con qué condición se comparó. Resuelve la relación N:M entre evaluación y regla.

Filas al generar: 91.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_evaluacion` | INTEGER | PK, FK a evaluacion_riesgo | Sí | Evaluación a la que pertenece. Parte de la clave primaria. |
| `id_regla` | INTEGER | PK, FK a regla_riesgo | Sí | Regla revisada. Parte de la clave primaria. Por esta clave foránea una regla usada no se puede borrar. |
| `valor_observado` | NUMERIC(14,2) | – | Sí | Valor de la variable para esa solicitud en el momento de evaluar. |
| `operador` | VARCHAR(2) | – | Sí | Operador de la regla ese día (copia histórica: la regla puede cambiar después). |
| `umbral` | NUMERIC(14,2) | – | Sí | Umbral de la regla ese día (copia histórica). |
| `puntos` | SMALLINT | – | Sí | Puntos que valía la regla ese día (copia histórica). Solo cuentan si la condición se cumplió. |

### evaluacion_riesgo

Resultado de aplicar las reglas a una solicitud: una evaluación por solicitud. Cuando tiene decisión final queda cerrada y un trigger impide cambiarla.

Filas al generar: 7.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_evaluacion` | INTEGER | PK | Sí | Clave primaria. |
| `id_solicitud` | INTEGER | FK a solicitud_credito, UK | Sí | Solicitud evaluada. Única: impide dos evaluaciones de la misma solicitud. |
| `puntaje` | SMALLINT | – | Sí | Puntos de riesgo obtenidos el día de la evaluación (suma del detalle, mínimo 0). Hecho histórico: no se recalcula. |
| `nivel` | VARCHAR(5) | – | Sí | BAJO, MEDIO o ALTO según los cortes vigentes ese día (tabla parametro). |
| `id_usuario_evalua` | INTEGER | FK a usuario | Sí | Usuario que ejecutó la evaluación. |
| `evaluada_en` | TIMESTAMPTZ | – | Sí | Fecha y hora de la evaluación. |
| `decision_final` | VARCHAR(9) | – | No | APROBADA o RECHAZADA. Vacía mientras la solicitud está en revisión manual. |
| `decidida_en` | TIMESTAMPTZ | – | No | Fecha y hora del cierre de la evaluación. |
| `id_usuario_decide` | INTEGER | FK a usuario | No | Aprobador que decidió en revisión manual. Vacío cuando la decisión fue automática. |
| `observacion` | VARCHAR(300) | – | No | Justificación de la decisión manual. |

### pago

Dinero recibido para un crédito. Un pago puede cubrir varias cuotas; el reparto queda en pago_cuota.

Filas al generar: 12.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_pago` | INTEGER | PK | Sí | Clave primaria. |
| `id_credito` | INTEGER | FK a credito | Sí | Crédito que se está pagando. |
| `valor` | NUMERIC(14,2) | – | Sí | Valor recibido, en pesos. |
| `fecha_pago` | DATE | – | Sí | Fecha en que el cliente pagó. |
| `medio` | VARCHAR(13) | – | Sí | EFECTIVO, TRANSFERENCIA, PSE o CONSIGNACION. |
| `registrado_en` | TIMESTAMPTZ | – | Sí | Fecha y hora en que se registró en el sistema. |
| `id_usuario_registro` | INTEGER | FK a usuario | Sí | Usuario que registró el pago. |

### pago_cuota

Cuánto de cada pago se aplicó a cada cuota. Resuelve la relación N:M entre pago y cuota.

Filas al generar: 13.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_pago` | INTEGER | PK, FK a pago | Sí | Pago del que sale el dinero. Parte de la clave primaria. |
| `id_cuota` | INTEGER | PK, FK a cuota | Sí | Cuota que recibe el dinero. Parte de la clave primaria. |
| `valor_aplicado` | NUMERIC(14,2) | – | Sí | Valor del pago aplicado a esa cuota. |

### parametro

Umbrales generales del sistema (cortes de nivel de riesgo, endeudamiento máximo, duración de la sesión). Se cambian sin tocar el código.

Filas al generar: 7.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `clave` | VARCHAR(40) | PK | Sí | Clave primaria natural del parámetro. |
| `valor` | NUMERIC(14,2) | – | Sí | Valor numérico vigente. |
| `descripcion` | VARCHAR(200) | – | Sí | Qué controla el parámetro. |

### producto_credito

Líneas de crédito que ofrece la empresa, con sus condiciones.

Filas al generar: 4.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_producto` | INTEGER | PK | Sí | Clave primaria. |
| `nombre` | VARCHAR(80) | UK | Sí | Nombre de la línea de crédito, único. |
| `descripcion` | VARCHAR(200) | – | No | Para qué sirve el producto (opcional). |
| `tasa_mensual` | NUMERIC(5,2) | – | Sí | Tasa de interés en porcentaje mes vencido (por ejemplo 1.80). |
| `plazo_max_meses` | SMALLINT | – | Sí | Plazo máximo permitido, en meses. |
| `monto_min` | NUMERIC(14,2) | – | Sí | Monto mínimo que se puede solicitar. |
| `monto_max` | NUMERIC(14,2) | – | Sí | Monto máximo que se puede solicitar. |
| `activo` | BOOLEAN | – | Sí | FALSE = ya no se ofrece. |

### regla_riesgo

Reglas de riesgo parametrizables: «si VARIABLE OPERADOR UMBRAL, entonces suma PUNTOS». El administrador las cambia sin tocar el código.

Filas al generar: 14.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_regla` | INTEGER | PK | Sí | Clave primaria. |
| `codigo` | VARCHAR(10) | UK | Sí | Código corto y único de la regla (por ejemplo R01). |
| `nombre` | VARCHAR(120) | – | Sí | Qué mide la regla, en lenguaje claro. |
| `variable` | VARCHAR(24) | – | Sí | Dato que se mide. Lo calcula fn_valor_variable para cada solicitud. |
| `operador` | VARCHAR(2) | – | Sí | Comparación: <, <=, >, >=, = o <>. |
| `umbral` | NUMERIC(14,2) | – | Sí | Valor contra el que se compara la variable. |
| `puntos` | SMALLINT | – | Sí | Puntos de riesgo que suma la regla cuando se cumple. Negativo = la regla resta riesgo. |
| `activa` | BOOLEAN | – | Sí | FALSE = la regla no se aplica en evaluaciones nuevas. |

### sector_economico

Sectores económicos de los clientes, con su nivel de riesgo. Evita repetir el nombre del sector en cada cliente.

Filas al generar: 9.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_sector` | INTEGER | PK | Sí | Clave primaria. |
| `nombre` | VARCHAR(80) | UK | Sí | Nombre del sector, único. |
| `riesgo_sector` | SMALLINT | – | Sí | Riesgo propio del sector: 1 = muy estable, 5 = muy volátil. Lo usa la regla RIESGO_SECTOR. |
| `activo` | BOOLEAN | – | Sí | FALSE = ya no se ofrece para clientes nuevos. |

### solicitud_credito

Solicitud de crédito de un cliente para un producto. Su estado solo cambia por los procedimientos almacenados.

Filas al generar: 10.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_solicitud` | INTEGER | PK | Sí | Clave primaria. |
| `id_cliente` | INTEGER | FK a cliente | Sí | Cliente que solicita. Clave foránea a cliente. |
| `id_producto` | INTEGER | FK a producto_credito | Sí | Producto solicitado. Clave foránea a producto_credito. |
| `monto_solicitado` | NUMERIC(14,2) | – | Sí | Monto pedido, en pesos. Un trigger comprueba que esté dentro de los límites del producto. |
| `plazo_meses` | SMALLINT | – | Sí | Plazo pedido, en meses. Un trigger comprueba que no pase del máximo del producto. |
| `destino` | VARCHAR(200) | – | Sí | Para qué se usará el dinero. |
| `estado` | VARCHAR(12) | – | Sí | RADICADA → (evaluación) → APROBADA, EN_REVISION o RECHAZADA → DESEMBOLSADA. |
| `fecha_solicitud` | TIMESTAMPTZ | – | Sí | Fecha y hora de radicación. |
| `id_usuario_registro` | INTEGER | FK a usuario | Sí | Usuario que radicó la solicitud. No puede ser quien la apruebe en revisión manual. |

## Esquema seguridad: acceso y trazabilidad

### auditoria

Bitácora: una fila por cada INSERT, UPDATE o DELETE en las tablas importantes. Solo se le agregan filas; un trigger impide modificarla o borrarla.

Filas al generar: 105.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_auditoria` | BIGINT | PK | Sí | Clave primaria (identidad autogenerada). |
| `fecha` | TIMESTAMPTZ | – | Sí | Fecha y hora exactas del cambio. |
| `tabla` | VARCHAR(60) | – | Sí | Tabla que cambió. |
| `operacion` | VARCHAR(6) | – | Sí | INSERT, UPDATE o DELETE. |
| `id_registro` | VARCHAR(60) | – | Sí | Valor de la clave primaria de la fila que cambió. |
| `datos_antes` | JSONB | – | No | La fila antes del cambio, en JSON (vacío en un INSERT). |
| `datos_despues` | JSONB | – | No | La fila después del cambio, en JSON (vacío en un DELETE). |
| `id_usuario` | INTEGER | FK a usuario | No | Usuario de la aplicación que hizo el cambio. Vacío si el cambio se hizo directamente en la base. |
| `usuario_bd` | NAME | – | Sí | Rol de PostgreSQL con el que se abrió la conexión (el de la API o el dueño del esquema). |

### rol

Roles de la aplicación. El nivel numérico decide qué puede hacer cada uno: un nivel mayor incluye lo del menor.

Filas al generar: 3.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `codigo` | VARCHAR(12) | PK | Sí | Clave primaria natural del rol: ANALISTA, APROBADOR o ADMIN. |
| `nivel` | SMALLINT | UK | Sí | Nivel de acceso (1 a 9), único. Las funciones de sesión comparan este número con el nivel mínimo de cada acción. |
| `descripcion` | VARCHAR(200) | – | Sí | Qué puede hacer el rol, en lenguaje claro. |

### sesion

Sesiones abiertas. Solo se guarda el hash SHA-256 del token; el token lo tiene únicamente el navegador o el cliente de la API.

Filas al generar: 0.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `token_hash` | CHAR(64) | PK | Sí | SHA-256 (hexadecimal) del token aleatorio de 256 bits. Con el hash no se puede reconstruir el token. |
| `id_usuario` | INTEGER | FK a usuario | Sí | Usuario dueño de la sesión. |
| `creada_en` | TIMESTAMPTZ | – | Sí | Momento del inicio de sesión. |
| `expira_en` | TIMESTAMPTZ | – | Sí | Vencimiento (parámetro HORAS_SESION). Después de esta hora el token deja de servir. |

### usuario

Personas que operan la plataforma. No se borran: se desactivan, para conservar la trazabilidad.

Filas al generar: 3.

| Columna | Tipo | Claves | Obligatoria | Descripción |
|---------|------|--------|-------------|-------------|
| `id_usuario` | INTEGER | PK | Sí | Clave primaria (identidad autogenerada). |
| `nombre_usuario` | VARCHAR(30) | UK | Sí | Nombre para iniciar sesión: único, en minúsculas y sin espacios. |
| `nombre_completo` | VARCHAR(120) | – | Sí | Nombre de la persona. |
| `rol` | VARCHAR(12) | FK a rol | Sí | Rol asignado. Clave foránea a seguridad.rol. |
| `clave_hash` | TEXT | – | Sí | Hash bcrypt de la clave (pgcrypto). La clave en texto plano no se guarda. El rol de la API no puede leer esta columna. |
| `activo` | BOOLEAN | – | Sí | FALSE = usuario desactivado: no puede iniciar sesión y sus sesiones dejan de valer. |
| `intentos_fallidos` | SMALLINT | – | Sí | Claves erradas seguidas. Vuelve a 0 al entrar bien. |
| `bloqueado_hasta` | TIMESTAMPTZ | – | No | Si tiene fecha futura, la cuenta está bloqueada por demasiados intentos fallidos. |
| `creado_en` | TIMESTAMPTZ | – | Sí | Fecha y hora de creación. |
| `ultimo_acceso` | TIMESTAMPTZ | – | No | Último inicio de sesión correcto. |
