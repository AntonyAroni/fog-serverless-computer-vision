// Arranque del panel: vistas por #hash, refresco cada 10 s y avisos de alerta.

import { ambiente, configurado } from "./api.js";
import { insignia } from "./componentes.js";
import { actualizar, estado, suscribir } from "./datos.js";
import { confianza, el, hora, refrescarTiempos } from "./util.js";
import { crearVistaAlertas } from "./vistas/alertas.js";
import { crearVistaArquitectura } from "./vistas/arquitectura.js";
import { crearVistaEnVivo } from "./vistas/en_vivo.js";
import { crearVistaFogVsNube } from "./vistas/fog_vs_nube.js";
import { crearVistaNodos } from "./vistas/nodos.js";

const INTERVALO_MS = 10_000;
const INTERVALO_TRAS_LIMITE_MS = 60_000; // tras un 429 se espera más
// La key `lectura` tiene 20 000 peticiones al día, compartidas con la app: una pestaña
// olvidada no debe gastarlas. Tras una hora sin tocar el panel, se pausa.
const INACTIVIDAD_MS = 60 * 60 * 1000;
const MAX_AVISOS = 3;

const VISTAS = {
  arquitectura: { titulo: "Arquitectura en vivo", crear: crearVistaArquitectura },
  "en-vivo": { titulo: "En vivo", crear: crearVistaEnVivo },
  nodos: { titulo: "Nodos fog", crear: crearVistaNodos },
  alertas: { titulo: "Alertas", crear: crearVistaAlertas },
  "fog-vs-nube": { titulo: "Fog vs nube", crear: crearVistaFogVsNube },
};

const contenedor = document.getElementById("vista");
const zonaEstado = document.getElementById("estado");
const zonaAvisos = document.getElementById("avisos");
const botonTema = document.getElementById("tema");

let vistaActual = null;
let temporizador = null;
let refrescando = false;
let ultimaInteraccion = Date.now();

// ---------- Vistas ----------

function crearVistaPendiente(titulo) {
  const raiz = el("section", { class: "tarjeta vacia" },
    el("h1", {}, titulo),
    el("p", {}, "Esta vista se construye en el siguiente paso de la Fase 8."));
  return { raiz, actualizar() {} };
}

function idDesdeHash() {
  const id = location.hash.slice(1);
  return id in VISTAS ? id : "arquitectura";
}

function mostrarVista() {
  const id = idDesdeHash();
  const definicion = VISTAS[id];
  vistaActual?.desmontar?.();
  vistaActual = (definicion.crear || crearVistaPendiente)(definicion.titulo);
  contenedor.replaceChildren(vistaActual.raiz);
  for (const enlace of document.querySelectorAll(".pestanas a")) {
    if (enlace.dataset.vista === id) enlace.setAttribute("aria-current", "page");
    else enlace.removeAttribute("aria-current");
  }
  document.title = `${definicion.titulo} · fogcv`;
  if (estado.listo || estado.error) vistaActual.actualizar({ nuevos: [] });
}

// ---------- Refresco ----------

const inactivo = () => Date.now() - ultimaInteraccion > INACTIVIDAD_MS;

function programar(ms) {
  clearTimeout(temporizador);
  temporizador = setTimeout(ciclo, ms);
}

async function ciclo() {
  temporizador = null;
  if (refrescando) return;
  // Con la pestaña oculta o el panel inactivo no se pide nada; se reanuda al volver.
  if (document.hidden || inactivo()) {
    pintarEstado();
    return;
  }
  refrescando = true;
  try {
    await actualizar();
  } finally {
    refrescando = false;
  }
  programar(estado.error?.tipo === "limite" ? INTERVALO_TRAS_LIMITE_MS : INTERVALO_MS);
}

function reanudarSiHaceFalta() {
  if (!temporizador && !refrescando) ciclo();
}

// ---------- Estado de la conexión ----------

function pintarEstado() {
  let contenido;
  if (!configurado()) {
    contenido = insignia("critico", "✕", "Falta config.js");
  } else if (document.hidden) {
    contenido = insignia("neutro", "❚❚", "En pausa: pestaña oculta");
  } else if (inactivo()) {
    contenido = insignia("neutro", "❚❚", "En pausa por inactividad · toca para seguir");
  } else if (estado.error) {
    const tipo = estado.error.tipo === "limite" ? "serio" : "critico";
    const icono = estado.error.tipo === "limite" ? "▲" : "✕";
    contenido = insignia(tipo, icono, estado.error.message);
  } else if (!estado.listo) {
    contenido = insignia("neutro", "…", "Cargando datos");
  } else {
    const segundos = Math.round((Date.now() - estado.ultimaActualizacion) / 1000);
    contenido = insignia("bien", "●", "En vivo", el("span", { class: "insignia-detalle" },
      segundos < 5 ? "· recién actualizado" : `· actualizado hace ${segundos} s`));
  }
  zonaEstado.replaceChildren(contenido);
}

// ---------- Avisos de alerta ----------

function mostrarAviso(evento) {
  const cerrar = el("button", { class: "aviso-cerrar", type: "button", "aria-label": "Cerrar aviso" }, "✕");
  const aviso = el("div", { class: "aviso", role: "alert" },
    el("span", { class: "aviso-icono", "aria-hidden": "true" }, "▲"),
    el("div", { class: "aviso-texto" },
      el("strong", {}, `Alerta: ${evento.alert_rule || "regla"}`),
      el("span", {}, `${evento.label} (${confianza(evento.confidence)}) en ${evento.device_id}, ` +
        `${hora(evento.timestamp)}. Se envió el correo por SNS.`)),
    cerrar);
  cerrar.addEventListener("click", () => aviso.remove());
  zonaAvisos.prepend(aviso);
  while (zonaAvisos.children.length > MAX_AVISOS) zonaAvisos.lastElementChild.remove();
}

// ---------- Tema ----------

const TEMAS = { sistema: null, claro: "light", oscuro: "dark" };

function aplicarTema(nombre) {
  const valor = TEMAS[nombre];
  if (valor) document.documentElement.dataset.theme = valor;
  else delete document.documentElement.dataset.theme;
  botonTema.textContent = `Tema: ${nombre}`;
  localStorage.setItem("fogcv-tema", nombre);
}

botonTema.addEventListener("click", () => {
  const nombres = Object.keys(TEMAS);
  const actual = localStorage.getItem("fogcv-tema") || "sistema";
  aplicarTema(nombres[(nombres.indexOf(actual) + 1) % nombres.length]);
});

// ---------- Arranque ----------

function arrancar() {
  aplicarTema(localStorage.getItem("fogcv-tema") || "sistema");

  const nombreAmbiente = ambiente();
  if (nombreAmbiente) {
    const etiqueta = document.getElementById("ambiente");
    etiqueta.textContent = nombreAmbiente;
    etiqueta.hidden = false;
  }

  if (!configurado()) {
    pintarEstado();
    contenedor.replaceChildren(el("section", { class: "tarjeta vacia" },
      el("h1", {}, "Falta la configuración"),
      el("p", {}, "El panel no encontró config.js con la URL de la API y la key lectura. " +
        "Se genera al publicar con infra/publicar-panel; para probar en local, ver panel/README.md.")));
    return;
  }

  suscribir((cambio) => {
    for (const evento of cambio.nuevos.filter((e) => e.alert === "1")) mostrarAviso(evento);
    vistaActual?.actualizar(cambio);
    pintarEstado();
  });

  window.addEventListener("hashchange", mostrarVista);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) reanudarSiHaceFalta();
    pintarEstado();
  });
  for (const tipo of ["pointerdown", "keydown", "wheel", "touchstart"]) {
    window.addEventListener(tipo, () => {
      const estabaInactivo = inactivo();
      ultimaInteraccion = Date.now();
      if (estabaInactivo) reanudarSiHaceFalta();
    }, { passive: true });
  }

  // Los "hace N s" avanzan cada segundo sin pedir nada a la API.
  setInterval(() => {
    refrescarTiempos(document);
    pintarEstado();
    vistaActual?.tic?.();
  }, 1000);

  mostrarVista();
  pintarEstado();
  ciclo();
}

arrancar();
