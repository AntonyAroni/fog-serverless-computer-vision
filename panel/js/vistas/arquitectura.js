// Portada: la arquitectura con números vivos, el ahorro del fog y lo último que pasó.
// Cuando llega un evento nuevo, su recorrido se ilumina pieza por pieza.

import { ahorroFog, esReciente, eventosOrdenados, estado, nombreTipo, resumen } from "../datos.js";
import {
  bytes, confianza, el, hace, numero, porcentaje, reducirMovimiento, svg, tiempoRelativo,
} from "../util.js";

const ANCHO = 150;
const ALTO = 104;
const FILAS = { escritura: 60, derivados: 200, lectura: 340 };
const MEDIO = ALTO / 2;

// `metrica`: la pieza muestra un número vivo. Si no, dos líneas que explican qué hace.
const CAJAS = [
  { id: "celular", x: 20, fila: "escritura", titulo: "Celular", sub: "CameraX · edge", metrica: "camaras" },
  { id: "fog", x: 200, fila: "escritura", titulo: "Nodo fog", sub: "YOLOv8n · filtro · cola", metrica: "nodos" },
  { id: "api", x: 420, fila: "escritura", titulo: "API Gateway", sub: "REST · API key",
    lineas: ["valida el JSON", "POST /events"] },
  { id: "sqs", x: 610, fila: "escritura", titulo: "SQS", sub: "cola de eventos",
    lineas: ["lotes de hasta 10", "DLQ tras 5 intentos"] },
  { id: "lambda", x: 800, fila: "escritura", titulo: "Lambda", sub: "procesar_eventos",
    lineas: ["guarda con TTL", "evalúa las reglas"] },
  { id: "dynamo", x: 990, fila: "escritura", titulo: "DynamoDB", sub: "eventos · nodos", metrica: "eventos" },
  { id: "s3", x: 420, fila: "derivados", titulo: "S3", sub: "fotos de los eventos", metrica: "fotos" },
  { id: "sns", x: 800, fila: "derivados", titulo: "SNS", sub: "alertas por correo", metrica: "alertas" },
  { id: "panel", x: 610, fila: "lectura", titulo: "Panel y app", sub: "key lectura", metrica: "consulta" },
  { id: "apiget", x: 800, fila: "lectura", titulo: "API Gateway", sub: "GET /events · /nodes",
    lineas: ["CORS", "máx. 10 peticiones/s"] },
  { id: "consultas", x: 990, fila: "lectura", titulo: "Lambda", sub: "consultas",
    lineas: ["Query por índice", "nunca Scan"] },
];

const y = (fila) => FILAS[fila];
const medio = (fila) => FILAS[fila] + MEDIO;

const FLECHAS = [
  { id: "celular-fog", d: `M170 ${medio("escritura")} H200` },
  { id: "fog-api", d: `M350 ${medio("escritura")} H420` },
  { id: "api-sqs", d: `M570 ${medio("escritura")} H610` },
  { id: "sqs-lambda", d: `M760 ${medio("escritura")} H800` },
  { id: "lambda-dynamo", d: `M950 ${medio("escritura")} H990` },
  { id: "fog-s3", d: `M275 ${y("escritura") + ALTO} V${medio("derivados")} H420`,
    etiqueta: { x: 285, y: medio("derivados") - 8, texto: "foto (PUT directo)" } },
  { id: "lambda-sns", d: `M875 ${y("escritura") + ALTO} V${y("derivados")}`,
    etiqueta: { x: 883, y: y("derivados") - 12, texto: "si cumple una regla" } },
  { id: "dynamo-consultas", d: `M1065 ${y("escritura") + ALTO} V${y("lectura")}`,
    etiqueta: { x: 1073, y: medio("derivados") + 4, texto: "Query" } },
  { id: "consultas-apiget", d: `M990 ${medio("lectura")} H950` },
  { id: "apiget-panel", d: `M800 ${medio("lectura")} H760` },
];

// Recorrido de un evento: escritura, ramas (foto y alerta) y lectura desde el panel.
const RECORRIDO = [
  ["celular"], ["celular-fog"], ["fog"], ["fog-api"], ["api"], ["api-sqs"], ["sqs"],
  ["sqs-lambda"], ["lambda"], ["lambda-dynamo"], ["dynamo"], ["dynamo-consultas"], ["consultas"],
  ["consultas-apiget"], ["apiget"], ["apiget-panel"], ["panel"],
];
const PASO_MS = 140;
const ENCENDIDO_MS = 1400;

function crearDiagrama(refs) {
  const defs = svg("defs", {},
    svg("marker", { id: "punta", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7",
      markerHeight: "7", orient: "auto-start-reverse" }, svg("path", { d: "M0 0L10 5L0 10z", class: "punta" })),
    svg("marker", { id: "punta-activa", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7",
      markerHeight: "7", orient: "auto-start-reverse" },
    svg("path", { d: "M0 0L10 5L0 10z", class: "punta-activa" })));

  const zonas = svg("g", { class: "zonas" },
    svg("line", { x1: "385", y1: "16", x2: "385", y2: "456", class: "frontera" }),
    svg("text", { x: "20", y: "36", class: "zona" }, "RED LOCAL"),
    svg("text", { x: "420", y: "36", class: "zona" }, "AWS · us-east-1 · creado con CloudFormation"));

  const flechas = svg("g", { class: "flechas" });
  for (const flecha of FLECHAS) {
    const camino = svg("path", { d: flecha.d, class: "flecha", "marker-end": "url(#punta)" });
    refs.piezas.set(flecha.id, camino);
    flechas.append(camino);
    if (flecha.etiqueta) {
      flechas.append(svg("text", { x: flecha.etiqueta.x, y: flecha.etiqueta.y, class: "flecha-etiqueta" },
        flecha.etiqueta.texto));
    }
  }

  const cajas = svg("g", { class: "cajas" });
  for (const caja of CAJAS) {
    const x = caja.x;
    const yCaja = y(caja.fila);
    const grupo = svg("g", { class: "caja" },
      svg("rect", { x, y: yCaja, width: ANCHO, height: ALTO, rx: "8", class: "caja-fondo" }),
      svg("text", { x: x + 12, y: yCaja + 24, class: "caja-titulo" }, caja.titulo),
      svg("text", { x: x + 12, y: yCaja + 41, class: "caja-sub" }, caja.sub));
    if (caja.metrica) {
      const valor = svg("text", { x: x + 12, y: yCaja + 74, class: "caja-valor" }, "—");
      const leyenda = svg("text", { x: x + 12, y: yCaja + 93, class: "caja-sub" }, "");
      refs.metricas.set(caja.metrica, { valor, leyenda });
      grupo.append(valor, leyenda);
    } else {
      grupo.append(
        svg("text", { x: x + 12, y: yCaja + 70, class: "caja-linea" }, caja.lineas[0]),
        svg("text", { x: x + 12, y: yCaja + 88, class: "caja-linea" }, caja.lineas[1]));
    }
    refs.piezas.set(caja.id, grupo);
    cajas.append(grupo);
  }

  return svg("svg", {
    viewBox: "0 0 1160 460", class: "diagrama", role: "img",
    "aria-label": "Arquitectura: celular, nodo fog, API Gateway, SQS, Lambda procesar_eventos y DynamoDB; " +
      "fotos en S3, alertas por SNS, y el panel consulta con API Gateway y la Lambda consultas.",
  }, defs, zonas, flechas, cajas);
}

function encender(refs, ids) {
  for (const id of ids) {
    const pieza = refs.piezas.get(id);
    if (!pieza) continue;
    pieza.classList.add("activa");
    if (pieza.tagName === "path") pieza.setAttribute("marker-end", "url(#punta-activa)");
    setTimeout(() => {
      pieza.classList.remove("activa");
      if (pieza.tagName === "path") pieza.setAttribute("marker-end", "url(#punta)");
    }, ENCENDIDO_MS);
  }
}

function animarRecorrido(refs, nuevos) {
  if (reducirMovimiento()) return;
  const conFoto = nuevos.some((e) => e.s3_key);
  const conAlerta = nuevos.some((e) => e.alert === "1");
  RECORRIDO.forEach((paso, i) => {
    const ids = [...paso];
    if (conFoto && paso[0] === "fog") ids.push("fog-s3", "s3");
    if (conAlerta && paso[0] === "lambda") ids.push("lambda-sns", "sns");
    refs.temporizadores.push(setTimeout(() => encender(refs, ids), i * PASO_MS));
  });
}

function indicador(titulo, { heroe = false } = {}) {
  const valor = el("p", { class: heroe ? "cifra-heroe" : "cifra" }, "—");
  const relleno = el("div", { class: "medidor-relleno" });
  const medidor = el("div", { class: "medidor", role: "img", hidden: true }, relleno);
  const detalle = el("p", { class: "indicador-detalle" });
  const nota = el("p", { class: "indicador-nota" });
  const raiz = el("article", { class: `tarjeta indicador${heroe ? " indicador-heroe" : ""}` },
    el("h2", { class: "indicador-titulo" }, titulo), valor, medidor, detalle, nota);
  return { raiz, valor, medidor, relleno, detalle, nota };
}

function pintarMedidor(ind, pct, etiqueta) {
  if (!Number.isFinite(pct)) {
    ind.medidor.hidden = true;
    return;
  }
  ind.medidor.hidden = false;
  ind.medidor.setAttribute("aria-label", etiqueta);
  ind.relleno.style.width = `${Math.min(Math.max(pct, 0), 100)}%`;
}

function filaEvento(evento) {
  const retraso = evento._retrasoMs > 30_000
    ? el("span", { class: "nota-retraso" },
      `llegó ${Math.round(evento._retrasoMs / 1000)} s después: estaba en la cola del fog`)
    : null;
  return el("li", { class: `evento-fila${esReciente(evento) ? " reciente" : ""}` },
    tiempoRelativo(evento.timestamp, { class: "evento-cuando" }),
    el("span", { class: "evento-que" },
      el("strong", {}, evento.label), ` ${confianza(evento.confidence)} · ${nombreTipo(evento.event_type)}`),
    el("span", { class: "evento-donde" }, `${evento.device_id} → ${evento.fog_node_id}`),
    el("span", { class: "evento-extras" },
      evento.s3_key ? el("span", { class: "chip" }, "foto") : null,
      evento.alert === "1"
        ? el("span", { class: "chip chip-critico" },
          el("span", { "aria-hidden": "true" }, "▲ "), `alerta ${evento.alert_rule || ""}`)
        : null,
      retraso));
}

export function crearVistaArquitectura() {
  const refs = { piezas: new Map(), metricas: new Map(), temporizadores: [] };

  const invocaciones = indicador("Invocaciones a la nube que evitó el fog", { heroe: true });
  const anchoBanda = indicador("Ancho de banda ahorrado");
  const ultimo = indicador("Último evento");

  const lista = el("ol", { class: "lista-eventos" });
  const raiz = el("section", { class: "vista-arquitectura" },
    el("div", { class: "fila-indicadores" }, invocaciones.raiz, anchoBanda.raiz, ultimo.raiz),
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h1", {}, "Arquitectura en vivo"),
        el("p", { class: "tarjeta-ayuda" },
          "Cada pieza se ilumina cuando pasa un evento nuevo. Las métricas internas de cada servicio " +
          "están en el dashboard de CloudWatch del stack.")),
      el("div", { class: "diagrama-contenedor" }, crearDiagrama(refs))),
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h2", {}, "Lo último que pasó"),
        el("a", { href: "#en-vivo", class: "enlace" }, "Ver todos los eventos →")),
      lista));

  function pintarMetrica(nombre, valor, leyenda) {
    const ref = refs.metricas.get(nombre);
    ref.valor.textContent = valor;
    ref.leyenda.textContent = leyenda;
  }

  function actualizar(cambio = { nuevos: [] }) {
    if (!estado.listo) return;
    const r = resumen();
    const masDe = r.cargaCompleta ? "" : "+";

    pintarMetrica("camaras", numero(r.camaras), "cámaras (24 h)");
    pintarMetrica("nodos", `${r.nodosEnLinea} de ${r.nodosTotal}`, "nodos en línea");
    refs.piezas.get("fog").classList.toggle("en-linea", r.nodosEnLinea > 0);
    pintarMetrica("eventos", numero(r.eventos) + masDe, "eventos (24 h)");
    pintarMetrica("fotos", numero(r.fotos) + masDe, "fotos (24 h)");
    pintarMetrica("alertas", numero(r.alertas) + masDe, "alertas (24 h)");
    pintarMetrica("consulta", hace(estado.ultimaActualizacion), "última consulta");
    refs.metricas.get("consulta").valor.setAttribute("data-desde", String(estado.ultimaActualizacion));

    const ahorro = ahorroFog();
    if (ahorro) {
      const origen = ahorro.enVivo
        ? `En línea: ${ahorro.nodos.join(", ")}. Cuenta desde que arrancó cada nodo.`
        : `Ningún nodo en línea: último dato de ${ahorro.nodos.join(", ")}.`;
      invocaciones.valor.textContent = porcentaje(ahorro.invocacionesEvitadasPct);
      pintarMedidor(invocaciones, ahorro.invocacionesEvitadasPct,
        `${porcentaje(ahorro.invocacionesEvitadasPct)} de invocaciones evitadas`);
      invocaciones.detalle.textContent =
        `${numero(ahorro.frames)} frames procesados en el fog; solo ${numero(ahorro.enviados)} ` +
        "llegaron a la nube como eventos.";
      invocaciones.nota.textContent = origen;

      anchoBanda.valor.textContent = porcentaje(ahorro.anchoBandaAhorradoPct);
      pintarMedidor(anchoBanda, ahorro.anchoBandaAhorradoPct,
        `${porcentaje(ahorro.anchoBandaAhorradoPct)} de ancho de banda ahorrado`);
      anchoBanda.detalle.textContent =
        `${bytes(ahorro.bytesCelular)} del celular al fog; ${bytes(ahorro.bytesNube)} del fog a la nube.`;
      anchoBanda.nota.textContent = "Incluye las fotos que el fog sube a S3.";
    } else {
      invocaciones.valor.textContent = "—";
      pintarMedidor(invocaciones, null);
      invocaciones.detalle.textContent = "Ningún nodo fog mandó todavía sus métricas de ahorro.";
      invocaciones.nota.textContent = "Aparecen cuando un nodo con la versión de la Fase 8 está en línea.";
      anchoBanda.valor.textContent = "—";
      pintarMedidor(anchoBanda, null);
      anchoBanda.detalle.textContent = "Del celular al fog frente a lo que sube a la nube.";
      anchoBanda.nota.textContent = "";
    }

    if (r.ultimo) {
      ultimo.valor.replaceChildren(tiempoRelativo(r.ultimo.timestamp));
      ultimo.detalle.textContent = `${r.ultimo.label} (${confianza(r.ultimo.confidence)}), ` +
        `${nombreTipo(r.ultimo.event_type)}.`;
      ultimo.nota.textContent = `${r.ultimo.device_id} → ${r.ultimo.fog_node_id}`;
    } else {
      ultimo.valor.textContent = "—";
      ultimo.detalle.textContent = "Sin eventos en las últimas 24 h.";
      ultimo.nota.textContent = "";
    }

    const recientes = eventosOrdenados().slice(0, 6);
    lista.replaceChildren(...(recientes.length
      ? recientes.map(filaEvento)
      : [el("li", { class: "lista-vacia" }, "Todavía no hay eventos en las últimas 24 h.")]));

    if (cambio.nuevos?.length) animarRecorrido(refs, cambio.nuevos);
  }

  function desmontar() {
    for (const t of refs.temporizadores) clearTimeout(t);
  }

  return { raiz, actualizar, desmontar };
}
