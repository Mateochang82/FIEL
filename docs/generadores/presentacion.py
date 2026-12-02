"""Presentación de la sustentación: docs/presentacion.pptx

13 diapositivas para 5 ponentes y unos 10 minutos. Cada diapositiva lleva en las notas del orador
lo que se dice. Las cifras salen de la base en vivo y de los informes reales de tests/resultados/.
"""
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from . import base
from .contenido import CONCLUSIONES, REPARTO

FUENTE, FUENTE_TITULO = "Segoe UI", "Segoe UI Semibold"       # fuentes de Windows: PowerPoint no incrusta la de la web


def _rgb(hexa):
    return RGBColor.from_string(hexa.lstrip("#").upper())


TINTA, TINTA_2, PAPEL, HOJA, BLANCO = (_rgb(c) for c in (base.TINTA, base.TINTA_2, base.PAPEL, base.HOJA, base.BLANCO))
BAJO, MEDIO, ALTO = (_rgb(c) for c in (base.BAJO, base.MEDIO, base.ALTO))


def resultados_de_pruebas():
    """Lee el resumen del informe más reciente de cada prueba. No se escribe ninguna cifra a mano."""
    carpeta = base.RAIZ / "tests" / "resultados"
    salida = {}
    for clave, patron in (("aceptacion", "aceptacion_*.md"), ("web", "web_*.md")):
        archivos = sorted(a for a in carpeta.glob(patron) if "error" not in a.name)
        if not archivos:
            salida[clave] = None
            continue
        m = re.search(r"Resumen: (\d+)/(\d+) comprobaciones correctas", archivos[-1].read_text(encoding="utf-8"))
        salida[clave] = {"bien": int(m.group(1)), "total": int(m.group(2)), "archivo": archivos[-1].name} if m else None
    return salida


class Lamina:
    def __init__(self, prs, ponente=None, oscura=False):
        self.s = prs.slides.add_slide(prs.slide_layouts[6])
        fondo = self.s.background.fill
        fondo.solid()
        fondo.fore_color.rgb = TINTA if oscura else PAPEL
        self.oscura = oscura
        self.color = BLANCO if oscura else TINTA
        if not oscura:
            self.texto(0.6, 0.32, 4, 0.35, base.NOMBRE, 12, negrita=True)
            self.linea(0.6, 0.72, 12.13)
        if ponente:
            self.texto(8.7, 0.32, 4.03, 0.35, base.PONENTES[ponente - 1], 11, color=TINTA_2, alinear=PP_ALIGN.RIGHT)

    def texto(self, x, y, an, al, contenido, tam, negrita=False, color=None, alinear=PP_ALIGN.LEFT, fuente=None, ancla=MSO_ANCHOR.TOP, interlinea=1.08):
        caja = self.s.shapes.add_textbox(Inches(x), Inches(y), Inches(an), Inches(al))
        tf = caja.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = ancla
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        lineas = contenido if isinstance(contenido, list) else [contenido]
        for i, linea in enumerate(lineas):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = alinear
            p.line_spacing = interlinea
            if i:
                p.space_before = Pt(tam * 0.45)
            r = p.add_run()
            r.text = linea
            r.font.size = Pt(tam)
            r.font.bold = negrita
            r.font.name = fuente or (FUENTE_TITULO if negrita else FUENTE)
            r.font.color.rgb = color or self.color
        return caja

    def titulo(self, contenido, sub=None):
        self.texto(0.6, 0.95, 12.1, 1.0, contenido, 32, negrita=True)
        if sub:
            self.texto(0.6, 1.78, 12.1, 0.5, sub, 16, color=TINTA_2)

    def linea(self, x, y, an, color=None):
        f = self.s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(an), Emu(12700))
        f.fill.solid()
        f.fill.fore_color.rgb = color or TINTA
        f.line.fill.background()

    def caja(self, x, y, an, al, relleno=None, borde=None):
        f = self.s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(an), Inches(al))
        f.adjustments[0] = 0.012
        f.fill.solid()
        f.fill.fore_color.rgb = relleno or HOJA
        if borde:
            f.line.color.rgb = borde
            f.line.width = Pt(1)
        else:
            f.line.fill.background()
        f.shadow.inherit = False
        return f

    def imagen(self, ruta, x, y, ancho=None, alto=None):
        if not ruta.exists():
            self.texto(x, y, ancho or 6, 0.5, f"(falta la imagen {ruta.name}: ejecutar el recorrido web)", 12, color=ALTO)
            return None
        return self.s.shapes.add_picture(str(ruta), Inches(x), Inches(y), Inches(ancho) if ancho else None, Inches(alto) if alto else None)

    def notas(self, contenido):
        self.s.notes_slide.notes_text_frame.text = contenido


def generar():
    cat = base.catalogo()
    n = cat["conteo"]
    pruebas = resultados_de_pruebas()
    funciones = base.objetos("FUNCION")
    de_negocio = sum(1 for o in funciones if o["esquema"] == "public")
    prs = Presentation()
    prs.core_properties.author = prs.core_properties.last_modified_by = base.AUTOR
    prs.core_properties.title = base.NOMBRE
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    # 1 ---------------------------------------------------------------- Portada
    L = Lamina(prs, oscura=True)
    L.texto(0.9, 1.9, 11.5, 1.6, base.NOMBRE, 88, negrita=True)
    L.texto(0.9, 3.55, 11.5, 0.8, base.MARCA["lema"], 26, color=_rgb("#d9dcf6"))
    L.linea(0.9, 4.6, 11.5, color=_rgb("#8087d8"))
    L.texto(0.9, 4.8, 11.5, 0.4, f"Proyecto Final de {base.CURSO}", 16)
    L.texto(0.9, 5.2, 11.5, 0.4, base.UNIVERSIDAD, 16, color=_rgb("#d9dcf6"))
    L.texto(0.9, 5.85, 11.5, 1.0, ["Integrantes: " + ", ".join(base.PONENTES)], 13, color=_rgb("#d9dcf6"))
    L.notas("Saludo y presentación del equipo. Decir el nombre del sistema y en una frase qué es: un sistema de gestión de riesgo crediticio "
            "cuya lógica vive en la base de datos.")

    # 2 ---------------------------------------------------------------- Problema
    L = Lamina(prs, ponente=1)
    L.titulo("Decidir un crédito no puede depender de quién atiende")
    for i, (cabeza, cuerpo) in enumerate([
            ("Respuestas distintas", "Dos solicitudes iguales reciben decisiones diferentes."),
            ("Decisiones sin explicación", "Después nadie puede decir por qué se aprobó un crédito."),
            ("Mora que se descubre tarde", "Las cuotas vencidas aparecen cuando ya hay varias.")]):
        x = 0.6 + i * 4.1
        L.caja(x, 2.6, 3.85, 2.5)
        L.texto(x + 0.3, 2.9, 3.3, 0.9, cabeza, 22, negrita=True)
        L.texto(x + 0.3, 3.85, 3.3, 1.1, cuerpo, 16, color=TINTA_2)
    L.texto(0.6, 5.6, 12.1, 0.9, "Hace falta un criterio único, que se pueda explicar y que deje rastro.", 22, negrita=True)
    L.notas("Una empresa que presta dinero necesita decidir rápido y siempre con el mismo criterio. Cuando la decisión depende de quién atiende "
            "pasan tres cosas: respuestas distintas para solicitudes iguales, decisiones que nadie puede explicar después y mora que se descubre tarde.")

    # 3 ---------------------------------------------------------------- Solución
    L = Lamina(prs, ponente=1)
    L.titulo("Seis pasos, cada uno a cargo de un objeto de la base", "Reglas deterministas guardadas en la base de datos. Sin inteligencia artificial.")
    pasos = [("1", "Radicar", "trg_solicitud_validar"), ("2", "Evaluar", "sp_evaluar_solicitud"), ("3", "Decidir", "sp_decidir_solicitud"),
             ("4", "Desembolsar", "sp_desembolsar_credito"), ("5", "Cobrar", "sp_registrar_pago"), ("6", "Vigilar", "sp_actualizar_mora y trg_cuota_mora")]
    L.linea(0.9, 3.38, 11.5)
    for i, (num, nombre, objeto) in enumerate(pasos):
        x = 0.6 + i * 2.05
        c = L.s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.05), Inches(3.08), Inches(0.6), Inches(0.6))
        c.fill.solid()
        c.fill.fore_color.rgb = TINTA
        c.line.fill.background()
        c.text_frame.text = num
        c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        c.text_frame.paragraphs[0].runs[0].font.size = Pt(16)
        c.text_frame.paragraphs[0].runs[0].font.bold = True
        c.text_frame.paragraphs[0].runs[0].font.color.rgb = BLANCO
        L.texto(x, 3.95, 1.95, 0.5, nombre, 20, negrita=True)
        L.texto(x, 4.5, 1.95, 1.2, objeto, 12.5, color=TINTA_2)
    L.texto(0.6, 6.0, 12.1, 0.8, "Con los mismos datos, el resultado es siempre el mismo, y se puede explicar regla por regla.", 18, color=TINTA_2)
    L.notas("El sistema recibe la solicitud, la evalúa con reglas automáticas, decide, desembolsa, registra los pagos y vigila la mora. "
            "En cada paso actúa un objeto de la base de datos. No hay inteligencia artificial: son reglas guardadas en una tabla.\n\n"
            "Frase de paso: «Para que eso funcione, los datos tienen que estar bien organizados. De eso habla mi compañero».")

    # 4 ---------------------------------------------------------------- Modelo
    L = Lamina(prs, ponente=2)
    L.titulo(f"{n['TABLA']} tablas en tercera forma normal", "Diagrama generado leyendo la base en vivo (vista resumida: solo columnas clave)")
    L.imagen(base.DOCS / "diagrama_er_resumen.png", 1.75, 2.3, alto=5.0)
    L.notas("El modelo tiene 17 tablas: 13 del negocio y 4 de seguridad. Este diagrama no se dibujó a mano: un script lo genera leyendo la base. "
            "Si la base cambia, el diagrama cambia. El diagrama completo, con todas las columnas, está en docs/diagrama_er.png: abrirlo si lo piden.")

    # 5 ---------------------------------------------------------------- 3FN
    L = Lamina(prs, ponente=2)
    L.titulo("Normalización: tres ejemplos del sistema")
    for i, (cabeza, cuerpo) in enumerate([
            ("1FN: un valor por columna", "Las cuotas son filas de la tabla cuota, no columnas cuota1, cuota2…"),
            ("2FN: depende de toda la clave", "En pago_cuota el valor aplicado depende del pago y de la cuota. La fecha del pago está en pago."),
            ("3FN: nada depende de otra columna", "El cliente guarda id_sector. El nombre y el riesgo del sector están en sector_economico.")]):
        x = 0.6 + i * 4.1
        L.caja(x, 2.2, 3.85, 2.25)
        L.texto(x + 0.25, 2.4, 3.4, 0.8, cabeza, 18, negrita=True)
        L.texto(x + 0.25, 3.2, 3.4, 1.2, cuerpo, 14, color=TINTA_2)
    L.caja(0.6, 4.75, 5.95, 2.2, relleno=_rgb(base.BAJO_FONDO))
    L.texto(0.85, 4.92, 5.5, 0.4, "Lo que se calcula no se guarda", 18, negrita=True)
    L.texto(0.85, 5.42, 5.5, 1.5, ["Días de mora, saldo, situación del crédito y antigüedad", "salen de funciones y vistas."], 14, color=TINTA_2)
    L.caja(6.75, 4.75, 5.98, 2.2, relleno=_rgb(base.MEDIO_FONDO))
    L.texto(7.0, 4.92, 5.5, 0.4, "Lo histórico sí se guarda", 18, negrita=True)
    L.texto(7.0, 5.42, 5.5, 1.5, ["El puntaje de cada evaluación y la tasa de cada crédito:", "las reglas pueden cambiar mañana. Un trigger los protege."], 14, color=TINTA_2)
    L.notas("Dos ejemplos de normalización: pago_cuota resuelve la relación de muchos a muchos entre pago y cuota; y el cliente guarda el código "
            "del sector, no su nombre. Una decisión más: lo que se puede calcular no se guarda (mora, saldo). El puntaje sí se guarda porque es un "
            "hecho histórico, como el precio en una factura.\n\nFrase de paso: «Estas tablas viven en un contenedor. Mi compañero explica dónde corre todo».")

    # 6 ---------------------------------------------------------------- Arquitectura
    L = Lamina(prs, ponente=3)
    L.titulo("Dos contenedores, una red interna y un volumen")
    L.imagen(base.DOCS / "arquitectura.png", 0.6, 2.05, ancho=8.3)
    L.texto(9.2, 2.2, 3.6, 4.6, ["db: PostgreSQL 16. Datos y lógica. Su puerto no se publica.",
                                   "app: Python y FastAPI. API y página web, puerto 8000.",
                                   "El volumen conserva los datos aunque se recreen los contenedores.",
                                   "En vivo: docker compose ps y docker inspect."], 17, color=TINTA_2)
    L.notas("Dos contenedores. db es PostgreSQL 16 y guarda los datos y toda la lógica. app es la aplicación en Python: sirve la API y la web.\n"
            "EN LA TERMINAL: docker compose ps. Señalar que la aplicación publica el 8000 y la base no publica ningún puerto.\n"
            "EN LA TERMINAL: docker inspect -f \"{{range .Config.Env}}{{println .}}{{end}}\" creditos-db-1. Señalar PG_VERSION=16.6 y POSTGRES_DB=creditos.")

    # 7 ---------------------------------------------------------------- Tecnología
    L = Lamina(prs, ponente=3)
    L.titulo("Por qué PostgreSQL, y por qué relacional")
    L.caja(0.6, 2.2, 5.95, 4.7)
    L.texto(0.9, 2.4, 5.4, 0.5, "Lo que el proyecto usa de verdad", 20, negrita=True)
    L.texto(0.9, 3.05, 5.4, 3.8, ["Claves foráneas, CHECK y UNIQUE", "Transacciones y bloqueo de fila (FOR UPDATE)", "Procedimientos con CALL",
                                   "Índices únicos parciales", "Permisos por columna y SECURITY DEFINER", "pgcrypto (bcrypt) y JSONB"], 17, color=TINTA_2)
    L.caja(6.75, 2.2, 5.98, 4.7)
    L.texto(7.05, 2.4, 5.4, 0.5, "Por qué no NoSQL", 20, negrita=True)
    L.texto(7.05, 3.05, 5.4, 3.8, ["Las relaciones son fijas: cuota, crédito, solicitud, cliente.",
                                    "Un pago se guarda completo o no se guarda.",
                                    "La forma de los datos es estable y la consistencia es obligatoria.",
                                    "Lo único variable, el antes y el después de la auditoría, va en una columna JSONB."], 17, color=TINTA_2)
    L.notas("Escogimos PostgreSQL, que es relacional. Un crédito tiene relaciones fijas y un pago debe guardarse completo o no guardarse: eso lo "
            "dan las claves foráneas y las transacciones. NoSQL sirve cuando la forma de los datos cambia mucho; aquí es estable.\n"
            "Backend: Python con FastAPI, en app/src. Frontend: HTML, CSS y JavaScript sin framework, en app/web.\n\n"
            "Frase de paso: «Ahora mi compañero muestra esa lógica funcionando».")

    # 8 ---------------------------------------------------------------- Funciones y procedimientos
    L = Lamina(prs, ponente=4)
    L.titulo(f"{n['FUNCION']} funciones y {n['PROCEDIMIENTO']} procedimientos")
    L.caja(0.6, 2.2, 5.95, 4.7)
    L.texto(0.9, 2.4, 5.4, 0.9, ["Función: calcula y devuelve un valor"], 19, negrita=True)
    L.texto(0.9, 3.15, 5.4, 3.6, ["fn_puntaje_riesgo: suma los puntos de las reglas que se cumplen", "fn_nivel_riesgo: BAJO, MEDIO o ALTO",
                                   "fn_dias_mora: días desde la cuota impaga más antigua", "fn_capacidad_pago: ingresos menos gastos menos cuotas",
                                   f"{de_negocio} de negocio y {n['FUNCION'] - de_negocio} de seguridad"], 17, color=TINTA_2)
    L.caja(6.75, 2.2, 5.98, 4.7)
    L.texto(7.05, 2.4, 5.4, 0.9, ["Procedimiento: una operación, todo o nada"], 19, negrita=True)
    L.texto(7.05, 3.15, 5.4, 3.6, ["sp_evaluar_solicitud", "sp_decidir_solicitud", "sp_desembolsar_credito", "sp_registrar_pago", "sp_actualizar_mora",
                                    "Cada uno bloquea su fila con FOR UPDATE: dos personas no pueden hacerlo dos veces."], 17, color=TINTA_2)
    L.notas("La función calcula y devuelve un valor. El procedimiento ejecuta una operación completa que cambia varias tablas: si un paso falla, "
            "se deshace todo. Mencionar el rollback: un pago mayor que la deuda no deja nada registrado.")

    # 9 ---------------------------------------------------------------- Vistas y triggers
    L = Lamina(prs, ponente=4)
    L.titulo(f"{n['VISTA']} vistas y {n['TRIGGER']} triggers")
    L.caja(0.6, 2.2, 5.95, 4.7)
    L.texto(0.9, 2.4, 5.4, 0.9, ["Vista: una consulta guardada"], 19, negrita=True)
    L.texto(0.9, 3.15, 5.4, 3.6, ["vw_cartera_vigente: une seis tablas (la vista multitabla)", "vw_mora_por_rango: cartera por días de atraso",
                                   "vw_detalle_evaluacion: qué reglas aplicaron", "vw_objetos_esquema: el inventario de la base, en vivo"], 17, color=TINTA_2)
    L.caja(6.75, 2.2, 5.98, 4.7)
    L.texto(7.05, 2.4, 5.4, 0.9, ["Trigger: se ejecuta solo"], 19, negrita=True)
    L.texto(7.05, 3.15, 5.4, 3.6, ["Auditoría: una función para 12 tablas", "Alerta cuando una cuota entra en mora",
                                    "Alerta de sobreendeudamiento al desembolsar", "Una evaluación cerrada no se puede cambiar",
                                    "La bitácora no se puede borrar"], 17, color=TINTA_2)
    L.notas("La vista es una consulta guardada: no duplica datos. El trigger se ejecuta solo cuando una tabla cambia.\n"
            "DEMO, PARTE 1 (web, como analista): entrar; abrir la solicitud 9; mostrar el puntaje preliminar; pulsar Evaluar riesgo; leer qué reglas "
            "aplicaron y cuántos puntos dio cada una; abrir «Ver esto mismo en la base» y pegar el SELECT en psql.\n\n"
            "Frase de paso: «La decisión la toma otro rol. Mi compañero cierra con la seguridad».")

    # 10 ---------------------------------------------------------------- Seguridad
    L = Lamina(prs, ponente=5)
    L.titulo("La seguridad vive en la base de datos")
    puntos = [("Inicio de sesión obligatorio", "La clave se compara dentro de la base contra su hash bcrypt."),
              ("Sesiones", "Token aleatorio; la base guarda solo su huella SHA-256. Vence a las 8 horas."),
              ("Tres niveles", "Analista 1, aprobador 2, admin 3. La base responde 401 o 403."),
              ("Rol mínimo de la API", "No lee las claves ni las sesiones. No toca la auditoría."),
              ("Auditoría", "Antes y después de cada cambio, con el usuario. Nadie puede borrarla."),
              ("Además", "Bloqueo a los 5 intentos, usuarios que no se borran, puerto de la base sin publicar.")]
    for i, (cabeza, cuerpo) in enumerate(puntos):
        x, y = 0.6 + (i % 3) * 4.1, 2.2 + (i // 3) * 2.45
        L.caja(x, y, 3.85, 2.2)
        L.texto(x + 0.25, y + 0.2, 3.4, 0.5, cabeza, 17, negrita=True)
        L.texto(x + 0.25, y + 0.8, 3.4, 1.3, cuerpo, 13.5, color=TINTA_2)
    L.notas("Todo esto vive en la base y se puede mostrar con psql. Quien decide el acceso es la base: cada petición llama a "
            "seguridad.fn_usuario_de_sesion, que responde con el usuario o con el error 401 o 403.")

    # 11 ---------------------------------------------------------------- Demo
    L = Lamina(prs, ponente=5)
    L.titulo("Demostración en vivo", "Agregar, ver en la base, eliminar, ver en la base")
    L.texto(0.6, 2.5, 5.6, 4.5, ["1. Cerrar sesión y entrar como aprobador", "2. Aprobar la solicitud y desembolsar", "3. Agregar un cliente en la web",
                                  "4. Verlo en la base con SELECT", "5. Eliminarlo en la web", "6. Ver en la base que ya no está y la auditoría",
                                  "7. Intentar borrar un cliente con historial"], 16, color=TINTA_2)
    L.imagen(base.CAPTURAS / "1440-23-solicitud-evaluando.png", 6.35, 2.55, ancho=6.4)
    L.notas("DEMO, PARTE 2. Cerrar sesión. Entrar como aprobador. Abrir la solicitud 9, aprobar con justificación y desembolsar.\n"
            "Clientes, Nuevo cliente, crear. En psql: SELECT id_cliente, nombre, activo FROM cliente ORDER BY id_cliente DESC LIMIT 3;\n"
            "Eliminar en la web. Repetir el SELECT. Luego: SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria ORDER BY id_auditoria DESC LIMIT 2;\n"
            "Claves: SELECT nombre_usuario, rol, left(clave_hash, 29) FROM usuario;\n"
            "Borrado impedido: DELETE FROM cliente WHERE id_cliente = 1;\n"
            "PLAN B: si algo falla, ejecutar .\\scripts\\demo_crud.ps1 -Pausa o mostrar las capturas de docs/capturas.")

    # 12 ---------------------------------------------------------------- Pruebas
    L = Lamina(prs, ponente=5)
    L.titulo("Probado de forma automática", "Cada prueba levanta un proyecto aislado, con volumen nuevo, y lo elimina al terminar")
    for i, (clave, nombre, que) in enumerate([
            ("aceptacion", "tests/acceptance.py", "Contenedores, esquema, seguridad, CRUD con auditoría, borrado protegido, flujo completo, mora, rollback, concurrencia y persistencia"),
            ("web", "tests/web/recorrido.cjs", "La web a 390, 1024 y 1440 px, ingreso y cierre de sesión, cada rol, flujo por la interfaz, sin errores de consola ni recursos externos")]):
        x = 0.6 + i * 6.15
        L.caja(x, 2.6, 5.95, 4.2)
        r = pruebas[clave]
        L.texto(x + 0.3, 2.8, 5.4, 1.3, f"{r['bien']} de {r['total']}" if r else "sin ejecutar", 54, negrita=True, color=BAJO if r and r["bien"] == r["total"] else ALTO)
        L.texto(x + 0.3, 4.2, 5.4, 0.4, nombre, 16, negrita=True)
        L.texto(x + 0.3, 4.7, 5.4, 1.6, que, 13.5, color=TINTA_2)
        L.texto(x + 0.3, 6.25, 5.4, 0.4, f"tests/resultados/{r['archivo']}" if r else "", 11, color=TINTA_2)
    L.notas("Dos pruebas automáticas. La de aceptación comprueba la base y la API, incluidas la concurrencia (10 peticiones simultáneas) y la "
            "persistencia al recrear los contenedores. El recorrido web comprueba la interfaz a tres anchos y con cada rol. Los informes están en tests/resultados.")

    # 13 ---------------------------------------------------------------- Conclusiones
    L = Lamina(prs, ponente=5)
    L.titulo("Conclusiones")
    L.texto(0.6, 2.2, 7.4, 4.8, CONCLUSIONES, 16, color=TINTA_2)
    L.caja(8.4, 2.2, 4.33, 4.7, relleno=_rgb(base.MEDIO_FONDO))
    L.texto(8.65, 2.4, 3.9, 0.5, "Lecciones aprendidas del equipo", 17, negrita=True)
    L.texto(8.65, 3.1, 3.9, 3.6, ["Pendiente: las escribe el equipo con su propia experiencia.", "Aquí no se inventó ninguna."], 14, color=TINTA_2)
    L.notas("Leer las conclusiones. Las lecciones aprendidas las debe escribir el equipo: reemplazar el recuadro antes de exponer.\n"
            "Cierre: «Gracias. Quedamos atentos a sus preguntas». Las respuestas a las preguntas probables están en docs/PREGUNTAS.md.")

    destino = base.DOCS / "presentacion.pptx"
    prs.save(destino)
    print(f"   presentacion.pptx: {len(prs.slides)} diapositivas; reparto: " + "; ".join(f"ponente {p} {t}" for _, p, t, _, _ in REPARTO))
    return [destino]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
