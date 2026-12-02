// =====================================================================================
// ingresar.js · Inicio de sesión (app/web/ingresar.html)
//
// Envía usuario y clave a POST /api/sesion. La API llama a seguridad.fn_iniciar_sesion:
// la clave se compara con el hash bcrypt DENTRO de la base. Si coincide, la respuesta
// trae una cookie HttpOnly con el token: este JavaScript no puede leerla ni la guarda.
// =====================================================================================
import { crearRoseton } from "/js/nucleo/guilloche.js";

// Rosetón de seguridad impreso sobre la carpeta, en tinta de imprenta (la de css/base.css).
crearRoseton(document.getElementById("roseton"), { capas: 22, lobulos: 14, tintaFija: "rgba(35, 48, 165, .3)" });

const formulario = document.getElementById("formulario");
const boton = document.getElementById("entrar");
const error = document.getElementById("error");

function mostrarError(mensaje) {
  error.textContent = mensaje;
  error.hidden = false;
  delete formulario.dataset.negado;
  void formulario.offsetWidth;                  // reinicia la animación
  formulario.dataset.negado = "";
}

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const usuario = formulario.usuario.value.trim();
  const clave = formulario.clave.value;
  if (!usuario || !clave) {
    mostrarError("Escribe el usuario y la clave.");
    return;
  }
  boton.dataset.cargando = "";
  error.hidden = true;
  try {
    const respuesta = await fetch("/api/sesion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ usuario, clave }),
      credentials: "same-origin",
    });
    const cuerpo = await respuesta.json().catch(() => ({}));
    if (respuesta.ok) {
      window.location.assign("/plataforma");    // la cookie de sesión ya quedó en el navegador
      return;
    }
    mostrarError(cuerpo.detail ?? "No se pudo iniciar sesión.");
    formulario.clave.select();
  } catch {
    mostrarError("No hay conexión con la aplicación. Revisa que los contenedores estén encendidos.");
  } finally {
    delete boton.dataset.cargando;
  }
});
