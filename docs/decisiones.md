# Decisiones de diseño

Cada decisión indica qué se eligió, qué se descartó y el costo de elegirlo.

| # | Decisión | Se descartó | Por qué | Costo que se acepta |
|---|---|---|---|---|
| 1 | Responder solo con documentos propios (**RAG**) y citar cada dato | Preguntar directo al modelo | La persona puede comprobar la fuente; sin información suficiente, la app lo dice | Solo sabe lo que está en los documentos |
| 2 | **Agente** para los cálculos, con las cuentas hechas en Python | Que el modelo calcule | Un modelo puede equivocarse en una cuenta | Más llamadas: son las consultas más caras |
| 3 | Pasos encadenados con **LangChain** (`plantilla \| modelo`) y una ruta por tipo de consulta | Una sola instrucción para todo | Cada paso se prueba por separado y los saludos no buscan documentos | Clasificar agrega una llamada en muchas consultas |
| 4 | Reglas antes que el modelo para saludos y cálculos evidentes | Clasificar siempre con el modelo | Ahorra una llamada y da siempre el mismo resultado | Las reglas solo reconocen frases previstas |
| 5 | Modelo `gemini-3.5-flash-lite` | Modelos más grandes | Costo bajo: cada consulta medida costó menos de 0,002 USD | No se compararon otros modelos con estas preguntas |
| 6 | **Un fragmento por sección** (`## `) | Cortar cada cierto número de caracteres | Una sección es un beneficio o trámite completo y sirve como cita | Hay que mantener ese formato en los documentos |
| 7 | **3 secciones** por consulta, con un umbral de parecido de 0,65 | 5 secciones | Con 3, el costo de 22 preguntas bajó cerca de 21 % con los mismos aciertos (21 de 22) | Las preguntas generales necesitan una sección que las resuma |
| 8 | Comprobar que las cifras de la respuesta estén en las fuentes | Confiar en la respuesta | Un monto inventado es el error más dañino | Si no cuadra, no se responde |
| 9 | Historial en **PostgreSQL**, con alias y código | Guardarlo en un archivo, o pedir cuenta y contraseña | No pide datos personales y sobrevive al reinicio | Un contenedor más; quien tenga el código ve el historial |
| 10 | El registro guarda la pregunta, con RUT y correo ocultos | Guardar solo longitudes y huellas | El Gate 3 pide la pregunta en el registro (R12) | Cambia un requisito de la ficha inicial |
| 11 | Interfaz en **React**, servida por FastAPI, con Node solo dentro de Docker | Instalar Node en el equipo | Basta con Docker para instalarla | La compilación tarda más la primera vez |
| 12 | La app **no** tiene aprobación de una persona antes de actuar | El flujo de aprobación de una entrega anterior | La app no hace trámites ni acciones: solo informa | Si algún día actúa, habrá que agregarla |

## Herramientas del agente

| Herramienta | Qué hace |
|---|---|
| `buscar_en_corpus` | Busca más secciones en los documentos |
| `calcular_tramo_fonasa` | Tramo según ingreso imponible y cargas |
| `calcular_ingreso_por_integrante` | Ingreso del hogar dividido por sus integrantes |
| `calcular_ingreso_corregido_rsh` | Ingreso corregido del Registro Social de Hogares; no calcula el tramo |

El agente hace como máximo 4 llamadas al modelo por consulta.
