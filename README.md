# 🎣 Cazaphish

Un detector de dominios que imitan a marcas conocidas y que, además, **te enseña a reconocerlos**. Le das un dominio y te devuelve una nota de 0 a 100, con cada motivo explicado en palabras sencillas: qué es, por qué es sospechoso y cómo protegerte.

```text
$ cazaphish analizar dgt-multa-pago.example

dgt-multa-pago.example
  [██████████████░░░░░░] 70/100  MUY SOSPECHOSO

  +45  Marca acompañada de otras palabras
       Une «dgt» a otras palabras: «dgt-multa-pago». Marca: DGT.
       Qué es: Une el nombre de la marca a otras palabras con guiones.
       Por qué: Parece un servicio oficial, pero las marcas suelen usar
       secciones de su propia web.
       Protégete: Entra en la web oficial y busca ese servicio desde ahí.
  ...
```

También tiene un panel web con dos juegos y un informe para guardar en PDF:

![El panel web analizando un dominio que coloca la marca Santander en el subdominio](docs/captura-web.png)

## Instalación en 3 pasos

Funciona en Windows, macOS y Linux. No necesita Docker, claves API ni bases de datos.

**1. Instala [Python](https://www.python.org/downloads/) 3.11 o superior y [Git](https://git-scm.com/downloads).** En Windows, marca «Add Python to PATH» al instalar Python.

**2. Instala pipx**, que mantiene cada herramienta separada del resto de tu sistema:

| Sistema | Comandos |
|---|---|
| Windows | `py -m pip install --user pipx` y después `py -m pipx ensurepath` |
| macOS | `brew install pipx` y después `pipx ensurepath` |
| Ubuntu o Debian | `sudo apt install pipx` y después `pipx ensurepath` |

**3. Abre una terminal nueva e instala Cazaphish:**

```bash
pipx install git+https://github.com/Marcociber/cazaphish
```

Para comprobar que funciona: `cazaphish demo`. Para desinstalarlo: `pipx uninstall cazaphish`.

### Probarlo sin instalar nada

Abre **[marcociber.github.io/cazaphish](https://marcociber.github.io/cazaphish/)**. Es el mismo programa de Python, ejecutado dentro de tu navegador. La primera vez descarga unos 13 MB. Lo que analizas no sale de tu navegador, salvo que pulses «Mirar más a fondo».

Para tocar el código sin instalar nada, usa [Codespaces](https://codespaces.new/Marcociber/cazaphish).

## Uso

```bash
cazaphish web                                 # abre el panel en tu navegador
cazaphish demo                                # ejemplos ficticios, sin internet
cazaphish analizar paypa1.example             # un dominio
cazaphish analizar https://ejemplo.com/ruta   # también vale una URL
cazaphish analizar uno.com dos.com            # o varios a la vez
cazaphish analizar --a-fondo ejemplo.com      # además, mira su antigüedad y su correo
cazaphish vigilar                             # busca sospechosos en certificados nuevos
cazaphish vistos                              # los que ha ido guardando
```

| Nota | Resultado |
|---|---|
| 60 a 100 | Muy sospechoso |
| 30 a 59 | Sospechoso |
| 0 a 29 | Sin señales claras |

### Mirar más a fondo

Muchas webs de phishing usan un dominio registrado hace pocos días. Con `--a-fondo`, o con el botón «Mirar más a fondo» del panel, Cazaphish hace dos preguntas por internet:

1. Al registro oficial de la extensión, cuándo se creó el dominio y con qué empresa.
2. Al DNS de Cloudflare, si el dominio existe y tiene servidor de correo.

- **Es opcional.** Si no lo pides, no se consulta nada.
- **Qué se envía.** Solo el dominio registrado: de `https://ana.malo.com/pago?correo=…` sale `malo.com`. Los dos ven también tu dirección IP; Cloudflare [dice borrar sus registros en 25 horas](https://developers.cloudflare.com/1.1.1.1/privacy/public-dns-resolver/). La página sospechosa no se visita.
- **No siempre se puede saber.** Extensiones como `.es`, `.de`, `.it` o `.io` no publican su antigüedad por esta vía (RDAP). En alojamientos gratuitos no se pregunta, porque la fecha sería la de la plataforma.
- **La versión pública llega a menos sitios:** la antigüedad solo la consulta en los registros de `.com`, `.net`, `.org`, `.online`, `.top`, `.app`, `.shop` y otras extensiones de esas mismas empresas.

### Vigilar certificados en vivo

Para que una web muestre el candado, alguien tiene que emitirle un certificado, y casi todos quedan apuntados en registros públicos ([Certificate Transparency](https://certificate.transparency.dev/)). `cazaphish vigilar` lee esos registros y te avisa cuando aparece un dominio que imita a una marca, normalmente a los pocos segundos.

```text
$ cazaphish vigilar

  17:32:05  dgt-multa-pago[.]example
            [██████████████░░░░░░] 70/100  MUY SOSPECHOSO
            DGT. Marca acompañada de otras palabras
```

| Opción | Para qué sirve |
|---|---|
| `--demo` | Prueba con dominios inventados, sin internet |
| `--minutos 30` | Cuánto tiempo vigila. Por defecto, 10 |
| `--nota 45` | Nota mínima para avisar. Por defecto, 60 |

Los dominios salen como `ejemplo[.]com` para que nadie los abra sin querer. **No los visites.** Para ver la explicación completa, pega uno tal cual en `cazaphish analizar`.

Los sospechosos se guardan solo en tu ordenador. `cazaphish vistos --borrar` elimina el historial.

### El panel web

- **Analizar:** lo mismo que en la terminal, con el dueño del dominio destacado.
- **Recién vistos:** los sospechosos que ha encontrado `cazaphish vigilar`. Necesita el programa instalado.
- **¿Real o phishing?:** seis enlaces por partida, con la explicación después de cada respuesta.
- **Engaña a Cazaphish:** inventas un dominio falso y te dice qué te ha delatado, o descubres un punto ciego.
- **Informe:** el resultado, los datos del incidente para completar a mano y qué hacer. Se guarda en PDF desde el propio navegador.
- **Colores y accesos:** compón los colores del panel y elige qué accesos quieres en el inicio.

Los juegos usan marcas inventadas y la extensión `.example`, que nadie puede registrar.

Con `cazaphish web`, el panel solo es accesible desde tu ordenador (127.0.0.1), no carga nada de otras webs y no guarda lo que analizas. Solo se conecta a internet si pulsas «Mirar más a fondo». Tu navegador sí puede guardar las direcciones en su historial.

## Qué detecta

| Señal | Ejemplo | Puntos |
|---|---|---|
| Caracteres que se hacen pasar por otros | `paypa1`, `rnicrosoft`, `аmazon` con а cirílica | 60 |
| Nombre casi idéntico | `netfliix` | 55 |
| Marca en el subdominio | `santander.otra-web.example` | 50 |
| Marca con otra extensión | `caixabank.example` | 50 |
| Marca con otras palabras | `bbva-login.example` | 45 |
| Marca dentro de otra palabra | `minetflixgratis.example` | 35 |

De esa tabla solo cuenta la señal más fuerte. Después suma el contexto: palabras gancho (15 o 25), alfabetos mezclados (15), extensión con mucho phishing (10), alojamiento gratuito (10) y dirección enrevesada (5). Si miras más a fondo, también un dominio de menos de un mes (30) o de menos de tres (15), y uno sin correo (10). Si no se parece a ninguna marca, la nota no pasa de 40.

## Límites

- **Es una pista, no una prueba.** «Sospechoso» no significa que la web sea peligrosa. Una tienda llamada `santanderina.example` da 35 puntos sin haber hecho nada malo.
- **Un 0 tampoco garantiza nada.** Una web de phishing puede usar un nombre que no se parezca a ninguna marca, o estar en una web legítima pirateada.
- **En alojamientos gratuitos, el azar es otra pista.** Un nombre como `x7k2p-9f3qz.pages.dev` suma 20 puntos, porque parece inventado por un programa. Las vistas previas que crea Vercel para sus clientes pueden saltar también.
- **Solo conoce las marcas y los dominios oficiales de su lista.** Un dominio oficial que falte, como el de otro país, saldrá como sospechoso.
- **Solo mira el nombre y, si lo pides, su antigüedad y su correo.** No visita la página. Solo se conectan a internet `vigilar`, a los registros públicos de certificados, y el análisis a fondo, al registro de cada extensión y al DNS de Cloudflare.
- **Nuevo no significa malo.** Una tienda honrada recién abierta saldrá como sospechosa si miras a fondo. Y un dominio antiguo no resta puntos, porque también se piratean webs con historia.
- **`vigilar` no lo ve todo.** Lee los registros de un solo operador, y cada certificado se apunta solo en algunos. Si tu conexión no da abasto, se salta una parte y te lo dice.
- **`vigilar` gasta datos:** alrededor de 1 GB por hora. Cuidado si usas el móvil para conectarte.
- **`vigilar` se fía del registro.** Usa HTTPS, pero no comprueba la firma criptográfica de lo que recibe.
- Los puntos son criterio propio, no el resultado de un estudio.

## Añadir una marca

Edita [`marcas.json`](src/cazaphish/datos/marcas.json) y añade una línea:

```json
{"nombre": "Mi Banco", "nombres_clave": ["mibanco"], "oficiales": ["mibanco.es"]}
```

Pon primero la web principal: es la que se recomienda al usuario. Si el nombre se parece a una palabra corriente, como `abanca` a `banca`, añade esa palabra a `palabras_normales` en [`listas.json`](src/cazaphish/datos/listas.json). Por eso faltan marcas como Booking u Orange: su nombre es una palabra que usa mucha gente.

## Para desarrollar

```bash
git clone https://github.com/Marcociber/cazaphish
cd cazaphish
python -m venv .venv
source .venv/bin/activate      # en Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

Para ver la versión pública en tu ordenador (hace falta [Node](https://nodejs.org/)):

```bash
npm ci --prefix pagina --ignore-scripts
python pagina/construir.py
python -m http.server --bind 127.0.0.1 --directory _site
```

En [Cómo funciona por dentro](docs/como-funciona.md) está el código explicado paso a paso.

La letra es [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/), con su [licencia OFL](src/cazaphish/web/estaticos/atkinson-licencia.txt). Está pensada para que no se confundan el 1, la l y la I.

## Próximas fases

- [x] Detector, comandos y tests
- [x] Panel web local, minijuego «¿Real o phishing?», modo reto «Engaña a Cazaphish» e informe para imprimir o guardar en PDF
- [x] Lectura de certificados nuevos en la terminal (Certificate Transparency)
- [x] Página «Recién vistos» en el panel web
- [x] Antigüedad y correo del dominio, como análisis a fondo opcional
- [ ] Alertas opcionales por Telegram
