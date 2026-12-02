"""Base común de los generadores de documentos.

Todo lo que los documentos dicen sobre la base de datos sale de la base REAL, leída en vivo con
psql dentro del contenedor db. Nada se escribe a mano dos veces:
  - nombre del producto ........ app/marca.json
  - tablas, columnas, claves ... vistas vw_diccionario_datos y vw_objetos_esquema + pg_constraint
  - colores y tipografía ....... los mismos de app/web/css/base.css
  - usuarios de demostración ... sql/usuarios_demo.csv
"""
import csv
import json
import os
import subprocess
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent
RAIZ = DOCS.parent
CAPTURAS = DOCS / "capturas"
CACHE = DOCS / ".cache"                    # archivos intermedios (fuentes convertidas); no se suben a git
CACHE.mkdir(exist_ok=True)

MARCA = json.loads((RAIZ / "app" / "marca.json").read_text(encoding="utf-8"))
NOMBRE = MARCA["nombre"]

# Colores (los mismos de la web: app/web/css/base.css). La web es un formulario preimpreso:
# tinta de imprenta azul para lo impreso (títulos, bandas, líneas), tinta de máquina negra para
# el texto, papel para las hojas y manila para la carpeta. Verde, ámbar y rojo solo significan riesgo.
TINTA = "#2330a5"                          # tinta de imprenta: títulos, bandas, encabezados de tabla y líneas
TEXTO, TINTA_2, TINTA_3 = "#17171c", "#45485a", "#686b80"   # tinta de máquina: texto, texto secundario y de apoyo
PAPEL, HOJA, BLANCO = "#e8d4a6", "#fdfcf8", "#ffffff"       # carpeta de manila (fondo), hoja y blanco
VELO = "#eef0fa"                           # tinte suave de la tinta de imprenta (renglones alternos, zonas)
BAJO, MEDIO, ALTO = "#2a9960", "#dc9c12", "#cd432d"
BAJO_FONDO, MEDIO_FONDO, ALTO_FONDO = "#dff1e6", "#faedc9", "#f9dfd9"
LINEA = "#b4b9e6"
SEGURIDAD = "#8b2a73"                      # solo en diagramas: distingue el esquema seguridad del de negocio

# Datos del curso y del equipo. Lo que el equipo no ha entregado queda marcado como pendiente.
CURSO = "Bases de Datos, curso 2424"
UNIVERSIDAD = "Universidad del Norte, Departamento de Ingeniería de Sistemas"
PONENTES = ["Ponente 1 (nombre pendiente)", "Ponente 2 (nombre pendiente)", "Ponente 3 (nombre pendiente)",
            "Ponente 4 (nombre pendiente)", "Ponente 5 (nombre pendiente)"]
REPOSITORIO = "https://github.com/Mateochang82/FIEL"
EN_LA_NUBE = "https://app-production-2c8dc5fc.up.railway.app"            # copia publicada para practicar (despliegue/railway/README.md)
AUTOR = f"Equipo {NOMBRE}"                 # autor que figura en las propiedades de los documentos

BD = os.getenv("POSTGRES_DB", "creditos")
DUENO = os.getenv("POSTGRES_USER", "creditos_owner")


def psql(sql: str) -> str:
    """Ejecuta SQL en el contenedor db (docker compose) y devuelve la salida sin adornos."""
    r = subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-U", DUENO, "-d", BD,
                        "-v", "ON_ERROR_STOP=1", "-At", "-c", sql],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"psql falló. ¿Están encendidos los contenedores?\n{r.stderr}")
    return r.stdout.strip()


def consulta(sql: str) -> list[dict]:
    """Devuelve las filas de una consulta como lista de diccionarios."""
    salida = psql(f"SELECT COALESCE(json_agg(t), '[]'::json) FROM ({sql}) t")
    return json.loads(salida)


_catalogo = None


def catalogo() -> dict:
    """Lee una sola vez todo lo que los documentos necesitan saber de la base."""
    global _catalogo
    if _catalogo is None:
        _catalogo = {
            "motor": psql("SELECT split_part(version(), ' on ', 1)"),
            "columnas": consulta("SELECT * FROM vw_diccionario_datos ORDER BY esquema, tabla, posicion"),
            "objetos": consulta("SELECT * FROM vw_objetos_esquema ORDER BY orden, esquema, nombre"),
            "conteo": {f["tipo"]: f["cantidad"] for f in consulta(
                "SELECT tipo, count(*) AS cantidad FROM vw_objetos_esquema GROUP BY tipo")},
            "filas": {f["tabla"]: f["filas"] for f in consulta("SELECT tabla, filas FROM vw_filas_por_tabla")},
            # Claves foráneas: tabla hija, columna, tabla padre, si la columna admite vacío y si es única.
            "foraneas": consulta("""
                SELECT k.conname AS nombre, h.relname AS hija, a.attname AS columna, p.relname AS padre,
                       NOT a.attnotnull AS opcional,
                       EXISTS (SELECT 1 FROM pg_constraint u WHERE u.conrelid = k.conrelid AND u.contype IN ('u', 'p')
                                  AND u.conkey = k.conkey) AS unica,
                       CASE k.confdeltype WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' ELSE 'NO ACTION' END AS al_borrar
                  FROM pg_constraint k
                  JOIN pg_class h ON h.oid = k.conrelid
                  JOIN pg_class p ON p.oid = k.confrelid
                  JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1]
                 WHERE k.contype = 'f' AND k.connamespace IN ('public'::regnamespace, 'seguridad'::regnamespace)
                 ORDER BY h.relname, a.attnum"""),
            "reglas": consulta("SELECT codigo, nombre, variable, operador, umbral, puntos, activa FROM regla_riesgo ORDER BY codigo"),
            "parametros": consulta("SELECT clave, valor, descripcion FROM parametro ORDER BY clave"),
            "roles": consulta("SELECT codigo, nivel, descripcion FROM seguridad.rol ORDER BY nivel"),
        }
    return _catalogo


def tablas() -> dict:
    """{nombre_tabla: {"esquema", "descripcion", "columnas": [...]}} en el orden del diccionario."""
    resultado = {}
    for c in catalogo()["columnas"]:
        t = resultado.setdefault(c["tabla"], {"esquema": c["esquema"], "descripcion": c["descripcion_tabla"], "columnas": []})
        t["columnas"].append(c)
    return resultado


def objetos(tipo: str) -> list[dict]:
    return [o for o in catalogo()["objetos"] if o["tipo"] == tipo]


def usuarios_demo() -> list[dict]:
    with open(RAIZ / "sql" / "usuarios_demo.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------------------
# Tipografía: la misma Archivo de la web, convertida a TTF para matplotlib y ReportLab
# ---------------------------------------------------------------------------------------
_FUENTES = {
    "Archivo": {"wght": 420, "wdth": 100},
    "Archivo-Media": {"wght": 560, "wdth": 100},
    "Archivo-Negra": {"wght": 680, "wdth": 100},
    "Archivo-Titulo": {"wght": 800, "wdth": 68},        # estrecha y pesada: la voz de los títulos, como en la web
    "Archivo-Estrecha": {"wght": 480, "wdth": 84},
}


def fuentes() -> dict:
    """Crea (una vez) las variantes TTF de Archivo y devuelve {nombre: ruta}."""
    rutas = {nombre: CACHE / f"{nombre}.ttf" for nombre in _FUENTES}
    if not all(r.exists() for r in rutas.values()):
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        origen = RAIZ / "app" / "web" / "fonts" / "archivo-latin-variable.woff2"
        for nombre, ejes in _FUENTES.items():
            fuente = instancer.instantiateVariableFont(TTFont(origen), ejes, inplace=False)
            fuente.flavor = None
            for registro in fuente["name"].names:              # nombre propio para que no se confundan entre sí
                if registro.nameID in (1, 4, 6, 16):
                    registro.string = nombre
            fuente.save(rutas[nombre])
    return rutas
