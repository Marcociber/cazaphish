// Ejecuta el Cazaphish de Python dentro del navegador y hace de "servidor" para él.
//
// La dirección de cada página va detrás de la almohadilla: #/?dominio=paypa1.example
// El navegador nunca envía esa parte por la red, así que GitHub no ve qué analizas.

import { loadPyodide } from "./pyodide/pyodide.mjs";

async function cargarMotor() {
  const [python, motor] = await Promise.all([
    loadPyodide(),
    fetch("cazaphish.zip").then((r) => {
      if (!r.ok) throw new Error(`cazaphish.zip: ${r.status}`);
      return r.arrayBuffer();
    }),
  ]);
  python.unpackArchive(motor, "zip");
  return {
    responder: python.pyimport("cazaphish.web.rutas").responder,
    detector: python.pyimport("cazaphish.detector"),
    antiguedad: python.pyimport("cazaphish.antiguedad"),
  };
}

// Pregunta al registro cuándo se creó el dominio. index.html solo permite conectarse a la
// lista oficial y a unos pocos registros: con los demás, fetch falla y así se dice.
async function preguntar({ detector, antiguedad }, consulta) {
  const traer = async (url) => {
    const r = await fetch(url, { redirect: "error", signal: AbortSignal.timeout(15000) });
    return [r.status, await r.text()];
  };
  try {
    const resultado = detector.analizar(new URLSearchParams(consulta).get("dominio"));
    if (antiguedad.por_que_no(resultado)) return [antiguedad.SIN_SERVIDOR, ""];
    const [, lista] = await traer(antiguedad.LISTA_OFICIAL);
    const url = antiguedad.a_quien_preguntar(lista, resultado.dominio);
    return url ? await traer(url) : [antiguedad.SIN_SERVIDOR, ""];
  } catch {
    return [503, ""];
  }
}

function pedir({ responder }, direccion, respuestaDelRegistro) {
  const [ruta, consulta = ""] = direccion.split(/\?(.*)/s);
  const respuesta = responder(ruta, consulta, respuestaDelRegistro && (() => respuestaDelRegistro));
  const html = respuesta.get(1);
  respuesta.destroy();
  return html;
}

// "aFondo" es falso al abrir la web: un enlace ajeno no debe lanzar consultas sin que las pidas.
async function mostrar(motor, aFondo) {
  const direccion = location.hash.slice(1) || "/";
  const consulta = direccion.split("?")[1];
  let respuesta;
  if (aFondo && new URLSearchParams(consulta).get("fondo") === "si") {
    document.querySelector("h1").textContent = "Preguntando al registro…";
    respuesta = await preguntar(motor, consulta);
    if (direccion !== location.hash.slice(1)) return; // Has cambiado de página mientras tanto.
  }
  const html = pedir(motor, direccion, respuesta);

  // DOMParser no ejecuta scripts, y la política de seguridad de index.html tampoco los deja.
  const pagina = new DOMParser().parseFromString(html, "text/html");
  document.title = pagina.title;
  document.body.replaceChildren(...pagina.body.childNodes);
  Panel.preparar();
  scrollTo(0, 0);
}

function escucharClics() {
  document.addEventListener("click", (evento) => {
    const enlace = evento.target.closest('a[href^="/"]');
    if (!enlace) return;
    evento.preventDefault();
    irA(enlace.getAttribute("href"));
  });
  document.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const consulta = new URLSearchParams(new FormData(evento.target));
    irA(`${evento.target.getAttribute("action")}?${consulta}`);
  });
}

function irA(direccion) {
  // Repetir la misma dirección no avisa del cambio. Pasa con "Jugar otra vez".
  if (location.hash === `#${direccion}`) dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = direccion;
}

try {
  const motor = await cargarMotor();
  Panel.pedir = async (direccion) => pedir(motor, direccion);
  escucharClics();
  addEventListener("hashchange", () => mostrar(motor, true));
  mostrar(motor, false);
} catch (error) {
  console.error(error);
  document.getElementById("estado").textContent =
    "No se ha podido cargar el detector. Recarga la página o prueba con otro navegador.";
}
