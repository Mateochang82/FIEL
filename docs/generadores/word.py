"""Documentos Word:

    docs/Guia_de_estudio.docx                la guía de estudio (convertida de GUIA_DE_ESTUDIO.md) con el diccionario y los objetos como anexos
    docs/Manual_de_uso.docx                  qué es, quién lo usa y un ejemplo completo con capturas reales
    docs/Guion_5_ponentes_10_minutos.docx    qué dice y qué hace cada ponente, frases de paso y plan B

Las capturas del manual son las que deja el recorrido web (tests/web/recorrido.cjs) en docs/capturas/.
"""
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

from . import base
from .contenido import CONCLUSIONES, REPARTO

TINTA = RGBColor.from_string(base.TINTA.lstrip("#").upper())
TINTA_2 = RGBColor.from_string(base.TINTA_2.lstrip("#").upper())
TEXTO = RGBColor.from_string(base.TEXTO.lstrip("#").upper())
FUENTE = "Segoe UI"


# ---------------------------------------------------------------------------------------
# Piezas comunes
# ---------------------------------------------------------------------------------------
def _documento(titulo, subtitulo):
    doc = Document()
    doc.core_properties.author = doc.core_properties.last_modified_by = base.AUTOR
    doc.core_properties.title = titulo
    for seccion in doc.sections:
        seccion.left_margin = seccion.right_margin = Cm(2.2)
        seccion.top_margin = seccion.bottom_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = FUENTE
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = TEXTO
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FUENTE)
    for nivel, tam in ((1, 18), (2, 14), (3, 11.5)):
        estilo = doc.styles[f"Heading {nivel}"]
        estilo.font.name = "Segoe UI Semibold"
        estilo.font.size = Pt(tam)
        estilo.font.bold = True
        estilo.font.color.rgb = TINTA
        estilo.element.rPr.rFonts.set(qn("w:eastAsia"), "Segoe UI Semibold")
        estilo.paragraph_format.space_before = Pt(14 if nivel < 3 else 9)
        estilo.paragraph_format.space_after = Pt(5)
    p = doc.add_paragraph()
    r = p.add_run(titulo)
    r.font.size, r.font.bold, r.font.name = Pt(26), True, "Segoe UI Semibold"
    p.paragraph_format.space_after = Pt(2)
    p = doc.add_paragraph()
    r = p.add_run(subtitulo)
    r.font.size, r.font.color.rgb = Pt(11), TINTA_2
    p = doc.add_paragraph()
    r = p.add_run(f"{base.NOMBRE}. Proyecto Final de {base.CURSO}. {base.UNIVERSIDAD}.")
    r.font.size, r.font.color.rgb = Pt(9.5), TINTA_2
    p.paragraph_format.space_after = Pt(10)
    return doc


def _sombrear(celda, hexa):
    propiedades = celda._tc.get_or_add_tcPr()
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:color"), "auto")
    sombra.set(qn("w:fill"), hexa.lstrip("#"))
    propiedades.append(sombra)


_TROZOS = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def _en_linea(parrafo, texto, tam=None, color=None):
    """Escribe un texto con **negrita**, `código` y [enlaces](…) dentro de un párrafo."""
    for trozo in _TROZOS.split(texto):
        if not trozo:
            continue
        if trozo.startswith("**"):
            r = parrafo.add_run(trozo[2:-2])
            r.bold = True
        elif trozo.startswith("`"):
            r = parrafo.add_run(trozo[1:-1])
            r.font.name = "Consolas"
            r.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        elif trozo.startswith("["):
            r = parrafo.add_run(re.match(r"\[([^\]]+)\]", trozo).group(1).strip("`"))
        else:
            r = parrafo.add_run(trozo)
        if tam:
            r.font.size = Pt(tam)
        if color:
            r.font.color.rgb = color
    return parrafo


def _tabla(doc, filas, anchos=None, tam=9):
    t = doc.add_table(rows=len(filas), cols=len(filas[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, fila in enumerate(filas):
        for j, valor in enumerate(fila):
            celda = t.cell(i, j)
            celda.text = ""
            p = celda.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            if i == 0:
                _sombrear(celda, base.TINTA)
                r = p.add_run(str(valor))
                r.bold, r.font.size, r.font.color.rgb = True, Pt(tam), RGBColor(0xFF, 0xFF, 0xFF)
            else:
                if i % 2 == 0:
                    _sombrear(celda, base.HOJA)
                _en_linea(p, str(valor), tam=tam)
            if anchos:
                celda.width = Cm(anchos[j])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def _codigo(doc, lineas):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("\n".join(lineas))
    r.font.name, r.font.size = "Consolas", Pt(9)
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:color"), "auto")
    sombra.set(qn("w:fill"), "EEF3F0")
    p._p.get_or_add_pPr().append(sombra)


def _markdown(doc, texto, nivel_base=0, omitir_titulo=False):
    """Convierte a Word el Markdown que usa este proyecto: títulos, párrafos, listas, tablas, citas y bloques de código."""
    lineas = texto.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if linea.startswith("```"):
            bloque = []
            i += 1
            while i < len(lineas) and not lineas[i].startswith("```"):
                bloque.append(lineas[i])
                i += 1
            _codigo(doc, bloque)
        elif linea.startswith("#"):
            marcas = len(linea) - len(linea.lstrip("#"))
            titulo = linea[marcas:].strip()
            if not (omitir_titulo and marcas == 1):
                doc.add_heading(titulo, level=min(marcas + nivel_base, 3))
        elif linea.startswith("|"):
            filas = []
            while i < len(lineas) and lineas[i].startswith("|"):
                celdas = [c.strip() for c in lineas[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in celdas):
                    filas.append(celdas)
                i += 1
            ancho = max(len(f) for f in filas)
            _tabla(doc, [f + [""] * (ancho - len(f)) for f in filas])
            continue
        elif re.match(r"^\s*- ", linea):
            _en_linea(doc.add_paragraph(style="List Bullet"), re.sub(r"^\s*- ", "", linea))
        elif re.match(r"^\d+\. ", linea):
            _en_linea(doc.add_paragraph(style="List Number"), re.sub(r"^\d+\. ", "", linea))
        elif linea.startswith(">"):
            p = _en_linea(doc.add_paragraph(), linea.lstrip("> ").strip(), color=TINTA_2)
            p.paragraph_format.left_indent = Cm(0.6)
        elif linea.strip():
            parrafo = [linea.strip()]
            while i + 1 < len(lineas) and lineas[i + 1].strip() and not re.match(r"^(#|\||```|>|\s*- |\d+\. )", lineas[i + 1]):
                i += 1
                parrafo.append(lineas[i].strip())
            _en_linea(doc.add_paragraph(), " ".join(parrafo)).paragraph_format.space_after = Pt(6)
        i += 1


def _captura(doc, nombre, pie, ancho_cm=16.0, alto_maximo=1.05):
    """Inserta una captura de docs/capturas (reducida y, si es muy alta, recortada por abajo)."""
    origen = base.CAPTURAS / nombre
    if not origen.exists():
        p = doc.add_paragraph(f"(Falta la captura {nombre}: se genera con tests/web/recorrido.cjs)")
        p.runs[0].font.color.rgb = RGBColor(0xCD, 0x43, 0x2D)
        return
    destino = base.CACHE / f"doc-{nombre}"
    with Image.open(origen) as im:
        im = im.convert("RGB")
        if im.height > im.width * alto_maximo:
            im = im.crop((0, 0, im.width, int(im.width * alto_maximo)))
        if im.width > 1280:
            im = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
        im.save(destino, optimize=True)
    doc.add_picture(str(destino), width=Cm(ancho_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    r = p.add_run(pie)
    r.italic, r.font.size, r.font.color.rgb = True, Pt(9), TINTA_2
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)


# ---------------------------------------------------------------------------------------
# 1. Guía de estudio
# ---------------------------------------------------------------------------------------
def guia():
    doc = _documento("Guía de estudio", "Todo lo que hay que saber explicar en la sustentación")
    _markdown(doc, (base.DOCS / "GUIA_DE_ESTUDIO.md").read_text(encoding="utf-8"), omitir_titulo=True)
    for titulo, archivo in (("Anexo A. Diccionario de datos", "DICCIONARIO_DE_DATOS.md"), ("Anexo B. Objetos de la base de datos", "OBJETOS_DE_LA_BASE.md")):
        doc.add_page_break()
        doc.add_heading(titulo, level=1)
        _markdown(doc, (base.DOCS / archivo).read_text(encoding="utf-8"), nivel_base=1, omitir_titulo=True)
    destino = base.DOCS / "Guia_de_estudio.docx"
    doc.save(destino)
    return destino


# ---------------------------------------------------------------------------------------
# 2. Manual de uso
# ---------------------------------------------------------------------------------------
def manual():
    cat = base.catalogo()
    doc = _documento("Manual de uso", "Qué es, quién lo usa y un ejemplo completo, con capturas del sistema en ejecución")
    P = lambda s: _en_linea(doc.add_paragraph(), s)  # noqa: E731

    doc.add_heading("1. Qué es", level=1)
    P(f"**{base.NOMBRE}** es un sistema para una empresa que otorga créditos. Recibe solicitudes, evalúa el riesgo con reglas automáticas, decide, "
      "desembolsa, registra pagos y detecta la mora. Cada paso queda registrado: quién lo hizo, cuándo y con qué resultado.")
    P("La decisión no la toma la página web ni la aplicación: la toma la base de datos, con reglas que un administrador puede cambiar. "
      "Por eso cada resultado se puede explicar regla por regla.")
    _captura(doc, "1440-01-portada.png", "La portada es pública. Su formulario de ejemplo muestra cómo las reglas suman puntos y cambian la decisión.")
    sentidos = base.MARCA.get("porque", [])
    if sentidos:
        P(f"**Por qué se llama {base.NOMBRE}.** " + " ".join(f"**{s['titulo']}.** {s['texto']}" for s in sentidos))
    P("**Cómo se lee la pantalla.** Toda la interfaz es un formulario preimpreso guardado en una carpeta. Las pestañas de arriba son las pantallas. "
      "Lo impreso en azul (líneas, casillas y rótulos) es la estructura, igual para todas las filas; lo escrito en negro son los datos. "
      "Una casilla con X significa «sí». Los sellos dicen el estado, y el verde, el ámbar y el rojo solo se usan para el riesgo: bajo, medio y alto.")

    doc.add_heading("2. Quién lo usa", level=1)
    P("Hay tres roles. Cada nivel incluye lo que puede hacer el anterior.")
    _tabla(doc, [["Rol", "Nivel", "Qué puede hacer"]] + [[r["codigo"], str(r["nivel"]), r["descripcion"]] for r in cat["roles"]], anchos=[3, 1.5, 12])
    P("Los usuarios de demostración y sus claves de prueba están en un solo archivo del repositorio: `sql/usuarios_demo.csv`.")

    doc.add_heading("3. Cómo entrar y cómo salir", level=1)
    P("Abrir `http://127.0.0.1:8000/` y pulsar **Ingresar**. Sin una sesión válida la plataforma no abre: el servidor devuelve a la página de ingreso.")
    _captura(doc, "1440-04-ingresar.png", "Página de ingreso. La clave se compara dentro de la base de datos contra su hash bcrypt.")
    P("Para salir, pulsar el ícono de la esquina superior derecha, junto al nombre del usuario. La base borra la sesión y ese acceso deja de servir.")
    P("Si se escribe mal la clave cinco veces seguidas, la cuenta se bloquea cinco minutos. Un administrador puede desbloquearla en la pantalla Usuarios.")

    doc.add_heading("4. El tablero", level=1)
    P("Es la primera pantalla. Muestra la cartera vigente, el índice de mora, las solicitudes que esperan una acción y las alertas abiertas. "
      "Todo se lee de vistas de la base de datos.")
    _captura(doc, "1440-50-tablero.png", "Tablero: indicadores, semáforo de riesgo, mora por rango, solicitudes por atender y alertas.", alto_maximo=0.95)

    doc.add_heading("5. Ejemplo completo: de la solicitud al pago", level=1)
    doc.add_heading("Paso 1. Registrar al cliente (analista)", level=2)
    P("En **Clientes**, pulsar **Nuevo cliente**, llenar los datos y pulsar **Crear cliente**.")
    _captura(doc, "1440-20-cliente-formulario.png", "Formulario de cliente. La base valida los datos: por ejemplo, no admite dos clientes con el mismo documento.")
    _captura(doc, "1440-21-cliente-creado.png", "Ficha del cliente. El aviso trae el SELECT para ver la fila en psql.")
    doc.add_heading("Paso 2. Radicar la solicitud (analista)", level=2)
    P("En la ficha del cliente, pulsar **Nueva solicitud**, elegir el producto y escribir el monto, el plazo y el destino. La base comprueba que el monto "
      "y el plazo estén dentro de los límites del producto.")
    _captura(doc, "1440-22-solicitud-preliminar.png", "Solicitud radicada. Antes de evaluar ya se ve el puntaje que daría hoy.")
    doc.add_heading("Paso 3. Evaluar el riesgo (analista)", level=2)
    P("Pulsar **Evaluar riesgo**. La base aplica cada regla, suma los puntos y decide. La pantalla revela las reglas una por una.")
    _captura(doc, "1440-23-solicitud-evaluando.png", "La evaluación en curso: las reglas se van revelando y el puntaje se va sumando.")
    _captura(doc, "1440-24-solicitud-evaluada.png", "Resultado: qué reglas aplicaron, cuántos puntos dio cada una y la decisión.")
    P("Con riesgo **bajo** la solicitud queda aprobada sola. Con riesgo **alto** queda rechazada sola. Con riesgo **medio** pasa a revisión.")
    doc.add_heading("Paso 4. Decidir (aprobador)", level=2)
    P("Una solicitud en revisión la decide un aprobador, que debe escribir la justificación. Quien radicó la solicitud no puede decidirla.")
    _captura(doc, "1440-25-decision-manual.png", "Decisión manual, con su justificación. Después la evaluación no se puede modificar.")
    doc.add_heading("Paso 5. Desembolsar (aprobador)", level=2)
    P("En una solicitud aprobada, pulsar **Desembolsar**. La base crea el crédito y todas sus cuotas en una sola transacción.")
    _captura(doc, "1440-26-credito-desembolsado.png", "Crédito con su plan de pagos.")
    doc.add_heading("Paso 6. Registrar pagos (analista)", level=2)
    P("En el crédito, pulsar **Registrar pago**. El pago se reparte entre las cuotas más antiguas.")
    _captura(doc, "1440-27-pago-formulario.png", "Formulario de pago, con el valor que le falta a la siguiente cuota.")
    P("Si el valor es mayor que todo lo que falta por pagar, la base lo rechaza y no queda nada registrado.")
    _captura(doc, "1440-28-pago-rechazado-rollback.png", "Pago rechazado por la base: no quedó nada a medias.")
    doc.add_heading("Paso 7. Vigilar la mora (aprobador)", level=2)
    P("En **Cartera**, pulsar **Corte de mora**. La base marca las cuotas vencidas y crea una alerta por cada una. Al pagar la cuota, la alerta se cierra sola.")
    _captura(doc, "1440-29-corte-de-mora.png", "Cartera después del corte de mora.")
    _captura(doc, "1440-30-alertas.png", "Alertas. Las crean los triggers de la base, no las personas.")

    doc.add_heading("6. Agregar, ver en la base, eliminar y ver en la base", level=1)
    P("Cada vez que se crea o se elimina algo, el aviso muestra el comando para comprobarlo en `psql`. Y casi todas las pantallas tienen al final "
      "el bloque **Ver esto mismo en la base de datos**.")
    _captura(doc, "1440-41-cliente-eliminado.png", "Cliente eliminado. La auditoría conserva el INSERT y el DELETE.")
    P("Si el cliente tiene solicitudes, la base no deja eliminarlo: lo impide una clave foránea. En ese caso se desactiva.")
    _captura(doc, "1440-40-eliminar-impedido-por-la-base.png", "La base de datos impidió eliminar un cliente con historial.")
    _captura(doc, "1440-45-auditoria-antes-y-despues.png", "Auditoría: el antes y el después de un cambio, con el usuario que lo hizo.")
    P("Los usuarios no se borran: al «eliminar» uno queda desactivado, para conservar quién hizo cada operación.")
    _captura(doc, "1440-44-usuarios.png", "Usuarios. La clave nunca aparece: la aplicación no tiene permiso para leerla.", alto_maximo=0.8)

    doc.add_heading("7. El papel de la web, la API y la base", level=1)
    _tabla(doc, [["Parte", "Qué hace", "Qué no hace"],
                 ["Web (app/web)", "Muestra las pantallas, esconde lo que el rol no puede usar y llama a la API", "No guarda el token de sesión ni decide permisos"],
                 ["API (app/src)", "Recibe cada petición, le pregunta a la base quién es el usuario y llama a la función o al procedimiento", "No calcula el puntaje ni decide; no puede insertar a mano créditos ni pagos"],
                 ["Base de datos (sql)", "Valida, calcula, decide, guarda, audita y protege", "No depende de que la aplicación se acuerde de hacer algo"]],
           anchos=[3.2, 7, 6.3])
    P("Para ver la API: `http://127.0.0.1:8000/docs`.")
    _captura(doc, "1440-70-docs-swagger.png", "Documentación de la API (Swagger), servida localmente.", alto_maximo=0.62)

    doc.add_heading("8. La pantalla Sistema", level=1)
    P("Muestra en vivo lo que hay dentro de la base: con qué rol está conectada la aplicación, cuántos objetos hay de cada tipo, su lista y el "
      "diccionario de datos. Debajo de cada número está el comando de `psql` que lista lo mismo.")
    _captura(doc, "1440-62-sistema.png", "Pantalla Sistema: conexión, conteo de objetos y lista de tablas.", alto_maximo=1.1)

    doc.add_heading("9. Si algo falla", level=1)
    P("Los comandos para encender, apagar, inspeccionar y reiniciar los datos están en `docs/CHULETA_TERMINAL.md`, sección «Si algo falla».")
    destino = base.DOCS / "Manual_de_uso.docx"
    doc.save(destino)
    return destino


# ---------------------------------------------------------------------------------------
# 3. Guion de la exposición
# ---------------------------------------------------------------------------------------
# Una frase que explica el nombre, armada con los títulos de «porque» de app/marca.json.
_SENTIDOS = [s["titulo"][0].lower() + s["titulo"][1:] for s in base.MARCA.get("porque", [])]
PORQUE = (f"El nombre viene de {len(_SENTIDOS)} ideas: " + ", ".join(_SENTIDOS[:-1]) + f" y {_SENTIDOS[-1]}.") if len(_SENTIDOS) > 1 else ""
GUION = [
    (1, "Problema y solución", "1:15", "Diapositivas 1 a 3", [
        ("Buenos días. Somos el equipo de «NOMBRE». PORQUE Una empresa que presta dinero necesita decidir rápido y siempre con el mismo criterio.",
         "Diapositiva 1 (portada)."),
        ("Cuando la decisión depende de quién atiende pasan tres cosas: dos solicitudes iguales reciben respuestas distintas, nadie puede explicar "
         "después por qué se aprobó un crédito, y la mora se descubre tarde.", "Diapositiva 2."),
        ("«NOMBRE» recibe la solicitud, la evalúa con reglas automáticas, decide, desembolsa, registra los pagos y vigila la mora. Son seis pasos, y en "
         "cada uno actúa un objeto de la base de datos. No hay inteligencia artificial: son reglas guardadas en una tabla, y con los mismos datos el "
         "resultado es siempre el mismo.", "Diapositiva 3."),
    ], "Para que eso funcione, los datos tienen que estar bien organizados. De eso habla mi compañero."),
    (2, "Modelo de datos", "1:45", "Diapositivas 4 y 5", [
        ("El modelo tiene 17 tablas en tercera forma normal. Trece son del negocio: cliente, producto, solicitud, regla de riesgo, evaluación, crédito, "
         "cuota, pago y alerta, entre otras. Cuatro son de seguridad: rol, usuario, sesión y auditoría.", "Diapositiva 4. Si lo piden, abrir docs/diagrama_er.png."),
        ("Este diagrama no lo dibujamos a mano: un script lo genera leyendo la base en vivo. Si la base cambia, el diagrama cambia.", "Señalar las claves PK y FK."),
        ("Dos ejemplos de normalización. Un pago puede cubrir varias cuotas y una cuota puede recibir varios pagos: esa relación de muchos a muchos la "
         "resuelve la tabla pago_cuota. Y el cliente guarda el código del sector, no su nombre ni su riesgo, porque esos datos dependen del sector.", "Diapositiva 5."),
        ("Tomamos una decisión más: lo que se puede calcular no se guarda. Los días de mora y el saldo salen de funciones. En cambio, el puntaje de una "
         "evaluación sí se guarda, porque es un hecho histórico: las reglas pueden cambiar mañana y lo que se decidió hoy debe quedar como fue.", "Diapositiva 5."),
    ], "Estas tablas viven en un contenedor. Mi compañero explica dónde corre todo."),
    (3, "Arquitectura y tecnología", "1:45", "Diapositivas 6 y 7", [
        ("Tenemos dos contenedores. El primero, db, es PostgreSQL 16 y guarda los datos y toda la lógica. El segundo, app, es la aplicación en Python con "
         "FastAPI: sirve la API y la página web.", "Diapositiva 6."),
        ("Aquí están los dos, sanos. Fíjense en los puertos: la aplicación publica el 8000 y la base no publica ninguno. Nadie llega a la base sin pasar "
         "por la aplicación.", "Terminal: `docker compose ps`"),
        ("Estas son las variables del contenedor de la base. El motor es PostgreSQL 16.6 y la base se llama creditos.",
         "Terminal: `docker inspect -f \"{{range .Config.Env}}{{println .}}{{end}}\" creditos-db-1`"),
        ("Los datos quedan en un volumen: si apago o recreo los contenedores, siguen ahí.", "Docker Desktop, pestaña Volumes (opcional)."),
        ("Escogimos PostgreSQL, que es relacional, porque un crédito tiene relaciones fijas y un pago debe guardarse completo o no guardarse. Eso lo dan "
         "las claves foráneas y las transacciones. Un motor NoSQL sirve cuando la forma de los datos cambia mucho; aquí es estable y la consistencia es "
         "obligatoria.", "Diapositiva 7."),
    ], "Ahora mi compañero muestra esa lógica funcionando."),
    (4, "Lógica en la base y demostración, parte 1", "2:30", "Diapositivas 8 y 9; navegador y psql", [
        ("La base tiene 21 funciones, 5 procedimientos, 13 vistas y 22 triggers. La función calcula y devuelve un valor. El procedimiento ejecuta una "
         "operación completa, todo o nada. La vista es una consulta guardada. Y el trigger se ejecuta solo cuando una tabla cambia.", "Diapositivas 8 y 9, sin detenerse."),
        ("Entro como analista, que es el nivel 1. Sin iniciar sesión la plataforma no abre.", "Navegador: /ingresar, entrar como `analista`."),
        ("Esta solicitud está radicada. Antes de evaluarla ya se ve el puntaje que daría.", "Solicitudes, abrir la solicitud 9 (Carlos Andrés Polo Herrera)."),
        ("Al evaluar, la aplicación solo llama al procedimiento sp_evaluar_solicitud. La base aplica cada regla, suma los puntos y decide. Aquí se ve qué "
         "reglas aplicaron: menos de un año de actividad, 15 puntos; sector de riesgo alto, 15 puntos. Total 30: riesgo medio, pasa a revisión.",
         "Pulsar **Evaluar riesgo** y esperar a que termine de contar."),
        ("Lo mismo que muestra la pantalla está en la base.", "Abrir «Ver esto mismo en la base de datos», copiar el segundo comando y pegarlo en psql."),
        ("Como analista no puedo aprobarla: el botón ni aparece, y si llamara a la API la base respondería 403.", "Señalar que no hay botón Aprobar."),
    ], "La decisión la toma otro rol. Mi compañero cierra con la seguridad."),
    (5, "Seguridad, demostración parte 2 y cierre", "2:45", "Diapositivas 10 a 13; navegador y psql", [
        ("La seguridad vive en la base. Cierro sesión: la base borra la sesión y ese acceso deja de servir. Entro como aprobador, que es el nivel 2.",
         "Pulsar cerrar sesión; entrar como `aprobador`."),
        ("Ahora sí aparece la decisión. Escribo la justificación y apruebo. Desembolso: la base crea el crédito con sus 36 cuotas en una sola transacción.",
         "Abrir la solicitud 9, **Aprobar**, escribir la justificación, **Aprobar**; luego **Desembolsar**."),
        ("Agrego un cliente.", "Clientes, **Nuevo cliente**, llenar y **Crear cliente**."),
        ("Aquí está en la base.", "psql: `SELECT id_cliente, nombre, activo FROM cliente ORDER BY id_cliente DESC LIMIT 3;`"),
        ("Lo elimino, y ya no está.", "Web: **Eliminar**. psql: repetir el SELECT (flecha arriba)."),
        ("La auditoría guardó las dos operaciones, con el usuario que las hizo.",
         "psql: `SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria ORDER BY id_auditoria DESC LIMIT 2;`"),
        ("Las claves no se guardan: se guarda su hash. Ni la aplicación puede leerlo.", "psql: `SELECT nombre_usuario, rol, left(clave_hash, 29) FROM usuario;`"),
        ("Y si intento borrar un cliente con historial, la base lo impide con una clave foránea.", "psql: `DELETE FROM cliente WHERE id_cliente = 1;`"),
        ("Todo esto lo comprobamos con dos pruebas automáticas, de la base y de la web. En resumen: la decisión de crédito quedó en la base de datos, "
         "cada decisión se puede explicar regla por regla, y la seguridad no depende de la interfaz. Gracias. Quedamos atentos a sus preguntas.",
         "Diapositivas 12 y 13."),
    ], None),
]


def guion():
    doc = _documento("Guion de la exposición", "5 ponentes, unos 10 minutos, con demostración en vivo")
    P = lambda s: _en_linea(doc.add_paragraph(), s)  # noqa: E731
    V = lambda s: _en_linea(doc.add_paragraph(style="List Bullet"), s)  # noqa: E731

    doc.add_heading("1. Datos de la exposición", level=1)
    _tabla(doc, [["Dato", "Valor"],
                 ["Ponentes", "5: " + "; ".join(base.PONENTES)],
                 ["Duración", "Unos 10 minutos, más las preguntas"],
                 ["Diferencia con la guía oficial", "La guía dice equipos de 6 y de 15 a 20 minutos más 5 de preguntas. El equipo indicó 5 ponentes y unos 10 minutos."],
                 ["Fecha y hora", "Pendiente: la confirma el equipo"],
                 ["Presentación", "docs/presentacion.pptx (13 diapositivas, con este mismo texto en las notas)"]], anchos=[5, 11.5])
    P("**Pendiente del equipo:** escribir los nombres reales (en `docs/generadores/base.py`, lista `PONENTES`, y regenerar con `docs/generar.py`), "
      "hacer un ensayo cronometrado y escribir las lecciones aprendidas en la última diapositiva.")

    doc.add_heading("2. Reparto", level=1)
    _tabla(doc, [["Ponente", "Momento", "Tiempo", "Contenido", "Diapositivas"]] +
           [[base.PONENTES[p - 1], momento, tiempo, contenido, diapos] for momento, p, tiempo, contenido, diapos in REPARTO], anchos=[3.6, 3.6, 1.5, 5.6, 2.2])
    P("Los tiempos suman 10 minutos. La guía sugiere seis momentos en 18 minutos; aquí se conservan los seis, comprimidos y repartidos entre cinco personas.")

    doc.add_heading("3. Antes de empezar", level=1)
    for paso in ["Ejecutar `.\\scripts\\abrir_todo.ps1`: abre Docker, los contenedores, el navegador, los documentos, el editor y la terminal con psql.",
                 "Si se ensayó antes, volver a los datos iniciales: `docker compose down -v` y `docker compose up -d --build`. Así la solicitud 9 vuelve a estar sin evaluar.",
                 "Dejar el navegador en la página de ingreso, con la sesión cerrada y el zoom al 110 %.",
                 "Dejar una pestaña de la terminal dentro de psql y otra en la carpeta del proyecto. Agrandar la letra de la terminal.",
                 "Tener a la mano `sql/usuarios_demo.csv` (usuarios y claves de demostración).",
                 "Abrir `docs/diagrama_er.png` por si piden el diagrama completo.",
                 "No hace falta internet. Solo las páginas de GitHub lo necesitan."]:
        V(paso)

    doc.add_heading("4. Guion por ponente", level=1)
    for numero, momento, tiempo, apoyo, pasos, frase in GUION:
        doc.add_heading(f"{base.PONENTES[numero - 1]}: {momento} ({tiempo})", level=2)
        P(f"Apoyo: {apoyo}.")
        _tabla(doc, [["Lo que digo", "Lo que hago en pantalla"]] + [[digo.replace("PORQUE", PORQUE).replace("NOMBRE", base.NOMBRE), hago] for digo, hago in pasos], anchos=[10, 6.5], tam=9.5)
        if frase:
            P(f"**Frase de paso:** «{frase}»")

    doc.add_heading("5. La demostración, de corrido", level=1)
    P("Es la parte que más se debe ensayar. El orden es: dos roles distintos, y luego agregar, ver en la base, eliminar y ver en la base.")
    _tabla(doc, [["Paso", "En la web", "En psql"],
                 ["1", "Entrar como `analista`. Abrir la solicitud 9 y pulsar **Evaluar riesgo**", "`SELECT codigo, regla, aplica, puntos_obtenidos FROM vw_detalle_evaluacion WHERE id_solicitud = 9 ORDER BY codigo;`"],
                 ["2", "Cerrar sesión. Entrar como `aprobador`. **Aprobar** y **Desembolsar**", "`SELECT * FROM vw_cartera_vigente;`"],
                 ["3", "Clientes, **Nuevo cliente**, **Crear cliente**", "`SELECT id_cliente, nombre, activo FROM cliente ORDER BY id_cliente DESC LIMIT 3;`"],
                 ["4", "En la ficha, **Eliminar**", "Repetir el SELECT anterior"],
                 ["5", "", "`SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria ORDER BY id_auditoria DESC LIMIT 2;`"],
                 ["6", "Intentar eliminar a un cliente con historial (aviso de la base)", "`DELETE FROM cliente WHERE id_cliente = 1;`"]], anchos=[1.2, 6.3, 9])
    P("Si falta tiempo, se omiten el paso 2 y el paso 6. Lo que no se debe omitir: el inicio de sesión con dos roles y el recorrido agregar, ver, eliminar, ver.")

    doc.add_heading("6. Plan B si algo falla", level=1)
    _tabla(doc, [["Si pasa esto", "Hacer esto"],
                 ["Docker Desktop no abre («The file cannot be accessed by the system»)", "Cerrarlo, renombrar `%LOCALAPPDATA%\\Docker\\run` y `%LOCALAPPDATA%\\docker-secrets-engine`, y abrirlo otra vez. Nunca «Reset to factory defaults»."],
                 ["La página no carga", "`docker compose ps`; si no hay contenedores, `docker compose up -d`."],
                 ["Un usuario quedó bloqueado por claves erradas", "Entrar con otro usuario, o en psql: `UPDATE usuario SET intentos_fallidos = 0, bloqueado_hasta = NULL;`"],
                 ["La solicitud 9 ya estaba evaluada", "Usar la 8 (riesgo bajo) o la 10 (riesgo alto), o radicar una nueva."],
                 ["La web falla en plena demostración", "Ejecutar `.\\scripts\\demo_crud.ps1 -Pausa`: hace el mismo recorrido por la API y por psql."],
                 ["No hay proyector o no hay tiempo", "Mostrar las capturas de `docs/capturas` y el informe `docs/informe.pdf`."],
                 ["Se dañaron los datos", "`docker compose down -v` y `docker compose up -d --build` (tarda menos de un minuto)."]], anchos=[6.5, 10])

    doc.add_heading("7. Cierre", level=1)
    for c in CONCLUSIONES:
        V(c)
    P("Las respuestas cortas a las preguntas probables están en `docs/PREGUNTAS.md`.")
    destino = base.DOCS / "Guion_5_ponentes_10_minutos.docx"
    doc.save(destino)
    return destino


def generar():
    return [guia(), manual(), guion()]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
