// =====================================================================================
// guilloche.js · Rosetón de líneas finas, como el grabado de seguridad de un billete
//
// Dibuja en un <canvas> varias curvas cerradas concéntricas. Cada curva es un círculo cuyo
// radio ondula:  r(θ) = R + A·sen(n·θ + fase) + B·sen(m·θ − fase)
// El «riesgo» (0 = bajo … 1 = alto) cambia el color de la tinta y la agitación del dibujo:
// con riesgo bajo el rosetón es redondo y lento; con riesgo alto se eriza y se acelera.
//
// Sin librerías. Respeta «prefers-reduced-motion»: en ese caso solo se redibuja cuando
// cambia el riesgo, sin animación continua.
// =====================================================================================

const SIN_MOVIMIENTO = window.matchMedia("(prefers-reduced-motion: reduce)");

// Color de la tinta según el riesgo: verde → ámbar → rojo (los mismos de css/base.css).
const TINTAS = [[42, 153, 96], [220, 156, 18], [205, 67, 45]];

function mezclar(a, b, t) {
  return a + (b - a) * t;
}

function colorDeRiesgo(riesgo, alfa) {
  const t = Math.min(Math.max(riesgo, 0), 1) * 2;
  const i = Math.min(Math.floor(t), 1);
  const f = t - i;
  const [r, g, b] = [0, 1, 2].map((k) => Math.round(mezclar(TINTAS[i][k], TINTAS[i + 1][k], f)));
  return `rgba(${r}, ${g}, ${b}, ${alfa})`;
}

export function crearRoseton(lienzo, { capas = 16, lobulos = 12, tintaFija = null } = {}) {
  const ctx = lienzo.getContext("2d");
  let ancho = 0;
  let alto = 0;
  let riesgo = 0;            // valor que se dibuja (se acerca suavemente al objetivo)
  let objetivo = 0;
  let fase = 0;
  let anterior = 0;
  let cuadro = null;
  let visible = true;

  function medir() {
    const caja = lienzo.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    ancho = caja.width;
    alto = caja.height;
    lienzo.width = Math.round(ancho * dpr);
    lienzo.height = Math.round(alto * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function dibujar() {
    ctx.clearRect(0, 0, ancho, alto);
    const cx = ancho / 2;
    const cy = alto / 2;
    const radioMax = Math.min(ancho, alto) / 2 - 2;
    const amplitud = radioMax * mezclar(0.035, 0.11, riesgo);     // más riesgo = más erizado
    const interferencia = radioMax * mezclar(0.012, 0.05, riesgo);
    ctx.lineWidth = 1;

    for (let c = 0; c < capas; c += 1) {
      const avance = c / (capas - 1);
      const radio = radioMax * mezclar(0.46, 0.9, avance);
      const desfase = fase * (c % 2 === 0 ? 1 : -1) + c * 0.42;
      ctx.beginPath();
      for (let p = 0; p <= 240; p += 1) {
        const angulo = (p / 240) * Math.PI * 2;
        const r = radio
          + amplitud * Math.sin(lobulos * angulo + desfase)
          + interferencia * Math.sin((lobulos * 2 + 1) * angulo - desfase * 1.7);
        const x = cx + r * Math.cos(angulo);
        const y = cy + r * Math.sin(angulo);
        if (p === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.strokeStyle = tintaFija ?? colorDeRiesgo(riesgo, mezclar(0.2, 0.55, 1 - Math.abs(avance - 0.5) * 2));
      ctx.stroke();
    }
  }

  function paso(ahora) {
    const dt = Math.min((ahora - anterior) / 1000, 0.05);
    anterior = ahora;
    riesgo += (objetivo - riesgo) * Math.min(1, dt * 5);          // se acerca al objetivo sin saltos
    fase += dt * mezclar(0.18, 0.7, riesgo);                       // más riesgo = gira más rápido
    dibujar();
    cuadro = visible && !SIN_MOVIMIENTO.matches ? requestAnimationFrame(paso) : null;
  }

  function arrancar() {
    if (cuadro !== null) return;
    if (SIN_MOVIMIENTO.matches) {            // sin animación: se dibuja una vez en el estado final
      riesgo = objetivo;
      dibujar();
      return;
    }
    anterior = performance.now();
    cuadro = requestAnimationFrame(paso);
  }

  // Solo se anima mientras el lienzo está a la vista: no gasta batería fuera de pantalla.
  const observador = new IntersectionObserver(([entrada]) => {
    visible = entrada.isIntersecting;
    if (visible) arrancar();
  });
  observador.observe(lienzo);

  const alRedimensionar = new ResizeObserver(() => { medir(); dibujar(); });
  alRedimensionar.observe(lienzo);
  SIN_MOVIMIENTO.addEventListener("change", arrancar);

  medir();
  arrancar();

  return {
    /** Cambia el riesgo que representa el rosetón (0 = bajo … 1 = alto). */
    fijarRiesgo(valor) {
      objetivo = Math.min(Math.max(valor, 0), 1);
      arrancar();
    },
    destruir() {
      if (cuadro !== null) cancelAnimationFrame(cuadro);
      observador.disconnect();
      alRedimensionar.disconnect();
    },
  };
}
