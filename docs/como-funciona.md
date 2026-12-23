# Cómo funciona por dentro

Esta guía explica las decisiones del código para que puedas entenderlo, cambiarlo y defenderlo. Léela con los archivos abiertos, en este orden.

```text
texto → dominio.py → detector.py → cli.py → terminal
        limpia y     compara con   muestra el
        trocea       las marcas    resultado
                     ↑         ↑
             parecidos.py   senales.py
             mide parecidos  puntos y explicaciones
```

Cada archivo hace una sola cosa. El detector no imprime nada, así que el panel web de la fase 2 podrá usar la misma función `analizar()`.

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
- `correo` está a una letra de `correos`, y `finance` a una de `binance`. Hay una lista de palabras normales que ignoramos.
- `santander.es` es del Ayuntamiento de Santander, no del banco. Por eso existe el campo `ajenos_legitimos`.

## 4. `senales.py` y `datos/`: lo que se puede ajustar

Los puntos y las explicaciones están juntos en `senales.py`. Las marcas y las listas de palabras están en archivos JSON, así que puedes ampliarlas sin tocar el código.

La lista de extensiones sale de los [datos de Cybercrime Information Center](https://www.cybercrimeinfocenter.org/phishing-activity-in-tlds-may-april-2026). Usamos la proporción de dominios de phishing y no el total: `.com` tiene más phishing que nadie, pero porque es la extensión más grande.

## 5. Los tests

- `test_dominio.py` prueba entradas normales, trucos y entradas rotas.
- `test_parecidos.py` prueba las dos herramientas de comparación por separado.
- `test_detector.py` prueba que caen las imitaciones y, con el mismo peso, que no molestamos a los legítimos.
- `test_cli.py` bloquea la red durante la prueba: si el programa intentara conectarse, el test fallaría.

## Preguntas que te pueden hacer

**¿Por qué no usas machine learning?** Unas reglas claras permiten explicar cada punto de la nota, y no necesitan datos de entrenamiento.

**¿Por qué no visitas la página?** Avisarías al atacante, podrías descargar algo peligroso y la herramienta dejaría de funcionar sin conexión.

**¿En qué se diferencia de VirusTotal?** VirusTotal reúne la opinión de muchos motores de seguridad sobre archivos, webs y dominios. Cazaphish solo estudia el nombre: sabe mucho menos, pero funciona sin conexión, no envía nada a nadie y explica cada punto de la nota.

**¿Cómo lo mejorarías?** Con la [Public Suffix List](https://publicsuffix.org/) completa en lugar de una lista corta de extensiones dobles, con la tabla de caracteres confundibles de Unicode y midiendo los aciertos con una lista real de phishing.
