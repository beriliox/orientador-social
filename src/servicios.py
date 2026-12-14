"""Lógica de negocio: cálculos exactos en Python, en vez de dejarlos a la aritmética del modelo. Sin LLM."""

# Reglas de docs/corpus/fonasa.txt, sección 1 "Tramos de Fonasa" (vigencia 1 de mayo de 2026). Con 3 o más cargas
# se baja un tramo (C -> B y D -> C). El tramo A no depende del ingreso.
# ponytail: valores copiados del corpus; tests/test_servicios.py falla si fonasa.txt deja de traerlos.
TOPE_B = 553_553
TOPE_C = 808_187
CARGAS_PARA_BAJAR = 3

# Registro Social de Hogares: "Orientaciones para el cálculo de la Calificación Socioeconómica" (MDSF, Res. Ex. 082),
# páginas 10 a 14. Índice de necesidades = N^0,7 + un coeficiente por integrante según su edad (sin discapacidad).
# Ingreso corregido = ingreso del hogar / índice. Los montos que separan los tramos no vienen en el documento.
COEFICIENTES = ((5, 0.40), (14, 0.30), (17, 0.09), (59, 0.0), (74, 0.61), (200, 0.75))  # (hasta qué edad, valor)


def pesos(n):
    return "$" + f"{n:,}".replace(",", ".")


def tramo_fonasa(ingreso_mensual, cargas=0):
    baja = cargas >= CARGAS_PARA_BAJAR
    if ingreso_mensual <= TOPE_B:
        return "B"
    if ingreso_mensual <= TOPE_C:
        return "B" if baja else "C"
    return "C" if baja else "D"


def explicar_tramo_fonasa(ingreso_mensual, cargas=0):
    return (f"Tramo {tramo_fonasa(ingreso_mensual, cargas)} para un ingreso imponible mensual de "
            f"{pesos(ingreso_mensual)} con {cargas} cargas. Reglas: B hasta {pesos(TOPE_B)}; C hasta {pesos(TOPE_C)}; "
            f"D sobre eso; con {CARGAS_PARA_BAJAR} o mas cargas se baja un tramo. Si la persona carece de recursos o "
            "es causante de subsidio familiar, corresponde el tramo A, sin importar este calculo.")


def explicar_ingreso_por_integrante(ingreso_hogar, integrantes):
    return (f"Ingreso por integrante: {pesos(ingreso_hogar // integrantes)} al mes ({pesos(ingreso_hogar)} entre "
            f"{integrantes} integrantes). Es solo una division: la calificacion socioeconomica del Registro Social "
            "de Hogares la calcula el Estado con mas datos.")


def indice_necesidades(integrantes, edades=()):
    return integrantes ** 0.7 + sum(next(v for tope, v in COEFICIENTES if edad <= tope) for edad in edades)


def explicar_ingreso_corregido_rsh(ingreso_hogar, integrantes=1, edades=None):
    edades = edades or []
    integrantes = max(integrantes, len(edades))
    indice = indice_necesidades(integrantes, edades)
    n = f"{indice:.2f}".replace(".", ",")
    supuesto = (f"Consideré las edades que indicaste ({', '.join(map(str, edades))}) y ninguna discapacidad." if edades
                else "No indicaste edades, así que calculé como si todos fueran adultos de 18 a 59 años sin "
                     "discapacidad. Con niños, adultos mayores o discapacidad, tu ingreso corregido sería menor.")
    return (
        "No puedo decirte tu tramo exacto del Registro Social de Hogares (40%, 50%, 60%, 70%, 80%, 90% o 100%): "
        "lo asigna el Estado con los ingresos de los últimos 12 meses y revisando bienes y servicios, y los montos "
        "que separan cada tramo no vienen en mis fuentes.\n\n"
        "Sí puedo calcular tu ingreso corregido, que es la base del tramo:\n"
        f"- Ingreso del hogar: {pesos(ingreso_hogar)} al mes\n"
        f"- Integrantes: {integrantes}\n"
        f"- Índice de necesidades: {n}\n"
        f"- Ingreso corregido: {pesos(int(ingreso_hogar / indice))} al mes ({pesos(ingreso_hogar)} dividido por {n})\n\n"
        f"{supuesto}\n"
        "Tu tramo está en la Cartola Hogar, en https://www.ventanillaunicasocial.gob.cl.")
