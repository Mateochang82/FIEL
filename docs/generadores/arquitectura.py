"""Diagrama de arquitectura: docs/arquitectura.png

Dos contenedores en una red interna de Docker y un volumen. Los datos que muestra (imagen,
puertos, nombre del volumen, conteo de objetos) se leen del docker-compose.yml y de la base en vivo.
"""
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from . import base  # noqa: E402


def generar():
    for ruta in base.fuentes().values():
        font_manager.fontManager.addfont(str(ruta))
    compose = (base.RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    imagen_db = re.search(r"image:\s*(\S+)", compose).group(1)
    proyecto = re.search(r"^name:\s*(\S+)", compose, re.M).group(1)
    n = base.catalogo()["conteo"]

    W, H = 16, 8.4
    fig = plt.figure(figsize=(W, H), dpi=170)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    fig.patch.set_facecolor(base.HOJA)

    def caja(x, y, an, al, relleno, borde, punteado=False, radio=0.03):
        ax.add_patch(FancyBboxPatch((x, y), an, al, boxstyle=f"round,pad=0,rounding_size={radio}", fc=relleno, ec=borde,
                                    lw=1.6, ls=(0, (5, 4)) if punteado else "-"))

    def t(x, y, s, tam=11, color=base.TINTA, fuente="Archivo", **kw):
        ax.text(x, y, s, fontsize=tam, color=color, fontfamily=fuente, va=kw.pop("va", "center"), **kw)

    def flecha(x1, y1, x2, y2, rotulo, arriba=True):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<|-|>", mutation_scale=16, lw=1.8, color=base.TINTA))
        t((x1 + x2) / 2, y1 + (0.26 if arriba else -0.28), rotulo, 10, fuente="Archivo-Media", ha="center")

    t(0.6, H - 0.55, f"Arquitectura de {base.NOMBRE}", 27, fuente="Archivo-Titulo")
    t(0.6, H - 1.0, "Dos contenedores orquestados con Docker Compose. Todo corre en este computador, sin internet.", 11.5, color=base.TINTA_2)

    # Computador (anfitrión)
    caja(0.5, 0.5, W - 1, H - 1.9, "none", base.TINTA_3, punteado=True, radio=0.03)
    t(0.8, H - 1.68, "Este computador (Windows + Docker Desktop)", 10.5, color=base.TINTA_3, fuente="Archivo-Media")

    # Navegador / clientes
    caja(1.0, 2.6, 3.0, 2.5, base.BLANCO, base.TINTA)
    t(1.25, 4.7, "Navegador", 19, fuente="Archivo-Titulo")
    t(1.25, 4.2, "Portada, ingreso y plataforma", 10.5, color=base.TINTA_2)
    t(1.25, 3.75, "También: curl y PowerShell", 10.5, color=base.TINTA_2)
    t(1.25, 3.05, "Solo ve el puerto 8000", 10.5, fuente="Archivo-Media")

    # Red interna
    caja(5.2, 1.0, 10.0, 5.0, base.VELO, base.TINTA_2, punteado=True, radio=0.03)
    t(5.5, 5.72, f"Red interna de Docker: {proyecto}_backend", 10.5, color=base.TINTA_2, fuente="Archivo-Media")

    # app
    caja(5.7, 2.2, 4.0, 3.1, base.BLANCO, base.TINTA)
    t(5.95, 4.92, "app", 23, fuente="Archivo-Titulo")
    t(5.95, 4.45, "python:3.12-slim (app/Dockerfile)", 10, color=base.TINTA_2)
    t(5.95, 4.03, "FastAPI + Uvicorn + psycopg 3", 10.5)
    t(5.95, 3.63, "API REST en /api y página web", 10.5)
    t(5.95, 3.23, "Se conecta como creditos_api", 10.5)
    t(5.95, 2.83, "(rol sin privilegios de dueño)", 10, color=base.TINTA_2)
    t(5.95, 2.45, "Publica 127.0.0.1:8000", 10.5, fuente="Archivo-Media")

    # db
    caja(10.9, 1.5, 3.9, 3.8, base.TINTA, base.TINTA)
    t(11.15, 4.92, "db", 23, color=base.BLANCO, fuente="Archivo-Titulo")
    t(11.15, 4.45, imagen_db, 10, color="#d9dcf6")
    t(11.15, 4.03, f"{n['TABLA']} tablas en 3FN", 10.5, color=base.BLANCO)
    t(11.15, 3.63, f"{n['FUNCION']} funciones, {n['PROCEDIMIENTO']} procedimientos", 10.5, color=base.BLANCO)
    t(11.15, 3.23, f"{n['VISTA']} vistas, {n['TRIGGER']} triggers", 10.5, color=base.BLANCO)
    t(11.15, 2.83, "Puerto 5432 NO publicado", 10.5, color="#f6dc9a", fuente="Archivo-Media")
    ax.add_patch(FancyBboxPatch((11.15, 1.72), 3.4, 0.72, boxstyle="round,pad=0,rounding_size=0.02", fc="none", ec="#c9cdf0", lw=1.1, ls=(0, (4, 3))))
    t(11.3, 2.2, f"Volumen {proyecto}_pgdata", 10, color=base.BLANCO, fuente="Archivo-Media")
    t(11.3, 1.92, "/var/lib/postgresql/data", 9, color="#d9dcf6")

    flecha(4.0, 3.85, 5.7, 3.85, "HTTP :8000")
    flecha(9.7, 3.85, 10.9, 3.85, "SQL")
    t(10.3, 3.42, "host «db»", 9, color=base.TINTA_2, ha="center")
    t(10.3, 3.17, "puerto 5432", 9, color=base.TINTA_2, ha="center")

    t(5.5, 1.62, "sql/01…07 se cargan una sola vez,", 9.5, color=base.TINTA_2)
    t(5.5, 1.34, "cuando se crea el volumen.", 9.5, color=base.TINTA_2)

    destino = base.DOCS / "arquitectura.png"
    fig.savefig(destino, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)
    return [destino]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
