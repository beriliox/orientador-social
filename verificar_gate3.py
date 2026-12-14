"""Comprueba el proyecto contra la rúbrica del Gate 3. Necesita la app levantada con Docker.

    python verificar_gate3.py              # muestra el puntaje y la decisión
    python verificar_gate3.py --escribir   # además guarda docs/gate3.md

Pesos, exigencia (60) y no compensables: clase del bloque S2.
"""
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import ensayo_demo

UMBRAL = 60
INFORME = Path("docs/gate3.md")


def correr(*orden):
    r = subprocess.run(orden, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def leer(ruta):
    return Path(ruta).read_text(encoding="utf-8") if Path(ruta).exists() else ""


def cuenta(*condiciones):
    return sum(map(bool, condiciones)), len(condiciones)


def pruebas(*archivos):
    codigo, salida = correr(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *archivos)
    n = {clave: sum(map(int, re.findall(rf"(\d+) {clave}", salida))) for clave in ("passed", "failed", "error")}
    total = sum(n.values())
    return (n["passed"], total) if total else (0, 1)


def demo():
    _, salida = correr(sys.executable, "ensayo_demo.py")
    print(salida)
    hallado = re.findall(r"(\d+) de (\d+) pasos", salida)
    return tuple(map(int, hallado[-1])) if hallado else (0, 1)


def stack():
    salida = correr("docker", "compose", "ps", "--format", "{{.Service}} {{.Status}}")[1]
    return cuenta(*(re.search(rf"^{s} .*\(healthy\)", salida, re.M) for s in ("api", "frontend", "db")))


def registro():
    salida = correr("docker", "compose", "exec", "-T", "api", "tail", "-n", "1", "logs/consultas.jsonl")[1]
    return cuenta(*(f'"{c}"' in salida for c in ("fecha", "pregunta", "tiempo_ms", "tokens", "costo_estimado_usd")))


def secretos():
    historial = correr("git", "log", "-p", "--all")[1]
    nombres = correr("git", "log", "--all", "--name-only", "--format=")[1].split()
    return cuenta(not re.search(r"AIza[0-9A-Za-z_-]{20,}|AQ\.[0-9A-Za-z_-]{30,}", historial),
                  not re.search(r"^\+(GEMINI_API_KEY|GOOGLE_API_KEY|POSTGRES_PASSWORD)=.+", historial, re.M),
                  ".env" not in nombres)


def contenedores():
    dockerfiles = [leer("Dockerfile"), leer("frontend/Dockerfile")]
    return cuenta(*("\nUSER " in d for d in dockerfiles), *("HEALTHCHECK" in d for d in dockerfiles),
                  correr("docker", "compose", "config", "--quiet")[0] == 0)


def readme():
    texto = leer("README.md")
    return cuenta(*(t in texto for t in ("## Instalar y ejecutar", "## Arquitectura", "## Recorrido de una consulta",
                                         "## Decisiones principales", "## Pruebas", "## Limitaciones")))


def matriz():
    texto = leer("docs/matriz_pruebas.md")
    return cuenta(*(f"| R{n} |" in texto for n in range(1, 14)))


def riesgos():
    filas = re.findall(r"^\| R-\d+ \|.*$", leer("docs/matriz_riesgos.md"), re.M)
    return (sum(len(re.findall(r"\d×\d = ", f)) >= 2 for f in filas), len(filas)) if filas else (0, 1)


def guion():
    texto = leer("docs/defensa.md")
    partes = re.findall(r"^### .*?\((\d+) minutos?.*?\)\n(.*?)(?=^### |^## )", texto, re.M | re.S)
    en_tiempo = [len(cuerpo.split()) <= int(minutos) * ensayo_demo.PALABRAS_POR_MINUTO for minutos, cuerpo in partes]
    listados = [titulo in texto for titulo, *_ in ensayo_demo.PASOS]
    return cuenta(len(partes) == 5, sum(int(m) for m, _ in partes) == 8, *en_tiempo, *listados)


# fuente -> función que devuelve (cumplidas, total)
FUENTES = {
    "ficha": lambda: cuenta(leer("docs/ficha_diseno_funcional.md")),
    "decisiones": lambda: cuenta(leer("docs/decisiones.md")),
    "demo": demo,
    "stack": stack,
    "ia": lambda: pruebas("tests/test_rag_cadena.py", "tests/test_rag_indexer.py", "tests/test_agente.py", "tests/test_prompts.py"),
    "servicio": lambda: pruebas("tests/test_api.py", "tests/test_api_historial.py"),
    "contenedores": contenedores,
    "pytest": pruebas,
    "matriz": matriz,
    "riesgos": riesgos,
    "secretos": secretos,
    "registro": registro,
    "readme": readme,
    "transferencia": lambda: cuenta(leer("docs/transferencia.md")),  # otra persona siguió el README
    "guion": guion,
    "respaldo": lambda: cuenta(correr(sys.executable, "ensayo_demo.py", "--comprobar")[0] == 0),
}

CRITERIOS = [  # (criterio, peso, fuentes)
    ("Problema, requerimientos y arquitectura", 10, ["ficha", "decisiones"]),
    ("Funcionamiento de punta a punta", 25, ["demo", "stack"]),
    ("Integración de IA, orquestación y RAG", 15, ["ia"]),
    ("Backend FastAPI y Docker", 15, ["servicio", "contenedores"]),
    ("QA y pruebas", 10, ["pytest", "matriz"]),
    ("Seguridad, riesgos y trazabilidad", 10, ["riesgos", "secretos", "registro"]),
    ("Documentación técnica", 5, ["readme", "transferencia"]),
    ("Demo y defensa", 10, ["guion", "demo", "respaldo"]),
]
NO_COMPENSABLES = [  # (nombre, fuentes, lo que solo confirma quien evalúa)
    ("Se ejecuta de punta a punta en contenedores", ["demo", "stack"], ""),
    ("Endpoints funcionales y validados", ["servicio"], ""),
    ("La demo es en vivo sobre lo construido", [], "Que la demo corra en vivo en la defensa"),
    ("Sin credenciales ni datos reales", ["secretos"], "Que los datos del corpus sean simulados"),
]


def puntuar(resultados):
    """Cada criterio vale su peso por la media de lo que cumplen sus fuentes."""
    return [(nombre, peso, peso * sum(resultados[f][0] / resultados[f][1] for f in fuentes) / len(fuentes), fuentes)
            for nombre, peso, fuentes in CRITERIOS]


def informe(resultados):
    filas = puntuar(resultados)
    total = sum(puntos for _, _, puntos, _ in filas)
    fallan = [n for n, fuentes, _ in NO_COMPENSABLES if any(resultados[f][0] < resultados[f][1] for f in fuentes)]
    pasa = total >= UMBRAL and not fallan
    lineas = [f"# Verificación del Gate 3", "", f"Ejecutada el {date.today()}.", "",
              f"**Puntaje: {total:.1f} de 100** (mínimo {UMBRAL}). "
              f"**{'Pasa lo que se puede comprobar solo' if pasa else 'No pasa'}.**", "",
              "| Criterio | Puntos | Evidencia (cumplidas/total) |", "|---|---|---|"]
    lineas += [f"| {n} | {p:.1f} de {peso} | {', '.join(f'{f} {resultados[f][0]}/{resultados[f][1]}' for f in fs)} |"
               for n, peso, p, fs in filas]
    lineas += ["", "## No compensables", "", "| Condición | Comprobación | Falta que confirme quien evalúa |", "|---|---|---|"]
    lineas += [f"| {n} | {'FALLA' if n in fallan else ('pasa' if fs else 'no se puede automatizar')} | {e or '-'} |"
               for n, fs, e in NO_COMPENSABLES]
    lineas += ["", "## Lo que esto no demuestra", "",
               "- La instalación desde cero en otro equipo.",
               "- El tiempo real de la demo: el habla se estima a 130 palabras por minuto.",
               "- Que la pauta de no compensables sea la definitiva: la clase dice que falta confirmarla.", ""]
    return "\n".join(lineas), pasa


def main(argumentos):
    texto, pasa = informe({nombre: fuente() for nombre, fuente in FUENTES.items()})
    print(texto)
    if "--escribir" in argumentos:
        INFORME.write_text(texto, encoding="utf-8")
        print(f"escrito {INFORME}")
    return 0 if pasa else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
