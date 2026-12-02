// =====================================================================================
// reglas.js · Pantalla «Reglas de riesgo» (#/reglas)
//
// Aquí se ve y se cambia la «automatización construida»: reglas y umbrales son DATOS de la
// base (tablas regla_riesgo y parametro), no código. Cambiar una regla cambia la siguiente
// evaluación; las evaluaciones cerradas no cambian.
//
// Botón            → ruta de la API                 → objeto de la base
// Nueva regla      → POST   /api/reglas             → INSERT en regla_riesgo
// Editar           → PUT    /api/reglas/{id}        → UPDATE
// Eliminar         → DELETE /api/reglas/{id}        → DELETE; si ya se usó, la FK lo impide (409)
// Cambiar umbral   → PUT    /api/parametros/{clave} → UPDATE parametro.valor
// Todos pueden ver (nivel 1); solo ADMIN (nivel 3) puede cambiar.
// =====================================================================================
import { h, icono, numero } from "/js/nucleo/util.js";
import { api, puede } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, casilla, confirmar, enLaBase, etiqueta, hoja, tabla } from "../ui.js";

export async function reglas(ctx) {
  const [lista, variables, parametros] = await Promise.all([api("/reglas"), api("/reglas/variables"), api("/parametros")]);
  const admin = puede(3);
  const variable = Object.fromEntries(variables.map((v) => [v.codigo, v]));
  const valorDe = (clave) => Number(parametros.find((p) => p.clave === clave).valor);
  const cortes = { medio: valorDe("PUNTAJE_MEDIO_DESDE"), alto: valorDe("PUNTAJE_ALTO_DESDE") };

  function formularioRegla(regla = null) {
    const v = regla ?? {};
    abrirCajon({
      titulo: regla ? `Editar la regla ${regla.codigo}` : "Nueva regla",
      descripcion: "Se lee así: si la VARIABLE cumple la CONDICIÓN contra el UMBRAL, la regla suma sus PUNTOS al puntaje de riesgo.",
      textoGuardar: regla ? "Guardar cambios" : "Crear regla",
      contenido: [
        h("div", { class: "fila-2" },
          campo({ nombre: "codigo", etiqueta: "Código", valor: v.codigo, maxlength: 10, placeholder: "R15", ayuda: "Mayúsculas y números." }),
          campo({ nombre: "puntos", etiqueta: "Puntos", tipo: "number", valor: v.puntos, min: -100, max: 100, step: 1, ayuda: "Negativo = resta riesgo." })),
        campo({ nombre: "nombre", etiqueta: "Qué mide la regla", valor: v.nombre, maxlength: 120 }),
        campo({ nombre: "variable", etiqueta: "Variable", valor: v.variable, opciones: variables.map((x) => ({ valor: x.codigo, texto: `${x.nombre}${x.unidad ? ` (${x.unidad})` : ""}` })), ayuda: "Cada variable la calcula la función fn_valor_variable." }),
        h("div", { class: "fila-2" },
          campo({ nombre: "operador", etiqueta: "Condición", valor: v.operador ?? ">", opciones: [[">", "mayor que"], [">=", "mayor o igual que"], ["<", "menor que"], ["<=", "menor o igual que"], ["=", "igual a"], ["<>", "distinto de"]].map(([o, t]) => ({ valor: o, texto: `${o}  ${t}` })) }),
          campo({ nombre: "umbral", etiqueta: "Umbral", tipo: "number", valor: v.umbral, step: "0.01" })),
        casilla({ nombre: "activa", etiqueta: "Regla activa (se aplica en las evaluaciones nuevas)", valor: regla ? v.activa : true }),
      ],
      alGuardar: async (datos) => {
        const cuerpo = { ...datos, codigo: (datos.codigo ?? "").toUpperCase() };
        const guardada = regla
          ? await api(`/reglas/${regla.id_regla}`, { metodo: "PUT", cuerpo })
          : await api("/reglas", { metodo: "POST", cuerpo });
        avisar(regla ? `Regla ${guardada.codigo} actualizada` : `Regla ${guardada.codigo} creada`, { sql: `SELECT * FROM regla_riesgo WHERE id_regla = ${guardada.id_regla};` });
        ctx.recargar();
      },
    });
  }

  async function eliminar(regla) {
    const seguro = await confirmar({ titulo: `¿Eliminar la regla ${regla.codigo}?`, mensaje: "Si la regla ya se usó en alguna evaluación, la base de datos lo va a impedir: en ese caso se desactiva.", textoSi: "Eliminar", peligro: true });
    if (!seguro) return;
    try {
      await api(`/reglas/${regla.id_regla}`, { metodo: "DELETE" });
      avisar(`Regla ${regla.codigo} eliminada`, { sql: `SELECT count(*) FROM regla_riesgo WHERE id_regla = ${regla.id_regla};` });
      ctx.recargar();
    } catch (error) {
      avisarError(error, "La base de datos no permitió eliminarla");
    }
  }

  function cambiarParametro(p) {
    abrirCajon({
      titulo: p.clave,
      descripcion: p.descripcion,
      contenido: campo({ nombre: "valor", etiqueta: "Valor", tipo: "number", valor: p.valor, min: 0, step: "0.01" }),
      alGuardar: async ({ valor }) => {
        await api(`/parametros/${p.clave}`, { metodo: "PUT", cuerpo: { valor } });
        avisar(`${p.clave} = ${numero(valor, 2)}`, { sql: `SELECT * FROM parametro WHERE clave = '${p.clave}';` });
        ctx.recargar();
      },
    });
  }

  const escala = h("div", { class: "regla" },
    h("div", { class: "regla__pista" }, h("span"), h("span"), h("span")),
    h("div", { class: "regla__zonas" },
      h("div", {}, h("b", {}, `Bajo, hasta ${cortes.medio - 1}`), "Se aprueba sola"),
      h("div", {}, h("b", {}, `Medio, de ${cortes.medio} a ${cortes.alto - 1}`), "La decide un aprobador"),
      h("div", {}, h("b", {}, `Alto, desde ${cortes.alto}`), "Se rechaza sola")));
  escala.style.setProperty("--col-bajo", `${cortes.medio}fr`);
  escala.style.setProperty("--col-medio", `${cortes.alto - cortes.medio}fr`);
  escala.style.setProperty("--col-alto", `${cortes.alto}fr`);

  return {
    titulo: "Reglas de riesgo",
    acciones: [admin && h("button", { class: "boton", type: "button", onclick: () => formularioRegla() }, icono("mas"), "Nueva regla")],
    contenido: [
      hoja({ titulo: "Cómo se convierte el puntaje en decisión", descripcion: "Los dos cortes son parámetros de la base (PUNTAJE_MEDIO_DESDE y PUNTAJE_ALTO_DESDE). La función fn_nivel_riesgo los lee en cada evaluación." }, escala),
      hoja({ titulo: "Reglas", descripcion: `${lista.filter((r) => r.activa).length} activas de ${lista.length}. Cada una suma (o resta) puntos cuando su condición se cumple.`, sinMargen: true },
        tabla({
          filas: lista,
          apagada: (r) => !r.activa,
          columnas: [
            { titulo: "Código", valor: (r) => h("span", { class: "fuerte" }, r.codigo) },
            { titulo: "Qué mide", valor: (r) => [r.nombre, h("small", {}, variable[r.variable]?.descripcion ?? r.variable)] },
            { titulo: "Condición", valor: (r) => h("code", {}, `${variable[r.variable]?.nombre ?? r.variable} ${r.operador} ${numero(r.umbral, Number.isInteger(Number(r.umbral)) ? 0 : 2)}`) },
            { titulo: "Puntos", clase: "num", valor: (r) => h("span", { class: "fuerte" }, r.puntos > 0 ? `+${r.puntos}` : `−${Math.abs(r.puntos)}`) },
            { titulo: "Usos", clase: "num opcional", valor: (r) => r.usos },
            { titulo: "Estado", valor: (r) => (r.activa ? etiqueta("VIGENTE", "Activa") : etiqueta("CERRADA", "Inactiva")) },
            admin && { titulo: "", clase: "acciones", valor: (r) => [
              h("button", { class: "boton-icono", type: "button", "aria-label": `Editar ${r.codigo}`, title: "Editar", onclick: () => formularioRegla(r) }, icono("editar")),
              h("button", { class: "boton-icono", type: "button", "aria-label": `Eliminar ${r.codigo}`, title: "Eliminar", onclick: () => eliminar(r) }, icono("borrar")),
            ] },
          ].filter(Boolean),
        })),
      hoja({ titulo: "Parámetros generales", descripcion: "Umbrales que usan las funciones y los triggers. Cambiarlos no requiere tocar el código.", sinMargen: true },
        tabla({
          filas: parametros,
          columnas: [
            { titulo: "Parámetro", valor: (p) => h("code", {}, p.clave) },
            { titulo: "Qué controla", valor: (p) => p.descripcion },
            { titulo: "Valor", clase: "num", valor: (p) => h("span", { class: "fuerte" }, numero(p.valor, Number.isInteger(Number(p.valor)) ? 0 : 2)) },
            admin && { titulo: "", clase: "acciones", valor: (p) => h("button", { class: "boton-icono", type: "button", "aria-label": `Cambiar ${p.clave}`, title: "Cambiar el valor", onclick: () => cambiarParametro(p) }, icono("editar")) },
          ].filter(Boolean),
        })),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT codigo, nombre, variable, operador, umbral, puntos, activa FROM regla_riesgo ORDER BY codigo;",
        "SELECT * FROM parametro ORDER BY clave;",
        "SELECT fn_nivel_riesgo(29), fn_nivel_riesgo(30), fn_nivel_riesgo(60);",
      ])),
    ],
  };
}
