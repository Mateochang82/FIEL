"""Informe del proyecto: docs/informe.pdf (máximo 5 páginas, como pide la guía del curso).

Contenido que exige la guía: descripción del problema, modelo ER, diccionario de datos, diagrama de
arquitectura y justificación de cada función, procedimiento, vista y trigger.
Las cifras, las tablas, las columnas y los objetos se leen de la base en vivo.
"""
import datetime as dt

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import base
from .contenido import JUSTIFICACION
from .markdown_generado import comprobar_justificaciones

MAX_PAGINAS = 5
TINTA, TEXTO, TINTA_2, LINEA, HOJA = (colors.HexColor(c) for c in (base.TINTA, base.TEXTO, base.TINTA_2, base.LINEA, base.VELO))


def _estilos():
    for nombre, ruta in base.fuentes().items():
        pdfmetrics.registerFont(TTFont(nombre, str(ruta)))
    # Para que <b> y <i> dentro de un párrafo encuentren su variante.
    pdfmetrics.registerFontFamily("Archivo", normal="Archivo", bold="Archivo-Negra", italic="Archivo-Media", boldItalic="Archivo-Negra")
    comun =dict(fontName="Archivo", textColor=TEXTO, alignment=TA_LEFT)
    return {
        "titulo": ParagraphStyle("titulo", fontName="Archivo-Titulo", fontSize=25, leading=25, textColor=TINTA, spaceAfter=2),
        "sub": ParagraphStyle("sub", fontName="Archivo", fontSize=9.2, leading=12, textColor=TINTA_2),
        "h": ParagraphStyle("h", fontName="Archivo-Titulo", fontSize=13.6, leading=14, textColor=TINTA, spaceBefore=7, spaceAfter=3),
        "p": ParagraphStyle("p", fontSize=8.7, leading=11.6, spaceAfter=3.5, **comun),
        "vi": ParagraphStyle("vi", fontSize=8.7, leading=11.4, leftIndent=9, bulletIndent=1, spaceAfter=1.2, **comun),
        "celda": ParagraphStyle("celda", fontSize=7.3, leading=8.9, **comun),
        "celda_n": ParagraphStyle("celda_n", fontName="Archivo-Media", fontSize=7.3, leading=8.9, textColor=TEXTO),
        "cab": ParagraphStyle("cab", fontName="Archivo-Negra", fontSize=7.3, leading=8.9, textColor=colors.white),
        "pie": ParagraphStyle("pie", fontName="Archivo", fontSize=7.4, leading=9.4, textColor=TINTA_2),
    }


def _tabla(filas, anchos, e, cabecera=True):
    datos = [[Paragraph(str(c), e["cab"] if (cabecera and i == 0) else (e["celda_n"] if j == 0 else e["celda"])) for j, c in enumerate(f)]
             for i, f in enumerate(filas)]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
              ("TOPPADDING", (0, 0), (-1, -1), 1.8), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
              ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA)]
    if cabecera:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), TINTA), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HOJA])]
    t.setStyle(TableStyle(estilo))
    return t


def _imagen(ruta, ancho):
    from PIL import Image as PILImage
    with PILImage.open(ruta) as im:
        w, h = im.size
    return Image(str(ruta), width=ancho, height=ancho * h / w)


def generar():
    comprobar_justificaciones()
    e = _estilos()
    cat = base.catalogo()
    n = cat["conteo"]
    tablas = base.tablas()
    ANCHO = letter[0] - 3.2 * cm
    destino = base.DOCS / "informe.pdf"
    paginas = {"total": 0}

    def pie(lienzo, doc):
        paginas["total"] = max(paginas["total"], doc.page)
        lienzo.saveState()
        lienzo.setFont("Archivo", 7.4)
        lienzo.setFillColor(TINTA_2)
        lienzo.drawString(1.6 * cm, 1.0 * cm, f"{base.NOMBRE} · Proyecto Final de Bases de Datos, curso 2424 · Universidad del Norte")
        lienzo.drawRightString(letter[0] - 1.6 * cm, 1.0 * cm, f"Página {doc.page}")
        lienzo.restoreState()

    P = lambda s, estilo="p": Paragraph(s, e[estilo])  # noqa: E731
    V = lambda s: Paragraph(s, e["vi"], bulletText="•")  # noqa: E731
    h = []

    # ---------------------------------------------------------------- Página 1
    h += [P(f"{base.NOMBRE}: gestión de riesgo crediticio", "titulo"),
          P(f"{base.CURSO}. {base.UNIVERSIDAD}.", "sub"),
          P("Integrantes: " + "; ".join(base.PONENTES) + ".", "sub"),
          P(f"Repositorio: {base.REPOSITORIO}. En la nube: {base.EN_LA_NUBE}. Documento generado el {dt.date.today():%d/%m/%Y} a partir de la base de datos en ejecución.", "sub"),
          Spacer(1, 5)]
    h += [P("1. Descripción del problema", "h"),
          P("Una empresa que otorga créditos necesita decidir cada solicitud rápido y siempre con el mismo criterio. Cuando la decisión "
            "depende de quién atiende, dos solicitudes iguales reciben respuestas distintas, nadie puede explicar después por qué se aprobó "
            "un crédito y la mora se descubre tarde."),
          P(f"<b>{base.NOMBRE}</b> recibe solicitudes, evalúa el riesgo con reglas automáticas, decide, desembolsa, registra pagos y detecta la "
            "mora, dejando constancia de cada paso. La automatización es «construida»: reglas deterministas guardadas en la base de datos, "
            "sin inteligencia artificial. Con los mismos datos el resultado es siempre el mismo y se puede explicar regla por regla."),
          P("<b>Alcance.</b> Cubre el ciclo de un crédito desde la solicitud hasta el último pago. No calcula intereses de mora ni se conecta "
            "con centrales de riesgo. Todos los datos son ficticios."),
          P("2. Solución: seis pasos, cada uno a cargo de un objeto de la base", "h"),
          _tabla([["Paso", "Qué pasa", "Objeto de la base"],
                  ["1. Radicar", "Se registra la solicitud de un cliente para un producto; la base revisa límites y que el cliente esté activo.", "Trigger trg_solicitud_validar"],
                  ["2. Evaluar", "Cada regla activa se compara con los datos del cliente y suma puntos: el total es el puntaje de riesgo.", "Procedimiento sp_evaluar_solicitud (usa fn_puntaje_riesgo)"],
                  ["3. Decidir", "Riesgo bajo se aprueba y alto se rechaza. El riesgo medio lo decide un aprobador distinto de quien radicó.", "Procedimiento sp_decidir_solicitud"],
                  ["4. Desembolsar", "Se crea el crédito con todas sus cuotas, o nada.", "Procedimiento sp_desembolsar_credito"],
                  ["5. Cobrar", "Cada pago se reparte entre las cuotas más antiguas.", "Procedimiento sp_registrar_pago"],
                  ["6. Vigilar", "El corte de mora marca las cuotas vencidas y la base crea sola la alerta.", "sp_actualizar_mora y trigger trg_cuota_mora"]],
                 [2.2 * cm, ANCHO - 8.0 * cm, 5.8 * cm], e),
          P("3. Tecnología", "h"),
          V(f"<b>Base de datos:</b> {cat['motor']}, relacional, en el contenedor <b>db</b>. Se usa de verdad: claves foráneas y CHECK, transacciones con "
            "bloqueo de fila (FOR UPDATE), CREATE PROCEDURE con CALL, errores con SQLSTATE propio, índices únicos parciales, permisos por columna, "
            "funciones SECURITY DEFINER, pgcrypto y JSONB."),
          V("<b>Por qué relacional y no NoSQL:</b> los datos de un crédito tienen relaciones fijas y un pago debe guardarse completo o no guardarse. "
            "Eso lo garantizan las claves foráneas y las transacciones. La forma de los datos es estable y la consistencia es obligatoria; lo único "
            "variable (el antes y el después de la auditoría) se guarda en JSONB dentro del mismo motor."),
          V("<b>Backend:</b> Python 3.12, FastAPI, Uvicorn y psycopg 3, con consultas parametrizadas y una transacción por petición (app/src/)."),
          V("<b>Frontend:</b> HTML, CSS y JavaScript con módulos, sin framework y sin CDN (app/web/). Lo sirve el mismo contenedor <b>app</b>."),
          V("<b>Contenedores:</b> Docker y Docker Compose. Todo funciona en local y sin internet."),
          PageBreak()]

    # ---------------------------------------------------------------- Página 2
    h += [P("4. Modelo entidad-relación", "h"),
          P(f"{n['TABLA']} tablas en tres esquemas: <b>public</b> (13 tablas del negocio), <b>seguridad</b> (rol, usuario, sesion y auditoria) y "
            "<b>extensiones</b> (pgcrypto). El diagrama se genera leyendo la base en vivo; aquí se muestra la vista resumida, con las columnas clave. "
            "El diagrama completo, con todas las columnas, es docs/diagrama_er.png."),
          _imagen(base.DOCS / "diagrama_er_resumen.png", ANCHO),
          P("PK clave primaria; FK clave foránea; UK clave alternativa. Las líneas punteadas son las claves foráneas hacia usuario "
            "(quién radicó, evaluó, decidió, desembolsó o cerró).", "pie"),
          P("<b>Normalización hasta 3FN.</b> Cada columna guarda un solo valor y no hay grupos repetidos: las cuotas son filas de <i>cuota</i> y las reglas "
            "aplicadas son filas de <i>evaluacion_detalle</i> (1FN). En las tablas de clave compuesta todo depende de la clave completa: en <i>pago_cuota</i> "
            "el valor aplicado depende del pago y de la cuota (2FN). Ninguna columna depende de otra que no sea clave: el cliente guarda <i>id_sector</i>, "
            "no el nombre ni el riesgo del sector (3FN)."),
          P("<b>Lo que se calcula no se guarda:</b> días de mora, saldo, situación del crédito, antigüedad del cliente y si una regla aplicó salen de "
            "funciones y vistas. <b>Lo histórico sí se guarda</b> y un trigger lo protege: el puntaje y el nivel de cada evaluación y la tasa de cada "
            "crédito, porque las reglas y las tasas pueden cambiar después. Es el mismo caso del precio en una factura."),
          PageBreak()]

    # ---------------------------------------------------------------- Página 3
    filas = [["Tabla", "Qué guarda", "Columnas (PK, FK y UK marcadas)"]]
    for nombre, t in tablas.items():
        columnas = []
        for c in t["columnas"]:
            marcas = [m for m in ("PK", "FK", "UK") if m in c["claves"]]
            columnas.append(f"{c['columna']} ({', '.join(marcas)})" if marcas else c["columna"])
        filas.append([nombre if t["esquema"] == "public" else f"seguridad.{nombre}", t["descripcion"], ", ".join(columnas)])
    h += [P("5. Diccionario de datos", "h"),
          P("Resumen por tabla. El diccionario completo, con el tipo y la descripción de cada columna, está en docs/DICCIONARIO_DE_DATOS.md y se ve en "
            "vivo en la pantalla Sistema: sale de los comentarios (COMMENT ON) guardados en la propia base."),
          _tabla(filas, [3.1 * cm, 6.3 * cm, ANCHO - 9.4 * cm], e),
          PageBreak()]

    # ---------------------------------------------------------------- Página 4
    h += [P("6. Arquitectura", "h"),
          _imagen(base.DOCS / "arquitectura.png", ANCHO * 0.86),
          _tabla([["Contenedor", "Imagen", "Qué hace y por qué existe"],
                  ["db", "postgres:16.6-alpine (oficial, versión fija)", "Guarda los datos y toda la lógica. Su puerto 5432 no se publica: solo el contenedor app lo alcanza, por la red interna, con el host «db»."],
                  ["app", "python:3.12-slim (app/Dockerfile)", "Sirve la API REST y la página web en el puerto 8000, publicado solo en 127.0.0.1. Se conecta con el rol creditos_api, de permisos mínimos."]],
                 [1.8 * cm, 4.6 * cm, ANCHO - 6.4 * cm], e),
          Spacer(1, 3),
          P("El volumen <b>creditos_pgdata</b> conserva los datos aunque los contenedores se apaguen o se recreen. Los scripts sql/01 a 07 se cargan una "
            "sola vez, al crear el volumen. Hay healthcheck en los dos servicios y la aplicación espera a que la base esté sana (depends_on)."),
          P("7. Seguridad (todo vive en la base)", "h"),
          V("<b>Inicio de sesión obligatorio.</b> La clave se compara dentro de la base contra su hash bcrypt (pgcrypto). La sesión es un token "
            "aleatorio de 256 bits; la base guarda solo su huella SHA-256, con vencimiento de 8 horas. Cerrar sesión la borra."),
          V("<b>Tres niveles:</b> " + "; ".join(f"{r['codigo']} (nivel {r['nivel']})" for r in cat["roles"]) + ". En cada petición la función "
            "seguridad.fn_usuario_de_sesion decide: sin sesión responde RC401 (HTTP 401) y con rol insuficiente RC403 (HTTP 403)."),
          V("<b>Rol de la API con permisos mínimos:</b> no es superusuario, no puede leer clave_hash ni la tabla sesion, no puede tocar la auditoría "
            "ni insertar a mano créditos, pagos o evaluaciones: solo llamando a los procedimientos."),
          V("<b>Auditoría:</b> un trigger genérico guarda cada INSERT, UPDATE y DELETE de 12 tablas con el antes y el después en JSON, el usuario de "
            "la aplicación y el rol de la base. Otro trigger impide editarla o borrarla, incluso al dueño."),
          V("<b>Además:</b> bloqueo de la cuenta a los 5 intentos fallidos, usuarios que se desactivan en vez de borrarse, segregación de funciones "
            "(quien radica no decide), CSP estricta en la web y puerto de la base sin publicar."),
          P("8. Justificación de los objetos de la base", "h"),
          P(f"Procedimientos almacenados ({n['PROCEDIMIENTO']}). Cada CALL es todo o nada y empieza bloqueando su fila con FOR UPDATE."),
          _tabla([["Procedimiento", "Por qué es un procedimiento"]] + [[o["nombre"], JUSTIFICACION[o["nombre"]][0]] for o in base.objetos("PROCEDIMIENTO")],
                 [3.9 * cm, ANCHO - 3.9 * cm], e),
          PageBreak()]

    # ---------------------------------------------------------------- Página 5
    funciones = base.objetos("FUNCION")
    h += [P(f"Funciones ({n['FUNCION']}: {sum(1 for o in funciones if o['esquema'] == 'public')} de negocio y "
            f"{sum(1 for o in funciones if o['esquema'] == 'seguridad')} de seguridad)"),
          _tabla([["Función", "Por qué existe"]] + [[o["nombre"], JUSTIFICACION[o["nombre"]][0]] for o in funciones], [3.9 * cm, ANCHO - 3.9 * cm], e),
          Spacer(1, 4),
          P(f"Vistas ({n['VISTA']}). La vista multitabla es vw_cartera_vigente."),
          _tabla([["Vista", "Por qué existe"]] + [[o["nombre"], JUSTIFICACION[o["nombre"]][0]] for o in base.objetos("VISTA")], [3.9 * cm, ANCHO - 3.9 * cm], e),
          Spacer(1, 4),
          P(f"Triggers ({n['TRIGGER']} triggers que ejecutan {n['FUNCION_TRIGGER']} funciones de trigger)."),
          _tabla([["Función de trigger", "Por qué es un trigger"]] + [[o["nombre"], JUSTIFICACION[o["nombre"]][0]] for o in base.objetos("FUNCION_TRIGGER")],
                 [3.9 * cm, ANCHO - 3.9 * cm], e),
          Spacer(1, 4),
          P("<b>Pruebas.</b> tests/acceptance.py (contenedores, esquema, seguridad, CRUD con auditoría, borrado protegido, flujo completo, mora, rollback, "
            "concurrencia y persistencia) y tests/web/recorrido.cjs (la web a 390, 1024 y 1440 px, cada rol y sin recursos externos). Los informes de cada "
            "ejecución están en tests/resultados/. <b>Diferencia con la guía:</b> el equipo expone con 5 ponentes en unos 10 minutos (la guía dice 6 "
            "integrantes y de 15 a 20 minutos).", "pie")]

    doc = SimpleDocTemplate(str(destino), pagesize=letter, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm,
                            title=f"{base.NOMBRE}: gestión de riesgo crediticio", author="Proyecto Final de Bases de Datos, curso 2424")
    doc.build(h, onFirstPage=pie, onLaterPages=pie)
    assert paginas["total"] <= MAX_PAGINAS, f"El informe quedó de {paginas['total']} páginas y la guía permite máximo {MAX_PAGINAS}"
    print(f"   informe.pdf: {paginas['total']} páginas")
    return [destino]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
