"""El catálogo de señales: cuántos puntos suma cada una y cómo se explica.

Los puntos son una decisión nuestra, no una medida científica. Están todos aquí para
que sea fácil verlos, discutirlos y cambiarlos.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Senal:
    titulo: str
    puntos: int
    que_es: str
    por_que: str
    como_protegerse: str


# Señales de imitación: solo cuenta la más fuerte de todas.
IMITACION = {
    "caracteres_parecidos": Senal(
        "Caracteres que se hacen pasar por otros",
        60,
        "Cambia letras por otras casi iguales: un 1 por una l, o una а rusa por una a.",
        "A simple vista se lee el nombre de la marca, pero para Internet es otro dominio.",
        "No te fíes de la vista: escribe tú la dirección o usa tus favoritos.",
    ),
    "erratas": Senal(
        "Nombre casi idéntico al de una marca",
        55,
        "Se diferencia de la marca en una o dos letras de más, de menos o cambiadas.",
        "Aprovecha que leemos las palabras de un vistazo y que nos equivocamos al teclear.",
        "Lee el dominio letra a letra antes de escribir una contraseña.",
    ),
    "marca_en_subdominio": Senal(
        "Marca colocada en el subdominio",
        50,
        "El nombre de la marca va delante, pero el dueño del dominio es otro.",
        "En el móvil solo se ve el principio de la dirección, justo donde está la marca.",
        "El dueño es lo que va justo antes de la extensión (.com, .es). Empieza por ahí.",
    ),
    "otra_extension": Senal(
        "Nombre de marca con otra extensión",
        50,
        "Se llama igual que la marca, pero no está entre los dominios oficiales que conocemos.",
        "Cualquiera puede registrar el mismo nombre con una extensión que la marca no compró.",
        "Busca la web oficial por tu cuenta y compara la extensión.",
    ),
    "marca_con_anadidos": Senal(
        "Marca acompañada de otras palabras",
        45,
        "Une el nombre de la marca a otras palabras con guiones.",
        "Parece un servicio oficial, pero las marcas suelen usar secciones de su propia web.",
        "Entra en la web oficial y busca ese servicio desde ahí.",
    ),
    "marca_incrustada": Senal(
        "Marca dentro de otra palabra",
        35,
        "El nombre de la marca aparece pegado a más texto.",
        "Puede ser una imitación, aunque también una coincidencia: es la señal más débil.",
        "Comprueba quién está detrás de la web antes de darle datos.",
    ),
}

# Señales de contexto: se suman a la de imitación.
CONTEXTO = {
    "palabras_gancho": Senal(
        "Palabras gancho",
        15,
        "Usa palabras como login, pago, multa o verificar.",
        "Buscan que actúes con prisa o que veas normal que te pidan la contraseña.",
        "Si te meten prisa, para. Entra en la web oficial sin usar el enlace.",
    ),
    "alfabetos_mezclados": Senal(
        "Alfabetos mezclados",
        15,
        "Una misma palabra combina letras de alfabetos distintos.",
        "Casi ningún nombre legítimo lo necesita, y sirve para camuflar imitaciones.",
        "Copia la dirección y mira si aparece como xn--: así se ven esos caracteres.",
    ),
    "extension_abusada": Senal(
        "Extensión con mucho phishing",
        10,
        "Su extensión tiene una proporción alta de dominios usados para phishing.",
        "Suelen ser baratas y fáciles de registrar en grandes cantidades.",
        "La extensión sola no prueba nada: súmala al resto de señales.",
    ),
    "alojamiento_gratuito": Senal(
        "Alojamiento gratuito",
        10,
        "La página está en un servicio donde cualquiera publica gratis.",
        "La plataforma es de fiar, pero no responde de lo que sube cada usuario.",
        "Un banco o una empresa grande no te pedirá datos desde un alojamiento así.",
    ),
    "nombre_al_azar": Senal(  # Solo en alojamientos gratuitos: con esa, suman 30.
        "Nombre que parece generado al azar",
        20,
        "Varias partes del nombre son mezclas de números y letras sin sentido.",
        "Quien monta muchas webs falsas deja que un programa invente los nombres.",
        "Si el nombre no te dice de quién es la página, no le des ningún dato.",
    ),
    "forma_rara": Senal(
        "Dirección enrevesada",
        5,
        "Es muy larga o tiene muchos guiones o subdominios.",
        "Cuanto más larga es, más fácil es esconder la parte importante.",
        "Localiza el dominio principal y olvida el resto.",
    ),
    "dominio_joven": Senal(  # Solo en el análisis a fondo.
        "Dominio recién registrado",
        15,
        "Alguien lo ha registrado hace menos de tres meses.",
        "El phishing suele estrenar dominio, porque los que usa se bloquean pronto.",
        "Una empresa conocida tendrá un dominio con años. Una tienda nueva, quizá no.",
    ),
    "sin_correo": Senal(  # Solo en el análisis a fondo.
        "Dominio sin correo",
        10,
        "No tiene ningún servidor preparado para recibir correo.",
        "Una empresa casi siempre lo tiene. A un dominio de usar y tirar no le hace falta.",
        "Es una pista débil: muchas webs pequeñas honradas tampoco tienen correo propio.",
    ),
}

# Sin parecerse a ninguna marca, un dominio no puede pasar de aquí.
MAXIMO_SIN_MARCA = 40
