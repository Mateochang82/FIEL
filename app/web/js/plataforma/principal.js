// =====================================================================================
// principal.js · Arranque de la plataforma
//   1. Pregunta a la API quién es el usuario (GET /api/sesion). Sin sesión → /ingresar.
//   2. Arma las pestañas según el nivel del rol: lo que el rol no puede usar NO se muestra.
//   3. Enrutador: cada dirección (#/clientes, #/solicitudes/12…) abre una pantalla.
//      Si el rol no alcanza el nivel de la pantalla, la ruta se bloquea.
//
// Tabla de rutas → archivo de la pantalla → rutas de la API que usa: ver RUTAS más abajo.
// =====================================================================================
import { agregar, h, hora, icono, vaciar } from "/js/nucleo/util.js";
import { api, puede, sesion } from "./api.js";
import { avisarError, confirmar, esqueleto } from "./ui.js";
import { tablero } from "./vistas/tablero.js";
import { solicitudes, solicitud } from "./vistas/solicitudes.js";
import { clientes, cliente } from "./vistas/clientes.js";
import { cartera, credito } from "./vistas/cartera.js";
import { alertas } from "./vistas/alertas.js";
import { reglas } from "./vistas/reglas.js";
import { productos } from "./vistas/productos.js";
import { usuarios } from "./vistas/usuarios.js";
import { auditoria } from "./vistas/auditoria.js";
import { sistema } from "./vistas/sistema.js";

// Pantalla              dirección             nivel   menú
const RUTAS = [
  { patron: /^\/tablero$/,            vista: tablero,     nivel: 1, menu: "tablero" },
  { patron: /^\/solicitudes$/,        vista: solicitudes, nivel: 1, menu: "solicitudes" },
  { patron: /^\/solicitudes\/(\d+)$/, vista: solicitud,   nivel: 1, menu: "solicitudes" },
  { patron: /^\/clientes$/,           vista: clientes,    nivel: 1, menu: "clientes" },
  { patron: /^\/clientes\/(\d+)$/,    vista: cliente,     nivel: 1, menu: "clientes" },
  { patron: /^\/cartera$/,            vista: cartera,     nivel: 1, menu: "cartera" },
  { patron: /^\/cartera\/(\d+)$/,     vista: credito,     nivel: 1, menu: "cartera" },
  { patron: /^\/alertas$/,            vista: alertas,     nivel: 1, menu: "alertas" },
  { patron: /^\/reglas$/,             vista: reglas,      nivel: 1, menu: "reglas" },
  { patron: /^\/productos$/,          vista: productos,   nivel: 1, menu: "productos" },
  { patron: /^\/usuarios$/,           vista: usuarios,    nivel: 3, menu: "usuarios" },
  { patron: /^\/auditoria$/,          vista: auditoria,   nivel: 3, menu: "auditoria" },
  { patron: /^\/sistema$/,            vista: sistema,     nivel: 1, menu: "sistema" },
];

const MENU = [
  { titulo: null, enlaces: [
    { id: "tablero", texto: "Tablero", nivel: 1 },
    { id: "solicitudes", texto: "Solicitudes", nivel: 1, contador: "solicitudes_pendientes" },
    { id: "clientes", texto: "Clientes", nivel: 1 },
    { id: "cartera", texto: "Cartera", nivel: 1 },
    { id: "alertas", texto: "Alertas", nivel: 1, contador: "alertas_abiertas", tono: "alto" },
  ] },
  { titulo: "Configuración", enlaces: [
    { id: "reglas", texto: "Reglas de riesgo", nivel: 1 },
    { id: "productos", texto: "Productos y sectores", nivel: 1 },
  ] },
  { titulo: "Administración", enlaces: [
    { id: "usuarios", texto: "Usuarios", nivel: 3 },
    { id: "auditoria", texto: "Auditoría", nivel: 3 },
  ] },
  { titulo: "Base de datos", enlaces: [
    { id: "sistema", texto: "Sistema", nivel: 1 },
  ] },
];

const elVista = document.getElementById("vista");
const elTitulo = document.getElementById("titulo");
const elVolver = document.getElementById("volver");
const elAcciones = document.getElementById("acciones");
const elMenu = document.getElementById("menu");
const elLateral = document.getElementById("lateral");
const elVelo = document.getElementById("velo-menu");
const botonMenu = document.getElementById("abrir-menu");
const MARCA = document.body.dataset.marca;

// ---- Pestañas del archivador ----------------------------------------------------------------
// En pantallas anchas son pestañas sobre la hoja; en angostas, el índice que abre «Abrir el menú».
function armarMenu() {
  vaciar(elMenu);
  for (const grupo of MENU) {
    const visibles = grupo.enlaces.filter((e) => puede(e.nivel));     // lo que el rol no puede usar se esconde
    if (visibles.length === 0) continue;
    elMenu.append(h("div", { class: "pestanas__grupo", role: "group", "aria-label": grupo.titulo ?? "Operación" },
      grupo.titulo && h("span", { class: "pestanas__titulo", "aria-hidden": "true" }, grupo.titulo),
      visibles.map((e) => h("a", { class: "pestana", href: `#/${e.id}`, data: { menu: e.id } },
        e.texto,
        e.contador && h("span", { class: "contador", hidden: true, data: { contador: e.contador, tono: e.tono } })))));
  }
}

function armarUsuario() {
  const u = sesion.usuario;
  agregar(vaciar(document.getElementById("usuario")), [
    h("div", { class: "carpeta__quien" },
      h("b", { title: u.nombre_completo }, u.nombre_usuario),
      h("small", {}, `${u.rol}, nivel ${u.nivel}`),
      h("small", {}, `La sesión vence a las ${hora(u.expira_en)}`)),
    h("button", { class: "boton-icono", type: "button", "aria-label": "Cerrar sesión", title: "Cerrar sesión", onclick: cerrarSesion }, icono("salir")),
  ]);
}

async function cerrarSesion() {
  const seguro = await confirmar({ titulo: "¿Cerrar la sesión?", mensaje: "La base borra la sesión y este navegador deja de tener acceso.", textoSi: "Cerrar sesión" });
  if (!seguro) return;
  try {
    await api("/sesion", { metodo: "DELETE" });       // seguridad.fn_cerrar_sesion borra la fila de la tabla sesion
  } finally {
    window.location.assign("/ingresar");
  }
}

async function refrescarContadores() {
  try {
    const { indicadores } = await api("/tablero");
    for (const el of elMenu.querySelectorAll("[data-contador]")) {
      const n = indicadores[el.dataset.contador] ?? 0;
      el.textContent = n;
      el.hidden = n === 0;
    }
  } catch { /* los contadores son un adorno: si fallan, la pantalla sigue */ }
}

// Índice en pantallas angostas
function alternarMenu(abrir) {
  elLateral.toggleAttribute("data-abierto", abrir);
  elVelo.hidden = !abrir;
  botonMenu.setAttribute("aria-expanded", String(abrir));
}
botonMenu.addEventListener("click", () => alternarMenu(!elLateral.hasAttribute("data-abierto")));
elVelo.addEventListener("click", () => alternarMenu(false));
document.addEventListener("keydown", (e) => { if (e.key === "Escape") alternarMenu(false); });

// ---- Enrutador ------------------------------------------------------------------------------
let turno = 0;

function pintar({ titulo, volver = null, acciones = [], contenido }) {
  const cambiar = () => {
    elTitulo.textContent = titulo;
    document.title = `${titulo} · ${MARCA}`;
    elVolver.hidden = !volver;
    if (volver) {
      elVolver.href = volver[0];
      elVolver.replaceChildren(icono("volver", "icono icono--chico"), volver[1]);
    }
    agregar(vaciar(elAcciones), acciones);
    agregar(vaciar(elVista), [contenido]);
  };
  // Transición suave entre pantallas cuando el navegador la ofrece.
  if (document.startViewTransition && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    // Si el navegador no puede animar (por ejemplo, la pestaña está oculta), «cambiar» se ejecuta igual.
    const transicion = document.startViewTransition(cambiar);
    transicion.ready.catch(() => {});
    transicion.finished.catch(() => {});
  } else {
    cambiar();
  }
}

function sinAcceso(nivel) {
  return {
    titulo: "Sin acceso",
    contenido: h("div", { class: "hoja sin-acceso" },
      h("span", { class: "sello", data: { tono: "alto", golpe: true } }, "Acceso negado"),
      h("h2", {}, "Tu rol no puede abrir esta pantalla."),
      h("p", {}, `Se necesita nivel ${nivel} y tu rol (${sesion.usuario.rol}) tiene nivel ${sesion.usuario.nivel}. Aunque escribieras la dirección a mano, la base de datos rechazaría la consulta con el error RC403.`),
      h("p", {}, h("a", { class: "boton boton--linea", href: "#/tablero" }, "Volver al tablero"))),
  };
}

async function navegar({ suave = true } = {}) {
  const direccion = window.location.hash.replace(/^#/, "") || "/tablero";
  const [camino, cadena = ""] = direccion.split("?");
  const miTurno = ++turno;
  alternarMenu(false);

  let ruta = null;
  let coincidencia = null;
  for (const r of RUTAS) {
    coincidencia = camino.match(r.patron);
    if (coincidencia) { ruta = r; break; }
  }
  if (!ruta) {
    window.location.hash = "#/tablero";
    return;
  }
  for (const enlace of elMenu.querySelectorAll("[data-menu]")) {
    if (enlace.dataset.menu === ruta.menu) enlace.setAttribute("aria-current", "page"); else enlace.removeAttribute("aria-current");
  }
  if (!puede(ruta.nivel)) {                                  // ruta bloqueada para este rol
    pintar(sinAcceso(ruta.nivel));
    return;
  }

  // Si la respuesta tarda, se muestra un esqueleto en vez de dejar la pantalla congelada.
  const espera = suave ? setTimeout(() => { if (miTurno === turno) agregar(vaciar(elVista), [esqueleto(), esqueleto()]); }, 180) : null;
  try {
    const contexto = {
      parametros: coincidencia.slice(1).map(Number),
      consulta: new URLSearchParams(cadena),
      recargar: () => navegar({ suave: false }),
      ir: (destino) => { if (window.location.hash === destino) navegar(); else window.location.hash = destino; },
    };
    const resultado = await ruta.vista(contexto);
    clearTimeout(espera);
    if (miTurno !== turno) return;                           // el usuario ya se fue a otra pantalla
    pintar(resultado);
    if (suave) {
      window.scrollTo({ top: 0 });
      elVista.focus({ preventScroll: true });
    }
    refrescarContadores();
  } catch (error) {
    clearTimeout(espera);
    if (miTurno !== turno) return;
    avisarError(error, "No se pudo abrir la pantalla");
    pintar({ titulo: "No se pudo abrir", contenido: h("div", { class: "hoja vacio" }, h("b", {}, "La pantalla no cargó."), error.message) });
  }
}

// ---- Arranque ---------------------------------------------------------------------------------
try {
  sesion.usuario = await api("/sesion");                    // 401 → api() redirige a /ingresar
  armarMenu();
  armarUsuario();
  window.addEventListener("hashchange", () => navegar());
  await navegar();
} catch (error) {
  console.error(error);
}
