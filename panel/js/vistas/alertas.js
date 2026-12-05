// Reglas de alerta (cloud_aws/reglas.json, copiado al publicar) y alertas recientes.

import { indiceUsado, pedirEventos } from "../api.js";
import { insignia, reconciliarTarjetas } from "../componentes.js";
import { estado, nombreTipo, normalizar, resumen } from "../datos.js";
import { el, numero } from "../util.js";

const LIMITE_ALERTAS = 12;

const aMinutos = (hhmm) => {
  const [h, m] = String(hhmm).split(":").map(Number);
  return h * 60 + m;
};

/** Hora actual en la zona de las reglas (UTC-5 fijo en Perú), en minutos desde medianoche. */
function minutosAhora(offsetHoras) {
  const ahora = new Date();
  const utc = ahora.getUTCHours() * 60 + ahora.getUTCMinutes();
  return (((utc + offsetHoras * 60) % 1440) + 1440) % 1440;
}

const formatoHora = (minutos) =>
  `${String(Math.floor(minutos / 60)).padStart(2, "0")}:${String(minutos % 60).padStart(2, "0")}`;

function dentroDeLaFranja(regla, minutos) {
  const desde = aMinutos(regla.desde);
  const hasta = aMinutos(regla.hasta);
  // Si desde > hasta, la franja cruza la medianoche (ej. 22:00 a 06:00).
  return desde <= hasta ? minutos >= desde && minutos < hasta : minutos >= desde || minutos < hasta;
}

function tarjetaRegla(regla, offsetHoras) {
  const minutos = minutosAhora(offsetHoras);
  const activa = dentroDeLaFranja(regla, minutos);
  const tipos = (regla.event_types || []).map(nombreTipo).join(" o ");
  const confianzaMin = Number.isFinite(regla.confianza_min) ? `${Math.round(regla.confianza_min * 100)} %` : null;

  return el("article", { class: "regla" },
    el("div", { class: "regla-cabecera" },
      el("h3", {}, regla.nombre),
      activa
        ? insignia("bien", "●", "Vigilando ahora")
        : insignia("neutro", "○", "Fuera de su horario")),
    el("p", {},
      "Avisa si aparece ", el("strong", {}, regla.label),
      confianzaMin ? ` con confianza de ${confianzaMin} o más` : "",
      ` entre las ${regla.desde} y las ${regla.hasta} (hora de Perú)`,
      tipos ? `, en eventos de tipo ${tipos}.` : "."),
    el("p", { class: "celda-nota" }, `Ahora son las ${formatoHora(minutos)} en Perú.`));
}

export function crearVistaAlertas() {
  const tarjetas = new Map();
  let alertas = [];
  let consultando = false;
  let errorConsulta = null;
  let reglas = null;
  let errorReglas = null;

  const contenedorReglas = el("div", { class: "reglas" }, el("p", { class: "lista-vacia" }, "Cargando reglas…"));
  const resumenAlertas = el("p", { class: "tarjeta-ayuda" });
  const grilla = el("div", { class: "grilla-eventos" });
  const vacio = el("p", { class: "lista-vacia", hidden: true });

  const raiz = el("section", { class: "vista-alertas" },
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h1", {}, "Reglas de alerta"),
        el("p", { class: "tarjeta-ayuda" },
          "La Lambda procesar_eventos evalúa cada evento contra estas reglas. Si una se cumple, marca el evento " +
          "y publica en SNS, que manda el correo.")),
      contenedorReglas),
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" }, el("h2", {}, "Alertas recientes"), resumenAlertas),
      el("p", { class: "nota-consulta" },
        "Consulta: ", el("code", {}, "GET /events?alert=1"), " → DynamoDB responde con el ",
        el("strong", {}, indiceUsado({ alert: "1" })),
        ": solo los eventos que dispararon una regla tienen el atributo alert."),
      grilla, vacio));

  async function cargarReglas() {
    try {
      const respuesta = await fetch("reglas.json", { cache: "no-store" });
      if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
      reglas = await respuesta.json();
      errorReglas = null;
    } catch (error) {
      errorReglas = error;
    }
    pintarReglas();
  }

  function pintarReglas() {
    if (errorReglas) {
      contenedorReglas.replaceChildren(el("p", { class: "lista-vacia" },
        "No se encontró reglas.json. Se copia de cloud_aws/ al publicar el panel."));
      return;
    }
    if (!reglas) return;
    const lista = reglas.reglas || [];
    contenedorReglas.replaceChildren(...(lista.length
      ? lista.map((regla) => tarjetaRegla(regla, Number(reglas.utc_offset_horas ?? -5)))
      : [el("p", { class: "lista-vacia" }, "No hay reglas definidas.")]));
  }

  async function consultar() {
    if (consultando) return;
    consultando = true;
    grilla.classList.add("refrescando");
    try {
      const respuesta = await pedirEventos({ alert: "1", limit: LIMITE_ALERTAS });
      alertas = (respuesta.items || []).map(normalizar);
      errorConsulta = null;
    } catch (error) {
      errorConsulta = error;
    } finally {
      consultando = false;
      grilla.classList.remove("refrescando");
      pintarAlertas();
    }
  }

  function pintarAlertas() {
    const r = resumen();
    resumenAlertas.textContent = `${numero(r.alertas)} en las últimas 24 h · se muestran las ${LIMITE_ALERTAS} ` +
      "más recientes de los últimos 30 días";
    reconciliarTarjetas(grilla, tarjetas, alertas);
    if (errorConsulta) {
      vacio.hidden = false;
      vacio.textContent = `No se pudo consultar: ${errorConsulta.message}`;
    } else {
      vacio.hidden = alertas.length > 0;
      vacio.textContent = "Todavía no hay alertas.";
    }
  }

  function actualizar() {
    if (!estado.listo) return;
    pintarReglas(); // el "vigilando ahora" depende de la hora
    consultar();
  }

  cargarReglas();
  return { raiz, actualizar };
}
