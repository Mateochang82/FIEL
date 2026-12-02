// =====================================================================================
// alertas.js · Pantalla «Alertas» (#/alertas)
//
// Las alertas NO las crea la aplicación: las crean tres triggers de la base
//   trg_cuota_mora            cuota que entra en mora (y la cierra sola al pagarse)
//   trg_credito_endeudamiento cliente que supera el tope de endeudamiento al desembolsar
//   trg_cliente_cambios       ingresos o gastos que cambian mucho con una solicitud en trámite
//
// Botón          → ruta de la API                  → objeto de la base
// Cerrar alerta  → POST /api/alertas/{id}/cierre   → UPDATE de alerta (solo columnas de cierre)
// Listado        → GET  /api/alertas               → vw_alertas
// =====================================================================================
import { fechaHora, h } from "/js/nucleo/util.js";
import { api, puede } from "../api.js";
import { abrirCajon, avisar, campo, enLaBase, etiqueta, filtros, hoja } from "../ui.js";

export async function alertas(ctx) {
  const estado = ctx.consulta.get("estado") ?? "ABIERTA";
  const todas = await api("/alertas");
  const visibles = estado === "TODAS" ? todas : todas.filter((a) => a.estado === estado);
  const cuenta = (e) => todas.filter((a) => a.estado === e).length;

  function cerrar(alerta) {
    abrirCajon({
      titulo: `Cerrar la alerta ${alerta.id_alerta}`,
      descripcion: alerta.mensaje,
      textoGuardar: "Cerrar alerta",
      contenido: campo({ nombre: "nota", etiqueta: "Qué se hizo para atenderla", tipo: "area", filas: 4, maxlength: 300, minlength: 5 }),
      alGuardar: async ({ nota }) => {
        await api(`/alertas/${alerta.id_alerta}/cierre`, { metodo: "POST", cuerpo: { nota: nota ?? "" } });
        avisar("Alerta cerrada", { sql: `SELECT id_alerta, estado, cerrada_por, nota_cierre FROM vw_alertas WHERE id_alerta = ${alerta.id_alerta};` });
        ctx.recargar();
      },
    });
  }

  const lista = visibles.length === 0
    ? h("div", { class: "vacio" }, h("b", {}, estado === "ABIERTA" ? "Sin alertas abiertas." : "No hay alertas."), "La base las crea sola cuando detecta mora, sobreendeudamiento o un cambio sospechoso.")
    : h("div", { class: "lista" }, visibles.map((a, i) => {
      const fila = h("div", { class: "lista__fila" },
        h("div", {},
          h("div", { class: "lista__meta" }, etiqueta(a.tipo), etiqueta(a.estado), h("small", {}, `Alerta ${a.id_alerta}, ${fechaHora(a.creada_en)}`)),
          h("b", {}, h("a", { href: `#/clientes/${a.id_cliente}` }, a.cliente), a.id_credito && [", ", h("a", { href: `#/cartera/${a.id_credito}` }, `crédito ${a.id_credito}`)]),
          h("p", {}, a.mensaje),
          a.estado === "CERRADA" && h("small", {}, `Cerrada el ${fechaHora(a.cerrada_en)} por ${a.cerrada_por ?? "el sistema"}: ${a.nota_cierre}`)),
        a.estado === "ABIERTA" && puede(2) && h("button", { class: "boton boton--chico boton--linea", type: "button", onclick: () => cerrar(a) }, "Cerrar"));
      fila.style.setProperty("--i", i);
      return fila;
    }));

  return {
    titulo: "Alertas",
    contenido: [
      h("div", { class: "barra-filtros" },
        filtros([{ valor: "ABIERTA", texto: "Abiertas", cuenta: cuenta("ABIERTA") }, { valor: "CERRADA", texto: "Cerradas", cuenta: cuenta("CERRADA") }, { valor: "TODAS", texto: "Todas", cuenta: todas.length }],
          estado, (valor) => ctx.ir(`#/alertas?estado=${valor}`))),
      hoja({ sinMargen: true }, lista),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT id_alerta, tipo, estado, cliente, id_credito, numero_cuota, creada_en FROM vw_alertas ORDER BY id_alerta;",
        "SELECT tgname, tgrelid::regclass AS tabla FROM pg_trigger WHERE tgname IN ('trg_cuota_mora', 'trg_credito_endeudamiento', 'trg_cliente_cambios');",
      ])),
    ],
  };
}
