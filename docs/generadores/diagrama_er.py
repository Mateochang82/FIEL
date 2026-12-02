"""Diagrama entidad-relación, dibujado a partir de la base EN VIVO.

Lee del catálogo de PostgreSQL las tablas, columnas, tipos, claves (PK, FK, UK) y si cada
columna es obligatoria, y dibuja:
    docs/diagrama_er.png           EL diagrama: las 17 tablas con todas sus columnas
    docs/diagrama_er_resumen.png   el mismo diagrama mostrando solo las columnas clave (para diapositivas)

Los dos archivos salen de la misma lectura y del mismo código: no pueden quedar con versiones distintas.
Lo único escrito a mano es la POSICIÓN de cada tabla. Si en la base aparece una tabla que no está en
POSICIONES (o al revés), el generador se detiene: así el diagrama nunca queda desactualizado en silencio.
"""
import datetime as dt

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from . import base  # noqa: E402

# Posición de cada tabla: (columna, fila). La columna «s» es la del esquema seguridad.
POSICIONES = {
    "rol": ("s", 0), "usuario": ("s", 1), "sesion": ("s", 2), "auditoria": ("s", 3),
    "sector_economico": (0, 0), "producto_credito": (1, 0), "parametro": (2, 0), "regla_riesgo": (3, 0),
    "cliente": (0, 1), "solicitud_credito": (1, 1), "evaluacion_riesgo": (2, 1), "evaluacion_detalle": (3, 1),
    "alerta": (0, 2), "credito": (1, 2), "cuota": (2, 2),
    "pago": (1, 3), "pago_cuota": (2, 3),
}
VERBOS = {   # texto de cada relación (hija, columna) -> verbo que se lee del padre hacia la hija
    ("usuario", "rol"): "define el nivel de", ("sesion", "id_usuario"): "abre", ("auditoria", "id_usuario"): "queda en",
    ("cliente", "id_sector"): "clasifica a", ("solicitud_credito", "id_cliente"): "radica", ("solicitud_credito", "id_producto"): "se pide en",
    ("evaluacion_riesgo", "id_solicitud"): "se evalúa en", ("evaluacion_detalle", "id_evaluacion"): "se detalla en",
    ("evaluacion_detalle", "id_regla"): "se aplica en", ("credito", "id_solicitud"): "origina", ("cuota", "id_credito"): "se paga en",
    ("pago", "id_credito"): "recibe", ("pago_cuota", "id_pago"): "se reparte en", ("pago_cuota", "id_cuota"): "recibe",
    ("alerta", "id_cliente"): "genera", ("alerta", "id_cuota"): "genera",
}


def _dibujar(destino, completo: bool):
    cat = base.catalogo()
    tablas = base.tablas()
    faltan, sobran = set(tablas) - set(POSICIONES), set(POSICIONES) - set(tablas)
    assert not faltan and not sobran, f"El diagrama no coincide con la base. Sin posición: {faltan}. Ya no existen: {sobran}"

    for ruta in base.fuentes().values():
        font_manager.fontManager.addfont(str(ruta))

    # ---- medidas (en pulgadas) ----------------------------------------------------------
    k = 1.0 if completo else 1.32                       # el resumen usa letra más grande
    ANCHO, FILA, CABEZA, HUECO = 4.15, 0.27 * k, 0.46 * k, 0.86
    X = {"s": 0.75, 0: 6.05, 1: 11.25, 2: 16.45, 3: 21.65}
    CANAL = 5.42                                        # canal vertical entre seguridad y negocio
    visibles = {t: [c for c in d["columnas"] if completo or c["claves"]] for t, d in tablas.items()}
    alto = {t: CABEZA + len(cols) * FILA for t, cols in visibles.items()}

    filas_negocio = sorted({f for (c, f) in POSICIONES.values() if c != "s"})
    alto_fila = {f: max(alto[t] for t, (c, ff) in POSICIONES.items() if c != "s" and ff == f) for f in filas_negocio}
    alto_negocio = sum(alto_fila.values()) + HUECO * (len(filas_negocio) - 1)
    alto_seguridad = sum(alto[t] for t, (c, _) in POSICIONES.items() if c == "s") + HUECO * 3
    MARGEN_SUP, MARGEN_INF = 1.55, 0.6
    H = max(alto_negocio, alto_seguridad) + MARGEN_SUP + MARGEN_INF
    W = X[3] + ANCHO + 0.75

    cima = {}                                            # y superior de cada tabla
    y = H - MARGEN_SUP
    techo_fila = {}
    for f in filas_negocio:
        techo_fila[f] = y
        y -= alto_fila[f] + HUECO
    y_seg = H - MARGEN_SUP
    for t, (c, f) in sorted(POSICIONES.items(), key=lambda par: (str(par[1][0]), par[1][1])):
        if c == "s":
            cima[t] = y_seg
            y_seg -= alto[t] + HUECO
        else:
            cima[t] = techo_fila[f]
    caja = {t: (X[POSICIONES[t][0]], cima[t] - alto[t], ANCHO, alto[t]) for t in tablas}          # x, y inferior, ancho, alto
    y_col = {t: {c["columna"]: cima[t] - CABEZA - (i + 0.5) * FILA for i, c in enumerate(cols)} for t, cols in visibles.items()}
    hueco_sobre = {f: techo_fila[f] + HUECO / 2 for f in filas_negocio}                           # centro del hueco sobre cada fila

    fig = plt.figure(figsize=(W, H), dpi=170)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    fig.patch.set_facecolor(base.HOJA)

    def texto(x, y, s, tam, color=base.TINTA, fuente="Archivo", **kw):
        ax.text(x, y, s, fontsize=tam * k, color=color, fontfamily=fuente, va=kw.pop("va", "center"), **kw)

    # ---- relaciones (se dibujan primero para que las cajas queden encima) ------------------
    def linea(puntos, color, punteada=False, grosor=1.5):
        xs, ys = zip(*puntos)
        ax.plot(xs, ys, color=color, lw=grosor, ls=(0, (4, 3)) if punteada else "-", solid_capstyle="round", zorder=1)

    def cardinalidad(x, y, s, color):
        ax.text(x, y, s, fontsize=8.6 * k, color=color, fontfamily="Archivo-Negra", ha="center", va="center", zorder=5,
                bbox=dict(fc=base.HOJA, ec="none", pad=1.2))

    def etiqueta(x, y, s, color):
        ax.text(x, y, s, fontsize=7.6 * k, color=color, fontfamily="Archivo", style="italic", ha="center", va="center", zorder=5,
                bbox=dict(fc=base.HOJA, ec="none", pad=1.5))

    hacia_usuario = {}
    for fk in cat["foraneas"]:
        hija, padre, col = fk["hija"], fk["padre"], fk["columna"]
        (ch, fh), (cp, fp) = POSICIONES[hija], POSICIONES[padre]
        xh, yh, _, ah = caja[hija]
        xp, yp, _, ap = caja[padre]
        lado_padre, lado_hija = ("0..1" if fk["opcional"] else "1"), ("0..1" if fk["unica"] else "0..N")
        color = base.SEGURIDAD if ch == "s" else base.TINTA
        verbo = VERBOS.get((hija, col), "")

        if padre == "usuario" and ch != "s":
            hacia_usuario.setdefault(hija, []).append(fk)            # se dibujan juntas más abajo (línea punteada)
            continue
        if ch == cp and fh == fp + 1:                                # misma columna: la hija está debajo del padre
            x = xh + ANCHO * (0.5 if ch != "s" else 0.5)
            linea([(x, yp), (x, yh + ah)], color)
            cardinalidad(x + 0.3, yp - 0.2, lado_padre, color)
            cardinalidad(x + 0.38, yh + ah + 0.2, lado_hija, color)
            etiqueta(x, (yp + yh + ah) / 2, verbo, color)
        elif fh == fp and ch != "s" and cp != "s" and ch == cp + 1:  # misma fila: la hija está a la derecha del padre
            y1, y2 = y_col[hija][col], yp + ap - CABEZA - FILA * 0.5
            xm = (xp + ANCHO + xh) / 2
            linea([(xh, y1), (xm, y1), (xm, y2), (xp + ANCHO, y2)], color)
            cardinalidad(xp + ANCHO + 0.22, y2 + 0.19, lado_padre, color)
            cardinalidad(xh - 0.34, y1 + 0.19, lado_hija, color)
            etiqueta(xm, (y1 + y2) / 2 if abs(y1 - y2) > 0.5 else y1 - 0.2, verbo, color)
        elif hija == "auditoria":                                     # rodea por la izquierda de la columna seguridad
            y1, y2, xi = y_col[hija][col], yp + ap * 0.35, xh - 0.42
            linea([(xh, y1), (xi, y1), (xi, y2), (xp, y2)], color)
            cardinalidad(xp - 0.2, y2 + 0.19, lado_padre, color)
            cardinalidad(xh - 0.2, y1 - 0.2, lado_hija, color)
        elif (hija, padre) == ("alerta", "cuota"):                    # baja al hueco inferior y sube hasta cuota
            x1, x2 = xh + ANCHO * 0.72, xp + ANCHO * 0.22
            yc = min(yh, yp) - HUECO * 0.62
            linea([(x1, yh), (x1, yc), (x2, yc), (x2, yp)], color)
            cardinalidad(x2 + 0.32, yp - 0.2, lado_padre, color)
            cardinalidad(x1 + 0.38, yh - 0.2, lado_hija, color)
            etiqueta((x1 + x2) / 2, yc, verbo, color)
        else:
            raise AssertionError(f"Falta decidir cómo dibujar la relación {hija}.{col} -> {padre}")

    # Claves foráneas hacia usuario: una línea punteada por tabla, por el hueco de arriba y el canal.
    xu, yu, _, au = caja["usuario"]
    for i, (hija, fks) in enumerate(sorted(hacia_usuario.items(), key=lambda par: POSICIONES[par[0]][::-1])):
        xh, yh, _, ah = caja[hija]
        fila = POSICIONES[hija][1]
        x1 = xh + ANCHO * 0.86
        yg = hueco_sobre[fila] + 0.14 - 0.1 * (i % 2)
        y_destino = yu + au * (0.82 - 0.11 * i)
        linea([(x1, yh + ah), (x1, yg), (CANAL + 0.09 * i, yg), (CANAL + 0.09 * i, y_destino), (xu + ANCHO, y_destino)], base.SEGURIDAD, punteada=True, grosor=1.2)
        cardinalidad(x1 + 0.36, yh + ah + 0.17, "0..N", base.SEGURIDAD)
    cardinalidad(xu + ANCHO + 0.3, yu + au * 0.92, "1", base.SEGURIDAD)

    # ---- cajas de las tablas ------------------------------------------------------------------
    for t, (x, yb, an, al) in caja.items():
        es_seg = POSICIONES[t][0] == "s"
        color = base.SEGURIDAD if es_seg else base.TINTA
        ax.add_patch(FancyBboxPatch((x, yb), an, al, boxstyle="round,pad=0,rounding_size=0.02", fc=base.BLANCO, ec=color, lw=1.4, zorder=3))
        ax.add_patch(FancyBboxPatch((x, yb + al - CABEZA), an, CABEZA, boxstyle="round,pad=0,rounding_size=0.02", fc=color, ec=color, lw=1.4, zorder=3))
        ax.add_patch(plt.Rectangle((x, yb + al - CABEZA), an, CABEZA * 0.5, fc=color, ec="none", zorder=3))
        ax.text(x + 0.16, yb + al - CABEZA / 2, t, fontsize=13 * k, color=base.BLANCO, fontfamily="Archivo-Titulo", va="center", zorder=4)
        ax.text(x + an - 0.14, yb + al - CABEZA / 2, f"{cat['filas'].get(t, 0)} filas" if completo else "", fontsize=7.2, color="#d9dcf6",
                fontfamily="Archivo", va="center", ha="right", zorder=4)
        for c in visibles[t]:
            yc = y_col[t][c["columna"]]
            marcas = [m for m in ("PK", "FK", "UK") if m in c["claves"]]
            color_marca = base.MEDIO if "PK" in marcas else (base.SEGURIDAD if "FK" in marcas and "usuario" in c["claves"] else base.TINTA_2)
            ax.text(x + 0.14, yc, " ".join(marcas), fontsize=6.9 * k, color="#8a5d00" if "PK" in marcas else color_marca,
                    fontfamily="Archivo-Negra", va="center", zorder=4)
            ax.text(x + 0.86 * (1 if completo else 1.18), yc, c["columna"], fontsize=8.7 * k, color=base.TINTA,
                    fontfamily="Archivo-Negra" if c["obligatorio"] else "Archivo", va="center", zorder=4)
            if completo:
                ax.text(x + an - 0.14, yc, c["tipo"], fontsize=7.2, color=base.TINTA_3, fontfamily="Archivo-Estrecha", va="center", ha="right", zorder=4)

    # ---- título, rótulos de esquema y leyenda ---------------------------------------------------
    texto(X["s"], H - 0.55, f"Diagrama entidad-relación de {base.NOMBRE}", 27 / k, fuente="Archivo-Titulo")
    texto(X["s"], H - 0.98, f"Generado desde la base en vivo el {dt.date.today():%d/%m/%Y}: {cat['motor']}, {len(tablas)} tablas, "
          f"{len(cat['foraneas'])} claves foráneas." + ("" if completo else "  Vista resumida: solo columnas clave. El diagrama completo es docs/diagrama_er.png"),
          10.5 / k, color=base.TINTA_2)
    texto(X["s"], H - MARGEN_SUP + 0.2, "Esquema seguridad", 9.5 / k, color=base.SEGURIDAD, fuente="Archivo-Negra")
    texto(X[0], H - MARGEN_SUP + 0.2, "Esquema public (negocio)", 9.5 / k, color=base.TINTA, fuente="Archivo-Negra")

    lx, ly = X[3], caja["evaluacion_detalle"][1] - 0.75
    notas = [
        ("Cómo leerlo", "Archivo-Negra", base.TINTA),
        ("PK clave primaria    FK clave foránea    UK clave alternativa (única)", "Archivo", base.TINTA_2),
        ("Columna en negrita = obligatoria (NOT NULL)", "Archivo", base.TINTA_2),
        ("1 y 0..N: un registro del lado «1» puede tener", "Archivo", base.TINTA_2),
        ("ninguno, uno o muchos del lado «0..N»", "Archivo", base.TINTA_2),
        ("0..1: como mucho uno (la clave foránea es única)", "Archivo", base.TINTA_2),
        ("Línea punteada: claves foráneas hacia usuario", "Archivo", base.SEGURIDAD),
        ("(quién radicó, evaluó, decidió, desembolsó o cerró)", "Archivo", base.SEGURIDAD),
        ("Todas las claves foráneas son ON DELETE RESTRICT,", "Archivo", base.TINTA_2),
        ("salvo la de sesion (CASCADE)", "Archivo", base.TINTA_2),
    ]
    for i, (s, fuente, color) in enumerate(notas):
        texto(lx, ly - i * 0.3 * k, s, 9 if i else 10.5, color=color, fuente=fuente)

    fig.savefig(destino, dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)
    return destino


def generar():
    completo = _dibujar(base.DOCS / "diagrama_er.png", completo=True)
    resumen = _dibujar(base.DOCS / "diagrama_er_resumen.png", completo=False)
    return [completo, resumen]


if __name__ == "__main__":
    for archivo in generar():
        print("escrito", archivo)
