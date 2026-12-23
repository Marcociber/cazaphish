# Cómo funciona por dentro

Esta guía explica las decisiones del código para que puedas entenderlo, cambiarlo y defenderlo. Léela con los archivos abiertos, en este orden.

```text
                                    ┌→ cli.py → terminal
texto → dominio.py → detector.py ───┤
        limpia y     compara con    └→ web/ → navegador
        trocea       las marcas
                     ↑         ↑
             parecidos.py   senales.py
             mide parecidos  puntos y explicaciones
```

El comando `vigilar` añade otra entrada al mismo detector:

```text
Internet → registros.py → certificados.py → vigilante.py → detector.py → historial.py
           descarga       saca los          descarta                     guarda los
           bloques        dominios          repetidos                    sospechosos
```

Cada archivo hace una sola cosa. El detector no imprime nada: la terminal y la web llaman a la misma función `analizar()`, así que siempre dan la misma nota.

## 1. `dominio.py`: limpiar la entrada

El dominio que analizamos puede haberlo escrito un atacante, así que lo tratamos como texto no fiable.

- **¿Qué host visitaría el navegador?** En `https://santander.com@malo.example`, lo que va antes de la `@` es un nombre de usuario. El sitio real es `malo.example`.
- **La barra invertida.** Los navegadores leen `\` como `/`, pero Python no. Si no la cambiáramos, un atacante podría hacer que analizásemos un dominio distinto del que se abre.
- **Punycode.** Internet solo admite letras ASCII en los dominios, así que `españa.example` viaja como `xn--espaa-rta.example`. Lo descodificamos para comparar lo que ve la persona.
- **Lista de permitidos.** Solo aceptamos letras, números, tildes y guiones. Es más seguro que intentar enumerar todo lo prohibido, y evita que un carácter de control cambie lo que se ve en la terminal.

Después troceamos: en `www.mi-banco.com.es`, el nombre principal es `mi-banco` y la extensión es `com.es`. El nombre principal, junto con la extensión, es lo que alguien ha registrado. Lo que va delante lo elige libremente su dueño.

## 2. `parecidos.py`: medir parecidos

**Esqueleto.** Convierte cada letra en «cómo se ve». `paypa1`, `páypal` y `pаypal` con а cirílica acaban en el mismo texto, `paypal` incluido. Si dos esqueletos coinciden pero los textos no, alguien ha cambiado letras por otras parecidas.

**Distancia de Damerau-Levenshtein.** Cuenta las erratas entre dos palabras. De `google` a `gogle` hay 1. Construye una tabla en la que cada casilla responde a «¿cuánto cuesta convertir este principio de A en este principio de B?», usando las casillas ya resueltas. Es un ejemplo clásico de programación dinámica.

## 3. `detector.py`: decidir

1. **¿Es oficial?** Si lo es, la nota es 0. Comprobamos que termine en `.paypal.com`, con el punto. Sin él, `falsopaypal.com` pasaría por oficial.
2. **¿Imita a una marca?** Partimos cada etiqueta por los guiones y comparamos los trozos con todas las marcas. Nos quedamos solo con la señal más fuerte, para no sumar varias veces el mismo hecho.
3. **¿Qué dice el contexto?** Sumamos palabras gancho, extensión y otras pistas.
4. **Límites.** El máximo es 100, o 40 si no hay ninguna marca, porque sin imitación solo tenemos indicios.

### Cómo evitamos falsos positivos

- `pineapple` contiene `apple`. Con las marcas de menos de 6 letras no buscamos erratas, y solo las aceptamos pegadas a otra palabra si esa palabra es un gancho, como en `loginbbva`.
- `correo` está a una letra de `correos`, y `finance` a una de `binance` y `banca` a una de `abanca`. Hay una lista de palabras normales que ignoramos.
- `globalcloud` acaba en `lcloud`, que se ve casi igual que `icloud`. Como «cloud» es una palabra corriente, solo sospechamos si la «i» está cambiada por un número o un carácter raro, o si lo demás es un gancho, como en `lcloudlogin`.
- `resplendent-souffle-d9c72f.netlify.app` es un nombre normal: Netlify añade un código a cada web. Por eso solo hablamos de nombres al azar si hay dos partes raras o más.
- `santander.es` es del Ayuntamiento de Santander, no del banco. Por eso existe el campo `ajenos_legitimos`.

### Nombres al azar en alojamientos gratuitos

En pages.dev o Vercel, publicar es gratis y se hace con un programa, así que quien monta phishing en cadena usa nombres como `izld0v-gyd-jv5x`. Buscamos partes con un número seguido de una letra, o con siete cifras seguidas.

Lo medimos el 23 de diciembre de 2026. De 179 webs de phishing alojadas gratis (lista de OpenPhish), avisábamos en 33 y ahora en 83. De 637 webs honradas de esos alojamientos, sacadas del catálogo de npm, avisábamos en 3 y ahora en 5: las dos nuevas son vistas previas de Vercel. La regla se ajustó con esos mismos datos, así que en otros días puede acertar menos.

**Lo que no ve.** Otros 58 usaban palabras inventadas que se pueden pronunciar, como `zavmari-kavdani-mavzelo`. Se podrían detectar porque repiten letras raras, pero la regla castigaría también a idiomas como el euskera o el croata.

## 4. `senales.py` y `datos/`: lo que se puede ajustar

Los puntos y las explicaciones están juntos en `senales.py`. Las marcas y las listas de palabras están en archivos JSON, así que puedes ampliarlas sin tocar el código.

La lista de extensiones sale de los [datos de Cybercrime Information Center](https://www.cybercrimeinfocenter.org/phishing-activity-in-tlds-may-april-2026). Usamos la proporción de dominios de phishing y no el total: `.com` tiene más phishing que nadie, pero porque es la extensión más grande.

## 5. `web/`: el panel

Usa el servidor que ya trae Python. No es para publicar en Internet, sino para una persona en su propio ordenador. Está dividido en cinco archivos:

- `servidor.py` recibe la petición de la red y envía la respuesta.
- `rutas.py` decide qué página toca. No usa la red.
- `paginas.py` convierte los datos en HTML.
- `pagina_vistos.py` es la página «Recién vistos». El historial lo lee `servidor.py`, porque la versión pública no puede: allí esa página explica cómo instalar el programa.
- `html.py` escapa los datos.

**Dos defensas contra la inyección de código (XSS).** Si alguien analiza `<script>…`, hay que mostrar ese texto y no ejecutarlo.

1. `componer()` escapa todos los datos salvo que ya sean HTML nuestro. Un olvido deja el texto feo, pero no abre un agujero.
2. La cabecera `Content-Security-Policy` solo deja ejecutar `panel.js`, que es nuestro. Si fallase la primera defensa, el navegador tampoco ejecutaría lo que se colase en la página. Por eso no hay ningún estilo ni script escrito dentro del HTML.

**El JavaScript (`estaticos/panel.js`).** Solo añade lo que el HTML no puede hacer. Sin él, la web sigue funcionando.

- **El agua es una fila de muelles.** Cada punto tira de sus vecinos y vuelve poco a poco a su sitio. Al empujar uno, el movimiento se contagia y aparece una ola. La boya cuelga de otro muelle cuyo punto de reposo es la nota, así que se pasa un poco, rebota y se queda ahí.
- **Se eligen cinco colores y los demás se calculan.** `estilos.css` los mezcla con `color-mix()`. `panel.js` mide el contraste con la fórmula de accesibilidad WCAG y, si un texto no se leyera, aclara u oscurece el fondo lo justo.
- **El reto responde mientras escribes.** Pide la página normal del reto y cambia solo el titular y el resultado. No hay una segunda forma de calcular la nota.
- **Los motivos señalan su palabra.** Cada motivo lleva las palabras que lo provocan en `data-foco`. Al pasar el ratón, se marcan en el dominio.
- **Memoria.** En el navegador solo se guardan los colores y los accesos que eliges, nunca lo que analizas.

**DNS rebinding.** Escuchar en `127.0.0.1` impide entrar desde otro ordenador, pero una web maliciosa abierta en tu navegador puede hacer que su dominio apunte a `127.0.0.1` y leer lo que responda tu programa. La delata la cabecera `Host`, que lleva el nombre de esa web. Solo aceptamos `localhost`, `127.0.0.1` y, en Codespaces, su enlace.

**Sin sesiones.** El estado de la partida va en la dirección: `semilla`, `ronda` y `aciertos`. Se pueden hacer trampas, pero es un juego local. A cambio, no hay cookies ni datos que proteger. Los números se acotan, porque cualquiera puede cambiarlos.

### La versión pública (`pagina/`)

GitHub Pages solo sirve archivos: no puede ejecutar Python. La solución es [Pyodide](https://pyodide.org/), que es Python compilado para funcionar dentro del navegador.

`app.js` carga Pyodide y el código de `src/cazaphish`, y llama a la misma función de `rutas.py` que usa el servidor local. Así hay un solo motor y las dos versiones dan siempre la misma nota.

- **Privacidad.** La dirección va detrás de una almohadilla: `#/?dominio=…`. Los navegadores no envían esa parte por la red, así que GitHub no recibe lo que analizas. Si pulsas «Mirar más a fondo», el dominio sí llega al registro de su extensión y a Cloudflare.
- **Seguridad.** La política solo deja conectarse a la lista de IANA, al DNS de Cloudflare y a seis registros que hemos comprobado. Permite solo el JavaScript de nuestra propia página y Pyodide, y no el que alguien pudiera colar en un texto. Pyodide se sirve desde el mismo sitio, con la versión fijada y su huella comprobada, para no depender de otra web.

## 6. `juego.py`: los dos juegos

Las rondas están en `datos/juego.json`. El reto llama a `analizar()` con las marcas ficticias en lugar de las reales.

Usamos marcas inventadas y `.example` para que nadie termine la partida con un dominio listo para engañar a gente de verdad.

## 7. Vigilar certificados

**Certificate Transparency.** Las autoridades que emiten certificados los apuntan en registros públicos, y navegadores como Chrome o Safari rechazan los que no estén apuntados. Así cualquiera puede detectar un certificado emitido por error. A nosotros nos sirve para ver dominios nuevos casi en el momento en que se preparan.

### `registros.py`: la red

- **Bloques.** Un registro es una lista a la que solo se puede añadir. Se publica en archivos de 256 certificados. Un archivo pequeño, el `checkpoint`, dice cuántos hay. Lo consultamos cada 5 segundos y descargamos los bloques nuevos.
- **Qué registro leer.** Los registros se abren y se cierran varias veces al año. Por eso leemos la lista oficial al arrancar en lugar de escribir direcciones fijas. Cada registro se divide por fecha de caducidad, así que hay que leer varias partes a la vez.
- **Defensas.** Solo HTTPS, sin redirecciones y con un tamaño máximo. El tope se aplica también al descomprimir, porque un archivo de pocos KB puede ocupar varios GB una vez abierto (bomba de compresión).

### `certificados.py`: leer bytes

Un certificado está en DER, un formato binario donde cada dato lleva delante su tipo y su longitud. Lo recorremos hasta la extensión «nombres alternativos», que es la lista de dominios.

Quien pide el certificado controla parte de esos bytes. `_Lector` comprueba cada longitud antes de leer, de modo que un dato falso da un error controlado. Un certificado roto se descarta sin perder los demás.

### `vigilante.py`: unir las piezas

- **Repetidos.** El mismo dominio llega muchas veces, porque se publica un aviso previo (precertificado) y luego el certificado. Recordamos los últimos 200.000 nombres, con tope para no llenar la memoria.
- **Un aviso por dueño.** Una empresa puede tener cientos de subdominios. Avisamos una vez por cada dueño y marca.
- **Si no da abasto**, salta a lo más nuevo y cuenta lo que se ha perdido. Es mejor que ir cada vez más atrasado.

### `historial.py`: guardar

Es un archivo SQLite, que ya viene con Python. Los datos van siempre separados de la orden SQL, con `?`, para que un dominio no pueda colar órdenes (inyección SQL).

## 8. Mirar más a fondo

```text
                        ┌→ antiguedad.py → ¿cuándo se registró?
resultado → a_fondo.py ─┤                                       → resultado con más datos
                        └→ correo.py     → ¿tiene correo?
```

`a_fondo.py` decide si merece la pena preguntar y junta las dos respuestas. Cada uno de los otros dos sabe a qué dirección preguntar y cómo entender lo que responden. La consulta la hace `registros.py`.

### `antiguedad.py`

**RDAP.** Cada extensión tiene un registro que apunta quién vende cada dominio y cuándo. RDAP es la forma común de preguntarle, y responde en JSON. IANA publica la lista de qué servidor lleva cada extensión, así que no hay direcciones escritas en el código.

**Por qué funciona.** Los dominios de phishing se bloquean pronto, así que quien los usa tiene que estrenar otros. Lo medimos el 23 de diciembre de 2026 con la lista pública de OpenPhish: de 96 dominios propios, el nombre solo delataba 9; con la antigüedad, 29. Es una muestra pequeña y de un solo día. No sirve con los alojamientos gratuitos, que eran 179 de los 276 dominios de la lista.

### `correo.py`

**Registros MX.** El DNS no solo dice en qué servidor está una web: los registros MX dicen cuál recibe el correo del dominio. De esos 96 dominios, 65 no tenían ninguno. En un grupo de comparación de 100 webs honradas, casi todas pequeñas y de programadores, eran 18.

**Por qué solo 10 puntos.** Con 15 avisaría en 3 dominios de phishing más, pero también en 4 honrados del grupo de comparación, donde ahora no avisa en ninguno. No compensa. Sirve para reforzar otras señales.

### Decisiones

- **Estos tres archivos no usan la red.** `a_fondo.py` recibe `preguntar`, una función que hace la consulta. El programa instalado le pasa la de `registros.py`, y la versión pública, las respuestas que ha pedido antes el navegador. En los tests le pasamos una falsa.
- **Se pregunta a Cloudflare y no al propio dominio.** Así su dueño no ve tu dirección IP.
- **Se envía lo mínimo.** Solo el dominio registrado, sin subdominios ni ruta: un enlace de phishing puede llevar dentro el correo de la víctima.
- **Si falla, se dice.** No saber la fecha no suma ni resta. Tratar un fallo como buena señal sería peligroso.
- **30 puntos con menos de un mes.** Es justo lo que hace falta para llegar a «Sospechoso». Sin imitar a una marca nunca llega a «Muy sospechoso», porque el tope es 40.
- **Nadie puede preguntar por ti.** Otra web podría enlazar a tu panel para lanzar consultas. El navegador lo delata en la cabecera `Sec-Fetch-Site`, y entonces no se pregunta. La versión pública tampoco pregunta al abrir un enlace: hay que pulsar el botón.

## 9. Los tests

- `test_dominio.py` prueba entradas normales, trucos y entradas rotas.
- `test_parecidos.py` prueba las dos herramientas de comparación por separado.
- `test_detector.py` prueba que caen las imitaciones y, con el mismo peso, que no molestamos a los legítimos.
- `test_cli.py` bloquea la red durante la prueba: si el programa intentara conectarse, el test fallaría.
- `test_certificados.py` fabrica certificados mínimos y los estropea al azar miles de veces: solo se admite un error controlado.
- `test_registros.py` prueba respuestas raras, enormes o cortadas, sin conectarse.
- `test_antiguedad.py` y `test_correo.py` prueban qué se envía, los puntos y las respuestas rotas, sin conectarse.
- `test_a_fondo.py` prueba el recorrido completo con un Internet falso.
- `test_vigilante.py` usa un registro falso para simular cortes, atrasos y bloques dañados.
- `test_historial.py` guarda, lee y borra en una carpeta temporal.
- `test_juego.py` comprueba que el detector está de acuerdo con la solución de cada ronda.
- `test_web.py` arranca el servidor de verdad y le lanza ataques: código en el dominio, `Host` falsos y números manipulados.

## Preguntas que te pueden hacer

**¿Por qué no usas machine learning?** Unas reglas claras permiten explicar cada punto de la nota, y no necesitan datos de entrenamiento.

**¿Por qué no visitas la página?** Avisarías al atacante, podrías descargar algo peligroso y la herramienta dejaría de funcionar sin conexión.

**¿En qué se diferencia de VirusTotal?** VirusTotal reúne la opinión de muchos motores de seguridad sobre archivos, webs y dominios. Cazaphish estudia el nombre y, si lo pides, su antigüedad y su correo: sabe mucho menos, pero funciona sin conexión, no envía nada si no se lo pides y explica cada punto de la nota.

**¿Por qué no usas Kafka para el streaming?** Kafka reparte muchos mensajes entre muchos programas. Aquí hay uno solo, y el propio registro ya guarda los datos en orden: si paramos, basta con recordar por qué bloque íbamos.

**¿Por qué lees tú el certificado en vez de usar una biblioteca?** Solo necesitamos un campo, y así se instala sin dependencias. Para validar firmas o cadenas de confianza sí usaría `cryptography`: eso no se debe programar a mano.

**¿Por qué no usas Flask o Django?** Son cuatro páginas para un solo usuario. Python ya trae lo necesario, y cada dependencia es algo más que instalar y vigilar. Si hubiera que publicarla en Internet, sí usaría uno.

**¿Cómo lo mejorarías?** Con la [Public Suffix List](https://publicsuffix.org/) completa en lugar de una lista corta de extensiones dobles, con la tabla de caracteres confundibles de Unicode y midiendo los aciertos con una lista real de phishing.
