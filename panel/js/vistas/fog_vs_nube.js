// Fog vs nube: el ahorro del fog en vivo (sale del latido de cada nodo) y los resultados
// de los experimentos de la Fase 9 (CSV publicados con el panel en resultados/).

import { indicador, insignia, pintarMedidor } from "../componentes.js";
import { ahorroDe, ahorroFog, estado, tieneMetricasDeAhorro } from "../datos.js";
import { bytes, decimal, el, fechaHora, numero, porcentaje, tiempoRelativo } from "../util.js";

// ---------- Barras horizontales ----------

/**
 * Una barra por fila, todas sobre el mismo eje que empieza en 0, con su valor escrito al lado.
 * filas: [{ etiqueta, valor, texto, color: "fog" | "nube" | "gris", detalle }]
 */
function graficoBarras(titulo, filas, descripcion = "") {
  const maximo = Math.max(0, ...filas.map((f) => f.valor));
  const cuerpo = el("div", { class: "barras" });
  for (const fila of filas) {
    const fraccion = maximo > 0 ? fila.valor / maximo : 0;
    const barra = el("span", { class: `barra barra-${fila.color}` });
    // Se reserva lugar para el valor escrito a la derecha; una barra distinta de 0 nunca desaparece.
    barra.style.width = fila.valor > 0 ? `max(2px, calc((100% - 104px) * ${fraccion}))` : "0px";
    cuerpo.append(el("div", { class: "barra-fila", tabindex: "0", "aria-label": `${fila.etiqueta}: ${fila.texto}` },
      el("span", { class: "barra-etiqueta" }, fila.etiqueta),
      el("span", { class: "barra-pista" }, barra, el("span", { class: "barra-valor" }, fila.texto)),
      fila.detalle ? el("span", { class: "barra-tip", role: "tooltip" }, fila.detalle) : null));
  }
  return el("figure", { class: "grafico" },
    el("figcaption", {}, el("strong", {}, titulo), descripcion ? el("span", {}, descripcion) : null),
    cuerpo);
}

// ---------- Resultados de los experimentos (formato en panel/README.md) ----------

const EXPERIMENTOS = {
  "exp1_fog_vs_nube.csv": {
    titulo: "Exp. 1 — Fog vs nube",
    descripcion: "El mismo video en tres modos: filtro del fog, reenviar todo y solo nube.",
    graficar: ["invocaciones", "bytes_subidos", "costo_usd_hora"],
  },
  "exp2_latencia.csv": {
    titulo: "Exp. 2 — Latencia",
    descripcion: "Celular → fog → respuesta frente a celular → nube → respuesta. Los arranques en frío van aparte.",
    graficar: ["media_ms", "p95_ms"],
  },
  "exp3_calidad_filtro.csv": {
    titulo: "Exp. 3 — Calidad del filtro",
    descripcion: "Eventos por minuto y cambios reales perdidos, frente al prototipo.",
  },
  "exp4_corte_red.csv": {
    titulo: "Exp. 4 — Corte de red de 60 s",
    descripcion: "Meta: 0 eventos perdidos.",
  },
  "exp5a_carga_fog.csv": {
    titulo: "Exp. 5a — Carga sobre el fog",
    descripcion: "FPS atendidos y latencia con 1, 2 y 4 flujos a la vez.",
  },
  "exp5b_rafaga_nube.csv": {
    titulo: "Exp. 5b — Ráfaga hacia la nube",
    descripcion: "Medido en el dashboard fogcv-dev de CloudWatch.",
  },
};

const COLUMNAS = {
  frames: "Frames",
  invocaciones: "Invocaciones a la nube",
  bytes_subidos: "Datos subidos a la nube",
  costo_usd_hora: "Costo estimado por hora",
  media_ms: "Latencia media",
  p95_ms: "Latencia p95",
};

const fmtCosto = new Intl.NumberFormat("es-PE", { maximumSignificantDigits: 3 });

function tituloColumna(columna) {
  if (COLUMNAS[columna]) return COLUMNAS[columna];
  const texto = columna.replace(/_(ms|s|pct|usd)$/, "").replaceAll("_", " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/** El sufijo de la columna dice la unidad: _ms, _s, _pct, _usd..., bytes_... */
function formatoColumna(columna, valor) {
  if (columna.endsWith("_ms")) return `${decimal(valor)} ms`;
  if (columna.endsWith("_s")) return `${decimal(valor)} s`;
  if (columna.endsWith("_pct")) return porcentaje(valor);
  if (columna.startsWith("bytes")) return bytes(valor);
  if (columna.includes("usd")) return `US$ ${fmtCosto.format(valor)}`;
  return Number.isInteger(valor) ? numero(valor) : decimal(valor);
}

/** "fog" y "nube" tienen su color en todo el panel; el resto es la referencia, en gris. */
function colorCategoria(valor, hayFogONube) {
  const nombre = valor.trim().toLowerCase();
  if (nombre === "fog") return "fog";
  if (nombre === "nube") return "nube";
  return hayFogONube ? "gris" : "fog";
}

/** CSV con comillas opcionales ("a, b" y "" dentro). Devuelve filas de texto, sin las vacías. */
function leerCsv(texto) {
  const filas = [];
  let fila = [];
  let campo = "";
  let entreComillas = false;
  const cerrarFila = () => {
    fila.push(campo);
    if (fila.some((c) => c.trim() !== "")) filas.push(fila.map((c) => c.trim()));
    fila = [];
    campo = "";
  };
  texto = texto.replace(/^﻿/, "");
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (entreComillas) {
      if (c === '"' && texto[i + 1] === '"') { campo += '"'; i++; }
      else if (c === '"') entreComillas = false;
      else campo += c;
    } else if (c === '"') entreComillas = true;
    else if (c === ",") { fila.push(campo); campo = ""; }
    else if (c === "\n") cerrarFila();
    else if (c !== "\r") campo += c;
  }
  cerrarFila();
  return filas;
}

function bloqueExperimento(nombre, filas) {
  const info = EXPERIMENTOS[nombre] || { titulo: nombre };
  const [cabecera, ...datos] = filas;
  const titulo = el("h3", {}, info.titulo);
  if (!cabecera || !datos.length) {
    return el("section", { class: "experimento" }, titulo, el("p", { class: "lista-vacia" }, `${nombre} no tiene filas.`));
  }

  const esNumero = (texto) => texto !== undefined && texto !== "" && Number.isFinite(Number(texto));
  const numericas = cabecera.map((_, i) => i).filter((i) => i > 0 && datos.every((f) => esNumero(f[i])));
  const hayFogONube = datos.some((f) => ["fog", "nube"].includes(f[0].toLowerCase()));
  const graficos = numericas
    .filter((i) => !info.graficar || info.graficar.includes(cabecera[i]))
    .filter((i) => datos.every((f) => Number(f[i]) >= 0))
    .map((i) => graficoBarras(tituloColumna(cabecera[i]), datos.map((f) => ({
      etiqueta: f[0],
      valor: Number(f[i]),
      texto: formatoColumna(cabecera[i], Number(f[i])),
      color: colorCategoria(f[0], hayFogONube),
      detalle: `${cabecera[0]} = ${f[0]} · ${cabecera[i]} = ${f[i]}`,
    }))));

  const tabla = el("table", { class: "tabla" },
    el("caption", { class: "visualmente-oculto" }, `${info.titulo} (${nombre})`),
    el("thead", {}, el("tr", {}, ...cabecera.map((c, i) =>
      el("th", { scope: "col", class: numericas.includes(i) ? "numero" : "" }, c)))),
    el("tbody", {}, ...datos.map((f) => el("tr", {}, ...cabecera.map((_, i) => i === 0
      ? el("th", { scope: "row" }, f[0])
      : el("td", { class: numericas.includes(i) ? "numero" : "" },
        numericas.includes(i) ? formatoColumna(cabecera[i], Number(f[i])) : (f[i] ?? "")))))));

  return el("section", { class: "experimento" },
    titulo,
    info.descripcion ? el("p", { class: "tarjeta-ayuda" }, info.descripcion) : null,
    graficos.length ? el("div", { class: "graficos-multiples" }, ...graficos) : null,
    el("details", { class: "ver-tabla", open: graficos.length ? null : "" },
      el("summary", {}, `Ver la tabla (${nombre})`),
      el("div", { class: "tabla-contenedor" }, tabla)));
}

async function cargarResultados(contenedor) {
  const sinResultados = (texto) => contenedor.replaceChildren(el("p", { class: "lista-vacia" }, texto));
  let indice;
  try {
    const respuesta = await fetch("resultados/indice.json", { cache: "no-store" });
    if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
    indice = await respuesta.json();
  } catch {
    sinResultados("No se encontró resultados/indice.json. Se genera al publicar el panel (infra/publicar-panel).");
    return;
  }
  const archivos = (indice.archivos || []).filter((n) => /^[A-Za-z0-9._-]+\.csv$/.test(n));
  if (!archivos.length) {
    sinResultados("Sin resultados todavía: llegan con la Fase 9. Cada experimento guarda un CSV en " +
      "experiments/resultados/ y se publica junto con el panel.");
    return;
  }
  const bloques = await Promise.all(archivos.map(async (nombre) => {
    try {
      const respuesta = await fetch(`resultados/${nombre}`, { cache: "no-store" });
      if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
      return bloqueExperimento(nombre, leerCsv(await respuesta.text()));
    } catch (error) {
      return el("section", { class: "experimento" },
        el("h3", {}, EXPERIMENTOS[nombre]?.titulo || nombre),
        el("p", { class: "lista-vacia" }, `No se pudo leer ${nombre}: ${error.message}`));
    }
  }));
  contenedor.replaceChildren(
    el("p", { class: "indicador-nota" }, `Publicados el ${fechaHora(indice.generado)}.`), ...bloques);
}

// ---------- Vista ----------

function filaNodo(nodo) {
  const a = ahorroDe([nodo]);
  return el("tr", { class: nodo.en_linea ? "" : "fuera-de-linea" },
    el("th", { scope: "row" }, nodo.fog_node_id),
    el("td", {}, nodo.en_linea ? insignia("bien", "●", "En línea") : insignia("neutro", "○", "Sin señal"),
      el("span", { class: "celda-nota" }, "latido ", tiempoRelativo(nodo.ultimo_latido))),
    el("td", { class: "numero" }, numero(a.frames)),
    el("td", { class: "numero" }, numero(a.llamadasNube)),
    el("td", { class: "numero" }, porcentaje(a.invocacionesEvitadasPct)),
    el("td", { class: "numero" }, bytes(a.bytesCelular)),
    el("td", { class: "numero" }, bytes(a.bytesNube)),
    el("td", { class: "numero" }, porcentaje(a.anchoBandaAhorradoPct)));
}

function filaTotal(etiqueta, a) {
  return el("tr", {},
    el("th", { scope: "row", colspan: "2" }, etiqueta),
    el("td", { class: "numero" }, numero(a.frames)),
    el("td", { class: "numero" }, numero(a.llamadasNube)),
    el("td", { class: "numero" }, porcentaje(a.invocacionesEvitadasPct)),
    el("td", { class: "numero" }, bytes(a.bytesCelular)),
    el("td", { class: "numero" }, bytes(a.bytesNube)),
    el("td", { class: "numero" }, porcentaje(a.anchoBandaAhorradoPct)));
}

export function crearVistaFogVsNube() {
  const invocaciones = indicador("Invocaciones a la nube que evitó el fog", { heroe: true });
  const banda = indicador("Ancho de banda ahorrado");
  const origen = indicador("De dónde salen estas cifras");

  const graficos = el("div", { class: "graficos-dos" });
  const vacioEnVivo = el("p", { class: "lista-vacia", hidden: true });
  const cuerpoTabla = el("tbody");
  const pieTabla = el("tfoot");
  const notaNodos = el("p", { class: "indicador-nota" });
  const resultados = el("div", { class: "resultados" }, el("p", { class: "lista-vacia" }, "Cargando resultados…"));

  const tabla = el("table", { class: "tabla" },
    el("caption", { class: "visualmente-oculto" }, "Ahorro de cada nodo fog"),
    el("thead", {}, el("tr", {},
      el("th", { scope: "col" }, "Nodo"),
      el("th", { scope: "col" }, "Estado"),
      el("th", { scope: "col", class: "numero" }, "Frames"),
      el("th", { scope: "col", class: "numero" }, "Llamadas a la nube"),
      el("th", { scope: "col", class: "numero" }, "Invocaciones evitadas"),
      el("th", { scope: "col", class: "numero" }, "Del celular"),
      el("th", { scope: "col", class: "numero" }, "Hacia la nube"),
      el("th", { scope: "col", class: "numero" }, "Ancho de banda ahorrado"))),
    cuerpoTabla, pieTabla);
  const tarjetaNodos = el("article", { class: "tarjeta" },
    el("div", { class: "tarjeta-cabecera" }, el("h2", {}, "Por nodo")),
    el("div", { class: "tabla-contenedor" }, tabla), notaNodos);

  const raiz = el("section", { class: "vista-fog-vs-nube" },
    el("div", { class: "fila-indicadores" }, invocaciones.raiz, banda.raiz, origen.raiz),
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h1", {}, "Con fog y sin fog"),
        el("p", { class: "tarjeta-ayuda" },
          "Sin fog es el modo solo nube (Fase 6): el celular manda cada frame a POST /infer. Con fog, la " +
          "laptop infiere en la red local y solo sube a la nube los cambios de la escena.")),
      graficos, vacioEnVivo),
    tarjetaNodos,
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" },
        el("h2", {}, "Resultados de los experimentos"),
        el("p", { class: "tarjeta-ayuda" }, "Mediciones controladas de la Fase 9, con videos grabados.")),
      resultados));

  function actualizar() {
    if (!estado.listo) return;
    const ahorro = ahorroFog();
    const conMetricas = estado.nodos.filter(tieneMetricasDeAhorro)
      .sort((a, b) => Number(b.en_linea) - Number(a.en_linea) || a.fog_node_id.localeCompare(b.fog_node_id));
    const sinMetricas = estado.nodos.filter((n) => !tieneMetricasDeAhorro(n)).map((n) => n.fog_node_id);

    if (!ahorro) {
      for (const ind of [invocaciones, banda]) {
        ind.valor.textContent = "—";
        pintarMedidor(ind, null);
        ind.detalle.textContent = "";
        ind.nota.textContent = "";
      }
      origen.valor.replaceChildren(insignia("neutro", "○", "Sin datos"));
      origen.detalle.textContent = "Ningún nodo fog mandó todavía sus cifras de ahorro.";
      origen.nota.textContent = "Aparecen cuando un nodo con la versión de la Fase 8 está en línea.";
      graficos.replaceChildren();
      vacioEnVivo.hidden = false;
      vacioEnVivo.textContent = "Enciende un nodo fog y una cámara: en 30 s aparece aquí lo que el fog le ahorra a la nube.";
      tarjetaNodos.hidden = true;
      return;
    }

    vacioEnVivo.hidden = true;
    tarjetaNodos.hidden = false;
    const evitadas = Math.max(ahorro.frames - ahorro.llamadasNube, 0);

    invocaciones.valor.textContent = porcentaje(ahorro.invocacionesEvitadasPct);
    pintarMedidor(invocaciones, ahorro.invocacionesEvitadasPct,
      `${porcentaje(ahorro.invocacionesEvitadasPct)} de invocaciones evitadas`);
    invocaciones.detalle.textContent = `${numero(evitadas)} de ${numero(ahorro.frames)} frames se resolvieron en el ` +
      "fog sin llamar a la nube.";
    invocaciones.nota.textContent = "";

    banda.valor.textContent = porcentaje(ahorro.anchoBandaAhorradoPct);
    pintarMedidor(banda, ahorro.anchoBandaAhorradoPct,
      `${porcentaje(ahorro.anchoBandaAhorradoPct)} de ancho de banda ahorrado`);
    banda.detalle.textContent = `Subieron ${bytes(ahorro.bytesNube)} en vez de ${bytes(ahorro.bytesCelular)}.`;
    banda.nota.textContent = "Cuenta el JSON de cada evento y las fotos que el fog sube a S3.";

    origen.valor.replaceChildren(ahorro.enVivo
      ? insignia("bien", "●", "En vivo")
      : insignia("neutro", "○", "Último dato conocido"));
    origen.detalle.textContent = `${ahorro.enVivo ? "Nodos en línea" : "Ningún nodo en línea; último latido de"}: ` +
      `${ahorro.nodos.join(", ")}.`;
    origen.nota.textContent = "Cada nodo cuenta desde que arrancó; vuelve a 0 si se reinicia.";

    graficos.replaceChildren(
      graficoBarras("Llamadas a la nube", [
        {
          etiqueta: "Sin fog", valor: ahorro.frames, texto: numero(ahorro.frames), color: "gris",
          detalle: "Una invocación de inferir_nube por cada frame.",
        },
        {
          etiqueta: "Con fog", valor: ahorro.llamadasNube, texto: numero(ahorro.llamadasNube), color: "fog",
          detalle: "Eventos, latidos y reintentos que el fog mandó a POST /events.",
        },
      ], "Una por frame sin fog; con fog, solo cuando la escena cambia."),
      graficoBarras("Datos hacia la nube", [
        {
          etiqueta: "Sin fog", valor: ahorro.bytesCelular, texto: bytes(ahorro.bytesCelular), color: "gris",
          detalle: "Todos los frames del celular subirían a la nube.",
        },
        {
          etiqueta: "Con fog", valor: ahorro.bytesNube, texto: bytes(ahorro.bytesNube), color: "fog",
          detalle: "El JSON de cada evento y las fotos que el fog sube a S3.",
        },
      ], "Lo que sale de la red local."));

    cuerpoTabla.replaceChildren(...conMetricas.map(filaNodo));
    pieTabla.replaceChildren(...(conMetricas.length > 1
      ? [filaTotal(ahorro.enVivo ? "Total de los nodos en línea" : "Total (último dato)", ahorro)]
      : []));
    notaNodos.textContent = sinMetricas.length
      ? `Sin estas cifras (fog anterior a la Fase 8): ${sinMetricas.join(", ")}.`
      : "";
  }

  cargarResultados(resultados);
  return { raiz, actualizar };
}
