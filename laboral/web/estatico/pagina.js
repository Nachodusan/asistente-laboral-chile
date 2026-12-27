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
    crear("p", { className: "lugar", textContent: oracion(a.ubicacion.at(-1)) }),
    crear("div", { className: "ley recorte" }, ...a.fragmento.map((t) => parrafo(t, false))),
    a.vigencia && crear("p", { className: "nota", textContent: a.vigencia }),
    crear("button", { type: "button", className: "enlace", textContent: "Ver el artículo completo", onclick: () => abrir(a) }));
}

function tarjetaDictamen(d) {
  return crear("article", { className: "articulo" },
    crear("h3", { className: "numero" }, "Dictamen ", crear("strong", { textContent: d.numero })),
    crear("p", { className: "lugar", textContent: `Dirección del Trabajo, ${d.anio}` }),
    crear("a", { className: "enlace", href: d.enlace, target: "_blank", rel: "noopener", textContent: "Leerlo en el sitio oficial ↗" }));
}

// Las primeras cinco letras juntan "trabajador" con "trabajadores", y los números escritos se comparan con las cifras.
const CIFRAS = { 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 10: "diez", 12: "doce", 15: "quince", 20: "veinte", 30: "treinta" };
const palabras = (t) => new Set((t.toLocaleLowerCase("es-CL").match(/[\p{L}\d]+/gu) ?? [])
  .map((p) => CIFRAS[p] ?? p).filter((p) => p.length > 3 || /\d/.test(p) || Object.values(CIFRAS).includes(p)).map((p) => p.slice(0, 5)));

// La parte del artículo que más se parece a las frases que lo citan. Las palabras que están en todas las partes no ayudan a elegir.
function parteCitada(partes, frases, inicial) {
  const buscadas = palabras(frases);
  const bolsas = partes.map((p) => palabras(p.join(" ")));
  const peso = (p) => Math.log((bolsas.length + 1) / (bolsas.filter((b) => b.has(p)).length + 0.5));
  const notas = bolsas.map((b) => [...b].filter((p) => buscadas.has(p)).reduce((n, p) => n + peso(p), 0) / Math.sqrt(b.size + 10));
  const mejor = Math.max(...notas);
  return mejor > 0 ? notas.indexOf(mejor) : Math.max(0, inicial);
}

function frasesQueCitan(texto, clave) {
  // Cada cita respalda lo que se dijo desde la cita anterior. Devuelve una frase por cada vez que se cita el artículo.
  const trozos = texto.split(/((?:\s*\[\[\w+\]\])+)/);
  return trozos.flatMap((t, i) => Array(trozos[i + 1]?.split(`[[${clave}]]`).length - 1 || 0).fill(t));
}

async function citadas(respuesta, nombres) {
  // JavaScript ordena solo las claves que son números, así que el orden se toma del texto: primero lo que se cita primero.
  const claves = Object.keys(nombres).sort((a, b) => respuesta.indexOf(`[[${a}]]`) - respuesta.indexOf(`[[${b}]]`));
  const fichas = await Promise.all(claves.map(async (clave) => {
    const r = await fetch(`/api/articulos/${encodeURIComponent(clave)}`);
    if (!r.ok) return vistos.get(clave);
    const a = await r.json();
    const citas = frasesQueCitan(respuesta, clave).map((f) => parteCitada(a.partes, f, vistos.get(clave)?.parte ?? 0));
    const mostradas = [...new Set(citas)].sort((x, y) => x - y);
    return { ...a, citas, parte: mostradas[0], fragmento: mostradas.map((n) => a.partes[n].join(" ")) };
  }));
  return fichas.filter(Boolean);
}

function conCitas(texto, nombres, dictamenes) {
  // El servidor deja las citas como [[67]] y solo de artículos que el modelo leyó.
  const veces = {};
  return crear("p", {}, ...texto.split(/(\[\[\w+\]\])/).map((t) => {
    const clave = t.match(/^\[\[(\w+)\]\]$/)?.[1];
    if (!clave) return t;
    const d = dictamenes[clave];
    if (d) return crear("a", { className: "cita dictamen", href: d.enlace, target: "_blank", rel: "noopener", title: "Dictamen en el sitio de la Dirección del Trabajo", textContent: `dictamen ${d.numero} (${d.anio}) ↗` });
    const a = vistos.get(clave) ?? { clave, articulo: nombres[clave], parte: -1 };
    const parte = a.citas?.[veces[clave] = (veces[clave] ?? -1) + 1] ?? a.parte;
    return crear("button", { type: "button", className: "cita", textContent: `art. ${a.articulo}`, onclick: () => abrir({ ...a, parte }) });
  }));
}

let vistos = new Map();
let ultima = 0;

async function redactar(r, caja, fuentes) {
  const mia = ++ultima;
  let nodos;
  let deDonde;
  try {
    const pedido = await fetch("/api/redactar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto: r.pregunta, articulos: r.articulos.map(({ clave, parte }) => ({ clave, parte })) }),
    });
    if (pedido.status === 429) throw new Limite((await pedido.json()).detail);
    if (!pedido.ok) throw new Error(pedido.status);
    const { respuesta, nombres, dictamenes } = await pedido.json();
    const usadas = respuesta ? await citadas(respuesta, nombres).catch(() => []) : [];
    if (mia !== ultima) return;
    for (const a of usadas) vistos.set(a.clave, a);
    if (usadas.length || Object.keys(dictamenes).length) deDonde = [usadas, Object.values(dictamenes)];
    nodos = respuesta
      ? [conCitas(respuesta, nombres, dictamenes), crear("p", { className: "nota", textContent: "Respuesta escrita por una inteligencia artificial. Revisa las fuentes antes de decidir algo." })]
      : [crear("p", { textContent: "Estos artículos no alcanzan para responder tu pregunta. Puede estar en otra ley, o faltar algún detalle en la pregunta." })];
  } catch (error) {
    const motivo = error instanceof Limite ? error.message : "Ahora no podemos escribir la respuesta.";
    nodos = [crear("p", { className: "nota", textContent: `${motivo} Estos son los artículos que encontramos.` })];
  }
  if (mia !== ultima) return;
  caja.replaceChildren(...nodos);
  if (!deDonde) return;
  const [usadas, dictamenes] = deDonde;
  const claves = new Set(usadas.map((a) => a.clave));
  const otras = [...r.articulos, ...r.otras_normas].filter((a) => !claves.has(a.clave)).sort((a, b) => b.nota - a.nota);
  const citadasEnTarjetas = [...usadas.map(tarjeta), ...dictamenes.map(tarjetaDictamen)];
  const principales = citadasEnTarjetas.slice(0, 3);
  const demas = citadasEnTarjetas.slice(3);
  fuentes.replaceChildren(crear("h2", { className: "seccion", textContent: "De dónde sale" }),
    crear("div", { className: "usadas" }, ...principales),
    ...(demas.length ? [crear("details", { className: "usadas" }, crear("summary", { textContent: demas.length === 1 ? "Ver la otra fuente citada" : `Ver las otras ${demas.length} fuentes citadas` }), ...demas)] : []),
    ...(otras.length ? [crear("details", {}, crear("summary", { textContent: "Otros artículos que encontramos" }), ...otras.map(tarjeta))] : []));
}

function mostrar(r) {
  const encontrados = [...r.articulos, ...r.otras_normas].sort((a, b) => b.nota - a.nota);
  const tarjetas = encontrados.map(tarjeta);
  vistos = new Map(encontrados.map((a) => [a.clave, a]));
  const caja = crear("div", { className: "redactada" }, crear("p", { className: "nota", textContent: "Leyendo los artículos para responderte…" }));
  const fuentes = crear("aside", { className: "fuentes" },
    crear("h2", { className: "seccion", textContent: "Artículos encontrados" }),
    crear("div", {}, ...tarjetas));
  if (r.hay_respuesta) redactar(r, caja, fuentes);
  else ultima++;
  $("#respuesta").replaceChildren(...(r.hay_respuesta
    ? [crear("div", { className: "columnas" },
         crear("section", {}, crear("h2", { className: "pregunta", textContent: r.pregunta }), caja), fuentes)]
    : [crear("div", { className: "sin-respuesta" },
         crear("h2", { className: "pregunta", textContent: "No encontramos un artículo que responda eso" }),
         crear("p", { textContent: "Prueba con más detalles, o con otras palabras. Aquí están el Código del Trabajo de Chile y las leyes sobre licencias, postnatal y seguro de cesantía." })),
       crear("details", { className: "parecidos" }, crear("summary", { textContent: "Ver igual los más parecidos" }), ...tarjetas)]));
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
    document.body.classList.add("con-respuesta");
    boton.disabled = false;
    boton.textContent = "Preguntar";
  }
  $("#texto").blur();
  scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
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
  const tipos = [["correcta", "correctas"], ["incompleta", "incompletas"], ["error", "con algún error"], ["no_responde", "en que dijo que no encontraba la respuesta"]];
  $("#examen").replaceChildren(
    crear("div", { className: "tramos", ariaHidden: "true" }, ...tipos.map(([tipo]) => {
      const tramo = crear("div", { className: tipo });
      tramo.style.flexGrow = n[tipo];
      return tramo;
    })),
    crear("ul", {}, ...tipos.map(([tipo, nombre]) => crear("li", { className: tipo }, crear("strong", { textContent: n[tipo] }), crear("span", { textContent: nombre })))));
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
  $("#portada-preguntar").hidden = resultados;
  $("#portada-resultados").hidden = !resultados;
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
$(".marca").onclick = () => {
  // Vuelve al inicio, listo para otra pregunta.
  ultima++;
  document.body.classList.remove("con-respuesta");
  $("#respuesta").hidden = true;
  $("#texto").value = "";
};
addEventListener("hashchange", navegar);
navegar();
