// Lo que la página no puede hacer sola: el mar, los colores, los accesos y el reto mientras
// escribes. Sin este archivo, todo lo demás funciona igual.

"use strict";

const Panel = (() => {
  const raiz = document.documentElement;
  const uno = (selector) => document.querySelector(selector);
  const todos = (selector) => [...document.querySelectorAll(selector)];

  // --- Memoria: solo preferencias, nunca lo que analizas ---

  function leer(clave) {
    try {
      return JSON.parse(localStorage.getItem(clave));
    } catch {
      return null; // Memoria bloqueada o dañada: valen los valores de siempre.
    }
  }

  function guardar(clave, valor) {
    try {
      localStorage.setItem(clave, JSON.stringify(valor));
    } catch {
      // Sin memoria, el cambio dura lo que dure la página.
    }
  }

  // --- Colores: la persona elige cinco y estilos.css saca de ahí los demás ---

  const TINTAS = ["lado", "accion", "cielo", "mar", "boya"];
  const BLANCO = "#ffffff";
  const NEGRO = "#000000";
  let elegidas = leer("cazaphish-colores");
  let color = {}; // Los que usa el mar.

  const canales = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

  function mezclar(a, b, parte) {
    const otro = canales(b);
    const suma = canales(a).map((v, i) => Math.round(v + (otro[i] - v) * parte));
    return "#" + suma.map((v) => v.toString(16).padStart(2, "0")).join("");
  }

  // Contraste entre dos colores según las pautas de accesibilidad WCAG: de 1 a 21.
  function contraste(a, b) {
    const [menor, mayor] = [a, b]
      .map((hex) => {
        const [r, g, b] = canales(hex).map((v) =>
          v <= 10 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4,
        );
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      })
      .sort((x, y) => x - y);
    return (mayor + 0.05) / (menor + 0.05);
  }

  const letraSobre = (fondo) =>
    contraste(BLANCO, fondo) >= contraste(NEGRO, fondo) ? BLANCO : NEGRO;

  // Aleja un fondo del color de su letra hasta que se lea bien.
  function legible(fondo, minimo, letra = letraSobre(fondo)) {
    const contrario = letra === BLANCO ? NEGRO : BLANCO;
    while (contraste(fondo, letra) < minimo) fondo = mezclar(fondo, contrario, 0.1);
    return fondo;
  }

  function pintar() {
    raiz.removeAttribute("style"); // Vuelven los colores de estilos.css.
    const base = getComputedStyle(raiz);
    // La memoria del navegador se puede tocar a mano: solo aceptamos colores de verdad.
    const t = Object.fromEntries(
      TINTAS.map((n) => [
        n,
        /^#[0-9a-f]{6}$/.test(elegidas?.[n]) ? elegidas[n] : base.getPropertyValue(`--${n}`).trim(),
      ]),
    );
    for (const campo of todos("[data-tinta]")) campo.value = t[campo.dataset.tinta];
    for (const boton of todos("[data-mezcla]")) {
      boton.ariaPressed = boton.dataset.mezcla === Object.values(t).join(" ");
    }

    color = {
      lado: legible(t.lado, 6),
      accion: legible(t.accion, 5.5),
      cielo: legible(t.cielo, 11),
      mar: legible(t.mar, 6, BLANCO),
      boya: t.boya,
    };
    raiz.style.colorScheme = letraSobre(color.cielo) === BLANCO ? "dark" : "light";
    for (const [nombre, valor] of Object.entries(color)) {
      raiz.style.setProperty(`--${nombre}`, valor);
      raiz.style.setProperty(`--sobre-${nombre}`, letraSobre(valor));
    }
    color.claro = mezclar(color.mar, BLANCO, 0.16);
    color.hondo = mezclar(color.mar, NEGRO, 0.5);
    color.brillo = mezclar(color.boya, BLANCO, 0.4);
  }

  function elegirColores(tintas) {
    elegidas = tintas;
    guardar("cazaphish-colores", tintas);
    pintar();
  }

  // --- El mar: el agua es una fila de muelles y la boya, un peso que cuelga de otro ---

  const PASO = 8; // Píxeles entre un muelle y el siguiente.
  const quieto = matchMedia("(prefers-reduced-motion: reduce)");
  const boya = { y: 0, vy: 0, giro: 0, vgiro: 0, nota: 0 };
  let alturas = [];
  let impulsos = [];
  let burbujas = [];
  let tiempo = 0;
  let anterior = 0;
  let m = null; // Medidas del dibujo en este momento.

  function hundir(nota) {
    const golpe = nota - boya.nota;
    boya.nota = nota;
    if (golpe <= 0) return;
    boya.vy += golpe * 0.035;
    if (m) agitar(m.x, Math.min(golpe * 0.16, 9));
    for (let i = 0; i < golpe / 5; i++) burbujear();
  }

  const notaDeLaPagina = () => Number(uno("#mar")?.dataset.nota ?? 0);

  function burbujear() {
    const azar = Math.random;
    burbujas.push({ x: azar() * 34 - 17, y: 20 + azar() * 30, r: 1.5 + azar() * 3.5 });
  }

  function agitar(x, fuerza) {
    const centro = Math.round(x / PASO);
    for (let i = -4; i <= 4; i++) {
      if (centro + i in impulsos) impulsos[centro + i] += fuerza * Math.exp((-i * i) / 5);
    }
  }

  function ola(x) {
    const vaiven = Math.sin(x * 0.011 + tiempo * 0.9) * 5 + Math.sin(x * 0.023 - tiempo * 1.3) * 2.6;
    return vaiven + (alturas[Math.round(x / PASO)] ?? 0);
  }

  function medir(lienzo) {
    const caja = lienzo.getBoundingClientRect();
    const hueco = uno("#agua").getBoundingClientRect();
    const escala = Math.min(devicePixelRatio, 2);
    const [ancho, alto] = [caja.width, caja.height].map((v) => Math.round(v * escala));
    if (lienzo.width !== ancho || lienzo.height !== alto) {
      Object.assign(lienzo, { width: ancho, height: alto });
      alturas = Array(Math.ceil(caja.width / PASO) + 2).fill(0);
      impulsos = [...alturas];
    }
    m = {
      escala,
      ancho: caja.width,
      alto: caja.height,
      nivel: hueco.top - caja.top + 36,
      x: hueco.left - caja.left + hueco.width * 0.46,
      derecha: hueco.right - caja.left - 10,
      recorrido: Math.max(90, Math.min(hueco.height - 36, 330) - 78),
    };
  }

  function mover() {
    tiempo += 1 / 60;
    // Cada punto del agua tira de sus vecinos y vuelve poco a poco a su sitio.
    impulsos = impulsos.map((v, i) => {
      const h = alturas[i];
      const vecinos = (alturas[i - 1] ?? h) + (alturas[i + 1] ?? h) - 2 * h;
      return (v + vecinos * 0.4 - h * 0.02) * 0.97;
    });
    alturas = alturas.map((h, i) => h + impulsos[i]);

    boya.vy = (boya.vy + ((m.recorrido * boya.nota) / 100 - boya.y) * 0.012) * 0.945;
    boya.y += boya.vy;
    const pendiente = (ola(m.x + 16) - ola(m.x - 16)) / 40;
    boya.vgiro = (boya.vgiro + (pendiente + boya.nota * 0.0012 - boya.giro) * 0.03) * 0.94;
    boya.giro += boya.vgiro;

    if (boya.nota > 25 && Math.random() < 0.035) burbujear();
    for (const b of burbujas) {
      b.y -= 0.4 + b.r * 0.15;
      b.x += Math.sin(tiempo * 3 + b.r * 9) * 0.25;
    }
    burbujas = burbujas.filter((b) => boya.y + b.y > ola(m.x) + 4);
  }

  function degradado(c, [x0, y0, x1, y1], ...tonos) {
    const g = c.createLinearGradient(x0, y0, x1, y1);
    tonos.forEach((tono, i) => g.addColorStop(i / (tonos.length - 1), tono));
    return g;
  }

  const VOLUMEN = ["#00000038", "#ffffff40", "#ffffff00", "#00000030", "#0000006b"];
  const CUERPO = new Path2D(
    "M0-38C22-38 33-20 33 0 33 26 14 40 0 47-14 40-33 26-33 0-33-20-22-38 0-38z",
  );

  function dibujarBoya(c) {
    c.save();
    c.translate(m.x, m.nivel + boya.y + ola(m.x) * Math.max(0.15, 1 - boya.y / 60));
    c.rotate(boya.giro);
    c.strokeStyle = "#ffffff70"; // La cadena.
    c.beginPath();
    c.moveTo(0, 44);
    c.quadraticCurveTo(Math.sin(tiempo) * 10, 90, 4 + Math.sin(tiempo * 0.8) * 8, 140);
    c.stroke();
    c.fillStyle = degradado(c, [-3, 0, 3, 0], "#dfe6ee", "#63707f"); // El mástil y la luz.
    c.fillRect(-2.4, -84, 4.8, 52);
    c.fillStyle = degradado(c, [-5, -92, 4, -80], color.brillo, color.boya);
    c.beginPath();
    c.arc(0, -86, 7, 0, 7);
    c.fill();
    c.clip(CUERPO);
    const franjas = [
      ["#f4f7fa", -40, 92],
      [color.boya, -40, 38],
      ["#14202d", -4, 7],
      [degradado(c, [-33, 0, 33, 0], ...VOLUMEN), -40, 92],
    ];
    for (const [tono, y, alto] of franjas) {
      c.fillStyle = tono;
      c.fillRect(-40, y, 80, alto);
    }
    c.restore();
  }

  function dibujarEscala(c) {
    c.font = '600 13px "Atkinson Next", sans-serif';
    c.textAlign = "right";
    c.textBaseline = "middle";
    const altura = (nota) => m.nivel + 22 + (m.recorrido * nota) / 100;
    for (let nota = 0; nota <= 100; nota += 10) {
      const larga = nota % 50 === 0;
      c.fillStyle = larga ? "#ffffffd9" : "#ffffff80";
      c.fillRect(m.derecha, altura(nota), larga ? -14 : -8, 1.5);
      if (larga) c.fillText(nota, m.derecha - 20, altura(nota));
    }
    const y = altura(Math.max(0, Math.min((boya.y / m.recorrido) * 100, 103)));
    c.fillStyle = color.boya;
    c.fill(new Path2D(`M${m.derecha + 2} ${y}l9-6v12z`));
  }

  function dibujar(lienzo) {
    const c = lienzo.getContext("2d");
    const { ancho, alto, nivel } = m;
    c.setTransform(m.escala, 0, 0, m.escala, 0, 0);
    c.fillStyle = color.cielo;
    c.fillRect(0, 0, ancho, alto);

    const superficie = new Path2D();
    for (let x = 0; x <= ancho + PASO; x += PASO) superficie.lineTo(x, nivel + ola(x));
    const agua = new Path2D(superficie);
    agua.lineTo(ancho + PASO, alto);
    agua.lineTo(0, alto);

    c.save();
    c.translate(0, -9); // Una ola más clara asoma por detrás.
    c.globalAlpha = 0.3;
    c.fillStyle = color.claro;
    c.fill(agua);
    c.restore();
    c.fillStyle = degradado(c, [0, nivel, 0, alto], color.claro, color.mar, color.hondo);
    c.fill(agua);

    dibujarBoya(c);

    c.save();
    c.clip(agua); // Lo que sigue solo se ve bajo el agua: el velo, los rayos y las burbujas.
    const velo = [`${color.claro}1f`, `${color.mar}4d`, `${color.mar}00`];
    c.fillStyle = degradado(c, [0, nivel, 0, alto], ...velo);
    c.fillRect(0, nivel - 20, ancho, alto);
    c.fillStyle = degradado(c, [0, nivel, 0, nivel + 280], "#ffffff20", "#ffffff00");
    for (let i = -2; i <= 2; i++) {
      const x = m.x + i * 90 + Math.sin(tiempo * 0.3 + i) * 22;
      c.fill(new Path2D(`M${x} ${nivel - 12}h26l-76 302h-60z`));
    }
    c.strokeStyle = "#ffffffb0";
    for (const b of burbujas) {
      c.beginPath();
      c.arc(m.x + b.x, nivel + boya.y + b.y, b.r, 0, 7);
      c.stroke();
    }
    c.restore();

    c.strokeStyle = "#ffffffa6";
    c.lineWidth = 2;
    c.stroke(superficie);
    dibujarEscala(c);
  }

  function animar(ahora) {
    requestAnimationFrame(animar);
    const lienzo = uno("#mar");
    if (!lienzo?.clientWidth) return;
    medir(lienzo);
    if (quieto.matches) {
      boya.y = (m.recorrido * boya.nota) / 100;
      burbujas = [];
    } else {
      // Siempre 60 pasos por segundo, vaya como vaya la pantalla de rápida.
      const pasos = Math.min(Math.floor((ahora - anterior) / 16), 4);
      for (let i = 0; i < pasos; i++) mover();
      if (pasos) anterior = ahora;
    }
    dibujar(lienzo);
  }

  // --- Accesos del inicio ---

  function mostrarAccesos() {
    const elegidos = leer("cazaphish-accesos");
    for (const tarjeta of todos("[data-acceso]")) {
      const { acceso } = tarjeta.dataset;
      if (Array.isArray(elegidos)) tarjeta.hidden = !elegidos.includes(acceso);
      uno(`#elegir [value="${acceso}"]`).checked = !tarjeta.hidden;
    }
    uno("#elegir")?.removeAttribute("hidden");
  }

  // --- El reto, mientras escribes ---

  let espera = 0;

  async function consultar(formulario) {
    const consulta = new URLSearchParams(new FormData(formulario)).toString();
    const html = await Panel.pedir(`${formulario.getAttribute("action")}?${consulta}`);
    // Si has seguido escribiendo o has cambiado de página, esta respuesta ya no sirve.
    const actual = new URLSearchParams(new FormData(formulario)).toString();
    if (actual !== consulta || !formulario.isConnected) return;
    const nueva = new DOMParser().parseFromString(html, "text/html"); // No ejecuta nada.
    for (const lugar of ["h1", "#fallo", "#resto"]) {
      uno(lugar).replaceChildren(...nueva.querySelector(lugar).childNodes);
    }
    uno("#mar").dataset.nota = nueva.querySelector("#mar").dataset.nota;
    hundir(notaDeLaPagina());
  }

  // --- Respuesta al ratón, al dedo y al teclado ---

  // Marca en el dominio las palabras que provocan el motivo señalado.
  function senalar(motivo) {
    if (!globalThis.Highlight) return; // Navegadores antiguos.
    const palabras = motivo?.dataset.foco.split(" ").filter(Boolean) ?? [];
    const tramos = todos(".anatomia label").flatMap(({ firstChild: texto }) =>
      palabras
        .filter((palabra) => texto.data.includes(palabra))
        .map((palabra) => {
          const inicio = texto.data.indexOf(palabra);
          return new StaticRange({
            startContainer: texto,
            startOffset: inicio,
            endContainer: texto,
            endOffset: inicio + palabra.length,
          });
        }),
    );
    CSS.highlights.set("foco", new Highlight(...tramos));
  }

  function asomarse({ target }) {
    hundir(Number(target.closest?.("a[data-nota], li[data-nota]")?.dataset.nota ?? notaDeLaPagina()));
    senalar(target.closest?.("[data-foco]"));
  }
  document.addEventListener("pointerover", asomarse);
  document.addEventListener("focusin", asomarse);

  document.addEventListener("pointermove", ({ target, clientX, clientY, movementY }) => {
    const viva = target.closest?.(".viva");
    if (viva) {
      const caja = viva.getBoundingClientRect();
      viva.style.setProperty("--x", `${clientX - caja.left}px`);
      viva.style.setProperty("--y", `${clientY - caja.top}px`);
    }
    tocarAgua(target, clientX, clientY, Math.max(-3, Math.min(movementY * 0.3, 3)));
  });
  document.addEventListener("pointerdown", ({ target, clientX, clientY }) => {
    if (tocarAgua(target, clientX, clientY, 8) && Math.abs(clientX - m.x) < 45) boya.vy += 7;
  });

  function tocarAgua(target, x, y, fuerza) {
    if (!m || target.closest?.(".mar") === null || target.closest?.(".tarjeta")) return false;
    const caja = uno("#mar").getBoundingClientRect();
    if (y - caja.top < m.nivel - 40) return false;
    agitar(x - caja.left, fuerza);
    return true;
  }

  document.addEventListener("input", ({ target }) => {
    if (target.dataset.tinta) {
      const tintas = todos("[data-tinta]").map((campo) => [campo.dataset.tinta, campo.value]);
      elegirColores(Object.fromEntries(tintas));
    } else if (target.closest("#elegir")) {
      guardar("cazaphish-accesos", todos("#elegir :checked").map((casilla) => casilla.value));
      mostrarAccesos();
    } else if (target.form?.matches("[data-vivo]")) {
      clearTimeout(espera);
      espera = setTimeout(consultar, 180, target.form);
    }
  });
  document.addEventListener("click", ({ target }) => {
    const mezcla = target.closest("[data-mezcla]")?.dataset.mezcla;
    if (mezcla === undefined) return;
    const valores = mezcla.split(" ");
    elegirColores(mezcla && Object.fromEntries(TINTAS.map((nombre, i) => [nombre, valores[i]])));
  });

  // --- Arranque ---

  function preparar() {
    pintar();
    mostrarAccesos();
    hundir(notaDeLaPagina());
  }

  pintar(); // Antes de que se vea la página, para que no parpadee con otros colores.
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", pintar);
  document.addEventListener("DOMContentLoaded", () => {
    preparar();
    requestAnimationFrame(animar);
  });

  return {
    preparar,
    // La versión pública cambia esta función: allí no hay servidor al que preguntar.
    pedir: async (direccion) => (await fetch(direccion)).text(),
  };
})();
