const $ = (s) => document.querySelector(s);

// Todo el texto entra con textContent: nada se ejecuta como HTML.
function crear(etiqueta, datos = {}, ...hijos) {
  const nodo = Object.assign(document.createElement(etiqueta), datos);
  nodo.append(...hijos.filter((h) => h != null));
  return nodo;
}

const EJEMPLOS = [
  "¿Cuánto dura el postnatal?",
  "¿Cuántas horas extra puedo hacer al día?",
  "¿Me pueden despedir si estoy embarazada?",
  "Mi jefe me grita todos los días, ¿es acoso laboral?",
];
const NOMBRES = {
  palabras: "Por palabras", significado: "Por significado", juntas: "Las dos juntas", "juntas + reranker": "Las dos y reordenar",
};
const ELEGIDA = "juntas + reranker";
const oracion = (t) => t.charAt(0) + t.slice(1).toLocaleLowerCase("es-CL");
const parrafo = (texto, marcado) => crear("p", {}, marcado ? crear("mark", { textContent: texto }) : texto);

// ---- Preguntar ----
class Limite extends Error {}

function tarjeta(a) {
  return crear("article", { className: "articulo" },
    crear("h3", { className: "numero" }, "Artículo ", crear("strong", { textContent: a.articulo })),
    crear("div", { className: "cuerpo" },
      crear("p", { className: "lugar", textContent: oracion(a.ubicacion.at(-1)) }),
      crear("div", { className: "ley" }, ...a.fragmento.map((t) => parrafo(t, false))),
      a.vigencia && crear("p", { className: "nota", textContent: a.vigencia }),
      crear("button", { type: "button", className: "enlace", textContent: "Ver el artículo completo", onclick: () => abrir(a) })));
}

function conCitas(texto, nombres, dictamenes) {
  // El servidor deja las citas como [[67]] y solo de artículos que el modelo leyó.
  return crear("p", {}, ...texto.split(/(\[\[\w+\]\])/).map((t) => {
    const clave = t.match(/^\[\[(\w+)\]\]$/)?.[1];
    if (!clave) return t;
    const d = dictamenes[clave];
    if (d) return crear("a", { className: "cita dictamen", href: d.enlace, target: "_blank", rel: "noopener", title: "Dictamen en el sitio de la Dirección del Trabajo", textContent: `dictamen ${d.numero} (${d.anio}) ↗` });
    const a = vistos.get(clave) ?? { clave, articulo: nombres[clave], parte: -1 };
    return crear("button", { type: "button", className: "cita", textContent: `art. ${a.articulo}`, onclick: () => abrir(a) });
  }));
}

let vistos = new Map();
let ultima = 0;

async function redactar(r, caja) {
  const mia = ++ultima;
  let nodos;
  try {
    const pedido = await fetch("/api/redactar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto: r.pregunta, articulos: r.articulos.map(({ clave, parte }) => ({ clave, parte })) }),
    });
    if (pedido.status === 429) throw new Limite((await pedido.json()).detail);
    if (!pedido.ok) throw new Error(pedido.status);
    const { respuesta, nombres, dictamenes } = await pedido.json();
    nodos = respuesta
      ? [conCitas(respuesta, nombres, dictamenes), crear("p", { className: "nota", textContent: "Respuesta escrita por una inteligencia artificial. Revisa las fuentes antes de decidir algo." })]
      : [crear("p", { textContent: "Estos artículos no alcanzan para responder tu pregunta. Puede estar en otra ley, o faltar algún detalle en la pregunta." })];
  } catch (error) {
    const motivo = error instanceof Limite ? error.message : "Ahora no podemos escribir la respuesta.";
    nodos = [crear("p", { className: "nota", textContent: `${motivo} Abajo están los artículos que encontramos.` })];
  }
  if (mia === ultima) caja.replaceChildren(...nodos);
}

function mostrar(r) {
  const encontrados = [...r.articulos, ...r.otras_normas].sort((a, b) => b.nota - a.nota);
  const tarjetas = encontrados.map(tarjeta);
  vistos = new Map(encontrados.map((a) => [a.clave, a]));
  const caja = crear("div", { className: "redactada" }, crear("p", { className: "nota", textContent: "Leyendo los artículos para responderte…" }));
  if (r.hay_respuesta) redactar(r, caja);
  else ultima++;
  $("#respuesta").replaceChildren(...(r.hay_respuesta
    ? [crear("p", { className: "lugar", textContent: r.pregunta }),
       caja,
       crear("h2", { className: "seccion", textContent: "Artículos encontrados" }),
       crear("p", { className: "nota", textContent: "Están ordenados del más al menos parecido. Puede que el que buscas no sea el primero, o que no esté." }),
       crear("div", {}, ...tarjetas)]
    : [crear("div", { className: "sin-respuesta" },
         crear("h2", { textContent: "No encontramos un artículo que responda eso" }),
         crear("p", { className: "nota", textContent: "Prueba con más detalles, o con otras palabras. Aquí están el Código del Trabajo de Chile y las leyes sobre licencias, postnatal y seguro de cesantía." })),
       crear("details", {}, crear("summary", { textContent: "Ver igual los más parecidos" }), ...tarjetas)]));
}

async function preguntar(evento) {
  evento.preventDefault();
  const boton = evento.target.querySelector("button");
  boton.disabled = true;
  boton.textContent = "Buscando…";
  try {
    const r = await fetch("/api/preguntar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto: $("#texto").value }),
    });
    if (r.status === 429) throw new Limite((await r.json()).detail);
    if (!r.ok) throw new Error(r.status);
    mostrar(await r.json());
  } catch (error) {
    $("#respuesta").replaceChildren(crear("p", { textContent: error instanceof Limite ? error.message : "No se pudo buscar. Revisa que el servidor y la base estén prendidos y vuelve a preguntar." }));
  } finally {
    $("#respuesta").hidden = false;
    boton.disabled = false;
    boton.textContent = "Buscar";
  }
  $("#respuesta").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

async function abrir(a) {
  const r = await fetch(`/api/articulos/${encodeURIComponent(a.clave)}`);
  const { partes, vigencia } = r.ok ? await r.json() : { partes: [["No se pudo abrir este artículo."]] };
  $("#visor-titulo").textContent = `Artículo ${a.articulo}`;
  $("#visor-texto").replaceChildren(...partes.flatMap((p, i) => p.map((t) => parrafo(t, r.ok && i === a.parte))), ...(vigencia ? [crear("p", { className: "nota", textContent: vigencia })] : []));
  $("#visor").showModal();
  const marcado = $("#visor-texto mark");
  $("#visor").scrollTop = marcado ? Math.max(0, marcado.parentElement.offsetTop - 120) : 0;
}

// ---- Resultados ----
const porcentaje = (n, total) => (n / total).toLocaleString("es-CL", { style: "percent", maximumFractionDigits: 0 });

function globo(fila, texto) {
  const g = $("#globo");
  fila.onpointermove = (e) => {
    g.textContent = texto;
    g.hidden = false;
    g.style.left = `${Math.min(e.clientX + 14, innerWidth - g.offsetWidth - 8)}px`;
    g.style.top = `${Math.min(e.clientY + 14, innerHeight - g.offsetHeight - 8)}px`;
  };
  fila.onpointerleave = () => (g.hidden = true);
}

let panelCargado = false;
async function cargarPanel() {
  if (panelCargado) return;
  const r = await fetch("/api/panel");
  if (!r.ok) return;
  panelCargado = true;
  const p = await r.json();
  const total = p.preguntas;
  const final = p.busquedas.find((b) => b.nombre === ELEGIDA);
  const n = p.respuestas;
  $("#logro").textContent = `${n.correcta} de ${n.preguntas}`;
  $("#notas").textContent = `De las demás, ${n.incompleta} quedaron incompletas, ${n.error} tenían algún error y en ${n.no_responde} dijo que no encontraba la respuesta.`;
  const antes = p.respuestas_primer_examen;
  $("#anterior").textContent = `Una versión anterior, con otro modelo y otras preguntas, había respondido bien ${antes.correcta} de ${antes.preguntas} el día antes. Los dos resultados no se pueden comparar directamente.`;
  $("#como").textContent = "Son preguntas reales que publica la Dirección del Trabajo, revisadas por ella desde 2024.";
  $("#busqueda").textContent = `La búsqueda se midió aparte, con ${total} preguntas: en ${final.primeros_5} encontró un artículo citado por la Dirección entre los primeros cinco, de ${p.articulos} posibles. En ${final.primero} salió primero.`;
  $("#grafico").replaceChildren(...p.busquedas.map((b) => {
    const barra = crear("div", { className: "barra" });
    barra.style.width = `${(b.primeros_5 / total) * 100}%`;
    const fila = crear("div", { className: `fila${b === final ? " elegida" : ""}` },
      crear("span", { className: "paso", textContent: NOMBRES[b.nombre] }),
      crear("div", { className: "pista" }, barra),
      crear("span", { className: "valor", textContent: porcentaje(b.primeros_5, total) }));
    globo(fila, `${b.primeros_5} de ${total} entre los primeros cinco; ${b.primero} en primer lugar`);
    return fila;
  }));
  $("#tabla").replaceChildren(
    crear("thead", {}, crear("tr", {}, ...["Búsqueda", "Primero", "Primeros 5", "Primeros 20"].map((t) => crear("th", { scope: "col", textContent: t })))),
    crear("tbody", {}, ...p.busquedas.map((b) => crear("tr", {}, crear("th", { scope: "row", textContent: NOMBRES[b.nombre] }),
      ...[b.primero, b.primeros_5, b.primeros_20].map((n) => crear("td", { textContent: `${n} (${porcentaje(n, total)})` }))))));
}

// ---- Navegación ----
function navegar() {
  const resultados = location.hash === "#resultados";
  $("#vista-preguntar").hidden = resultados;
  $("#vista-resultados").hidden = !resultados;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === (resultados ? "#resultados" : "#preguntar")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (resultados) cargarPanel();
}

$("#ejemplos ul").append(...EJEMPLOS.map((texto) => crear("li", {}, crear("button", {
  type: "button", textContent: texto,
  onclick: () => { $("#texto").value = texto; $("#formulario").requestSubmit(); },
}))));
$("#formulario").addEventListener("submit", preguntar);
$("#cerrar").onclick = () => $("#visor").close();
$("#visor").onclick = (e) => { if (e.target === $("#visor")) $("#visor").close(); };
addEventListener("hashchange", navegar);
navegar();
