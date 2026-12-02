// =====================================================================================
// auditoria.js · Pantalla «Auditoría» (#/auditoria) · solo ADMIN (nivel 3)
//
// API: GET /api/auditoria   →   vista seguridad.vw_auditoria (tabla seguridad.auditoria)
//
// Cada fila la escribió el trigger genérico seguridad.trg_fn_auditar: tabla, operación,
// la fila ANTES y DESPUÉS en JSON, el usuario de la aplicación y el rol de la base.
// La aplicación solo puede leerla; ni el dueño de la base puede editarla o borrarla.
// =====================================================================================
import { fechaHora, h, icono } from "/js/nucleo/util.js";
import { api, consulta } from "../api.js";
import { abrirCajon, enLaBase, etiqueta, hoja, tabla } from "../ui.js";

const TABLAS = ["cliente", "solicitud_credito", "evaluacion_riesgo", "credito", "pago", "alerta", "regla_riesgo", "producto_credito", "sector_economico", "parametro", "usuario", "rol"];

function mostrar(valor) {
  if (valor === null || valor === undefined) return "(vacío)";
  if (typeof valor === "object") return JSON.stringify(valor);
  return String(valor);
}

/** Compara el JSON de antes y de después, clave por clave, y resalta lo que cambió. */
function verCambios(a) {
  const antes = a.datos_antes ?? {};
  const despues = a.datos_despues ?? {};
  const claves = [...new Set([...Object.keys(antes), ...Object.keys(despues)])];
  const filas = claves.map((clave) => {
    const cambio = a.operacion === "UPDATE" && mostrar(antes[clave]) !== mostrar(despues[clave]);
    return h("div", { class: "cambios__fila", data: { cambio } },
      h("span", {}, clave),
      h("span", { class: cambio ? "tachado" : "" }, a.datos_antes ? mostrar(antes[clave]) : "–"),
      h("span", { class: cambio ? "fuerte" : "" }, a.datos_despues ? mostrar(despues[clave]) : "–"));
  });
  abrirCajon({
    titulo: `${a.operacion} en ${a.tabla}`,
    descripcion: `Registro ${a.id_registro}, ${fechaHora(a.fecha)}. Usuario de la aplicación: ${a.usuario_app}. Rol de la base: ${a.usuario_bd}.`,
    contenido: h("div", { class: "cambios" },
      h("div", { class: "cambios__fila cambios__cabeza" }, h("span", {}, "Columna"), h("span", {}, "Antes"), h("span", {}, "Después")),
      filas),
  });
}

export async function auditoria(ctx) {
  const filtroTabla = ctx.consulta.get("tabla") ?? "";
  const filtroOperacion = ctx.consulta.get("operacion") ?? "";
  const lista = await api(`/auditoria${consulta({ tabla: filtroTabla, operacion: filtroOperacion, limite: 200 })}`);
  const ir = (cambios) => ctx.ir(`#/auditoria${consulta({ tabla: filtroTabla, operacion: filtroOperacion, ...cambios })}`);

  const selectorTabla = h("select", { class: "entrada", "aria-label": "Filtrar por tabla", onchange: () => ir({ tabla: selectorTabla.value }) },
    h("option", { value: "" }, "Todas las tablas"), TABLAS.map((t) => h("option", { value: t, selected: t === filtroTabla }, t)));
  const selectorOperacion = h("select", { class: "entrada", "aria-label": "Filtrar por operación", onchange: () => ir({ operacion: selectorOperacion.value }) },
    h("option", { value: "" }, "Todas las operaciones"), ["INSERT", "UPDATE", "DELETE"].map((o) => h("option", { value: o, selected: o === filtroOperacion }, o)));

  return {
    titulo: "Auditoría",
    contenido: [
      h("div", { class: "barra-filtros" }, h("div", { class: "buscador" }, selectorTabla), h("div", { class: "buscador" }, selectorOperacion)),
      hoja({ titulo: "Bitácora", descripcion: `Últimos ${lista.length} cambios, del más reciente al más antiguo. Pulsa una fila para ver el antes y el después.`, sinMargen: true },
        tabla({
          filas: lista,
          vacio: "No hay cambios con ese filtro.",
          alPulsar: verCambios,
          columnas: [
            { titulo: "Fecha", valor: (a) => fechaHora(a.fecha) },
            { titulo: "Operación", valor: (a) => etiqueta(a.operacion) },
            { titulo: "Tabla", valor: (a) => h("code", {}, a.tabla) },
            { titulo: "Registro", clase: "num", valor: (a) => a.id_registro },
            { titulo: "Usuario de la aplicación", valor: (a) => a.usuario_app },
            { titulo: "Rol de la base", clase: "opcional", valor: (a) => h("code", {}, a.usuario_bd) },
            { titulo: "", clase: "acciones", valor: () => icono("ir", "icono icono--chico") },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT id_auditoria, fecha, tabla, operacion, id_registro, usuario_app, usuario_bd FROM seguridad.vw_auditoria ORDER BY id_auditoria DESC LIMIT 10;",
        "SELECT datos_antes, datos_despues FROM auditoria ORDER BY id_auditoria DESC LIMIT 1;",
        "DELETE FROM auditoria;   -- falla: la bitácora no se puede borrar (trigger trg_auditoria_inmutable)",
      ])),
    ],
  };
}
