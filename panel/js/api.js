// Cliente de la API de fogcv (contrato en docs/api.md). Solo lectura, con la key `lectura`.

const config = window.FOGCV || {};

export class ErrorApi extends Error {
  /** tipo: "red" | "key" | "limite" | "api" */
  constructor(tipo, mensaje, estado = null) {
    super(mensaje);
    this.tipo = tipo;
    this.estado = estado;
  }
}

export function configurado() {
  return Boolean(config.apiUrl && config.apiKey && !config.apiKey.startsWith("<"));
}

export function ambiente() {
  return config.ambiente || "";
}

async function pedir(ruta, parametros = {}) {
  const url = new URL(config.apiUrl.replace(/\/+$/, "") + ruta);
  for (const [clave, valor] of Object.entries(parametros)) {
    if (valor !== undefined && valor !== null && valor !== "") url.searchParams.set(clave, valor);
  }

  let respuesta;
  try {
    respuesta = await fetch(url, { headers: { "x-api-key": config.apiKey }, cache: "no-store" });
  } catch {
    throw new ErrorApi("red", "Sin conexión con la API");
  }

  if (respuesta.status === 403) throw new ErrorApi("key", "La API rechazó la key (403)", 403);
  if (respuesta.status === 429) throw new ErrorApi("limite", "Límite de peticiones de la key lectura (429)", 429);

  let cuerpo = null;
  try {
    cuerpo = await respuesta.json();
  } catch {
    // cuerpo vacío o no JSON
  }
  if (!respuesta.ok) {
    const detalle = cuerpo?.detalle || cuerpo?.error || `HTTP ${respuesta.status}`;
    throw new ErrorApi("api", detalle, respuesta.status);
  }
  return cuerpo;
}

/** GET /events. parametros: device_id, fog_node_id, label, alert, desde, hasta, limit, next. */
export function pedirEventos(parametros = {}) {
  return pedir("/events", parametros);
}

/** GET /nodes. */
export function pedirNodos() {
  return pedir("/nodes");
}

/**
 * Índice de DynamoDB que usa la Lambda `consultas` para estos filtros
 * (misma regla que docs/api.md: device_id > fog_node_id > label > alert > sin filtro).
 */
export function indiceUsado(filtros) {
  if (filtros.device_id) return "tabla (device_id + timestamp)";
  if (filtros.fog_node_id) return "GSI fog_node_id-timestamp";
  if (filtros.label) return "GSI label-timestamp";
  if (filtros.alert) return "GSI alert-timestamp (disperso)";
  return "GSI dia-timestamp";
}
