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
    fondo: python.pyimport("cazaphish.a_fondo"),
    antiguedad: python.pyimport("cazaphish.antiguedad"),
    correo: python.pyimport("cazaphish.correo"),
  };
}

// Hace las dos preguntas del análisis a fondo. index.html solo permite conectarse a unos
// pocos sitios: con los demás, fetch falla y la página dice que no se ha podido saber.
async function preguntar({ detector, fondo, antiguedad, correo }, consulta) {
  const traer = async (url, formato = "*/*") => {
    if (!url) return [antiguedad.SIN_SERVIDOR, ""];
    const r = await fetch(url, {
      headers: { Accept: formato },
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
    return [r.status, await r.text()];
  };
  const fallo = () => [503, ""];
  let resultado;
  try {
    resultado = detector.analizar(new URLSearchParams(consulta).get("dominio"));
  } catch {
    return; // No es un dominio: la página ya lo explica.
  }
  if (fondo.por_que_no(resultado)) return [];
  const { dominio } = resultado;
  return Promise.all([
    traer(antiguedad.LISTA_OFICIAL)
      .then(([, lista]) => traer(antiguedad.direccion(lista, dominio)))
      .catch(fallo),
    traer(correo.direccion(dominio), correo.FORMATO).catch(fallo),
  ]);
}

function pedir({ responder }, direccion, respuestas) {
  const [ruta, consulta = ""] = direccion.split(/\?(.*)/s);
  const respuesta = responder(ruta, consulta, respuestas && (() => respuestas));
  const html = respuesta.get(1);
  respuesta.destroy();
  return html;
}

// "aFondo" es falso al abrir la web: un enlace ajeno no debe lanzar consultas sin que las pidas.
async function mostrar(motor, aFondo) {
  const direccion = location.hash.slice(1) || "/";
  const consulta = direccion.split("?")[1];
  let respuestas;
  if (aFondo && new URLSearchParams(consulta).get("fondo") === "si") {
    document.querySelector("h1").textContent = "Mirando a fondo…";
    respuestas = await preguntar(motor, consulta);
    if (direccion !== location.hash.slice(1)) return; // Has cambiado de página mientras tanto.
  }
  const html = pedir(motor, direccion, respuestas);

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
