// =====================================================================================
// cartera.js · Pantallas «Cartera» (#/cartera) y «Crédito» (#/cartera/3)
//
// Botón            → ruta de la API                    → objeto de la base
// Corte de mora    → POST /api/mora/corte              → CALL sp_actualizar_mora (+ trg_cuota_mora crea alertas)
// Registrar pago   → POST /api/creditos/{id}/pagos     → CALL sp_registrar_pago (+ trg_cuota_mora cierra alertas)
// Listado          → GET  /api/creditos                → vw_creditos (vista multitabla)
// Detalle          → GET  /api/creditos/{id}           → vw_creditos, cuota, pago, pago_cuota
// =====================================================================================
import { dinero, dineroCorto, dineroExacto, fecha, h, numero } from "/js/nucleo/util.js";
import { api, puede } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, confirmar, enLaBase, etiqueta, ficha, filtros, hoja, tabla } from "../ui.js";

function avance(pagadas, total) {
  const barra = h("span");
  barra.style.width = `${total ? (pagadas / total) * 100 : 0}%`;
  return [h("span", { class: "avance", "aria-hidden": "true" }, barra), `${pagadas} de ${total}`];
}

export async function cartera(ctx) {
  const todos = await api("/creditos");
  const situacion = ctx.consulta.get("situacion") ?? "";
  const cuenta = (s) => todos.filter((c) => c.situacion === s).length;
  const visibles = situacion ? todos.filter((c) => c.situacion === situacion) : todos;
  const vigentes = todos.filter((c) => c.estado === "VIGENTE");
  const saldo = vigentes.reduce((suma, c) => suma + Number(c.saldo), 0);
  const enMora = vigentes.filter((c) => c.dias_mora > 0);

  async function corte(boton) {
    const seguro = await confirmar({
      titulo: "¿Hacer el corte de mora de hoy?",
      mensaje: "La base marca como VENCIDA cada cuota atrasada y un trigger crea una alerta por cada una. Repetirlo no duplica alertas.",
      textoSi: "Hacer el corte",
    });
    if (!seguro) return;
    boton.dataset.cargando = "";
    try {
      const r = await api("/mora/corte", { metodo: "POST" });
      avisar(r.cuotas_marcadas === 0 ? "Corte hecho: no había cuotas nuevas en mora" : `Corte hecho: ${r.cuotas_marcadas} cuotas pasaron a VENCIDA`, {
        detalle: r.cuotas_marcadas === 0 ? null : "El trigger trg_cuota_mora creó una alerta por cada una.",
        tono: r.cuotas_marcadas === 0 ? "bajo" : "medio",
        sql: "SELECT id_alerta, tipo, estado, cliente, numero_cuota, creada_en FROM vw_alertas WHERE tipo = 'MORA' ORDER BY id_alerta DESC;",
      });
      ctx.recargar();
    } catch (error) {
      avisarError(error, "No se pudo hacer el corte");
    } finally {
      delete boton.dataset.cargando;
    }
  }
  const botonCorte = puede(2) && h("button", { class: "boton", type: "button", onclick: () => corte(botonCorte) }, "Corte de mora");

  return {
    titulo: "Cartera",
    acciones: [botonCorte],
    contenido: [
      hoja({},
        ficha([
          ["Créditos vigentes", String(vigentes.length), true],
          ["Saldo de capital", dineroCorto(saldo), true],
          ["Créditos en mora", String(enMora.length), true],
          ["Saldo en mora", dineroCorto(enMora.reduce((suma, c) => suma + Number(c.saldo), 0)), true],
        ])),
      h("div", { class: "barra-filtros" },
        filtros([{ valor: "", texto: "Todos", cuenta: todos.length }, { valor: "AL_DIA", texto: "Al día", cuenta: cuenta("AL_DIA") }, { valor: "EN_MORA", texto: "En mora", cuenta: cuenta("EN_MORA") }, { valor: "PAGADO", texto: "Pagados", cuenta: cuenta("PAGADO") }],
          situacion, (valor) => ctx.ir(valor ? `#/cartera?situacion=${valor}` : "#/cartera"))),
      hoja({ sinMargen: true },
        tabla({
          filas: visibles,
          vacio: "No hay créditos en esta situación.",
          alPulsar: (c) => ctx.ir(`#/cartera/${c.id_credito}`),
          columnas: [
            { titulo: "N.º", clase: "num", valor: (c) => c.id_credito },
            { titulo: "Cliente", valor: (c) => [h("span", { class: "fuerte" }, c.cliente), h("small", {}, c.producto)] },
            { titulo: "Monto", clase: "num opcional", valor: (c) => dinero(c.monto) },
            { titulo: "Saldo de capital", clase: "num", valor: (c) => dinero(c.saldo) },
            { titulo: "Cuotas pagadas", clase: "opcional", valor: (c) => avance(c.cuotas_pagadas, c.cuotas_total) },
            { titulo: "Días de mora", clase: "num", valor: (c) => (c.dias_mora > 0 ? h("span", { class: "fuerte" }, c.dias_mora) : "0") },
            { titulo: "Situación", valor: (c) => etiqueta(c.situacion) },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT id_credito, cliente, monto, saldo, cuotas_pagadas, dias_mora, situacion FROM vw_cartera_vigente ORDER BY dias_mora DESC;",
        "SELECT * FROM vw_mora_por_rango;",
        "SELECT id_credito, fn_dias_mora(id_credito), fn_saldo_credito(id_credito) FROM credito;",
      ])),
    ],
  };
}

export async function credito(ctx) {
  const [id] = ctx.parametros;
  const c = await api(`/creditos/${id}`);
  const siguiente = c.cuotas.find((q) => q.estado !== "PAGADA");

  function pagar() {
    abrirCajon({
      titulo: `Registrar un pago al crédito ${id}`,
      descripcion: "La base reparte el pago entre las cuotas más antiguas. Si el valor es mayor que todo lo que falta por pagar, lo rechaza y no guarda nada.",
      textoGuardar: "Registrar pago",
      contenido: [
        campo({ nombre: "valor", etiqueta: "Valor recibido", tipo: "number", min: 1, step: "0.01", valor: siguiente ? siguiente.pendiente : "", ayuda: siguiente ? `A la cuota ${siguiente.numero} le faltan ${dineroExacto(siguiente.pendiente)}.` : null }),
        campo({ nombre: "medio", etiqueta: "Medio de pago", valor: "TRANSFERENCIA", opciones: [{ valor: "TRANSFERENCIA", texto: "Transferencia" }, { valor: "PSE", texto: "PSE" }, { valor: "EFECTIVO", texto: "Efectivo" }, { valor: "CONSIGNACION", texto: "Consignación" }] }),
      ],
      alGuardar: async (datos) => {
        const r = await api(`/creditos/${id}/pagos`, { metodo: "POST", cuerpo: datos });
        avisar(`Pago ${r.id_pago} registrado`, {
          detalle: r.credito.estado === "PAGADO" ? "El crédito quedó completamente pagado." : `Saldo de capital: ${dinero(r.credito.saldo)}.`,
          sql: `SELECT pc.id_pago, q.numero AS cuota, pc.valor_aplicado FROM pago_cuota pc JOIN cuota q USING (id_cuota) WHERE pc.id_pago = ${r.id_pago};`,
        });
        ctx.recargar();
      },
    });
  }

  return {
    titulo: `Crédito ${id}`,
    volver: ["#/cartera", "Cartera"],
    acciones: [c.estado === "VIGENTE" && h("button", { class: "boton", type: "button", onclick: pagar }, "Registrar pago")],
    contenido: [
      hoja({},
        ficha([
          ["Cliente", h("a", { href: `#/clientes/${c.id_cliente}` }, c.cliente)],
          ["Producto", c.producto],
          ["Situación", etiqueta(c.situacion, c.situacion === "EN_MORA" ? `En mora: ${c.dias_mora} días` : null)],
          ["Monto desembolsado", dinero(c.monto), true],
          ["Saldo de capital", dinero(c.saldo), true],
          ["Cuota mensual", dineroExacto(c.cuota_mensual), true],
          ["Tasa pactada", `${numero(c.tasa_mensual, 2)} % mensual`],
          ["Desembolsado el", `${fecha(c.fecha_desembolso)}, por ${c.desembolsado_por}`],
          ["Solicitud de origen", h("a", { href: `#/solicitudes/${c.id_solicitud}` }, `Solicitud ${c.id_solicitud}`)],
        ])),
      hoja({ titulo: "Plan de pagos", descripcion: `${c.cuotas_pagadas} de ${c.cuotas_total} cuotas pagadas. Las generó sp_desembolsar_credito al desembolsar.`, sinMargen: true },
        tabla({
          filas: c.cuotas,
          apagada: (q) => q.estado === "PAGADA",
          columnas: [
            { titulo: "Cuota", clase: "num", valor: (q) => q.numero },
            { titulo: "Vence", valor: (q) => fecha(q.fecha_vencimiento) },
            { titulo: "Capital", clase: "num opcional", valor: (q) => dineroExacto(q.capital) },
            { titulo: "Interés", clase: "num opcional", valor: (q) => dineroExacto(q.interes) },
            { titulo: "Valor", clase: "num", valor: (q) => dineroExacto(q.valor) },
            { titulo: "Pagado", clase: "num", valor: (q) => (Number(q.pagado) > 0 ? dineroExacto(q.pagado) : "–") },
            { titulo: "Estado", valor: (q) => etiqueta(q.estado) },
          ],
        })),
      hoja({ titulo: "Pagos recibidos", descripcion: "Un pago puede cubrir varias cuotas: el reparto queda en la tabla pago_cuota.", sinMargen: true },
        tabla({
          filas: c.pagos, vacio: "Todavía no hay pagos.",
          columnas: [
            { titulo: "Pago", clase: "num", valor: (p) => p.id_pago },
            { titulo: "Fecha", valor: (p) => fecha(p.fecha_pago) },
            { titulo: "Valor", clase: "num", valor: (p) => dineroExacto(p.valor) },
            { titulo: "Medio", clase: "opcional", valor: (p) => p.medio.charAt(0) + p.medio.slice(1).toLowerCase() },
            { titulo: "Cómo se repartió", valor: (p) => p.reparto },
            { titulo: "Registró", clase: "opcional", valor: (p) => p.registrado_por },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase([
        `SELECT * FROM vw_creditos WHERE id_credito = ${id};`,
        `SELECT numero, fecha_vencimiento, capital, interes, estado FROM cuota WHERE id_credito = ${id} ORDER BY numero;`,
        `SELECT p.id_pago, p.valor, q.numero AS cuota, pc.valor_aplicado FROM pago p JOIN pago_cuota pc USING (id_pago) JOIN cuota q USING (id_cuota) WHERE p.id_credito = ${id} ORDER BY p.id_pago, q.numero;`,
      ])),
    ],
  };
}
