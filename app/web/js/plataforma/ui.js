// =====================================================================================
// ui.js · Piezas de interfaz que reutilizan todas las pantallas
//   avisar()        mensaje breve abajo a la derecha (confirmaciones y errores)
//   confirmar()     diálogo de «¿seguro?» antes de una acción que no se puede deshacer
//   abrirCajon()    panel lateral con un formulario
//   tabla()         tabla con filas que entran escalonadas
//   hoja()          sección del formulario: banda impresa, instrucciones y contenido
//   ficha()         casillas de datos: rótulo impreso arriba, dato escrito debajo
//   enLaBase()      bloque «Copia fiel»: el comando de psql que muestra lo mismo que la pantalla
//   etiquetas       sellos de estado: solicitud, nivel de riesgo, situación de crédito…
// =====================================================================================
import { agregar, h, icono } from "/js/nucleo/util.js";
import { ErrorApi } from "./api.js";

// ---- Avisos -------------------------------------------------------------------------------
const avisos = document.getElementById("avisos");

export function avisar(titulo, { detalle = null, tono = "bajo", sql = null, duracion = 6500 } = {}) {
  let reloj = null;
  const cerrar = () => {
    clearTimeout(reloj);
    delete aviso.dataset.visible;
    setTimeout(() => aviso.remove(), 400);
  };
  const aviso = h("div", { class: "aviso", data: { tono } },
    h("div", {}, h("b", {}, titulo), detalle && h("p", {}, detalle)),
    h("button", { class: "boton-icono", type: "button", "aria-label": "Cerrar el aviso", onclick: cerrar }, icono("cerrar", "icono icono--chico")),
    sql && bloqueSql(sql));
  while (avisos.children.length >= 2) avisos.firstElementChild.remove();     // máximo dos avisos a la vez
  avisos.append(aviso);
  requestAnimationFrame(() => requestAnimationFrame(() => { aviso.dataset.visible = ""; }));
  const programar = () => { reloj = setTimeout(cerrar, sql ? duracion * 1.5 : duracion); };
  aviso.addEventListener("pointerenter", () => clearTimeout(reloj));   // mientras se lee, no se va
  aviso.addEventListener("pointerleave", programar);
  programar();
}

/** Muestra el error de una acción. Los errores que vienen de la base dicen qué restricción los causó. */
export function avisarError(error, titulo = "No se pudo completar") {
  const detalle = error instanceof ErrorApi ? error.message : "Ocurrió un error inesperado en la página.";
  if (!(error instanceof ErrorApi)) console.error(error);
  avisar(titulo, { detalle, tono: "alto", duracion: 9000 });
}

// ---- Bloque de SQL para comprobar en psql -----------------------------------------------------
export function bloqueSql(sentencia) {
  const boton = h("button", {
    class: "boton-icono", type: "button", "aria-label": "Copiar el comando",
    onclick: async () => {
      try {
        await navigator.clipboard.writeText(sentencia);
        boton.replaceChildren(icono("si", "icono icono--chico"));
        setTimeout(() => boton.replaceChildren(icono("copiar", "icono icono--chico")), 1400);
      } catch { /* el portapapeles puede estar bloqueado: el texto se puede seleccionar a mano */ }
    },
  }, icono("copiar", "icono icono--chico"));
  return h("div", { class: "sql" }, h("pre", {}, sentencia), boton);
}

export function enLaBase(sentencias, nota = "Abre psql con: docker compose exec db psql -U creditos_owner -d creditos") {
  return h("details", { class: "en-la-base" },
    h("summary", {}, h("span", { class: "etiqueta" }, "Copia fiel"), "Ver esto mismo en la base de datos (psql)", icono("ir", "icono icono--chico")),
    h("div", { class: "en-la-base__cuerpo" }, sentencias.map(bloqueSql), h("p", {}, nota)));
}

// ---- Diálogo de confirmación --------------------------------------------------------------------
function animarApertura(dialogo) {
  document.body.append(dialogo);
  dialogo.showModal();
  requestAnimationFrame(() => { dialogo.dataset.abierto = ""; });
  dialogo.addEventListener("close", () => dialogo.remove());
}

export function confirmar({ titulo, mensaje, textoSi = "Sí, continuar", peligro = false }) {
  return new Promise((resolver) => {
    let respuesta = false;
    const dialogo = h("dialog", { class: "dialogo" },
      h("h2", {}, titulo),
      h("p", {}, mensaje),
      h("div", { class: "cajon__pie" },
        h("button", { class: "boton boton--linea", type: "button", onclick: () => dialogo.close() }, "Cancelar"),
        h("button", { class: peligro ? "boton boton--alto" : "boton", type: "button", onclick: () => { respuesta = true; dialogo.close(); } }, textoSi)));
    dialogo.addEventListener("close", () => resolver(respuesta));
    animarApertura(dialogo);
  });
}

// ---- Campos de formulario --------------------------------------------------------------------------
let serie = 0;

export function campo({ nombre, etiqueta, tipo = "text", valor = "", opciones = null, ayuda = null, requerido = true, filas = 3, ...resto }) {
  serie += 1;
  const id = `c-${nombre}-${serie}`;
  let control;
  if (opciones) {
    control = h("select", { id, name: nombre, required: requerido },
      h("option", { value: "" }, "Selecciona…"),
      opciones.map((o) => h("option", { value: String(o.valor), selected: String(o.valor) === String(valor ?? "") }, o.texto)));
  } else if (tipo === "area") {
    control = h("textarea", { id, name: nombre, required: requerido, rows: filas, ...resto }, valor ?? "");
  } else {
    control = h("input", { id, name: nombre, type: tipo, required: requerido, value: valor ?? "", ...resto });
  }
  return h("div", { class: "campo" }, h("label", { for: id }, etiqueta), control, ayuda && h("small", {}, ayuda));
}

export function casilla({ nombre, etiqueta, valor = false }) {
  return h("label", { class: "casilla-linea" }, h("input", { type: "checkbox", name: nombre, checked: Boolean(valor) }), etiqueta);
}

/** Lee un formulario como objeto: números como número, casillas como verdadero/falso, vacíos como null. */
export function leerFormulario(formulario) {
  const datos = {};
  for (const control of formulario.elements) {
    if (!control.name) continue;
    if (control.type === "checkbox") datos[control.name] = control.checked;
    else if (control.type === "number") datos[control.name] = control.value === "" ? null : Number(control.value);
    else datos[control.name] = control.value.trim() === "" ? null : control.value.trim();
  }
  return datos;
}

// ---- Cajón lateral con formulario -----------------------------------------------------------------------
/**
 * Abre un panel lateral. «alGuardar» recibe los datos del formulario y debe devolver una promesa:
 * si se cumple, el cajón se cierra; si falla, el error de la API se muestra dentro del cajón.
 */
export function abrirCajon({ titulo, descripcion = null, contenido, textoGuardar = "Guardar", alGuardar = null, peligro = false }) {
  const error = h("p", { class: "error-formulario", role: "alert", hidden: true });
  const guardar = alGuardar && h("button", { class: peligro ? "boton boton--alto" : "boton", type: "submit" }, textoGuardar);
  const cerrar = () => {
    dialogo.dataset.cerrando = "";
    delete dialogo.dataset.abierto;
    setTimeout(() => dialogo.close(), 200);
  };
  const formulario = h("form", {
    novalidate: true,
    onsubmit: async (evento) => {
      evento.preventDefault();
      if (!alGuardar) return;
      if (!formulario.reportValidity()) return;
      guardar.dataset.cargando = "";
      error.hidden = true;
      try {
        await alGuardar(leerFormulario(formulario), formulario);
        cerrar();
      } catch (e) {
        error.textContent = e instanceof ErrorApi ? e.message : "Ocurrió un error inesperado.";
        error.hidden = false;
        if (!(e instanceof ErrorApi)) console.error(e);
      } finally {
        delete guardar.dataset.cargando;
      }
    },
  },
    h("div", { class: "cajon__cabeza" },
      h("div", {}, h("h2", {}, titulo), descripcion && h("p", {}, descripcion)),
      h("button", { class: "boton-icono", type: "button", "aria-label": "Cerrar", onclick: cerrar }, icono("cerrar"))),
    h("div", { class: "cajon__cuerpo" }, contenido, error),
    h("div", { class: "cajon__pie" },
      h("button", { class: "boton boton--linea", type: "button", onclick: cerrar }, alGuardar ? "Cancelar" : "Cerrar"),
      guardar));
  const dialogo = h("dialog", { class: "cajon" }, formulario);
  animarApertura(dialogo);
  return { cerrar, formulario };
}

// ---- Tablas ------------------------------------------------------------------------------------------------
/**
 * columnas: [{ titulo, valor: (fila) => texto o nodo, clase }]
 * alPulsar: (fila) => … hace toda la fila pulsable (con ratón o con Enter).
 */
export function tabla({ columnas, filas, alPulsar = null, vacio = "No hay registros.", clase = "", apagada = null, pie = null }) {
  if (filas.length === 0) return h("div", { class: "vacio" }, vacio);
  const cuerpo = filas.map((fila, i) => {
    const tr = h("tr", { data: { pulsable: Boolean(alPulsar), apagada: apagada ? apagada(fila) : false }, tabindex: alPulsar ? 0 : null },
      columnas.map((c) => h("td", { class: c.clase ?? "" }, c.valor(fila))));
    tr.style.setProperty("--i", i);
    if (alPulsar) {
      tr.addEventListener("click", (e) => { if (!e.target.closest("button, a, input, select")) alPulsar(fila); });
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === tr) alPulsar(fila); });
    }
    return tr;
  });
  return h("div", { class: "tabla-caja" },
    h("table", { class: `tabla ${clase}` },
      h("thead", {}, h("tr", {}, columnas.map((c) => h("th", { class: c.clase ?? "", scope: "col" }, c.titulo)))),
      h("tbody", {}, cuerpo),
      pie && h("tfoot", {}, pie)));
}

/** Sección del formulario: banda impresa con el título, una línea de instrucciones y el contenido. */
export function hoja({ titulo = null, descripcion = null, acciones = null, clase = "", sinMargen = false }, ...contenido) {
  return h("section", { class: `hoja ${clase}` },
    titulo && h("div", { class: "hoja__cabeza banda" }, h("h2", {}, titulo), acciones),
    titulo && descripcion && h("p", { class: "hoja__nota" }, descripcion),
    h("div", { class: sinMargen ? "hoja__cuerpo hoja__cuerpo--sin-margen" : "hoja__cuerpo" }, contenido));
}

export function ficha(pares) {
  return h("dl", { class: "ficha" }, pares.filter(Boolean).map(([rotulo, valor, grande]) =>
    h("div", {}, h("dt", {}, rotulo), h("dd", { class: grande ? "grande cifra" : "" }, valor ?? "–"))));
}

/** Grupo de opciones como casillas: la elegida queda marcada con X. opciones: [{ valor, texto, cuenta }] */
export function filtros(opciones, actual, alCambiar) {
  const grupo = h("div", { class: "filtros", role: "group" });
  agregar(grupo, opciones.map((o) => h("button", {
    type: "button", "aria-pressed": String(o.valor === actual),
    onclick: () => alCambiar(o.valor),
  }, o.texto, o.cuenta !== undefined && h("b", {}, o.cuenta))));
  return grupo;
}

export function esqueleto() {
  return h("div", { class: "hoja" }, h("div", { class: "esqueleto", "aria-label": "Cargando" }, h("span"), h("span"), h("span"), h("span"), h("span")));
}

// ---- Etiquetas -------------------------------------------------------------------------------------------------
const ESTADOS = {
  RADICADA: ["Radicada", null], EN_REVISION: ["En revisión", "medio"], APROBADA: ["Aprobada", "bajo"],
  RECHAZADA: ["Rechazada", "alto"], DESEMBOLSADA: ["Desembolsada", "tinta"],
  AL_DIA: ["Al día", "bajo"], EN_MORA: ["En mora", "alto"], PAGADO: ["Pagado", "tinta"], VIGENTE: ["Vigente", "bajo"],
  PENDIENTE: ["Pendiente", null], VENCIDA: ["Vencida", "alto"], PAGADA: ["Pagada", "bajo"],
  ABIERTA: ["Abierta", "medio"], CERRADA: ["Cerrada", null],
  MORA: ["Mora", "alto"], SOBREENDEUDAMIENTO: ["Sobreendeudamiento", "medio"], CAMBIO_SOSPECHOSO: ["Cambio sospechoso", "medio"],
  BAJO: ["Riesgo bajo", "bajo"], MEDIO: ["Riesgo medio", "medio"], ALTO: ["Riesgo alto", "alto"],
  INSERT: ["INSERT", "bajo"], UPDATE: ["UPDATE", "medio"], DELETE: ["DELETE", "alto"],
};

export function etiqueta(codigo, textoPropio = null) {
  if (!codigo) return h("span", { class: "tenue" }, "–");
  const [texto, tono] = ESTADOS[codigo] ?? [codigo, null];
  return h("span", { class: "etiqueta", data: { tono } }, textoPropio ?? texto);
}

export const tonoDeNivel = (nivel) => ({ BAJO: "bajo", MEDIO: "medio", ALTO: "alto" })[nivel] ?? null;
export const textoDeEstado = (codigo) => (ESTADOS[codigo] ?? [codigo])[0];
