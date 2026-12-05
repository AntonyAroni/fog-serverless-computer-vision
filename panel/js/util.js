// Utilidades sin dependencias: DOM seguro, tiempos y formatos.
// Todo texto que viene de la API entra al DOM como texto (nunca con innerHTML).

const SVG_NS = "http://www.w3.org/2000/svg";
const ZONA = "America/Lima"; // UTC-5 fijo, como las reglas de alerta (D7)

const fmtNumero = new Intl.NumberFormat("es-PE");
const fmtDecimal = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 1 });
const fmtHora = new Intl.DateTimeFormat("es-PE", {
  timeZone: ZONA, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
});
const fmtFechaHora = new Intl.DateTimeFormat("es-PE", {
  timeZone: ZONA, day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false,
});

function aplicar(nodo, props) {
  for (const [clave, valor] of Object.entries(props)) {
    if (valor === undefined || valor === null || valor === false) continue;
    if (clave.startsWith("on") && typeof valor === "function") {
      nodo.addEventListener(clave.slice(2), valor);
    } else {
      nodo.setAttribute(clave, valor === true ? "" : String(valor));
    }
  }
}

function agregarHijos(nodo, hijos) {
  for (const hijo of hijos.flat(Infinity)) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    nodo.append(hijo instanceof Node ? hijo : String(hijo));
  }
}

/** Crea un elemento HTML. Los hijos que son texto se insertan como nodos de texto. */
export function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  aplicar(nodo, props);
  agregarHijos(nodo, hijos);
  return nodo;
}

/** Igual que el(), para elementos SVG. */
export function svg(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElementNS(SVG_NS, etiqueta);
  aplicar(nodo, props);
  agregarHijos(nodo, hijos);
  return nodo;
}

/** "hace 5 s", "hace 3 min"... a partir de un instante ISO o de un número en ms. */
export function hace(instante) {
  const ms = Date.now() - (typeof instante === "number" ? instante : Date.parse(instante));
  if (!Number.isFinite(ms)) return "—";
  const s = Math.round(ms / 1000);
  if (s < 5) return "ahora";
  if (s < 60) return `hace ${s} s`;
  const min = Math.floor(s / 60);
  if (min < 60) return `hace ${min} min`;
  const h = Math.floor(min / 60);
  if (h < 48) return `hace ${h} h`;
  return `hace ${Math.floor(h / 24)} d`;
}

/** Los elementos con data-desde="<ISO o ms>" muestran su antigüedad; se llama cada segundo. */
export function refrescarTiempos(raiz = document) {
  for (const nodo of raiz.querySelectorAll("[data-desde]")) {
    const desde = nodo.dataset.desde;
    nodo.textContent = hace(/^\d+$/.test(desde) ? Number(desde) : desde);
  }
}

/** Nodo de texto que se mantiene como "hace N s". */
export function tiempoRelativo(instante, props = {}) {
  const desde = typeof instante === "number" ? String(instante) : instante;
  return el("span", { ...props, "data-desde": desde, title: instante ? fechaHora(instante) : null },
    hace(instante));
}

export function hora(instante) {
  const fecha = new Date(instante);
  return Number.isNaN(fecha.getTime()) ? "—" : fmtHora.format(fecha);
}

export function fechaHora(instante) {
  const fecha = new Date(instante);
  return Number.isNaN(fecha.getTime()) ? "—" : fmtFechaHora.format(fecha);
}

export function numero(valor) {
  return Number.isFinite(valor) ? fmtNumero.format(valor) : "—";
}

export function decimal(valor) {
  return Number.isFinite(valor) ? fmtDecimal.format(valor) : "—";
}

export function porcentaje(valor) {
  return Number.isFinite(valor) ? `${fmtDecimal.format(valor)} %` : "—";
}

export function bytes(valor) {
  if (!Number.isFinite(valor)) return "—";
  if (valor < 1024) return `${fmtNumero.format(valor)} B`;
  if (valor < 1024 * 1024) return `${fmtDecimal.format(valor / 1024)} KB`;
  return `${fmtDecimal.format(valor / (1024 * 1024))} MB`;
}

/** Confianza 0-1 como porcentaje entero. */
export function confianza(valor) {
  return Number.isFinite(valor) ? `${Math.round(valor * 100)} %` : "—";
}

export const reducirMovimiento = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
