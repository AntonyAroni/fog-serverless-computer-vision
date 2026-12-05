// Eventos con su foto. Sin filtros, muestra lo que el panel ya cargó (24 h).
// Con filtros, consulta la API con ese filtro: así se ve qué índice de DynamoDB responde.

import { indiceUsado, pedirEventos } from "../api.js";
import { reconciliarTarjetas } from "../componentes.js";
import { estado, eventosOrdenados, normalizar } from "../datos.js";
import { el, numero } from "../util.js";

const POR_PAGINA = 24;

const FILTROS = [
  { clave: "device_id", etiqueta: "Cámara", todas: "Todas las cámaras" },
  { clave: "fog_node_id", etiqueta: "Nodo fog", todas: "Todos los nodos" },
  { clave: "label", etiqueta: "Clase", todas: "Todas las clases" },
];

export function crearVistaEnVivo() {
  const filtros = { device_id: "", fog_node_id: "", label: "" };
  const tarjetas = new Map();
  let mostrar = POR_PAGINA;
  // Resultado de la consulta con filtros: { items, next }
  let filtrado = null;
  let consultando = false;
  let errorConsulta = null;
  let version = 0;

  const selectores = new Map();
  const filaFiltros = el("div", { class: "filtros" });
  for (const filtro of FILTROS) {
    const selector = el("select", { id: `filtro-${filtro.clave}` });
    selector.addEventListener("change", () => {
      filtros[filtro.clave] = selector.value;
      cambiarFiltros();
    });
    selectores.set(filtro.clave, { selector, filtro, firma: "" });
    filaFiltros.append(el("label", { class: "filtro", for: `filtro-${filtro.clave}` },
      el("span", {}, filtro.etiqueta), selector));
  }
  const limpiar = el("button", { class: "boton-secundario", type: "button" }, "Quitar filtros");
  limpiar.addEventListener("click", () => {
    for (const filtro of FILTROS) filtros[filtro.clave] = "";
    cambiarFiltros();
  });
  filaFiltros.append(limpiar);

  const notaConsulta = el("p", { class: "nota-consulta" });
  const resumenLista = el("p", { class: "tarjeta-ayuda" });
  const grilla = el("div", { class: "grilla-eventos" });
  const vacio = el("p", { class: "lista-vacia", hidden: true });
  const botonMas = el("button", { class: "boton-secundario boton-mas", type: "button" }, "Mostrar más");
  botonMas.addEventListener("click", () => {
    if (hayFiltros()) consultar({ siguientePagina: true });
    else {
      mostrar += POR_PAGINA;
      pintar();
    }
  });

  const raiz = el("section", { class: "vista-en-vivo" },
    filaFiltros,
    el("article", { class: "tarjeta" },
      el("div", { class: "tarjeta-cabecera" }, el("h1", {}, "Eventos en vivo"), resumenLista),
      notaConsulta, grilla, vacio, botonMas));

  const hayFiltros = () => FILTROS.some((f) => filtros[f.clave]);

  function cambiarFiltros() {
    mostrar = POR_PAGINA;
    filtrado = null;
    errorConsulta = null;
    if (hayFiltros()) consultar();
    else pintar();
  }

  async function consultar({ siguientePagina = false } = {}) {
    const miVersion = ++version;
    consultando = true;
    pintar();
    try {
      const parametros = { ...filtros, limit: POR_PAGINA };
      if (siguientePagina && filtrado?.next) parametros.next = filtrado.next;
      const respuesta = await pedirEventos(parametros);
      if (miVersion !== version) return; // cambiaron los filtros mientras tanto
      const items = (respuesta.items || []).map(normalizar);
      if (!filtrado) {
        filtrado = { items, next: respuesta.next };
      } else if (siguientePagina) {
        filtrado = { items: unir(filtrado.items, items), next: respuesta.next };
      } else {
        // Refresco: suma lo nuevo y conserva las páginas ya cargadas.
        const previos = new Set(filtrado.items.map((e) => e._clave));
        for (const evento of items) {
          if (!previos.has(evento._clave) && !evento._nuevo) {
            evento._nuevo = true;
            evento._vistoEn = Date.now();
          }
        }
        filtrado = { items: unir(filtrado.items, items), next: filtrado.next };
      }
      errorConsulta = null;
    } catch (error) {
      if (miVersion === version) errorConsulta = error;
    } finally {
      if (miVersion === version) {
        consultando = false;
        pintar();
      }
    }
  }

  function unir(a, b) {
    const porClave = new Map(a.map((e) => [e._clave, e]));
    for (const evento of b) porClave.set(evento._clave, evento);
    return [...porClave.values()].sort((x, y) => y.timestamp.localeCompare(x.timestamp));
  }

  function opciones(clave) {
    const valores = new Set();
    for (const evento of estado.eventos.values()) valores.add(evento[clave]);
    for (const evento of filtrado?.items || []) valores.add(evento[clave]);
    if (clave === "fog_node_id") for (const nodo of estado.nodos) valores.add(nodo.fog_node_id);
    if (filtros[clave]) valores.add(filtros[clave]);
    valores.delete(undefined);
    valores.delete("");
    return [...valores].sort((a, b) => a.localeCompare(b));
  }

  function pintarFiltros() {
    for (const [clave, info] of selectores) {
      const valores = opciones(clave);
      const firma = valores.join("\n");
      // No se reconstruye si nada cambió: así no se cierra un selector abierto.
      if (firma !== info.firma) {
        info.firma = firma;
        info.selector.replaceChildren(
          el("option", { value: "" }, info.filtro.todas),
          ...valores.map((valor) => el("option", { value: valor }, valor)));
      }
      info.selector.value = filtros[clave];
    }
    limpiar.disabled = !hayFiltros();
  }

  function pintar() {
    pintarFiltros();
    let lista;
    let hayMas;
    if (hayFiltros()) {
      const consulta = Object.entries(filtros).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`).join("&");
      notaConsulta.replaceChildren(
        "Consulta: ", el("code", {}, `GET /events?${consulta}`), " → DynamoDB responde con el ",
        el("strong", {}, indiceUsado(filtros)), ". Incluye eventos de hasta 30 días (TTL).");
      lista = filtrado?.items || [];
      hayMas = Boolean(filtrado?.next);
      resumenLista.textContent = consultando && !filtrado
        ? "Consultando…"
        : `${numero(lista.length)} eventos con este filtro${hayMas ? " (hay más)" : ""}`;
    } else {
      notaConsulta.replaceChildren(
        "Eventos de las últimas 24 h que el panel ya cargó (", el("code", {}, "GET /events"),
        " sin filtro → ", el("strong", {}, indiceUsado({})), "). Filtra para consultar un índice concreto.");
      const todos = eventosOrdenados();
      lista = todos.slice(0, mostrar);
      hayMas = todos.length > mostrar;
      resumenLista.textContent = `Mostrando ${numero(lista.length)} de ${numero(todos.length)} eventos (24 h)`;
    }

    grilla.classList.toggle("refrescando", consultando);
    reconciliarTarjetas(grilla, tarjetas, lista);

    if (errorConsulta) {
      vacio.hidden = false;
      vacio.textContent = `No se pudo consultar: ${errorConsulta.message}`;
    } else if (!lista.length && !consultando) {
      vacio.hidden = false;
      vacio.textContent = hayFiltros() ? "No hay eventos con este filtro." : "No hay eventos en las últimas 24 h.";
    } else {
      vacio.hidden = true;
    }
    botonMas.hidden = !hayMas;
    botonMas.disabled = consultando;
  }

  function actualizar() {
    if (!estado.listo) return;
    // Con filtros, cada refresco del panel vuelve a pedir la primera página (1 petición más).
    if (hayFiltros() && !consultando) consultar();
    else pintar();
  }

  return { raiz, actualizar };
}
