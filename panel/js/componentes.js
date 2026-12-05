// Piezas que usan varias vistas: insignias de estado, chips y la tarjeta de un evento con su foto.

import { esReciente, nombreTipo } from "./datos.js";
import { confianza, decimal, el, fechaHora, hora, tiempoRelativo } from "./util.js";

const DIA_MS = 24 * 60 * 60 * 1000;

/** Estado con icono + texto: el color nunca va solo. tipo: bien | aviso | serio | critico | neutro */
export function insignia(tipo, icono, texto, extra = null) {
  return el("span", { class: `insignia insignia-${tipo}` },
    el("span", { class: "insignia-icono", "aria-hidden": "true" }, icono), texto, extra);
}

/** Tarjeta con una cifra, un medidor opcional, un detalle y una nota. */
export function indicador(titulo, { heroe = false } = {}) {
  const valor = el("p", { class: heroe ? "cifra-heroe" : "cifra" }, "—");
  const relleno = el("div", { class: "medidor-relleno" });
  const medidor = el("div", { class: "medidor", role: "img", hidden: true }, relleno);
  const detalle = el("p", { class: "indicador-detalle" });
  const nota = el("p", { class: "indicador-nota" });
  const raiz = el("article", { class: `tarjeta indicador${heroe ? " indicador-heroe" : ""}` },
    el("h2", { class: "indicador-titulo" }, titulo), valor, medidor, detalle, nota);
  return { raiz, valor, medidor, relleno, detalle, nota };
}

/** pct null oculta el medidor. */
export function pintarMedidor(ind, pct, etiqueta) {
  if (!Number.isFinite(pct)) {
    ind.medidor.hidden = true;
    return;
  }
  ind.medidor.hidden = false;
  ind.medidor.setAttribute("aria-label", etiqueta);
  ind.relleno.style.width = `${Math.min(Math.max(pct, 0), 100)}%`;
}

export function chipAlerta(evento) {
  if (evento.alert !== "1") return null;
  return el("span", { class: "chip chip-critico" },
    el("span", { "aria-hidden": "true" }, "▲ "), `alerta ${evento.alert_rule || ""}`.trim());
}

export function notaRetraso(evento) {
  if (!(evento._retrasoMs > 30_000)) return null;
  return el("span", { class: "nota-retraso" },
    `llegó ${Math.round(evento._retrasoMs / 1000)} s después: estaba en la cola del fog`);
}

/** {"person": 2, "laptop": 1} -> "person 2 · laptop 1" */
export function describirConteos(counts) {
  if (!counts || typeof counts !== "object") return "";
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .map(([clase, n]) => `${clase} ${n}`)
    .join(" · ");
}

/** Hora corta si es de las últimas 24 h; si no, fecha y hora. */
export function cuando(timestamp) {
  return Date.now() - Date.parse(timestamp) < DIA_MS ? hora(timestamp) : fechaHora(timestamp);
}

/** Tarjeta de un evento con su foto. actualizar() renueva la URL prefirmada sin recrear la imagen. */
export function crearTarjetaEvento(evento) {
  const marco = el("div", { class: "evento-foto" });
  let urlActual = null;
  let fotoFallida = false;

  function pintarFoto(url) {
    if (!url) {
      const texto = evento.s3_key ? "foto no disponible" : "sin foto";
      marco.replaceChildren(el("span", { class: "sin-foto" }, texto));
      return;
    }
    urlActual = url;
    fotoFallida = false;
    const imagen = el("img", {
      src: url, loading: "lazy", decoding: "async",
      alt: `Foto del evento: ${evento.label} en ${evento.device_id}`,
    });
    // La URL prefirmada vence a los 5 min: si falla, se reintenta con la próxima URL que llegue.
    imagen.addEventListener("error", () => {
      fotoFallida = true;
      marco.replaceChildren(el("span", { class: "sin-foto" }, "el enlace de la foto venció; se renueva solo"));
    });
    marco.replaceChildren(el("a", { href: url, target: "_blank", rel: "noopener", title: "Abrir la foto" }, imagen));
  }

  const latencias = [
    Number.isFinite(evento.fog_latency_ms) ? `inferencia en el fog ${decimal(evento.fog_latency_ms)} ms` : null,
    Number.isFinite(evento.edge_latency_ms) ? `celular ${decimal(evento.edge_latency_ms)} ms` : null,
  ].filter(Boolean).join(" · ");

  const chipNuevo = el("span", { class: "chip chip-nuevo" }, "nuevo");
  const raiz = el("article", { class: "evento-tarjeta" },
    marco,
    el("div", { class: "evento-cuerpo" },
      el("div", { class: "evento-titulo" },
        el("strong", {}, evento.label), ` ${confianza(evento.confidence)}`, chipNuevo),
      el("p", { class: "evento-tipo" },
        [nombreTipo(evento.event_type), describirConteos(evento.counts)].filter(Boolean).join(" · ")),
      el("p", { class: "evento-meta" },
        tiempoRelativo(evento.timestamp), ` (${cuando(evento.timestamp)}) · ${evento.device_id} → ${evento.fog_node_id}`),
      latencias ? el("p", { class: "evento-meta" }, latencias) : null,
      el("div", { class: "evento-chips" }, chipAlerta(evento), notaRetraso(evento))));

  pintarFoto(evento.foto_url);

  function actualizar(nuevo) {
    const reciente = esReciente(nuevo);
    raiz.classList.toggle("reciente", reciente);
    chipNuevo.hidden = !reciente;
    if (nuevo.foto_url && nuevo.foto_url !== urlActual && (fotoFallida || !urlActual)) pintarFoto(nuevo.foto_url);
  }

  actualizar(evento);
  return { raiz, actualizar };
}

/**
 * Pone en `contenedor` las tarjetas de `eventos`, en ese orden, reutilizando las que ya existían
 * (así no parpadean ni se vuelven a descargar las fotos).
 */
export function reconciliarTarjetas(contenedor, tarjetas, eventos) {
  const visibles = new Set();
  const nodos = eventos.map((evento) => {
    let tarjeta = tarjetas.get(evento._clave);
    if (tarjeta) tarjeta.actualizar(evento);
    else {
      tarjeta = crearTarjetaEvento(evento);
      tarjetas.set(evento._clave, tarjeta);
    }
    visibles.add(evento._clave);
    return tarjeta.raiz;
  });
  for (const clave of tarjetas.keys()) if (!visibles.has(clave)) tarjetas.delete(clave);
  contenedor.replaceChildren(...nodos);
}
