// =====================================================================================
// tablero.js · Pantalla «Tablero»  (#/tablero)
// API: GET /api/tablero
// Base de datos: vistas vw_indicadores, vw_resumen_riesgo, vw_mora_por_rango,
//                vw_solicitudes_pendientes y vw_alertas
// =====================================================================================
import { animarNumero, dinero, dineroCorto, fechaHora, h, numero, porcentaje } from "/js/nucleo/util.js";
import { api, puede } from "../api.js";
import { enLaBase, etiqueta, hoja } from "../ui.js";

function indicador(i, rotulo, valor, formato, nota, tono = null) {
  const cifra = h("span", { class: "indicador__valor cifra titular" }, formato(0));
  // La cifra cuenta desde cero al cargar; usa números tabulares para que no «baile».
  requestAnimationFrame(() => animarNumero(cifra, valor, { formato, desde: 0, duracion: 1000 }));
  const caja = h("div", { class: "indicador", data: { tono } }, h("span", { class: "indicador__rotulo" }, rotulo), cifra, h("span", { class: "indicador__nota" }, nota));
  caja.style.setProperty("--i", i);
  return caja;
}

function semaforo(resumen) {
  const total = resumen.reduce((suma, r) => suma + r.evaluaciones, 0);
  const barra = h("div", { class: "semaforo", role: "img", "aria-label": resumen.map((r) => `${r.nivel}: ${r.evaluaciones}`).join(", ") },
    resumen.filter((r) => r.evaluaciones > 0).map((r) => {
      const tramo = h("span", { data: { tono: r.nivel.toLowerCase() }, title: `${r.nivel}: ${r.evaluaciones}` });
      tramo.style.flexGrow = String(r.evaluaciones);
      return tramo;
    }));
  const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
  const detalle = {
    BAJO: (r) => plural(r.aprobadas, "aprobada sola", "aprobadas solas"),
    MEDIO: (r) => `${r.en_revision} en revisión, ${plural(r.aprobadas, "aprobada", "aprobadas")}, ${plural(r.rechazadas, "rechazada", "rechazadas")}`,
    ALTO: (r) => plural(r.rechazadas, "rechazada sola", "rechazadas solas"),
  };
  return [
    total === 0 ? h("div", { class: "vacio" }, "Todavía no hay evaluaciones.") : barra,
    h("div", { class: "semaforo__leyenda" }, resumen.map((r) =>
      h("div", { data: { tono: r.nivel.toLowerCase() } },
        h("b", { class: "cifra" }, r.evaluaciones),
        h("span", {}, `Riesgo ${r.nivel.toLowerCase()}`),
        h("small", {}, detalle[r.nivel](r)),
        h("small", {}, `Puntaje promedio ${numero(r.puntaje_promedio, 1)}`)))),
  ];
}

function mora(rangos) {
  const mayor = Math.max(...rangos.map((r) => Number(r.saldo)), 1);
  const tonos = ["bajo", "medio", "medio", "alto", "alto"];
  return h("div", { class: "barras" }, rangos.map((r, i) => {
    const barra = h("span", { class: "barras__barra", data: { tono: tonos[i] } });
    barra.style.width = `${Math.max((Number(r.saldo) / mayor) * 100, r.creditos > 0 ? 2 : 0)}%`;
    barra.style.setProperty("--i", i);
    return h("div", { class: "barras__fila" },
      h("span", {}, r.rango),
      h("div", { class: "barras__pista" }, barra),
      h("span", { class: "barras__valor cifra" }, dineroCorto(r.saldo), h("small", {}, r.creditos === 1 ? "1 crédito" : `${r.creditos} créditos`)));
  }));
}

function porAtender(pendientes) {
  if (pendientes.length === 0) return h("div", { class: "vacio" }, h("b", {}, "Nada por atender."), "Las solicitudes nuevas aparecerán aquí.");
  return h("div", { class: "lista" }, pendientes.map((p, i) => {
    const fila = h("a", { class: "lista__fila", href: `#/solicitudes/${p.id_solicitud}` },
      h("div", {},
        h("div", { class: "lista__meta" },
          etiqueta(p.estado),
          etiqueta(p.nivel, `${p.puntaje} puntos${p.puntaje_preliminar ? " (preliminar)" : ""}`),
          h("small", {}, `Solicitud ${p.id_solicitud}`)),
        h("b", {}, p.cliente),
        h("p", {}, `${p.producto}, ${dinero(p.monto_solicitado)} a ${p.plazo_meses} meses`)),
      h("span", { class: puede(p.nivel_requerido) ? "boton boton--chico" : "boton boton--chico boton--linea" }, puede(p.nivel_requerido) ? p.siguiente_paso : "Ver"));
    fila.style.setProperty("--i", i);
    return fila;
  }));
}

function alertasAbiertas(alertas) {
  if (alertas.length === 0) return h("div", { class: "vacio" }, h("b", {}, "Sin alertas abiertas."), "Los triggers de la base las crean cuando hay mora, sobreendeudamiento o cambios sospechosos.");
  return h("div", { class: "lista" }, alertas.map((a, i) => {
    const fila = h("a", { class: "lista__fila", href: "#/alertas" },
      h("div", {},
        h("div", { class: "lista__meta" }, etiqueta(a.tipo), h("small", {}, fechaHora(a.creada_en))),
        h("b", {}, a.cliente),
        h("p", {}, a.mensaje)));
    fila.style.setProperty("--i", i);
    return fila;
  }));
}

export async function tablero() {
  const d = await api("/tablero");
  const k = d.indicadores;
  return {
    titulo: "Tablero",
    contenido: [
      h("section", { class: "hoja indicadores" },
        indicador(0, "Cartera vigente", Number(k.cartera_total), dineroCorto, `${k.creditos_vigentes} créditos sin terminar de pagar`),
        indicador(1, "Índice de mora", Number(k.indice_mora_pct), (n) => porcentaje(n, 1), `${dineroCorto(k.saldo_en_mora)} en ${k.creditos_en_mora} créditos atrasados`, Number(k.indice_mora_pct) > 0 ? "alto" : null),
        indicador(2, "Solicitudes por atender", k.solicitudes_pendientes, (n) => numero(Math.round(n)), "por evaluar, decidir o desembolsar"),
        indicador(3, "Alertas abiertas", k.alertas_abiertas, (n) => numero(Math.round(n)), "generadas por triggers de la base", k.alertas_abiertas > 0 ? "medio" : null)),
      h("div", { class: "rejilla" },
        h("div", { class: "a-7" }, hoja({ titulo: "Semáforo de riesgo", descripcion: `${k.evaluaciones} evaluaciones. De las ya decididas se aprobó el ${porcentaje(k.tasa_aprobacion_pct, 1)}.` }, semaforo(d.resumen_riesgo))),
        h("div", { class: "a-5" }, hoja({ titulo: "Mora por rango", descripcion: "Saldo de capital de la cartera vigente según los días de atraso." }, mora(d.mora_por_rango))),
        h("div", { class: "a-7" }, hoja({ titulo: "Por atender", sinMargen: true, acciones: h("a", { class: "boton boton--chico boton--suave", href: "#/solicitudes" }, "Ver todas") }, porAtender(d.pendientes))),
        h("div", { class: "a-5" }, hoja({ titulo: "Alertas abiertas", sinMargen: true, acciones: h("a", { class: "boton boton--chico boton--suave", href: "#/alertas" }, "Ver todas") }, alertasAbiertas(d.alertas)))),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT * FROM vw_indicadores;",
        "SELECT * FROM vw_resumen_riesgo;",
        "SELECT * FROM vw_mora_por_rango;",
      ])),
    ],
  };
}
