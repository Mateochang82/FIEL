// =====================================================================================
// util.js · Utilidades compartidas por la portada, el ingreso y la plataforma
//   h()             crea elementos del DOM sin usar innerHTML (no hay forma de inyectar HTML)
//   icono()         dibuja un ícono del archivo /img/iconos.svg
//   formatos        dinero, números, porcentajes y fechas en español de Colombia
//   animarNumero()  cuenta de un número a otro (respeta «prefers-reduced-motion»)
// =====================================================================================

export const sinMovimiento = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Crea un elemento. Ejemplo: h("button", { class: "boton", onclick: guardar }, "Guardar")
 * - Las claves «on…» son manejadores de eventos; «data» es un objeto de atributos data-*.
 * - Los hijos pueden ser nodos, textos, números, listas o valores vacíos (se ignoran).
 */
export function h(etiqueta, atributos = {}, ...hijos) {
  const elemento = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos ?? {})) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave.startsWith("on") && typeof valor === "function") {
      elemento.addEventListener(clave.slice(2).toLowerCase(), valor);
    } else if (clave === "data") {
      for (const [d, v] of Object.entries(valor)) if (v !== null && v !== undefined && v !== false) elemento.dataset[d] = v === true ? "" : v;
    } else if (clave === "class") {
      elemento.className = valor;
    } else if (clave in elemento && !clave.startsWith("aria") && clave !== "list" && clave !== "form") {
      elemento[clave] = valor;                    // propiedades: value, checked, disabled, type, href…
    } else {
      elemento.setAttribute(clave, valor === true ? "" : valor);
    }
  }
  agregar(elemento, hijos);
  return elemento;
}

export function agregar(padre, hijos) {
  for (const hijo of hijos.flat(Infinity)) {
    if (hijo === null || hijo === undefined || hijo === false || hijo === "") continue;
    padre.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
  }
  return padre;
}

export function vaciar(elemento) {
  elemento.replaceChildren();
  return elemento;
}

/** Ícono del archivo de símbolos /img/iconos.svg (mismo sitio: permitido por la CSP). */
export function icono(nombre, clase = "icono") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", clase);
  svg.setAttribute("aria-hidden", "true");
  const uso = document.createElementNS("http://www.w3.org/2000/svg", "use");
  uso.setAttribute("href", `/img/iconos.svg#${nombre}`);
  svg.append(uso);
  return svg;
}

// ---- Formatos -------------------------------------------------------------------------
const fmtDinero = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const fmtDineroExacto = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", minimumFractionDigits: 2 });
const fmtPartes = new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", year: "numeric" });
const fmtHora = new Intl.DateTimeFormat("es-CO", { hour: "numeric", minute: "2-digit" });

export const dinero = (v) => (v === null || v === undefined ? "–" : fmtDinero.format(Number(v)));
export const dineroExacto = (v) => (v === null || v === undefined ? "–" : fmtDineroExacto.format(Number(v)));
export const numero = (v, decimales = 0) =>
  v === null || v === undefined ? "–" : Number(v).toLocaleString("es-CO", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
export const porcentaje = (v, decimales = 1) => (v === null || v === undefined ? "–" : `${numero(v, decimales)} %`);

/** «2026-12-01» es una fecha sin hora: se muestra tal cual, sin moverla por la zona horaria. */
export function fecha(v) {
  if (!v) return "–";
  const texto = String(v);
  const d = texto.length === 10 ? new Date(`${texto}T12:00:00`) : new Date(texto);
  const p = Object.fromEntries(fmtPartes.formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.day} ${p.month.replace(".", "")} ${p.year}`;                    // 1 dic 2026
}
export const hora = (v) => (v ? fmtHora.format(new Date(v)) : "–");             // 7:09 p. m.
export const fechaHora = (v) => (v ? `${fecha(v)}, ${hora(v)}` : "–");

/** Dinero abreviado para cifras grandes del tablero: $ 49,2 M */
export function dineroCorto(v) {
  const n = Number(v ?? 0);
  if (Math.abs(n) >= 1e9) return `$ ${numero(n / 1e9, 2)} MM`;
  if (Math.abs(n) >= 1e6) return `$ ${numero(n / 1e6, 1)} M`;
  return dinero(n);
}

// ---- Animación de cifras --------------------------------------------------------------
/**
 * Lleva el texto de un elemento desde su valor actual hasta «hasta».
 * El elemento debe usar cifras tabulares (clase .cifra) para que no «baile» mientras cuenta.
 */
export function animarNumero(elemento, hasta, { duracion = 900, formato = (n) => numero(n), desde = null } = {}) {
  const fin = Number(hasta ?? 0);
  const inicio = desde ?? Number(elemento.dataset.valor ?? 0);
  elemento.dataset.valor = fin;
  if (sinMovimiento() || inicio === fin || document.hidden) {
    elemento.textContent = formato(fin);
    return;
  }
  const t0 = performance.now();
  const suavizar = (t) => 1 - Math.pow(1 - t, 4);              // arranca rápido y frena al final
  function cuadro(ahora) {
    const t = Math.min((ahora - t0) / duracion, 1);
    elemento.textContent = formato(inicio + (fin - inicio) * suavizar(t));
    if (t < 1 && Number(elemento.dataset.valor) === fin) requestAnimationFrame(cuadro);
    else if (Number(elemento.dataset.valor) === fin) elemento.textContent = formato(fin);
  }
  requestAnimationFrame(cuadro);
}

/** Ejecuta «accion» una sola vez cuando el elemento entra en pantalla. */
export function alVer(elemento, accion, margen = "0px 0px -12% 0px") {
  const observador = new IntersectionObserver((entradas) => {
    if (entradas.some((e) => e.isIntersecting)) {
      observador.disconnect();
      accion(elemento);
    }
  }, { rootMargin: margen });
  observador.observe(elemento);
}
