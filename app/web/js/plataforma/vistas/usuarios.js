// =====================================================================================
// usuarios.js · Pantalla «Usuarios» (#/usuarios) · solo ADMIN (nivel 3)
//
// Botón           → ruta de la API                        → objeto de la base
// Nuevo usuario   → POST   /api/usuarios                  → seguridad.fn_crear_usuario (bcrypt)
// Editar          → PUT    /api/usuarios/{id}             → UPDATE nombre, rol y activo
// Cambiar clave   → POST   /api/usuarios/{id}/clave       → seguridad.fn_cambiar_clave
// Desbloquear     → POST   /api/usuarios/{id}/desbloqueo  → UPDATE intentos y bloqueo
// Desactivar      → DELETE /api/usuarios/{id}             → UPDATE activo = false (NO se borra)
// Listado         → GET    /api/usuarios                  → seguridad.usuario SIN clave_hash
// =====================================================================================
import { fechaHora, h, icono } from "/js/nucleo/util.js";
import { api, sesion } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, casilla, confirmar, enLaBase, etiqueta, hoja, tabla } from "../ui.js";

export async function usuarios(ctx) {
  const [lista, roles] = await Promise.all([api("/usuarios"), api("/roles")]);
  const opcionesRol = roles.map((r) => ({ valor: r.codigo, texto: `${r.codigo} (nivel ${r.nivel})` }));

  function nuevo() {
    abrirCajon({
      titulo: "Nuevo usuario",
      descripcion: "La clave viaja una sola vez hasta la base, que la cifra con bcrypt. Después nadie puede leerla.",
      textoGuardar: "Crear usuario",
      contenido: [
        campo({ nombre: "nombre_usuario", etiqueta: "Nombre de usuario", maxlength: 30, autocomplete: "off", ayuda: "Minúsculas, números, punto o guion. De 3 a 30 caracteres." }),
        campo({ nombre: "nombre_completo", etiqueta: "Nombre completo", maxlength: 120, autocomplete: "off" }),
        campo({ nombre: "rol", etiqueta: "Rol", opciones: opcionesRol }),
        campo({ nombre: "clave", etiqueta: "Clave inicial", tipo: "password", autocomplete: "new-password", ayuda: "Mínimo 8 caracteres, con letras y números." }),
      ],
      alGuardar: async (datos, formulario) => {
        const cuerpo = { ...datos, clave: formulario.elements.clave.value };       // la clave se envía tal cual, sin recortar
        const u = await api("/usuarios", { metodo: "POST", cuerpo });
        avisar(`Usuario ${u.nombre_usuario} creado`, { detalle: "En la base solo quedó el hash de la clave.", sql: `SELECT id_usuario, nombre_usuario, rol, left(clave_hash, 29) || '…' AS clave_hash FROM usuario WHERE id_usuario = ${u.id_usuario};` });
        ctx.recargar();
      },
    });
  }

  function editar(u) {
    abrirCajon({
      titulo: `Editar a ${u.nombre_usuario}`,
      descripcion: "El cambio de rol vale desde la siguiente petición del usuario: su nivel se consulta en la base cada vez.",
      textoGuardar: "Guardar cambios",
      contenido: [
        campo({ nombre: "nombre_completo", etiqueta: "Nombre completo", valor: u.nombre_completo, maxlength: 120 }),
        campo({ nombre: "rol", etiqueta: "Rol", valor: u.rol, opciones: opcionesRol }),
        casilla({ nombre: "activo", etiqueta: "Usuario activo (puede iniciar sesión)", valor: u.activo }),
      ],
      alGuardar: async (datos) => {
        await api(`/usuarios/${u.id_usuario}`, { metodo: "PUT", cuerpo: datos });
        avisar(`Usuario ${u.nombre_usuario} actualizado`, { sql: `SELECT id_usuario, nombre_usuario, rol, activo FROM usuario WHERE id_usuario = ${u.id_usuario};` });
        ctx.recargar();
      },
    });
  }

  function cambiarClave(u) {
    abrirCajon({
      titulo: `Cambiar la clave de ${u.nombre_usuario}`,
      descripcion: "Se guarda el hash nuevo, se quita el bloqueo y se cierran todas las sesiones abiertas del usuario.",
      textoGuardar: "Cambiar clave",
      contenido: campo({ nombre: "clave", etiqueta: "Clave nueva", tipo: "password", autocomplete: "new-password", ayuda: "Mínimo 8 caracteres, con letras y números." }),
      alGuardar: async (_, formulario) => {
        await api(`/usuarios/${u.id_usuario}/clave`, { metodo: "POST", cuerpo: { clave: formulario.elements.clave.value } });
        avisar("Clave cambiada", { detalle: "En la auditoría queda la marca «clave_cambiada», nunca la clave ni su hash.", sql: `SELECT fecha, usuario_app, datos_despues FROM seguridad.vw_auditoria WHERE tabla = 'usuario' AND id_registro = '${u.id_usuario}' ORDER BY fecha DESC LIMIT 1;` });
        ctx.recargar();
      },
    });
  }

  async function desbloquear(u) {
    try {
      await api(`/usuarios/${u.id_usuario}/desbloqueo`, { metodo: "POST" });
      avisar(`Cuenta de ${u.nombre_usuario} desbloqueada`);
      ctx.recargar();
    } catch (error) {
      avisarError(error);
    }
  }

  async function desactivar(u) {
    const seguro = await confirmar({
      titulo: `¿Eliminar a ${u.nombre_usuario}?`,
      mensaje: "Los usuarios no se borran: quedan desactivados para conservar la trazabilidad de lo que hicieron. No podrá iniciar sesión y sus sesiones abiertas dejan de servir.",
      textoSi: "Desactivar", peligro: true,
    });
    if (!seguro) return;
    try {
      const r = await api(`/usuarios/${u.id_usuario}`, { metodo: "DELETE" });
      avisar("Usuario desactivado", { detalle: r.mensaje, tono: "medio", sql: `SELECT id_usuario, nombre_usuario, activo FROM usuario WHERE id_usuario = ${u.id_usuario};` });
      ctx.recargar();
    } catch (error) {
      avisarError(error, "La base de datos no lo permitió");
    }
  }

  const estado = (u) => {
    if (!u.activo) return etiqueta("CERRADA", "Desactivado");
    if (u.bloqueado) return etiqueta("ALTO", "Bloqueado");
    return etiqueta("VIGENTE", "Activo");
  };

  return {
    titulo: "Usuarios",
    acciones: [h("button", { class: "boton", type: "button", onclick: nuevo }, icono("mas"), "Nuevo usuario")],
    contenido: [
      hoja({ titulo: "Roles", sinMargen: true },
        tabla({
          filas: roles,
          columnas: [
            { titulo: "Rol", valor: (r) => h("span", { class: "fuerte" }, r.codigo) },
            { titulo: "Nivel", clase: "num", valor: (r) => r.nivel },
            { titulo: "Qué puede hacer", valor: (r) => r.descripcion },
          ],
        })),
      hoja({ titulo: "Usuarios", descripcion: "La clave no aparece porque el rol de la API no tiene permiso para leer la columna clave_hash.", sinMargen: true },
        tabla({
          filas: lista,
          apagada: (u) => !u.activo,
          columnas: [
            { titulo: "Usuario", valor: (u) => [h("span", { class: "fuerte" }, u.nombre_usuario, u.id_usuario === sesion.usuario.id_usuario ? " (tú)" : ""), h("small", {}, u.nombre_completo)] },
            { titulo: "Rol", valor: (u) => [u.rol, h("small", {}, `Nivel ${u.nivel}`)] },
            { titulo: "Último acceso", clase: "opcional", valor: (u) => fechaHora(u.ultimo_acceso) },
            { titulo: "Estado", valor: estado },
            { titulo: "", clase: "acciones", valor: (u) => [
              u.bloqueado && h("button", { class: "boton boton--chico boton--linea", type: "button", onclick: () => desbloquear(u) }, "Desbloquear"),
              h("button", { class: "boton-icono", type: "button", "aria-label": `Editar a ${u.nombre_usuario}`, title: "Editar", onclick: () => editar(u) }, icono("editar")),
              h("button", { class: "boton-icono", type: "button", "aria-label": `Cambiar la clave de ${u.nombre_usuario}`, title: "Cambiar clave", onclick: () => cambiarClave(u) }, icono("candado")),
              u.activo && h("button", { class: "boton-icono", type: "button", "aria-label": `Eliminar a ${u.nombre_usuario}`, title: "Eliminar (desactiva)", onclick: () => desactivar(u) }, icono("borrar")),
            ] },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT id_usuario, nombre_usuario, rol, activo, left(clave_hash, 29) || '…' AS clave_hash FROM usuario ORDER BY id_usuario;",
        "SELECT left(token_hash, 16) || '…' AS token_hash, id_usuario, creada_en, expira_en FROM sesion;",
        "DELETE FROM usuario WHERE nombre_usuario = 'analista';   -- falla: los usuarios no se borran (trigger)",
      ], "Estas consultas solo funcionan como dueño del esquema (creditos_owner). Con el rol de la API (creditos_api) la base responde «permission denied».")),
    ],
  };
}
