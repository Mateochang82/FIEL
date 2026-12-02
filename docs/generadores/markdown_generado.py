"""Documentos Markdown que se escriben SOLOS a partir de la base en vivo:

    docs/DICCIONARIO_DE_DATOS.md   cada tabla y cada columna, con tipo, claves y descripción
    docs/OBJETOS_DE_LA_BASE.md     cada función, procedimiento, vista y trigger: qué hace, por qué existe y dónde se ve

No se editan a mano: se regeneran con  docs/generar.py
"""
import datetime as dt

from . import base
from .contenido import JUSTIFICACION

AVISO = ("> Este archivo lo escribe `docs/generar.py` leyendo la base de datos en vivo. "
         "No se edita a mano: para cambiarlo se cambia la base (o `docs/generadores/contenido.py`) y se regenera.\n")


def comprobar_justificaciones():
    """Los objetos justificados deben ser exactamente los que existen en la base."""
    en_base = {o["nombre"] for tipo in ("FUNCION", "PROCEDIMIENTO", "VISTA", "FUNCION_TRIGGER") for o in base.objetos(tipo)}
    faltan, sobran = en_base - set(JUSTIFICACION), set(JUSTIFICACION) - en_base
    assert not faltan and not sobran, f"contenido.py no coincide con la base. Sin justificar: {faltan}. Ya no existen: {sobran}"


def _diccionario():
    cat = base.catalogo()
    lineas = ["# Diccionario de datos", "", AVISO,
              f"Base `{base.BD}`, {cat['motor']}. Generado el {dt.date.today():%d/%m/%Y}.", "",
              "Claves: **PK** clave primaria, **FK** clave foránea (con la tabla a la que apunta), **UK** clave alternativa (única).", ""]
    for esquema, titulo in (("public", "Esquema public: el negocio"), ("seguridad", "Esquema seguridad: acceso y trazabilidad")):
        lineas += [f"## {titulo}", ""]
        for nombre, t in base.tablas().items():
            if t["esquema"] != esquema:
                continue
            lineas += [f"### {nombre}", "", t["descripcion"], "",
                       f"Filas al generar: {cat['filas'].get(nombre, 0)}.", "",
                       "| Columna | Tipo | Claves | Obligatoria | Descripción |", "|---------|------|--------|-------------|-------------|"]
            for c in t["columnas"]:
                claves = c["claves"].replace("→", "a") or "–"
                lineas.append(f"| `{c['columna']}` | {c['tipo']} | {claves} | {'Sí' if c['obligatorio'] else 'No'} | {c['descripcion']} |")
            lineas.append("")
    destino = base.DOCS / "DICCIONARIO_DE_DATOS.md"
    destino.write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    return destino


def _objetos():
    cat = base.catalogo()
    n = cat["conteo"]
    lineas = ["# Objetos de la base de datos", "", AVISO,
              f"Base `{base.BD}`, {cat['motor']}. Generado el {dt.date.today():%d/%m/%Y}.", "",
              "| Tipo | Cantidad | Cómo listarlo en psql |", "|------|----------|-----------------------|",
              f"| Esquemas | {n['ESQUEMA']} | `\\dn` |", f"| Extensiones | {n['EXTENSION']} | `\\dx` |",
              f"| Tablas | {n['TABLA']} | `\\dt public.*` y `\\dt seguridad.*` |", f"| Vistas | {n['VISTA']} | `\\dv public.*` y `\\dv seguridad.*` |",
              f"| Funciones | {n['FUNCION']} | `\\df public.fn_*` y `\\df seguridad.fn_*` |", f"| Procedimientos | {n['PROCEDIMIENTO']} | `\\df public.sp_*` |",
              f"| Funciones de trigger | {n['FUNCION_TRIGGER']} | `\\df public.trg_fn_*` y `\\df seguridad.trg_fn_*` |",
              f"| Triggers | {n['TRIGGER']} | consulta a `pg_trigger` |", f"| Índices | {n['INDICE']} | `\\di public.*` |",
              f"| Secuencias | {n['SECUENCIA']} | `\\ds public.*` |", f"| Claves primarias | {n['CLAVE_PRIMARIA']} | `\\d tabla` |",
              f"| Claves foráneas | {n['CLAVE_FORANEA']} | `\\d tabla` |", f"| Restricciones únicas | {n['UNICA']} | `\\d tabla` |",
              f"| Restricciones CHECK | {n['CHECK']} | `\\d tabla` |", f"| Roles de la base | {n['ROL_BD']} | `\\du` |", ""]

    def seccion(titulo, tipo, intro, con_detalle=True):
        nonlocal lineas
        elementos = base.objetos(tipo)
        lineas += [f"## {titulo} ({len(elementos)})", "", intro, ""]
        for o in elementos:
            porque, donde = JUSTIFICACION[o["nombre"]]
            lineas += [f"### {o['esquema']}.{o['nombre']}" if o["esquema"] == "seguridad" else f"### {o['nombre']}", ""]
            if con_detalle and o["detalle"]:
                lineas += [f"`{o['nombre']}{o['detalle'].replace('→', 'devuelve')}`", ""]
            lineas += [f"- **Qué hace:** {o['descripcion']}", f"- **Por qué existe:** {porque}", f"- **Dónde se ve:** {donde}.", ""]

    seccion("Funciones", "FUNCION", "Una función calcula y devuelve un valor. Las de `public` son del negocio; las de `seguridad`, del acceso.")
    seccion("Procedimientos almacenados", "PROCEDIMIENTO", "Un procedimiento ejecuta una operación que cambia varias tablas. Se llama con `CALL` y es todo o nada.")
    seccion("Vistas", "VISTA", "Una vista es una consulta guardada con nombre. No duplica datos.", con_detalle=False)
    seccion("Funciones de trigger", "FUNCION_TRIGGER", "El código que ejecutan los triggers.", con_detalle=False)

    lineas += [f"## Triggers ({n['TRIGGER']})", "", "Un trigger conecta una tabla con una función de trigger.", "",
               "| Trigger | Cuándo y dónde | Para qué |", "|---------|----------------|----------|"]
    for o in base.objetos("TRIGGER"):
        lineas.append(f"| `{o['nombre']}` | {o['detalle'].replace('→', 'ejecuta')} | {o['descripcion']} |")

    parciales = base.consulta("""
        SELECT c.relname AS indice, t.relname AS tabla, i.indisunique AS unico, pg_get_expr(i.indpred, i.indrelid) AS condicion,
               COALESCE(obj_description(c.oid, 'pg_class'), '') AS descripcion
          FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_class t ON t.oid = i.indrelid
         WHERE i.indpred IS NOT NULL AND c.relnamespace = 'public'::regnamespace ORDER BY 1""")
    lineas += ["", "## Índices parciales", "", "Índices con condición `WHERE`. Los que empiezan por `ux_` además son únicos.", "",
               "| Índice | Tabla | Único | Para qué |", "|--------|-------|-------|----------|"]
    for p in parciales:
        lineas.append(f"| `{p['indice']}` | {p['tabla']} | {'Sí' if p['unico'] else 'No'} | {p['descripcion']} |")

    lineas += ["", "## Claves foráneas", "", "| Tabla | Columna | Apunta a | Al borrar |", "|-------|---------|----------|-----------|"]
    for f in cat["foraneas"]:
        lineas.append(f"| {f['hija']} | `{f['columna']}` | {f['padre']} | {f['al_borrar']} |")
    lineas.append("")
    destino = base.DOCS / "OBJETOS_DE_LA_BASE.md"
    destino.write_text("\n".join(lineas), encoding="utf-8", newline="\n")
    return destino


def generar():
    comprobar_justificaciones()
    return [_diccionario(), _objetos()]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
