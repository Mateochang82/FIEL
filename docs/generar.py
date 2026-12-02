"""Regenera TODOS los diagramas y documentos del proyecto a partir de la base en vivo.

Requisitos: los contenedores encendidos (docker compose up -d) y el entorno virtual de docs:
    python -m venv docs/.venv
    docs/.venv/Scripts/python -m pip install -r docs/requirements.txt      (Windows)
    docs/.venv/Scripts/python docs/generar.py

Qué escribe (en docs/):
    diagrama_er.png, diagrama_er_resumen.png    diagrama entidad-relación, leído del catálogo de PostgreSQL
    arquitectura.png                            diagrama de arquitectura
    DICCIONARIO_DE_DATOS.md, OBJETOS_DE_LA_BASE.md
    informe.pdf                                 informe de máximo 5 páginas
    presentacion.pptx                           presentación de 13 diapositivas
    Guia_de_estudio.docx, Manual_de_uso.docx, Guion_5_ponentes_10_minutos.docx

Lo que NO genera (se escribe a mano): GUIA_DE_ESTUDIO.md, CHULETA_TERMINAL.md, PREGUNTAS.md y MATRIZ_REQUISITOS.md.
Las capturas de docs/capturas/ las produce el recorrido web: tests/web/recorrido.cjs
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
for flujo in (sys.stdout, sys.stderr):
    flujo.reconfigure(encoding="utf-8", errors="replace")      # la consola de Windows no siempre usa UTF-8

from docs.generadores import arquitectura, base, diagrama_er, informe, markdown_generado, presentacion, word  # noqa: E402


def main():
    cat = base.catalogo()
    n = cat["conteo"]
    print(f"Base leída: {cat['motor']}, {n['TABLA']} tablas, {n['VISTA']} vistas, {n['FUNCION']} funciones, "
          f"{n['PROCEDIMIENTO']} procedimientos, {n['TRIGGER']} triggers.")
    for nombre, modulo in (("Diagrama ER", diagrama_er), ("Arquitectura", arquitectura), ("Diccionario y objetos", markdown_generado),
                           ("Informe PDF", informe), ("Presentación", presentacion), ("Documentos Word", word)):
        print(f"- {nombre}")
        for archivo in modulo.generar():
            print(f"   escrito docs/{archivo.name}  ({archivo.stat().st_size / 1024:.0f} KB)")
    print("Listo.")


if __name__ == "__main__":
    main()
