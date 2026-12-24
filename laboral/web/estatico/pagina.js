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
function tarjeta(a) {
  return crear("article", { className: "articulo" },
    crear("h3", { className: "numero" }, "Artículo ", crear("strong", { textContent: a.articulo })),
    crear("div", { className: "cuerpo" },
      crear("p", { className: "lugar", textContent: oracion(a.ubicacion.at(-1)) }),
      crear("div", { className: "ley" }, ...a.fragmento.map((t) => parrafo(t, false))),
      crear("button", { type: "button", className: "enlace", textContent: "Ver el artículo completo", onclick: () => abrir(a) })));
}

function mostrar(r) {
  const tarjetas = r.articulos.map(tarjeta);
  $("#respuesta").replaceChildren(...(r.hay_respuesta
    ? [crear("h2", { textContent: `Para “${r.pregunta}”` }),
       crear("p", { className: "nota", textContent: "Están ordenados del más al menos parecido. Puede que el que buscas no sea el primero, o que no esté." }),
       crear("div", {}, ...tarjetas)]
    : [crear("div", { className: "sin-respuesta" },
         crear("h2", { textContent: "No encontramos un artículo que responda eso" }),
         crear("p", { className: "nota", textContent: "Prueba con más detalles, o con otras palabras. Aquí solo está el Código del Trabajo de Chile." })),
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
    if (!r.ok) throw new Error(r.status);
    mostrar(await r.json());
  } catch {
    $("#respuesta").replaceChildren(crear("p", { textContent: "No se pudo buscar. Revisa que el servidor y la base estén prendidos y vuelve a preguntar." }));
  } finally {
    $("#respuesta").hidden = false;
    boton.disabled = false;
    boton.textContent = "Buscar";
  }
  $("#respuesta").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

async function abrir(a) {
  const r = await fetch(`/api/articulos/${encodeURIComponent(a.clave)}`);
  const partes = r.ok ? (await r.json()).partes : [["No se pudo abrir este artículo."]];
  $("#visor-titulo").textContent = `Artículo ${a.articulo}`;
  $("#visor-texto").replaceChildren(...partes.flatMap((p, i) => p.map((t) => parrafo(t, r.ok && i === a.parte))));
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
  $("#logro").textContent = `${final.primeros_5} de ${total}`;
  $("#como").textContent = `Usamos preguntas reales que publica la Dirección del Trabajo, con el artículo que cita en cada respuesta. Se cuenta como acierto si alguno de los artículos citados aparece entre los primeros cinco, de ${p.articulos} posibles. En ${final.primero} salió primero.`;
  $("#examen").textContent = `Con estas ${total} preguntas ajustamos el buscador, así que el número podría ser algo optimista. Otras ${p.examen} están apartadas para un examen final que se corre una sola vez, y todavía está pendiente.`;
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
