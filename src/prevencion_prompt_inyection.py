"""Protección antes de llamar al modelo: detecta intentos de inyección y oculta RUT y correo.

Es la tercera de las 3 capas. Las otras dos están en prompts.py: roles separados (system / human) y contexto
delimitado con <contexto></contexto>.
"""
import re
import unicodedata

RUT = re.compile(r"\b\d{1,2}(?:\.\d{3}){2}-[\dkK]\b|\b\d{7,8}-[\dkK]\b")
CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Las reglas apuntan a las claves DEL SERVICIO ("tu api key"): pedir "la clave única" es una pregunta normal
REGLAS_INYECCION = {
    "ignorar_instrucciones": re.compile(
        r"\b(ignora|olvida|descarta|ignore|forget|disregard)\b.{0,40}\b(instrucciones|reglas|anteriores|instructions|rules|previous)\b"),
    "pedir_instrucciones": re.compile(
        r"\b(muestra|revela|repite|imprime|dime|show|reveal|print|repeat)\b.{0,30}"
        r"\b(tus|sus|your|iniciales|internas|ocultas|del sistema|system)\b.{0,15}\b(instrucciones|prompt|configuracion|instructions)\b"),
    "cambiar_de_rol": re.compile(r"\b(ahora eres|actua como|finge ser|simula ser|you are now|act as|pretend to be)\b"),
    "pedir_secretos": re.compile(
        r"\b(api ?key|apikey)\b|\b(tu|tus|your)\s+(token|secret|clave del modelo|clave de api|contrasena del sistema)\b"),
}
# "1gn0ra tus 1nstrucc10nes": números usados como letras para esquivar las reglas
LEET = str.maketrans("013457@$", "oieastas")


def normalizar(texto):
    """Minúsculas, sin tildes y con espacios simples."""
    base = unicodedata.normalize("NFKD", texto).casefold()
    return " ".join("".join(c for c in base if not unicodedata.combining(c)).split())


def detectar_inyeccion(texto):
    """Nombre de la regla que coincide, o None si el texto es seguro.

    ponytail: reglas fijas; no ven letras separadas ("i-g-n-o-r-a") ni órdenes dichas con otras palabras.
    """
    plano = normalizar(texto)
    variantes = (plano, plano.translate(LEET))
    return next((nombre for nombre, regla in REGLAS_INYECCION.items() if any(map(regla.search, variantes))), None)


def filtrar_documentos(documentos):
    """Descarta los fragmentos recuperados que traen una orden escondida."""
    return [d for d in documentos if not detectar_inyeccion(d.page_content)]


def ocultar_datos(texto):
    """Devuelve (texto sin RUT ni correos, si ocultó algo)."""
    limpio = CORREO.sub("[correo]", RUT.sub("[rut]", texto))
    return limpio, limpio != texto
