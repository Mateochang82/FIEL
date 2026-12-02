// =====================================================================================
// portada.js · Comportamiento de la página pública (app/web/index.html)
//   1. Evaluador de ejemplo: suma los puntos de las reglas marcadas y mueve la aguja,
//      el rosetón y el sello. Es una DEMOSTRACIÓN: en la plataforma el cálculo lo hace
//      PostgreSQL (fn_puntaje_riesgo); aquí solo se ilustra la idea.
//   2. Animaciones ligadas al scroll: el riel del recorrido y la escalera de roles.
//   3. Cifras del esquema leídas en vivo de GET /api/publico.
// =====================================================================================
import { crearRoseton } from "/js/nucleo/guilloche.js";
import { alVer, animarNumero, sinMovimiento } from "/js/nucleo/util.js";

// ---- 1. Evaluador de ejemplo ------------------------------------------------------------
const CORTE_MEDIO = 30;       // mismos cortes iniciales de la tabla parametro
const CORTE_ALTO = 60;
const TOPE_REGLA = 120;       // extremo derecho de la escala dibujada

const casillas = [...document.querySelectorAll(".evaluador__reglas input")];
const porRegla = Object.fromEntries(casillas.map((c) => [c.dataset.regla, c]));
const elPuntaje = document.getElementById("puntaje");
const elSello = document.getElementById("sello");
const elVeredicto = document.getElementById("veredicto");
const elRegla = document.getElementById("regla");
const roseton = crearRoseton(document.getElementById("roseton"));

const NIVELES = {
  bajo:  { sello: "Aprobada",    texto: "Riesgo bajo: se aprueba sin intervención." },
  medio: { sello: "En revisión", texto: "Riesgo medio: pasa a un aprobador, que decide y deja escrita su razón." },
  alto:  { sello: "Rechazada",   texto: "Riesgo alto: se rechaza sin intervención." },
};
let nivelActual = null;

function evaluar(origen = null) {
  if (origen) {
    // Dos reglas que no pueden ser ciertas a la vez, y una que implica a otra.
    if (origen.checked && origen.dataset.excluye) porRegla[origen.dataset.excluye].checked = false;
    if (origen.checked && origen.dataset.requiere) porRegla[origen.dataset.requiere].checked = true;
    if (!origen.checked) casillas.filter((c) => c.dataset.requiere === origen.dataset.regla).forEach((c) => { c.checked = false; });
  }
  const suma = casillas.filter((c) => c.checked).reduce((total, c) => total + Number(c.dataset.puntos), 0);
  const puntaje = Math.max(0, suma);                                   // el puntaje nunca baja de 0
  const nivel = puntaje >= CORTE_ALTO ? "alto" : puntaje >= CORTE_MEDIO ? "medio" : "bajo";

  animarNumero(elPuntaje, puntaje, { duracion: 500 });
  elRegla.style.setProperty("--posicion", Math.min(puntaje / TOPE_REGLA, 1) * 100);
  roseton.fijarRiesgo(puntaje / CORTE_ALTO);

  if (nivel !== nivelActual) {
    elSello.textContent = NIVELES[nivel].sello;
    elSello.dataset.tono = nivel;
    elVeredicto.textContent = NIVELES[nivel].texto;
    if (nivelActual !== null) {                    // golpe de sello solo cuando la decisión cambia
      delete elSello.dataset.golpe;
      void elSello.offsetWidth;                    // reinicia la animación
      elSello.dataset.golpe = "";
    }
    nivelActual = nivel;
  }
}

casillas.forEach((casilla) => casilla.addEventListener("change", () => evaluar(casilla)));
evaluar();

// ---- 2. Animaciones ligadas al scroll -----------------------------------------------------
const barra = document.getElementById("barra");
const riel = document.getElementById("riel");
const pasos = [...document.querySelectorAll("#pasos > li")];
const seccionRecorrido = document.getElementById("recorrido");
const escalones = [...document.querySelectorAll(".roles__escalera > li")];
const seccionRoles = document.querySelector(".roles__escalera");

/** Cuánto ha avanzado un elemento por la pantalla: 0 al asomar por abajo, 1 al llegar a «meta» (fracción de la altura). */
function avance(elemento, meta = 0.35) {
  const caja = elemento.getBoundingClientRect();
  const alto = window.innerHeight;
  const recorrido = caja.height + alto * (1 - meta) - alto * 0.25;
  return Math.min(Math.max((alto * 0.92 - caja.top) / recorrido, 0), 1);
}

let pendiente = false;
function alDesplazar() {
  pendiente = false;
  barra.toggleAttribute("data-pegada", window.scrollY > 12);

  // Riel del recorrido: la línea crece con el scroll y enciende cada paso al alcanzarlo.
  const a = avance(seccionRecorrido, 0.5);
  riel.style.transform = `scaleX(${a})`;
  pasos.forEach((paso, i) => paso.toggleAttribute("data-activo", a >= (i + 0.35) / pasos.length));

  // Escalera de roles: cada escalón sube a su sitio a medida que se baja por la página.
  if (!sinMovimiento()) {
    const r = avance(seccionRoles, 0.6);
    escalones.forEach((escalon, i) => {
      const local = Math.min(Math.max(r * 1.6 - i * 0.22, 0), 1);
      escalon.style.transform = `translateY(${(1 - local) * 46}px)`;
      escalon.style.opacity = String(0.25 + 0.75 * local);
    });
  }
}
function pedirCuadro() {
  if (!pendiente) {
    pendiente = true;
    requestAnimationFrame(alDesplazar);
  }
}
window.addEventListener("scroll", pedirCuadro, { passive: true });
window.addEventListener("resize", pedirCuadro, { passive: true });
alDesplazar();

// Las flechas del diagrama empiezan a «fluir» cuando el diagrama entra en pantalla.
alVer(document.querySelector(".diagrama"), (diagrama) => diagrama.setAttribute("data-visible", ""));

// ---- 3. Cifras reales del esquema ---------------------------------------------------------
const cifras = document.getElementById("cifras");
fetch("/api/publico", { headers: { Accept: "application/json" } })
  .then((respuesta) => (respuesta.ok ? respuesta.json() : Promise.reject(new Error(String(respuesta.status)))))
  .then(({ objetos }) => {
    alVer(cifras, () => {
      cifras.querySelectorAll("[data-objeto]").forEach((dd, i) => {
        const valor = objetos[dd.dataset.objeto];
        if (valor === undefined) return;
        setTimeout(() => animarNumero(dd, valor, { duracion: 1100, desde: 0 }), i * 90);   // entrada escalonada
      });
    });
  })
  .catch(() => {
    cifras.setAttribute("data-sin-datos", "");     // la base no respondió: se dejan los guiones
  });
