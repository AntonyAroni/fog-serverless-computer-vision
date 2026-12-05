// Estado compartido por todas las vistas: eventos de las últimas 24 h y nodos fog.
// Cada refresco hace 2 peticiones (GET /nodes y GET /events), sea cual sea la vista abierta.

import { ErrorApi, pedirEventos, pedirNodos } from "./api.js";

const VENTANA_MS = 24 * 60 * 60 * 1000;
const PAGINAS_CARGA_INICIAL = 10; // hasta 1000 eventos al abrir el panel
const LIMITE_REFRESCO = 50;
const PAGINAS_REFRESCO = 3; // si llegan más de 50 eventos entre dos refrescos
const RECIENTE_MS = 20_000; // cuánto tiempo se resalta un evento nuevo

// Métricas de ahorro que el nodo fog manda en su latido (docs/api.md, "Latido del nodo").
export const METRICAS_AHORRO = {
  frames: "frames_recibidos",
  enviados: "eventos_enviados",
  fallidos: "eventos_fallidos",
  descartados: "eventos_descartados",
  bytesCelular: "bytes_celular_fog",
  bytesNube: "bytes_fog_nube",
};

const TIPOS = {
  new_detection: "nueva detección",
  state_change: "cambio en la escena",
  scene_cleared: "escena vacía",
  low_confidence: "baja confianza",
  heartbeat: "escena sin cambios",
};

export function nombreTipo(tipo) {
  return TIPOS[tipo] || tipo || "—";
}

export const estado = {
  eventos: new Map(), // clave device_id|timestamp -> evento
  nodos: [],
  listo: false, // terminó la carga inicial
  cargaCompleta: true, // false si las 24 h tenían más eventos de los que se cargaron
  ultimaActualizacion: null, // ms
  error: null, // ErrorApi
};

const oyentes = new Set();

/** fn({ nuevos, error }) se llama tras cada refresco. Devuelve la función para desuscribirse. */
export function suscribir(fn) {
  oyentes.add(fn);
  return () => oyentes.delete(fn);
}

function avisar(cambio) {
  for (const fn of oyentes) {
    try {
      fn(cambio);
    } catch (error) {
      console.error(error);
    }
  }
}

const clave = (evento) => `${evento.device_id}|${evento.timestamp}`;
const dentroDeLaVentana = (evento) => Date.parse(evento.timestamp) >= Date.now() - VENTANA_MS;

function incorporar(items, sonNuevos) {
  const nuevos = [];
  const ahora = Date.now();
  for (const evento of items) {
    const k = clave(evento);
    const previo = estado.eventos.get(k);
    if (previo) {
      // La URL prefirmada de la foto vence a los 5 min: se guarda la más reciente.
      if (evento.foto_url) previo.foto_url = evento.foto_url;
      continue;
    }
    const registro = { ...evento, _clave: k, _vistoEn: ahora };
    if (sonNuevos) {
      registro._nuevo = true;
      // Cuánto tardó en llegar desde que el fog lo generó (aprox.: el refresco es cada 10 s).
      registro._retrasoMs = ahora - Date.parse(evento.timestamp);
      nuevos.push(registro);
    }
    estado.eventos.set(k, registro);
  }
  return nuevos;
}

function podar() {
  for (const [k, evento] of estado.eventos) {
    if (!dentroDeLaVentana(evento)) estado.eventos.delete(k);
  }
}

async function cargaInicial() {
  const desde = new Date(Date.now() - VENTANA_MS).toISOString();
  let next = null;
  let paginas = 0;
  do {
    const respuesta = await pedirEventos({ desde, limit: 100, next });
    incorporar(respuesta.items || [], false);
    next = respuesta.next;
    paginas += 1;
  } while (next && paginas < PAGINAS_CARGA_INICIAL);
  estado.cargaCompleta = !next;
  return [];
}

async function refrescarEventos() {
  const nuevos = [];
  let next = null;
  let paginas = 0;
  do {
    const respuesta = await pedirEventos({ limit: LIMITE_REFRESCO, next });
    const items = (respuesta.items || []).filter(dentroDeLaVentana);
    const dePagina = incorporar(items, true);
    nuevos.push(...dePagina);
    // Solo se sigue paginando si toda la página era nueva (hubo una ráfaga).
    next = dePagina.length === items.length && items.length > 0 ? respuesta.next : null;
    paginas += 1;
  } while (next && paginas < PAGINAS_REFRESCO);
  return nuevos;
}

let enCurso = null;

/** Pide nodos y eventos y avisa a las vistas. Si ya hay un refresco en curso, devuelve ese. */
export function actualizar() {
  if (enCurso) return enCurso;
  enCurso = (async () => {
    try {
      const [nodos, nuevos] = await Promise.all([
        pedirNodos(),
        estado.listo ? refrescarEventos() : cargaInicial(),
      ]);
      estado.nodos = (nodos?.items || []).sort((a, b) => a.fog_node_id.localeCompare(b.fog_node_id));
      estado.listo = true;
      estado.error = null;
      estado.ultimaActualizacion = Date.now();
      podar();
      avisar({ nuevos });
    } catch (error) {
      estado.error = error instanceof ErrorApi ? error : new ErrorApi("api", error.message);
      console.error(error);
      avisar({ nuevos: [], error: estado.error });
    } finally {
      enCurso = null;
    }
  })();
  return enCurso;
}

/**
 * Para eventos que llegan de otra consulta (filtros, alertas): si el panel ya lo tenía, devuelve ese
 * registro (con su retraso y su marca de nuevo); si no, el evento con su clave.
 */
export function normalizar(evento) {
  const conocido = estado.eventos.get(clave(evento));
  if (conocido) {
    if (evento.foto_url) conocido.foto_url = evento.foto_url;
    return conocido;
  }
  return { ...evento, _clave: clave(evento) };
}

/** Eventos de las últimas 24 h, del más nuevo al más viejo. */
export function eventosOrdenados() {
  return [...estado.eventos.values()].sort((a, b) => b.timestamp.localeCompare(a.timestamp));
}

export function esReciente(evento) {
  return Boolean(evento._nuevo) && Date.now() - evento._vistoEn < RECIENTE_MS;
}

export function resumen() {
  const lista = eventosOrdenados();
  return {
    eventos: lista.length,
    fotos: lista.filter((e) => e.s3_key).length,
    alertas: lista.filter((e) => e.alert === "1").length,
    camaras: new Set(lista.map((e) => e.device_id)).size,
    ultimo: lista[0] || null,
    nodosTotal: estado.nodos.length,
    nodosEnLinea: estado.nodos.filter((n) => n.en_linea).length,
    cargaCompleta: estado.cargaCompleta,
  };
}

function metrica(nodo, nombre) {
  const valor = Number(nodo.metrics?.[nombre]);
  return Number.isFinite(valor) ? valor : 0;
}

export function tieneMetricasDeAhorro(nodo) {
  return Number.isFinite(Number(nodo.metrics?.[METRICAS_AHORRO.frames]));
}

/** Ahorro de un conjunto de nodos, con la misma fórmula que el fog en /metrics. */
export function ahorroDe(nodos) {
  const suma = (nombre) => nodos.reduce((total, nodo) => total + metrica(nodo, nombre), 0);
  const frames = suma(METRICAS_AHORRO.frames);
  const enviados = suma(METRICAS_AHORRO.enviados);
  // Los fallidos y descartados tampoco cuentan como invocaciones evitadas.
  const noEvitados = enviados + suma(METRICAS_AHORRO.fallidos) + suma(METRICAS_AHORRO.descartados);
  const bytesCelular = suma(METRICAS_AHORRO.bytesCelular);
  const bytesNube = suma(METRICAS_AHORRO.bytesNube);
  return {
    frames,
    enviados,
    // Todo lo que el fog mandó o intentó mandar a la nube: es lo que NO se evitó.
    llamadasNube: noEvitados,
    bytesCelular,
    bytesNube,
    invocacionesEvitadasPct: frames > 0 ? (Math.max(frames - noEvitados, 0) / frames) * 100 : null,
    anchoBandaAhorradoPct: bytesCelular > 0 ? Math.max(1 - bytesNube / bytesCelular, 0) * 100 : null,
  };
}

/**
 * Ahorro de los nodos en línea. Si ninguno está en línea, el último dato conocido.
 * null si ningún nodo mandó todavía las métricas de ahorro.
 */
export function ahorroFog() {
  const conMetricas = estado.nodos.filter(tieneMetricasDeAhorro);
  const enLinea = conMetricas.filter((n) => n.en_linea);
  const base = enLinea.length ? enLinea : conMetricas;
  if (!base.length) return null;
  return {
    ...ahorroDe(base),
    enVivo: enLinea.length > 0,
    nodos: base.map((n) => n.fog_node_id),
    ultimoLatido: base.map((n) => n.ultimo_latido).sort().at(-1),
  };
}
