"""Textos escritos a mano que usan varios documentos.

JUSTIFICACION: por qué existe cada función, procedimiento, vista y función de trigger, y en qué
flujo se ve. Es lo que pide la guía del curso («justificación de cada función, procedimiento,
vista y trigger»). El generador comprueba que aquí estén EXACTAMENTE los objetos que hay en la
base: si se agrega o se quita uno y no se actualiza este archivo, la generación se detiene.
"""

# nombre -> (por qué existe, dónde se ve)
JUSTIFICACION = {
    # ---- Funciones de negocio ---------------------------------------------------------
    "fn_parametro": ("Lee un umbral de la tabla parametro, para que cambiarlo no exija tocar el código.", "La usan fn_nivel_riesgo, los triggers de alertas y el inicio de sesión"),
    "fn_pesos": ("Da formato de dinero legible a los mensajes de error y de alerta.", "Mensajes de la base que muestra la web"),
    "fn_cuota_mensual": ("Calcula la cuota fija en un solo lugar: la usan la evaluación, el plan de pagos y el endeudamiento, y así los tres coinciden.", "Pantallas Solicitud y Crédito"),
    "fn_compromiso_mensual": ("Suma lo que el cliente ya paga cada mes; es la base de la capacidad de pago y del endeudamiento.", "Pantalla Cliente"),
    "fn_capacidad_pago": ("Dice cuánto le queda libre al cliente. Se calcula en vez de guardarse para que nunca quede desactualizado.", "Pantalla Cliente; regla R03"),
    "fn_endeudamiento": ("Porcentaje del ingreso comprometido en cuotas. Es el dato que dispara la alerta de sobreendeudamiento.", "Pantalla Cliente; trigger de endeudamiento"),
    "fn_dias_mora": ("La mora depende de la fecha, así que no puede ser una columna: se calcula cuando se pregunta.", "Cartera, tablero y reglas R09 y R10"),
    "fn_saldo_credito": ("Obtiene el saldo de capital a partir de las cuotas y los pagos, sin guardar un saldo que pueda descuadrarse.", "Cartera y tablero"),
    "fn_valor_variable": ("Traduce el nombre de una variable de riesgo al dato real del cliente. Es lo que permite que las reglas sean datos y no código.", "Columna «Valor del cliente» de la evaluación"),
    "fn_cumple_regla": ("Aplica el operador de una regla. Hace que una regla sea configurable sin construir SQL a mano.", "Columna «Aplica» de la evaluación"),
    "fn_reglas_aplicadas": ("Explica el puntaje regla por regla: es la transparencia de la decisión.", "Tabla de reglas de la pantalla Solicitud"),
    "fn_puntaje_riesgo": ("Resume el riesgo de una solicitud en un número que siempre se obtiene igual con los mismos datos.", "sp_evaluar_solicitud y puntaje preliminar"),
    "fn_nivel_riesgo": ("Convierte el puntaje en BAJO, MEDIO o ALTO con cortes que el administrador puede cambiar.", "Evaluación y pantalla Reglas"),
    "fn_decision_por_nivel": ("Deja en un solo lugar la regla que va del nivel a la decisión, para no guardarla repetida en cada evaluación.", "Sello de la evaluación"),
    # ---- Funciones de seguridad ---------------------------------------------------------
    "fn_hash_token": ("Calcula la huella SHA-256 del token: la base nunca guarda el token.", "Tabla sesion"),
    "fn_validar_clave": ("Deja la política de claves en un solo lugar.", "Crear usuario y cambiar clave"),
    "fn_crear_usuario": ("Es la única vía para crear usuarios: cifra la clave con bcrypt dentro de la base.", "Pantalla Usuarios"),
    "fn_cambiar_clave": ("Reemplaza el hash y cierra las sesiones abiertas del usuario.", "Pantalla Usuarios"),
    "fn_iniciar_sesion": ("Compara la clave dentro de la base, crea la sesión y cuenta los intentos fallidos.", "Página de ingreso"),
    "fn_usuario_de_sesion": ("Decide el acceso en cada petición (errores RC401 y RC403) y anota el usuario para la auditoría.", "Todas las rutas de la API"),
    "fn_cerrar_sesion": ("Borra la sesión: el token deja de servir de inmediato.", "Botón Cerrar sesión"),
    # ---- Procedimientos -------------------------------------------------------------------
    "sp_evaluar_solicitud": ("Evaluar implica calcular, guardar la evaluación y su detalle, y cambiar el estado: varias tablas que deben cambiar juntas o no cambiar.", "Botón Evaluar riesgo"),
    "sp_decidir_solicitud": ("La decisión manual exige justificación y que no decida quien radicó; al cerrar la evaluación cambia también la solicitud.", "Botones Aprobar y Rechazar"),
    "sp_desembolsar_credito": ("Crear el crédito y todas sus cuotas es una sola operación: no puede quedar un crédito sin plan de pagos, ni dos créditos de una solicitud.", "Botón Desembolsar"),
    "sp_registrar_pago": ("Un pago toca pago, pago_cuota, cuota y crédito. Si el valor excede la deuda, todo se deshace.", "Botón Registrar pago"),
    "sp_actualizar_mora": ("El paso del tiempo no dispara nada en la base: hace falta un proceso que marque las cuotas vencidas.", "Botón Corte de mora"),
    # ---- Vistas -----------------------------------------------------------------------------
    "vw_creditos": ("Reúne en una consulta lo que se necesita para mostrar un crédito, con saldo y mora calculados.", "Pantallas Cartera y Crédito"),
    "vw_cartera_vigente": ("Vista multitabla principal: créditos sin terminar de pagar, con cliente, saldo y días de mora.", "Cartera y tablero"),
    "vw_mora_por_rango": ("Agrupa la cartera por días de atraso, como se analiza la mora en la práctica.", "Tablero"),
    "vw_solicitudes": ("Une la solicitud con su cliente, su producto, su evaluación y su crédito.", "Pantallas Solicitudes y Solicitud"),
    "vw_solicitudes_pendientes": ("Dice qué solicitudes esperan una acción, cuál es el siguiente paso y qué nivel puede darlo.", "Tablero"),
    "vw_resumen_riesgo": ("Cuenta las evaluaciones por nivel y decisión.", "Semáforo de riesgo del tablero"),
    "vw_detalle_evaluacion": ("Calcula, a partir de lo guardado, si cada regla aplicó y cuántos puntos sumó, sin almacenar ese resultado.", "Tabla de reglas de una evaluación"),
    "vw_alertas": ("Resuelve a qué cliente y crédito pertenece cada alerta, venga por la cuota o por el cliente.", "Pantalla Alertas y tablero"),
    "vw_indicadores": ("Entrega las cifras del tablero en una sola fila.", "Tablero"),
    "vw_objetos_esquema": ("Lee el catálogo de PostgreSQL para mostrar en vivo qué hay en la base.", "Pantalla Sistema y scripts/objetos.sql"),
    "vw_diccionario_datos": ("Convierte los comentarios de las columnas en un diccionario de datos que nunca se desactualiza.", "Pantalla Sistema y documentos"),
    "vw_filas_por_tabla": ("Muestra cuántas filas tiene cada tabla: se ve en vivo el efecto de un INSERT o un DELETE.", "Pantalla Sistema"),
    "vw_auditoria": ("Muestra la bitácora con el nombre del usuario en vez de su número.", "Pantalla Auditoría"),
    # ---- Funciones de trigger ------------------------------------------------------------------
    "trg_fn_auditar": ("La auditoría debe registrarse siempre, incluso si el cambio se hace directo en psql. Una sola función sirve para 12 tablas.", "Pantalla Auditoría"),
    "trg_fn_auditoria_inmutable": ("Ni el dueño de la base debe poder editar o borrar la bitácora.", "DELETE FROM auditoria falla"),
    "trg_fn_cuota_mora": ("La alerta de mora no puede depender de que alguien la cree; y al pagar, se cierra sola.", "Corte de mora y pagos"),
    "trg_fn_credito_endeudamiento": ("Vigila cada desembolso sin que nadie lo pida.", "Alerta al desembolsar"),
    "trg_fn_cliente_cambios": ("Detecta que mejoren los ingresos de un cliente justo antes de evaluarlo.", "Alerta de cambio sospechoso"),
    "trg_fn_evaluacion_cerrada": ("La evidencia de una decisión no se puede alterar después.", "UPDATE de una evaluación cerrada falla"),
    "trg_fn_solicitud_validar": ("Los límites del producto se cumplen en cualquier INSERT, venga de la API o de psql.", "Radicar una solicitud"),
    "trg_fn_usuario_proteger": ("Los usuarios no se borran, para conservar quién hizo cada cosa, y siempre debe quedar un administrador.", "Eliminar un usuario"),
}

# Reparto de la exposición: 5 ponentes, unos 10 minutos.
# (momento, ponente, minutos, contenido, diapositivas)
REPARTO = [
    ("Problema y solución", 1, "1:15", "Qué problema resuelve y los seis pasos de una solicitud", "1 a 3"),
    ("Modelo de datos", 2, "1:45", "Las 17 tablas, el diagrama ER y la tercera forma normal", "4 y 5"),
    ("Arquitectura y tecnología", 3, "1:45", "Dos contenedores, red, volumen, y por qué PostgreSQL", "6 y 7"),
    ("Lógica en la base y demo, parte 1", 4, "2:30", "Funciones, procedimientos, vistas y triggers; evaluar una solicitud en vivo", "8 y 9"),
    ("Seguridad, demo parte 2 y cierre", 5, "2:45", "Roles y sesiones; agregar, ver en la base, eliminar, ver en la base; conclusiones", "10 a 13"),
]

CONCLUSIONES = [
    "La decisión de crédito quedó en la base de datos: la aplicación solo pregunta y muestra.",
    "Cada decisión se puede explicar regla por regla y queda guardada sin que nadie pueda alterarla.",
    "Lo que se puede calcular no se guarda; lo histórico se guarda y se protege con triggers.",
    "La seguridad no depende de la interfaz: sin sesión o sin nivel, la base rechaza la operación.",
    "Todo es reproducible: un solo comando levanta el sistema y dos pruebas automáticas lo verifican.",
]
