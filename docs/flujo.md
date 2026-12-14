# Cómo funciona la aplicación, de punta a punta

Este documento explica qué pasa desde que una persona escribe una pregunta hasta que ve la respuesta, por qué se hizo así y qué cuesta cada decisión.

## 1. La idea en una frase

La app **busca** en sus propios documentos, le **entrega al modelo** solo lo encontrado y **revisa** lo que el modelo responde antes de mostrarlo. Los cálculos los hace Python, no el modelo.

## 2. Palabras que hay que saber

| Palabra | Qué significa aquí |
|---|---|
| **Modelo de chat** | `gemini-3.5-flash-lite`. Clasifica, reescribe preguntas y redacta. |
| **Modelo de embeddings** | `gemini-embedding-001`. Convierte un texto en 3.072 números que representan su significado. No redacta. |
| **Corpus** | Los 4 archivos de [corpus](corpus/): Fonasa, Registro Social de Hogares (RSH), bonos y vivienda. |
| **Fragmento** | Una sección (`## `) de un documento. Hay 55. |
| **RAG** | Responder usando fragmentos buscados en el corpus, en vez de la memoria del modelo. |
| **Índice (Chroma)** | Donde quedan guardados los 55 fragmentos ya convertidos en números. |
| **K** | Cuántos fragmentos se traen por búsqueda. Hoy es **3**. |
| **Distancia** | Qué tan lejos está un fragmento de la pregunta. **Menor es más parecido**. |
| **Umbral** | Distancia máxima aceptada: **0,65**. Lo que está más lejos se descarta. |
| **Token** | Trozo de texto con que el modelo cuenta lo que lee (entrada) y lo que escribe (salida). Es lo que se cobra. |
| **Agente** | El modelo elige qué herramienta usar, Python la ejecuta y el modelo redacta con el resultado. |
| **Latencia** | Tiempo que demora una consulta. |

## 3. Antes de la primera pregunta: preparar el índice

Ocurre cada vez que arranca el contenedor de la API ([rag_indexer.py](../src/rag_indexer.py)):

1. Lee los 4 documentos y corta **un fragmento por sección**. A cada uno le guarda archivo, número y título, que después es la cita.
2. Manda a Gemini (embeddings) **solo los fragmentos nuevos o modificados**.
3. Guarda los números en Chroma y borra los fragmentos que ya no existen.

## 4. El recorrido de una pregunta

```
Persona
  → Interfaz React
  → Servidor de la interfaz (puerto 8080)
  → API FastAPI
      1. valida la pregunta (3 a 500 caracteres)
      2. si hay código de historial, carga los turnos anteriores (PostgreSQL)
      3. oculta RUT y correo
      4. filtro contra manipulación ─── si la detecta: "bloqueada", sin llamar al modelo
      5. si hay conversación previa, reescribe la pregunta      [modelo]
      6. clasifica: por reglas, o si no alcanzan                [modelo]
      7. sigue la ruta que corresponde (sección 5)              [embeddings + modelo]
      8. revisa la respuesta
      9. anota la línea del registro y guarda en el historial
  → Respuesta, fuentes citadas, herramienta usada y estado
```

### Las 5 rutas

| Ruta | Ejemplo | Qué hace |
|---|---|---|
| **trámite** | "¿Cómo me inscribo en Fonasa?" | Busca y redacta (RAG) |
| **reclamo** | "Me cobraron mal en Fonasa" | El mismo RAG, con una instrucción extra |
| **cálculo** | "Gano 600 mil y tengo 3 cargas, ¿qué tramo soy?" | Agente con herramientas |
| **conversación** | "Hola" | El modelo responde sin documentos |
| **fuera de tema** | "¿Quién ganó el partido?" | Mensaje fijo |

Dos detalles de seguridad en esta tabla:

- Si el clasificador no se puede leer, se usa **trámite**, porque esa ruta solo responde con documentos.
- Antes de rechazar algo como fuera de tema, se hace una búsqueda. Si aparece un fragmento cercano, se trata como trámite. Así un error del clasificador no rechaza una pregunta válida.

## 5. Las consultas al modelo

### Cuántas llamadas hay en cada caso

| Caso | Llamadas al modelo de chat | Búsquedas (embeddings) |
|---|---|---|
| Intento de manipulación | 0 | 0 |
| Saludo reconocido por reglas, sin historial | 1 (responder) | 0 |
| Fuera de tema | 1 (clasificar) | 1 |
| Trámite o reclamo | 2 (clasificar y redactar) | 1 |
| Trámite sin fragmentos cercanos | 1 (clasificar) | 1 |
| Cálculo de Fonasa o por integrante | 2 normalmente, 4 como máximo | 1 o más |
| Cálculo del RSH | 1 (sacar los datos) | 0 |
| Cualquiera **con** historial | 1 más (reescribir) | igual |

Un cálculo evidente lo reconocen las reglas (habla de ingreso, trae un monto y pide un tramo o "por persona"). Si no, hay una llamada más para clasificar.

### Qué se le manda al modelo

Cada llamada tiene dos partes separadas:

- **Instrucciones** (texto fijo, escrito por mí): el rol, "responde solo con el contexto", "cita cada dato", "no confirmes derechos".
- **Datos**: los fragmentos dentro de `<contexto>`, la conversación dentro de `<conversacion>` y la pregunta.

Están separadas para que un texto de la persona no se confunda con una orden. Los textos completos están en [prompts.py](../src/prompts.py).

### Si el modelo falla

Cada intento espera máximo **12 segundos** y hay **2 intentos** (el original y un reintento).

| Qué pasó | Qué ve la persona |
|---|---|
| Gemini saturado o sin cuota | Error 503: intentar en unos segundos |
| Clave o modelo rechazado | Error 503: modelo no disponible |
| No respondió a tiempo | Error 504 |

## 6. La recuperación en el RAG

1. La pregunta se convierte en números con el modelo de embeddings.
2. Chroma trae los **3** fragmentos más cercanos.
3. Se descartan los que tienen distancia **mayor a 0,65**.
4. Se descartan los que traigan una orden escondida (por ejemplo "ignora las instrucciones").
5. Los que quedan se numeran [1], [2], [3] y se entregan al modelo.

Si no queda ninguno, la app responde "No tengo contexto confiable para responder esa consulta" **sin llamar al modelo a redactar**.

Sobre el 0,65: los vectores tienen largo 1 y Chroma usa distancia al cuadrado, así que equivale a una similitud coseno de al menos **0,68** aproximadamente.

## 7. El flujo del agente

El agente está en [agente.py](../src/agente.py). Hay **un solo agente**, con 4 herramientas:

| Herramienta | Qué hace |
|---|---|
| `buscar_en_corpus` | Busca más fragmentos |
| `calcular_tramo_fonasa` | Tramo según ingreso y cargas |
| `calcular_ingreso_por_integrante` | Ingreso del hogar dividido por las personas |
| `calcular_ingreso_corregido_rsh` | Ingreso corregido del RSH (no calcula el tramo) |

### Camino de Fonasa o ingreso por integrante

1. **El código** hace la primera búsqueda. No se deja al modelo, para que siempre tenga la regla a la vista.
2. En su primera respuesta el modelo está **obligado** a usar una herramienta de cálculo. Cuando podía elegir, a veces calculaba de memoria.
3. Python hace la cuenta y le devuelve el resultado.
4. El modelo redacta citando la regla, o pide otra búsqueda o cálculo.
5. Máximo **4** llamadas. Si no terminó, no se muestra una respuesta a medias.

Si el modelo entrega datos inválidos (un ingreso negativo, texto en vez de número), la herramienta no calcula y se piden los datos a la persona.

### Camino del Registro Social de Hogares

1. El código toma la sección 7 de `rsh.txt`, que describe el cálculo.
2. El modelo **solo extrae los datos** de la pregunta (ingreso, integrantes, edades).
3. Python calcula y **escribe la respuesta completa**, porque el modelo al redactar omitía el resultado.
4. Aclara que no puede dar el tramo: esos montos no están en las fuentes.

## 8. La respuesta: qué se revisa antes de mostrarla

| Revisión | Si falla |
|---|---|
| ¿Trae una clave o copia un trozo largo de las instrucciones? | No se muestra |
| ¿Nombra un documento que no se le entregó? | No se muestra |
| ¿Tiene una cifra que no está en los fragmentos, la pregunta o el cálculo? | No se muestra |

Después se muestran como fuentes **solo los fragmentos que la respuesta cita**, se quitan los asteriscos de formato y se anota el registro: pregunta (sin RUT ni correo), ruta, estado, fuentes, herramientas, tiempo de cada etapa, tokens y costo.

**Límite que hay que reconocer:** la revisión compara cifras, no entiende el texto. No detecta una afirmación falsa sin números ni una cifra escrita con letras.

## 9. Indicadores

### K (fragmentos por búsqueda)

Es un equilibrio: con K bajo se paga menos pero puede faltar información; con K alto entra más información, también la que sobra, y se paga más.

Se compararon dos valores con las mismas 22 preguntas ([mediciones.json](mediciones.json)):

| | K = 5 | K = 3 |
|---|---|---|
| Respuestas correctas | 21 de 22 | 21 de 22 |
| Costo de las 22 | 0,0220 USD | 0,0173 USD (21 % menos) |
| Consulta más cara | 0,0022 USD | 0,0017 USD |

Se eligió **3**. El costo: algunas preguntas generales no encontraban su sección y hubo que agregar secciones que las resuman.

### Costo

```
costo = (tokens de entrada × 0,30 + tokens de salida × 2,50) / 1.000.000     (USD)
```

Las tarifas están en [config.py](../src/config.py) y se pueden cambiar. **No incluye los embeddings**, y es una estimación, no la factura.

Promedio medido por ruta (K = 3):

| Ruta | Preguntas | Tokens de entrada | Tokens de salida | Costo (USD) | Tiempo típico |
|---|---|---|---|---|---|
| cálculo | 8 | 3.306 | 100 | 0,00124 | 9,3 s |
| trámite | 6 | 1.835 | 117 | 0,00084 | 9,6 s |
| reclamo | 2 | 1.816 | 74 | 0,00073 | 10,2 s |
| conversación | 3 | 258 | 41 | 0,00018 | 0,9 s |
| fuera de tema | 3 | 208 | 16 | 0,00010 | 1,3 s |

Qué explica el costo: casi todo es **entrada** (los fragmentos y las instrucciones). El agente es lo más caro porque cada llamada vuelve a enviar todo lo anterior. A 0,00124 USD, mil cálculos cuestan cerca de 1,24 USD.

"Tiempo típico" es la mediana: la mitad de las consultas demora menos.

### Latencia

En las 22 preguntas: mediana **8 s**, entre 0,7 y 32,8 s, y 21 de 22 en 25 s o menos. Casi todo el tiempo es esperar a Gemini. La meta inicial de 5 s **no se cumple**.

### Riesgo, probabilidad e impacto

- **Probabilidad** (1 a 5): qué tan posible es que pase.
- **Impacto** (1 a 5): cuánto daño hace a la persona o al proyecto si pasa.
- **Riesgo** = probabilidad × impacto. Crítico 15 o más, alto 9 a 14, medio 4 a 8, bajo 1 a 3.
- **Antes** es sin protección; **queda** es con lo ya construido.

Son estimaciones propias, no mediciones. El detalle está en [matriz_riesgos.md](matriz_riesgos.md).

## 10. Cada decisión: qué gana, qué cuesta y qué riesgo atiende

| Decisión | Qué se gana | Costo o desventaja | Riesgo que baja (antes → queda) |
|---|---|---|---|
| RAG con citas | La persona puede comprobar la fuente | Solo sabe lo que está en los documentos | R-01 desactualizada: 16 → 12. R-05 confusa: 16 → 8 |
| Un fragmento por sección | Cada cita es un trámite completo | Hay que mantener el formato de los documentos | R-05 |
| K = 3 y umbral 0,65 | 21 % menos de costo que con 5 | Puede faltar contexto en preguntas generales | R-10 gasto: 9 → 4 |
| Reglas antes del modelo | Una llamada menos y siempre igual resultado | Solo reconocen frases previstas | R-10 |
| Una ruta por tipo de consulta | Los saludos no buscan documentos | Clasificar agrega una llamada | R-10 |
| Cálculos en Python con agente | Cuentas exactas | Son las consultas más caras; las reglas se actualizan a mano | R-06 cifra inventada: 15 → 5 |
| Revisar cifras de la respuesta | Un monto inventado no llega a la persona | Puede bloquear una respuesta correcta | R-06 |
| No confirmar derechos | No crea falsas expectativas | La persona debe confirmar en otro lugar | R-07: 15 → 5 |
| Tres capas contra manipulación | Más difícil que un texto malicioso cambie el comportamiento | El filtro no ve todas las formas | R-04: 16 → 8 |
| Máximo 12 s y un reintento | No deja a la persona esperando sin fin | Una consulta lenta puede terminar en error | R-02 dependencia de Gemini: 16 → 12 |
| Modelo `flash-lite` | Barato: menos de 0,002 USD por consulta medida | No se compararon otros modelos | R-10 |
| Ocultar RUT y correo | No llegan al modelo ni al registro | Nombres y direcciones sí quedan | R-03 datos personales: 16 → 9 |
| Historial con código, sin cuenta | No pide datos personales | Quien tenga el código ve el historial | R-08: 8 → 4 |

Las otras alternativas descartadas están en [decisiones.md](decisiones.md). Solo K = 5 contra K = 3 se comparó con números; el resto se decidió por razonamiento.

## 11. Preguntas que te pueden hacer

**¿Por qué RAG y no preguntar directo al modelo?**
Porque los montos y plazos cambian y el modelo puede inventarlos. Con documentos propios cada dato tiene una fuente que se puede abrir.

**¿Por qué K = 3?**
Porque con 22 preguntas acertó lo mismo que 5 y costó 21 % menos.

**¿Por qué 0,65?**
Es el límite para no usar fragmentos poco relacionados. No comparé otros valores de forma sistemática.

**¿Por qué un agente, si se podría calcular directo?**
El modelo sirve para entender cómo la persona escribe sus datos ("600 lucas, somos tres"); Python sirve para calcular bien. El agente junta las dos cosas.

**¿Qué pasa si Gemini se cae?**
La app avisa con un error claro. No responde de memoria. Para la demostración hay un [plan B](demo_respaldo.md).

**¿Puede equivocarse igual?**
Sí. Puede redactar mal algo sin cifras o el documento puede estar desactualizado. Por eso muestra la fuente y no confirma derechos.
