"""Comprobación de coherencia: que el SQL, la API, la web y los documentos hablen de lo mismo.

Compara, contra la base de datos en ejecución y la API en ejecución:
  1. cada objeto de la base que se nombra (fn_…, sp_…, vw_…, trg_…, ux_…, ix_…) en la API, la web y los documentos existe de verdad;
  2. cada ruta que la web llama y cada ruta que los documentos mencionan existe en la API;
  3. las cifras que dan los documentos (17 tablas, 21 funciones…) son las de la base;
  4. las 17 tablas aparecen en la guía, el diccionario, el informe y el diagrama;
  5. las pantallas que nombran los documentos existen en el menú de la plataforma;
  6. los archivos que citan los documentos existen;
  7. el nombre del producto es el de app/marca.json en todos lados, y no queda rastro del proyecto anterior.

Lee Markdown, PDF, PowerPoint y Word. Necesita el entorno de docs (docs/requirements.txt):
    docs/.venv/Scripts/python tests/coherencia.py
    BASE=http://127.0.0.1:8010 docs/.venv/Scripts/python tests/coherencia.py      (si la app corre en otro puerto)
Guarda el informe en tests/resultados/coherencia_<fecha>.md
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):
    _flujo.reconfigure(encoding="utf-8", errors="replace")

RAIZ = Path(__file__).resolve().parent.parent
BASE = os.getenv("BASE", "http://127.0.0.1:8000")
EJECUCION = dt.datetime.now().strftime("%Y%m%d%H%M%S")
MARCA = json.loads((RAIZ / "app" / "marca.json").read_text(encoding="utf-8"))["nombre"]

lineas, resultados = [], []


def log(m=""):
    print(m, flush=True)
    lineas.append(m)


def ok(nombre, condicion, evidencia=""):
    resultados.append((nombre, bool(condicion)))
    log(f"[{'OK ' if condicion else 'FALLA'}] {nombre}" + (f"  ->  {evidencia}" if evidencia else ""))


def psql(sql):
    r = subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-U", "creditos_owner", "-d", "creditos", "-At", "-c", sql],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


# ---------------------------------------------------------------------------------------
# Lectura de textos
# ---------------------------------------------------------------------------------------
def texto_pdf(ruta):
    import pymupdf
    with pymupdf.open(ruta) as d:
        return "\n".join(p.get_text() for p in d)


def texto_pptx(ruta):
    from pptx import Presentation
    partes = []
    for lamina in Presentation(ruta).slides:
        for forma in lamina.shapes:
            if forma.has_text_frame:
                partes.append(forma.text_frame.text)
        if lamina.has_notes_slide:
            partes.append(lamina.notes_slide.notes_text_frame.text)
    return "\n".join(partes)


def texto_docx(ruta):
    from docx import Document
    d = Document(ruta)
    partes = [p.text for p in d.paragraphs]
    for tabla in d.tables:
        for fila in tabla.rows:
            partes += [c.text for c in fila.cells]
    return "\n".join(partes)


def main():
    log(f"# Comprobación de coherencia · {dt.datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"- Base: contenedor db del proyecto en ejecución · API: {BASE} · Producto: «{MARCA}»")

    # ---- La verdad: lo que hay en la base y en la API -----------------------------------
    objetos = {f.split("|")[1]: f.split("|")[0] for f in psql("SELECT tipo, nombre FROM vw_objetos_esquema").splitlines()}
    conteo = dict(f.split("|") for f in psql("SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY tipo").splitlines())
    conteo = {k: int(v) for k, v in conteo.items()}
    tablas = set(psql("SELECT tabla FROM vw_filas_por_tabla").splitlines())
    de_negocio = int(psql("SELECT count(*) FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND prokind = 'f' AND prorettype <> 'trigger'::regtype"))
    tablas_public = int(psql("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"))
    auditadas = int(psql("SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'trg_auditoria_%' AND tgname NOT IN ('trg_auditoria_inmutable', 'trg_auditoria_no_truncar')"))
    with urllib.request.urlopen(f"{BASE}/openapi.json", timeout=15) as r:
        api = json.load(r)
    rutas_api = {(metodo.upper(), ruta) for ruta, metodos in api["paths"].items() for metodo in metodos}
    log(f"- En la base: {conteo['TABLA']} tablas, {conteo['VISTA']} vistas, {conteo['FUNCION']} funciones ({de_negocio} de negocio), "
        f"{conteo['PROCEDIMIENTO']} procedimientos, {conteo['TRIGGER']} triggers. En la API: {len(rutas_api)} operaciones.")

    def existe_ruta(metodo, ruta):
        ruta = ruta.split("?")[0].rstrip("/") or "/"
        for m, patron in rutas_api:
            if m != metodo:
                continue
            exp = "^" + re.sub(r"\{[^}]+\}", "[^/]+", patron) + "$"
            if re.match(exp, ruta):
                return True
        return False

    # ---- Los textos ------------------------------------------------------------------------
    docs = RAIZ / "docs"
    fuentes = {
        "README.md": (RAIZ / "README.md").read_text(encoding="utf-8"),
        **{f"docs/{a.name}": a.read_text(encoding="utf-8") for a in sorted(docs.glob("*.md"))},
        "docs/informe.pdf": texto_pdf(docs / "informe.pdf"),
        "docs/presentacion.pptx": texto_pptx(docs / "presentacion.pptx"),
        **{f"docs/{a.name}": texto_docx(a) for a in sorted(docs.glob("*.docx"))},
    }
    codigo = {
        **{str(a.relative_to(RAIZ)).replace("\\", "/"): a.read_text(encoding="utf-8") for a in sorted((RAIZ / "app" / "src").rglob("*.py"))},
        **{str(a.relative_to(RAIZ)).replace("\\", "/"): a.read_text(encoding="utf-8") for a in sorted((RAIZ / "app" / "web").rglob("*"))
           if a.suffix in (".js", ".html") and "vendor" not in a.parts},
        **{f"scripts/{a.name}": a.read_text(encoding="utf-8-sig") for a in sorted((RAIZ / "scripts").glob("*")) if a.is_file()},
    }
    log(f"- Documentos leídos: {len(fuentes)} · archivos de código leídos: {len(codigo)}")

    # ---------------------------------------------------------------------------------
    log("\n## 1. Los objetos de la base que se nombran existen")
    patron = re.compile(r"\b((?:fn|sp|vw|trg|ux|ix)_[a-z0-9_]*[a-z0-9])\b")
    for origen, grupo in (("documentos", fuentes), ("código de la API, la web y los scripts", codigo)):
        inventados = {}
        nombrados = set()
        for nombre, texto in grupo.items():
            for objeto in set(patron.findall(texto)):
                nombrados.add(objeto)
                if objeto not in objetos and objeto not in ("trg_fn", "trg_auditoria", "fn_usuario", "ix_auditoria"):
                    inventados.setdefault(objeto, []).append(nombre)
        ok(f"En los {origen}: los {len(nombrados)} objetos nombrados existen en la base", not inventados,
           "; ".join(f"{o} (en {', '.join(sorted(set(d))[:3])})" for o, d in sorted(inventados.items())))

    sin_mencion = [o for o, t in objetos.items() if t in ("FUNCION", "PROCEDIMIENTO", "VISTA", "FUNCION_TRIGGER")
                   and o not in fuentes["docs/OBJETOS_DE_LA_BASE.md"]]
    ok("Cada función, procedimiento, vista y función de trigger de la base está documentado en OBJETOS_DE_LA_BASE.md", not sin_mencion, ", ".join(sin_mencion))
    sin_uso = [o for o, t in objetos.items() if t in ("PROCEDIMIENTO", "VISTA") and not any(o in texto for n, texto in codigo.items() if n.startswith("app/src"))
               and o not in ("vw_cartera_vigente",)]
    ok("Cada procedimiento y cada vista se usa desde la API", not sin_uso, ", ".join(sin_uso))

    # ---------------------------------------------------------------------------------
    log("\n## 2. Las rutas que usa la web y las que citan los documentos existen en la API")
    llamadas, malas = set(), []
    for nombre, texto in codigo.items():
        if not nombre.startswith("app/web/js") or nombre.endswith("/api.js"):
            continue
        for m in re.finditer(r"""\bapi\(\s*(["'`])(/[^"'`]*)\1\s*(?:,\s*\{[^}]*?metodo:\s*["'](\w+)["'])?""", texto):
            ruta = re.sub(r"\$\{consulta\(.*$", "", m.group(2))          # «?a=1&b=2» que arma consulta()
            ruta = re.sub(r"\$\{[^}]*\}", "X", ruta)                     # un identificador: /clientes/${id}
            if ruta.startswith("/X"):                                    # ruta armada con una variable (productos o sectores)
                continue
            metodo = (m.group(3) or "GET").upper()
            llamadas.add((metodo, ruta))
            if not existe_ruta(metodo, "/api" + ruta.split("?")[0]):
                malas.append(f"{metodo} /api{ruta} ({nombre})")
    ok(f"Las {len(llamadas)} llamadas distintas de la web corresponden a rutas de la API", not malas, "; ".join(malas))

    citadas, malas = set(), []
    for nombre, texto in fuentes.items():
        for metodo, ruta in re.findall(r"\b(GET|POST|PUT|DELETE)\s+`?(/(?:api|health)[A-Za-z0-9_/{}.\-]*)", texto):
            if "..." in ruta or ruta.endswith("."):
                ruta = ruta.rstrip(".")
            if ruta.endswith("/"):
                continue
            citadas.add((metodo, ruta))
            comparable = re.sub(r"\{[^}]+\}", "1", ruta)
            if not existe_ruta(metodo, comparable):
                malas.append(f"{metodo} {ruta} ({nombre})")
    ok(f"Las {len(citadas)} rutas distintas citadas en los documentos existen en la API", not malas, "; ".join(sorted(set(malas))))

    # ---------------------------------------------------------------------------------
    log("\n## 3. Las cifras de los documentos son las de la base")
    permitidas = {
        "tablas": {conteo["TABLA"], tablas_public, conteo["TABLA"] - tablas_public, auditadas, 6},
        "funciones": {conteo["FUNCION"], de_negocio, conteo["FUNCION"] - de_negocio, conteo["FUNCION_TRIGGER"], 2},
        "procedimientos": {conteo["PROCEDIMIENTO"], 2},
        "vistas": {conteo["VISTA"], 2},
        "triggers": {conteo["TRIGGER"], 2},
    }
    log(f"- Valores válidos: " + "; ".join(f"{k}: {sorted(v)}" for k, v in permitidas.items()))
    malas, vistas_cifras = [], 0
    for nombre, texto in fuentes.items():
        for numero, sustantivo in re.findall(r"\b(\d+)\s+(tablas|funciones|procedimientos|vistas|triggers)\b", texto):
            vistas_cifras += 1
            if int(numero) not in permitidas[sustantivo]:
                malas.append(f"«{numero} {sustantivo}» en {nombre}")
    ok(f"Las {vistas_cifras} cifras de tablas, funciones, procedimientos, vistas y triggers coinciden con la base", not malas, "; ".join(sorted(set(malas))))

    # ---------------------------------------------------------------------------------
    log("\n## 4. Las 17 tablas aparecen en los documentos principales")
    for nombre in ("docs/GUIA_DE_ESTUDIO.md", "docs/DICCIONARIO_DE_DATOS.md", "docs/informe.pdf", "docs/Guia_de_estudio.docx"):
        faltan = [t for t in sorted(tablas) if t not in fuentes[nombre]]
        ok(f"{nombre} nombra las {len(tablas)} tablas", not faltan, ", ".join(faltan))
    generador = (docs / "generadores" / "diagrama_er.py").read_text(encoding="utf-8")
    faltan = [t for t in sorted(tablas) if f'"{t}"' not in generador]
    ok("El generador del diagrama ER tiene posición para las 17 tablas (y falla si la base cambia)", not faltan and "assert not faltan and not sobran" in generador, ", ".join(faltan))
    ok("Hay un solo diagrama ER y su vista resumida, del mismo generador",
       sorted(a.name for a in docs.glob("diagrama_er*.png")) == ["diagrama_er.png", "diagrama_er_resumen.png"], ", ".join(a.name for a in docs.glob("diagrama_er*")))

    # ---------------------------------------------------------------------------------
    log("\n## 5. Las pantallas que nombran los documentos existen en la plataforma")
    principal = (RAIZ / "app" / "web" / "js" / "plataforma" / "principal.js").read_text(encoding="utf-8")
    del_menu = set(re.findall(r'texto: "([^"]+)"', principal))
    conocidas = del_menu | {"Solicitud", "Cliente", "Crédito", "Reglas", "Productos", "Ingreso"}
    malas, vistas_pantallas = [], set()
    for nombre, texto in fuentes.items():
        for pantalla in re.findall(r"[Pp]antallas? ((?:Reglas de riesgo|Productos y sectores|[A-ZÁÉÍÓÚ][a-záéíóúñ]+))", texto):
            vistas_pantallas.add(pantalla)
            if pantalla not in conocidas:
                malas.append(f"«{pantalla}» en {nombre}")
    ok(f"Las pantallas nombradas ({', '.join(sorted(vistas_pantallas))}) existen", not malas, "; ".join(sorted(set(malas))))
    ok(f"El menú de la plataforma tiene {len(del_menu)} pantallas", len(del_menu) == 10, ", ".join(sorted(del_menu)))

    # ---------------------------------------------------------------------------------
    log("\n## 6. Los archivos que citan los documentos existen")
    malas, citados = [], set()
    for nombre, texto in fuentes.items():
        if not nombre.endswith(".md"):
            continue
        for ruta in re.findall(r"`((?:docs|sql|scripts|tests|app)[/\\][A-Za-z0-9_./\\\-]+)`", texto):
            ruta = ruta.replace("\\", "/").rstrip("/.")
            if "*" in ruta or "…" in ruta or "<" in ruta:
                continue
            citados.add(ruta)
            if not (RAIZ / ruta).exists():
                malas.append(f"{ruta} (en {nombre})")
    ok(f"Los {len(citados)} archivos y carpetas citados existen", not malas, "; ".join(sorted(set(malas))))

    # ---------------------------------------------------------------------------------
    log("\n## 7. Nombre del producto y restos del proyecto anterior")
    sin_nombre = [n for n in ("README.md", "docs/GUIA_DE_ESTUDIO.md", "docs/informe.pdf", "docs/presentacion.pptx", "docs/Manual_de_uso.docx",
                              "docs/Guion_5_ponentes_10_minutos.docx") if MARCA not in fuentes[n]]
    ok(f"El nombre «{MARCA}» (app/marca.json) aparece en los documentos principales", not sin_nombre, ", ".join(sin_nombre))
    # Solo se revisan las páginas HTML: en los formularios «Umbral» también es una palabra del negocio (el umbral de una regla).
    escrito_en_web = [n for n, texto in codigo.items() if n.endswith(".html") and re.search(rf"\b{re.escape(MARCA)}\b", texto)]
    ok("En las páginas HTML el nombre no está escrito a mano: sale de {{NOMBRE}} (app/marca.json)", not escrito_en_web, ", ".join(escrito_en_web))
    viejo = [n for n, texto in {**fuentes, **codigo}.items() if re.search(r"\bEquipa\b|prestamos_app|prestamo\b", texto) and n not in ("docs/MATRIZ_REQUISITOS.md",)]
    ok("No queda ninguna mención al proyecto anterior en el código ni en los documentos", not viejo, ", ".join(viejo))
    lf = subprocess.run(["git", "ls-files", "--eol", "sql", "scripts/demo_crud.sh", "scripts/objetos.sql"], cwd=RAIZ, capture_output=True, text=True).stdout
    con_crlf = [l.split()[-1] for l in lf.splitlines() if "w/crlf" in l or "i/crlf" in l]
    ok("Los scripts que entran al contenedor tienen saltos de línea LF", not con_crlf, ", ".join(con_crlf))

    bien = sum(1 for _, r in resultados if r)
    log(f"\n## Resumen: {bien}/{len(resultados)} comprobaciones correctas")
    for nombre, r in resultados:
        if not r:
            log(f"- FALLA: {nombre}")
    salida = RAIZ / "tests" / "resultados" / f"coherencia_{EJECUCION}.md"
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    print(f"Informe: {salida}")
    return 0 if bien == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
