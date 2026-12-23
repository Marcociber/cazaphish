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
  return python.pyimport("cazaphish.web.rutas").responder;
}

function pedir(responder, direccion) {
  const [ruta, consulta = ""] = direccion.split(/\?(.*)/s);
  const respuesta = responder(ruta, consulta);
  const html = respuesta.get(1);
  respuesta.destroy();
  return html;
}

function mostrar(responder) {
  const html = pedir(responder, location.hash.slice(1) || "/");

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
  const responder = await cargarMotor();
  Panel.pedir = async (direccion) => pedir(responder, direccion);
  escucharClics();
  addEventListener("hashchange", () => mostrar(responder));
  mostrar(responder);
} catch (error) {
  console.error(error);
  document.getElementById("estado").textContent =
    "No se ha podido cargar el detector. Recarga la página o prueba con otro navegador.";
}
