// =====================================================================================
// solicitudes.js · Pantallas «Solicitudes» (#/solicitudes) y «Solicitud» (#/solicitudes/12)
//
// Botón              → ruta de la API                         → objeto de la base
// Nueva solicitud    → POST   /api/solicitudes                → INSERT + trg_solicitud_validar
// Evaluar riesgo     → POST   /api/solicitudes/{id}/evaluacion → CALL sp_evaluar_solicitud
// Aprobar / Rechazar → POST   /api/solicitudes/{id}/decision   → CALL sp_decidir_solicitud
// Desembolsar        → POST   /api/solicitudes/{id}/desembolso → CALL sp_desembolsar_credito
// Eliminar           → DELETE /api/solicitudes/{id}            → DELETE (la FK protege las evaluadas)
// Listado y detalle  → GET    /api/solicitudes[/{id}]          → vw_solicitudes, vw_detalle_evaluacion
// =====================================================================================
import { animarNumero, dinero, dineroExacto, fechaHora, h, icono, numero, sinMovimiento } from "/js/nucleo/util.js";
import { api, puede, sesion } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, confirmar, enLaBase, etiqueta, ficha, filtros, hoja, tabla, textoDeEstado, tonoDeNivel } from "../ui.js";

// ---- Listado ----------------------------------------------------------------------------
const ORDEN_ESTADOS = ["RADICADA", "EN_REVISION", "APROBADA", "DESEMBOLSADA", "RECHAZADA"];

export async function nuevaSolicitud(ctx, idCliente = null) {
  const [clientes, productos] = await Promise.all([api("/clientes?activo=true"), api("/productos")]);
  abrirCajon({
    titulo: "Nueva solicitud",
    descripcion: "Queda RADICADA. La base revisa que el monto y el plazo estén dentro de los límites del producto.",
    textoGuardar: "Radicar solicitud",
    contenido: [
      campo({ nombre: "id_cliente", etiqueta: "Cliente", valor: idCliente, opciones: clientes.map((c) => ({ valor: c.id_cliente, texto: `${c.nombre} (${c.tipo_documento} ${c.numero_documento})` })) }),
      campo({ nombre: "id_producto", etiqueta: "Producto", opciones: productos.filter((p) => p.activo).map((p) => ({ valor: p.id_producto, texto: `${p.nombre}: ${dinero(p.monto_min)} a ${dinero(p.monto_max)}, hasta ${p.plazo_max_meses} meses, ${numero(p.tasa_mensual, 2)} % mensual` })) }),
      h("div", { class: "fila-2" },
        campo({ nombre: "monto_solicitado", etiqueta: "Monto solicitado", tipo: "number", min: 1, step: "any", placeholder: "10000000" }),
        campo({ nombre: "plazo_meses", etiqueta: "Plazo en meses", tipo: "number", min: 1, max: 120, step: 1 })),
      campo({ nombre: "destino", etiqueta: "Destino del crédito", maxlength: 200, placeholder: "Para qué se usará el dinero" }),
    ],
    alGuardar: async (datos) => {
      const s = await api("/solicitudes", { metodo: "POST", cuerpo: { ...datos, id_cliente: Number(datos.id_cliente), id_producto: Number(datos.id_producto) } });
      avisar(`Solicitud ${s.id_solicitud} radicada`, { detalle: `Puntaje preliminar: ${s.puntaje_preliminar.puntaje} (${s.puntaje_preliminar.nivel}).`, sql: `SELECT * FROM solicitud_credito WHERE id_solicitud = ${s.id_solicitud};` });
      ctx.ir(`#/solicitudes/${s.id_solicitud}`);
    },
  });
}

export async function solicitudes(ctx) {
  const todas = await api("/solicitudes");
  const estado = ctx.consulta.get("estado") ?? "";
  const cuentas = Object.fromEntries(ORDEN_ESTADOS.map((e) => [e, todas.filter((s) => s.estado === e).length]));
  const visibles = estado ? todas.filter((s) => s.estado === estado) : todas;

  return {
    titulo: "Solicitudes",
    acciones: [h("button", { class: "boton", type: "button", onclick: () => nuevaSolicitud(ctx).catch(avisarError) }, icono("mas"), "Nueva solicitud")],
    contenido: [
      h("div", { class: "barra-filtros" },
        filtros([{ valor: "", texto: "Todas", cuenta: todas.length }, ...ORDEN_ESTADOS.map((e) => ({ valor: e, texto: textoDeEstado(e), cuenta: cuentas[e] }))],
          estado, (valor) => ctx.ir(valor ? `#/solicitudes?estado=${valor}` : "#/solicitudes"))),
      hoja({ sinMargen: true },
        tabla({
          filas: visibles,
          vacio: "No hay solicitudes en este estado.",
          alPulsar: (s) => ctx.ir(`#/solicitudes/${s.id_solicitud}`),
          columnas: [
            { titulo: "N.º", clase: "num", valor: (s) => s.id_solicitud },
            { titulo: "Cliente", valor: (s) => [h("span", { class: "fuerte" }, s.cliente), h("small", {}, s.producto)] },
            { titulo: "Monto", clase: "num", valor: (s) => dinero(s.monto_solicitado) },
            { titulo: "Plazo", clase: "num opcional", valor: (s) => `${s.plazo_meses} meses` },
            { titulo: "Radicada", clase: "opcional", valor: (s) => fechaHora(s.fecha_solicitud) },
            { titulo: "Riesgo", valor: (s) => (s.nivel ? etiqueta(s.nivel, `${s.puntaje} puntos`) : h("span", { class: "tenue" }, "Sin evaluar")) },
            { titulo: "Estado", valor: (s) => etiqueta(s.estado) },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase(["SELECT id_solicitud, cliente, producto, monto_solicitado, estado, puntaje, nivel FROM vw_solicitudes ORDER BY id_solicitud;", "SELECT * FROM vw_solicitudes_pendientes;"])),
    ],
  };
}

// ---- Detalle con la evaluación regla por regla ---------------------------------------------
function conUnidad(valor, unidad) {
  if (unidad === "%") return `${numero(valor, 2)} %`;
  if (unidad === "veces") return `${numero(valor, 2)} veces`;
  if (unidad === "meses" || unidad === "días") return `${numero(valor)} ${unidad}`;
  if (unidad === "1 a 5") return `${numero(valor)} de 5`;
  return numero(valor);
}

function reglaDePuntaje(puntaje, cortes) {
  const tope = cortes.alto * 2;
  const regla = h("div", { class: "regla" },
    h("div", { class: "regla__marca" }),
    h("div", { class: "regla__pista" }, h("span"), h("span"), h("span")),
    h("div", { class: "regla__zonas" },
      h("div", {}, h("b", {}, `Bajo, hasta ${cortes.medio - 1}`), "Se aprueba sola"),
      h("div", {}, h("b", {}, `Medio, de ${cortes.medio} a ${cortes.alto - 1}`), "La decide un aprobador"),
      h("div", {}, h("b", {}, `Alto, desde ${cortes.alto}`), "Se rechaza sola")));
  regla.style.setProperty("--col-bajo", `${cortes.medio}fr`);
  regla.style.setProperty("--col-medio", `${cortes.alto - cortes.medio}fr`);
  regla.style.setProperty("--col-alto", `${tope - cortes.alto}fr`);
  const mover = (p) => regla.style.setProperty("--posicion", Math.min(Math.max(p, 0) / tope, 1) * 100);
  mover(puntaje);
  return { regla, mover };
}

export async function solicitud(ctx) {
  const [id] = ctx.parametros;
  const [inicial, parametros, variables] = await Promise.all([api(`/solicitudes/${id}`), api("/parametros"), api("/reglas/variables")]);
  const valorDe = (clave) => Number(parametros.find((p) => p.clave === clave).valor);
  const cortes = { medio: valorDe("PUNTAJE_MEDIO_DESDE"), alto: valorDe("PUNTAJE_ALTO_DESDE") };
  const unidadDe = Object.fromEntries(variables.map((v) => [v.codigo, v.unidad]));
  const raiz = h("div", { class: "pila" });

  // ---- Acciones: cada una llama a la API y vuelve a dibujar con lo que respondió la base ----
  async function evaluar(boton) {
    boton.dataset.cargando = "";
    try {
      const r = await api(`/solicitudes/${id}/evaluacion`, { metodo: "POST" });
      dibujar(r.solicitud, true);
      avisar(`Evaluación guardada: ${r.puntaje} puntos, riesgo ${r.nivel.toLowerCase()}`, {
        detalle: `Decisión de la base: ${textoDeEstado(r.decision).toLowerCase()}.`, tono: tonoDeNivel(r.nivel),
        sql: `SELECT * FROM vw_detalle_evaluacion WHERE id_solicitud = ${id};`,
      });
    } catch (error) {
      avisarError(error, "No se pudo evaluar");
      delete boton.dataset.cargando;
    }
  }

  function decidir(aprobar) {
    abrirCajon({
      titulo: aprobar ? `Aprobar la solicitud ${id}` : `Rechazar la solicitud ${id}`,
      descripcion: "La decisión manual queda con tu usuario, la fecha y esta justificación. Después la evaluación no se puede cambiar.",
      textoGuardar: aprobar ? "Aprobar" : "Rechazar",
      peligro: !aprobar,
      contenido: campo({ nombre: "observacion", etiqueta: "Justificación", tipo: "area", filas: 4, maxlength: 300, ayuda: "Mínimo 10 caracteres." }),
      alGuardar: async ({ observacion }) => {
        const s = await api(`/solicitudes/${id}/decision`, { metodo: "POST", cuerpo: { aprobar, observacion: observacion ?? "" } });
        dibujar(s, false);
        avisar(aprobar ? "Solicitud aprobada" : "Solicitud rechazada", { tono: aprobar ? "bajo" : "alto", sql: `SELECT decision_final, decidida_en, observacion FROM evaluacion_riesgo WHERE id_solicitud = ${id};` });
      },
    });
  }

  async function desembolsar(s, boton) {
    const seguro = await confirmar({
      titulo: `¿Desembolsar ${dinero(s.monto_solicitado)}?`,
      mensaje: `La base crea el crédito de ${s.cliente} y sus ${s.plazo_meses} cuotas en una sola transacción. Si algo falla, no queda nada a medias.`,
      textoSi: "Desembolsar",
    });
    if (!seguro) return;
    boton.dataset.cargando = "";
    try {
      const c = await api(`/solicitudes/${id}/desembolso`, { metodo: "POST" });
      avisar(`Crédito ${c.id_credito} desembolsado`, { detalle: `${c.cuotas_total} cuotas de ${dineroExacto(c.cuota_mensual)}.`, sql: `SELECT numero, fecha_vencimiento, capital, interes, estado FROM cuota WHERE id_credito = ${c.id_credito} ORDER BY numero;` });
      if (c.alertas_del_cliente.length > 0) avisar("La base generó una alerta", { detalle: c.alertas_del_cliente[0].mensaje, tono: "medio" });
      ctx.ir(`#/cartera/${c.id_credito}`);
    } catch (error) {
      avisarError(error, "No se pudo desembolsar");
      delete boton.dataset.cargando;
    }
  }

  async function eliminar() {
    const seguro = await confirmar({ titulo: `¿Eliminar la solicitud ${id}?`, mensaje: "Solo se pueden eliminar solicitudes que no han sido evaluadas.", textoSi: "Eliminar", peligro: true });
    if (!seguro) return;
    try {
      await api(`/solicitudes/${id}`, { metodo: "DELETE" });
      avisar(`Solicitud ${id} eliminada`, { sql: `SELECT count(*) FROM solicitud_credito WHERE id_solicitud = ${id};` });
      ctx.ir("#/solicitudes");
    } catch (error) {
      avisarError(error, "La base no permitió eliminarla");
    }
  }

  // ---- Dibujo ---------------------------------------------------------------------------------
  function dibujar(s, animar) {
    const preliminar = s.reglas_preliminares;
    const puntaje = preliminar ? s.puntaje_preliminar.puntaje : s.puntaje;
    const nivel = preliminar ? s.puntaje_preliminar.nivel : s.nivel;
    const conMovimiento = animar && !sinMovimiento();

    const cifra = h("span", { class: "cifra titular" }, conMovimiento ? "0" : String(puntaje));
    cifra.dataset.valor = conMovimiento ? 0 : puntaje;
    const { regla, mover } = reglaDePuntaje(conMovimiento ? 0 : puntaje, cortes);
    const decision = s.decision_final ?? (s.estado === "EN_REVISION" ? "EN_REVISION" : null);
    const sello = decision && h("span", { class: "sello", hidden: conMovimiento, data: { tono: { APROBADA: "bajo", EN_REVISION: "medio", RECHAZADA: "alto" }[decision] } }, textoDeEstado(decision));

    const filas = s.reglas.map((r) => {
      const tr = h("tr", { data: { aplica: r.aplica ? "si" : "no", pendiente: conMovimiento } },
        h("td", {}, h("span", { class: "fuerte" }, r.codigo), " ", r.regla),
        h("td", { class: "num" }, conUnidad(r.valor_observado, unidadDe[r.variable])),
        h("td", { class: "num opcional" }, `${r.operador} ${numero(r.umbral, Number.isInteger(Number(r.umbral)) ? 0 : 2)}`),
        // Casilla «Aplica»: con X si la condición se cumple, vacía si no (como en un formulario).
        h("td", { class: "opcional" }, r.aplica
          ? h("span", { class: "marca-si", role: "img", "aria-label": "Sí aplica", title: "La condición se cumple" })
          : h("span", { class: "marca-no", role: "img", "aria-label": "No aplica", title: "La condición no se cumple" })),
        h("td", { class: "num puntos", data: { signo: r.puntos_obtenidos < 0 ? "menos" : null } }, r.aplica ? (r.puntos_obtenidos > 0 ? `+${r.puntos_obtenidos}` : `−${Math.abs(r.puntos_obtenidos)}`) : "0"));
      return { tr, r };
    });

    // Al evaluar, las reglas se revelan una por una y el puntaje se va sumando a la vista.
    if (conMovimiento) {
      let acumulado = 0;
      filas.forEach(({ tr, r }, i) => setTimeout(() => {
        delete tr.dataset.pendiente;
        if (r.aplica) {
          tr.dataset.contando = "";
          setTimeout(() => { delete tr.dataset.contando; }, 650);
          acumulado += r.puntos_obtenidos;
          animarNumero(cifra, Math.max(0, acumulado), { duracion: 240 });
          mover(acumulado);
        }
        if (i === filas.length - 1 && sello) setTimeout(() => { sello.hidden = false; sello.dataset.golpe = ""; }, 380);
      }, 260 + i * 115));
    }

    const acciones = [];
    if (s.estado === "RADICADA") {
      const b = h("button", { class: "boton", type: "button", onclick: () => evaluar(b) }, "Evaluar riesgo");
      acciones.push(b, h("button", { class: "boton boton--linea", type: "button", onclick: eliminar }, "Eliminar solicitud"));
    } else if (s.estado === "EN_REVISION") {
      if (!puede(2)) acciones.push(h("p", { class: "apoyo" }, "Riesgo medio: espera la decisión de un aprobador (nivel 2)."));
      else if (s.radicada_por === sesion.usuario.nombre_usuario) acciones.push(h("p", { class: "apoyo" }, "Tú radicaste esta solicitud: debe decidirla otro usuario (segregación de funciones)."));
      else acciones.push(h("button", { class: "boton boton--bajo", type: "button", onclick: () => decidir(true) }, "Aprobar"), h("button", { class: "boton boton--alto", type: "button", onclick: () => decidir(false) }, "Rechazar"));
    } else if (s.estado === "APROBADA") {
      if (puede(2)) {
        const b = h("button", { class: "boton", type: "button", onclick: () => desembolsar(s, b) }, "Desembolsar");
        acciones.push(b);
      } else acciones.push(h("p", { class: "apoyo" }, "Aprobada: lista para que un aprobador (nivel 2) la desembolse."));
    } else if (s.estado === "DESEMBOLSADA") {
      acciones.push(h("a", { class: "boton boton--linea", href: `#/cartera/${s.id_credito}` }, `Ver el crédito ${s.id_credito}`));
    }

    raiz.replaceChildren(
      hoja({},
        ficha([
          ["Cliente", h("a", { href: `#/clientes/${s.id_cliente}` }, s.cliente)],
          ["Documento", s.documento],
          ["Producto", s.producto],
          ["Monto solicitado", dinero(s.monto_solicitado), true],
          ["Plazo", `${s.plazo_meses} meses`, true],
          ["Cuota estimada", dineroExacto(s.cuota_estimada), true],
          ["Tasa del producto", `${numero(s.tasa_mensual, 2)} % mensual`],
          ["Destino", s.destino],
          ["Estado", etiqueta(s.estado)],
        ])),
      hoja({
        titulo: "Evaluación de riesgo",
        descripcion: preliminar
          ? "Todavía no se ha evaluado. Esto es lo que daría hoy con las reglas vigentes; al evaluar, la base guarda el resultado y decide."
          : "Qué reglas aplicaron y cuántos puntos dio cada una. Este resultado quedó guardado y no se puede modificar.",
      },
        h("div", { class: "evaluacion__resumen" },
          h("div", { class: "evaluacion__puntaje" }, cifra, h("small", {}, preliminar ? "puntos, preliminar" : "puntos de riesgo")),
          h("div", { class: "evaluacion__lado" },
            h("div", { class: "evaluacion__veredicto" }, etiqueta(nivel), sello, acciones),
            regla))),
      hoja({ titulo: "Reglas", sinMargen: true },
        h("div", { class: "tabla-caja" }, h("table", { class: "tabla reglas" },
          h("thead", {}, h("tr", {}, [["Regla", ""], ["Valor del cliente", "num"], ["Condición", "num opcional"], ["Aplica", "opcional"], ["Puntos", "num"]].map(([t, c]) => h("th", { scope: "col", class: c }, t)))),
          h("tbody", {}, filas.map((f) => f.tr)),
          h("tfoot", {}, h("tr", {}, h("td", { colspan: 2 }, "Puntaje (la suma nunca baja de 0)"), h("td", { class: "opcional" }), h("td", { class: "opcional" }), h("td", { class: "num" }, String(puntaje))))))),
      hoja({ titulo: "Trazabilidad" },
        ficha([
          ["Radicada por", s.radicada_por],
          ["Radicada el", fechaHora(s.fecha_solicitud)],
          s.evaluada_por && ["Evaluada por", s.evaluada_por],
          s.evaluada_en && ["Evaluada el", fechaHora(s.evaluada_en)],
          s.decidida_en && ["Decisión", s.decidida_por ? `Manual, por ${s.decidida_por}` : "Automática, por la base"],
          s.decidida_en && ["Decidida el", fechaHora(s.decidida_en)],
          s.observacion && ["Justificación", s.observacion],
        ])),
      h("section", { class: "hoja" }, enLaBase([
        `SELECT * FROM vw_solicitudes WHERE id_solicitud = ${id};`,
        preliminar ? `SELECT * FROM fn_reglas_aplicadas(${id});` : `SELECT codigo, regla, valor_observado, operador, umbral, aplica, puntos_obtenidos FROM vw_detalle_evaluacion WHERE id_solicitud = ${id} ORDER BY codigo;`,
        `SELECT fecha, operacion, tabla, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE (tabla = 'solicitud_credito' AND id_registro = '${id}') ORDER BY fecha;`,
      ])));
  }

  dibujar(inicial, false);
  return { titulo: `Solicitud ${id}`, volver: ["#/solicitudes", "Solicitudes"], contenido: raiz };
}
