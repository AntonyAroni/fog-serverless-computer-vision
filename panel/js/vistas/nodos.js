// Estado de cada laptop fog, a partir de su último latido (GET /nodes).

import { insignia } from "../componentes.js";
import { METRICAS_AHORRO, ahorroDe, estado, tieneMetricasDeAhorro } from "../datos.js";
import { decimal, el, fechaHora, numero, porcentaje, tiempoRelativo } from "../util.js";

function metrica(nodo, nombre) {
  const valor = Number(nodo.metrics?.[nombre]);
  return Number.isFinite(valor) ? valor : null;
}

function indicador(titulo) {
  const valor = el("p", { class: "cifra" }, "—");
  const detalle = el("p", { class: "indicador-detalle" });
  const raiz = el("article", { class: "tarjeta indicador" },
    el("h2", { class: "indicador-titulo" }, titulo), valor, detalle);
  return { raiz, valor, detalle };
}

const celdaNumero = (texto) => el("td", { class: "numero" }, texto);

function filaNodo(nodo) {
  const pendientes = metrica(nodo, "pendientes");
  // El fog manda 0 ms cuando todavía no procesó ningún frame.
  const inferencia = metrica(nodo, "latencia_media_ms");
  const ahorro = tieneMetricasDeAhorro(nodo) ? ahorroDe([nodo]) : null;
  const estadoNodo = nodo.en_linea
    ? insignia("bien", "●", "En línea")
    : insignia("neutro", "○", "Sin señal");
  const celdaPendientes = nodo.en_linea && pendientes > 0
    ? el("td", { class: "numero" }, insignia("aviso", "▲", numero(pendientes)))
    : celdaNumero(numero(pendientes));

  return el("tr", { class: nodo.en_linea ? "" : "fuera-de-linea" },
    el("th", { scope: "row" }, nodo.fog_node_id),
    el("td", {}, estadoNodo),
    el("td", {}, tiempoRelativo(nodo.ultimo_latido), el("span", { class: "celda-nota" }, fechaHora(nodo.ultimo_latido))),
    celdaNumero(decimal(metrica(nodo, "fps"))),
    celdaPendientes,
    celdaNumero(inferencia > 0 ? `${decimal(inferencia)} ms` : "—"),
    celdaNumero(numero(metrica(nodo, METRICAS_AHORRO.frames))),
    celdaNumero(numero(metrica(nodo, METRICAS_AHORRO.enviados))),
    celdaNumero(ahorro ? porcentaje(ahorro.invocacionesEvitadasPct) : "—"));
}

export function crearVistaNodos() {
  const enLinea = indicador("Nodos en línea");
  const enCola = indicador("Eventos esperando en la cola del fog");
  const latencia = indicador("Inferencia media en el fog");

  const cuerpo = el("tbody");
  const tabla = el("table", { class: "tabla" },
    el("caption", { class: "visualmente-oculto" }, "Nodos fog y su último latido"),
    el("thead", {}, el("tr", {},
      el("th", { scope: "col" }, "Nodo"),
      el("th", { scope: "col" }, "Estado"),
      el("th", { scope: "col" }, "Último latido"),
      el("th", { scope: "col", class: "numero" }, "FPS"),
      el("th", { scope: "col", class: "numero" }, "En cola"),
      el("th", { scope: "col", class: "numero" }, "Inferencia"),
      el("th", { scope: "col", class: "numero" }, "Frames"),
      el("th", { scope: "col", class: "numero" }, "Eventos enviados"),
      el("th", { scope: "col", class: "numero" }, "Invocaciones evitadas"))),
    cuerpo);

  const raiz = el("section", { class: "vista-nodos" },
    el("div", { class: "fila-indicadores fila-tres" }, enLinea.raiz, enCola.raiz, latencia.raiz),
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h1", {}, "Nodos fog"),
        el("p", { class: "tarjeta-ayuda" },
          "Cada nodo manda un latido cada 30 s con sus métricas. Está en línea si el último llegó hace menos de " +
          "90 s. Durante un corte de red no puede latir: al volver, manda los eventos que guardó en su cola.")),
      el("div", { class: "tabla-contenedor" }, tabla)));

  function actualizar() {
    if (!estado.listo) return;
    const nodos = [...estado.nodos].sort((a, b) =>
      Number(b.en_linea) - Number(a.en_linea) || (b.ultimo_latido || "").localeCompare(a.ultimo_latido || ""));
    const activos = nodos.filter((n) => n.en_linea);

    enLinea.valor.textContent = `${activos.length} de ${nodos.length}`;
    enLinea.detalle.textContent = activos.length
      ? activos.map((n) => n.fog_node_id).join(", ")
      : "Ningún nodo está latiendo ahora.";

    const pendientes = activos.reduce((total, n) => total + (metrica(n, "pendientes") || 0), 0);
    enCola.valor.textContent = activos.length ? numero(pendientes) : "—";
    enCola.detalle.textContent = "Suma de los nodos en línea, según su último latido.";

    const latencias = activos.map((n) => metrica(n, "latencia_media_ms")).filter((v) => v > 0);
    latencia.valor.textContent = latencias.length
      ? `${decimal(latencias.reduce((a, b) => a + b, 0) / latencias.length)} ms`
      : "—";
    latencia.detalle.textContent = "Promedio por frame de los nodos en línea (YOLOv8n).";

    cuerpo.replaceChildren(...(nodos.length
      ? nodos.map(filaNodo)
      : [el("tr", {}, el("td", { colspan: "9", class: "lista-vacia" }, "Ningún nodo ha latido todavía."))]));
  }

  return { raiz, actualizar };
}
