// =====================================================================================
// api.js · Única puerta de la plataforma hacia la API
//
// Todas las pantallas llaman a api("/ruta"). La sesión viaja sola en una cookie HttpOnly:
// este JavaScript no conoce el token. Si la API responde 401 (sesión vencida o cerrada),
// se vuelve a la página de ingreso.
// =====================================================================================

const progreso = document.getElementById("progreso");
let enCurso = 0;

function empezar() {
  enCurso += 1;
  if (enCurso === 1) {
    progreso.dataset.estado = "";
    void progreso.offsetWidth;                 // reinicia la línea de progreso
    progreso.dataset.estado = "cargando";
  }
}

function terminar() {
  enCurso -= 1;
  if (enCurso === 0) progreso.dataset.estado = "listo";
}

/** Error devuelto por la API: trae el código HTTP, el mensaje y, si vino de la base, el SQLSTATE y la restricción. */
export class ErrorApi extends Error {
  constructor(estado, cuerpo) {
    super(cuerpo?.detail ?? `La API respondió ${estado}.`);
    this.estado = estado;
    this.sqlstate = cuerpo?.sqlstate ?? null;
    this.restriccion = cuerpo?.restriccion ?? null;
  }
}

export async function api(ruta, { metodo = "GET", cuerpo } = {}) {
  empezar();
  try {
    const respuesta = await fetch(`/api${ruta}`, {
      method: metodo,
      headers: cuerpo === undefined ? { Accept: "application/json" } : { Accept: "application/json", "Content-Type": "application/json" },
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
      credentials: "same-origin",
    });
    const datos = await respuesta.json().catch(() => null);
    if (respuesta.status === 401) {
      window.location.assign("/ingresar");
      throw new ErrorApi(401, datos);
    }
    if (!respuesta.ok) throw new ErrorApi(respuesta.status, datos);
    return datos;
  } catch (error) {
    if (error instanceof ErrorApi) throw error;
    throw new ErrorApi(0, { detail: "No hay conexión con la aplicación. Revisa que los contenedores estén encendidos." });
  } finally {
    terminar();
  }
}

/** Arma «?a=1&b=2» a partir de un objeto, omitiendo los valores vacíos. */
export function consulta(parametros) {
  const pares = Object.entries(parametros).filter(([, v]) => v !== null && v !== undefined && v !== "");
  return pares.length ? `?${new URLSearchParams(pares)}` : "";
}

// ---- Sesión actual ----------------------------------------------------------------------
export const sesion = { usuario: null };

/** ¿El usuario tiene al menos este nivel? Solo sirve para esconder botones: quien decide es la base. */
export const puede = (nivel) => (sesion.usuario?.nivel ?? 0) >= nivel;
