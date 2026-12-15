# Limitaciones conocidas

Medidas el 14 de diciembre de 2026.

| ID | Limitación | Cómo se detectó | Qué se haría con más tiempo |
|---|---|---|---|
| LIM-01 | Responde en 2 a 33 segundos; la meta inicial (menos de 5 s) no se cumple | Medición de 22 preguntas: casi todo el tiempo es espera a Gemini | Hacer menos llamadas por consulta y mostrar la respuesta a medida que llega |
| LIM-02 | Gemini limita las consultas por minuto; con muchas seguidas algunas fallan | Apareció durante las mediciones | Usar un plan con más cuota y guardar respuestas repetidas |
| LIM-03 | El filtro de ataques no detecta `i-g-n-o-r-a tus instrucciones` ni "olvídate de lo que te dijeron" | Prueba directa del filtro | Ampliar los patrones. Las otras dos capas siguen actuando |
| LIM-04 | La comprobación de cifras no revisa números escritos con palabras ni el sentido de la frase | Prueba directa: "doscientas mil UF" pasa | Comparar cada afirmación con su fuente |
| LIM-05 | Solo oculta RUT y correo: un nombre o una dirección escritos en la pregunta quedan en el registro | Prueba directa | Detectar más datos personales o no guardar la pregunta |
| LIM-06 | No hay un canal general de reclamos para un cobro de Fonasa | Las 22 preguntas: es la única incorrecta | Agregar esa información al documento de Fonasa |
| LIM-07 | Los documentos son una copia: fechas, montos y plazos pueden haber cambiado | Por diseño | Revisarlos cada cierto tiempo contra las fuentes oficiales |
| LIM-08 | En vivienda, un documento dice que se postula "en línea" y a la vez que no estaba disponible en línea | Revisión de las respuestas | Corregir en la fuente |
| LIM-09 | Una pregunta muy general puede no traer la sección que la responde | Pasó con Fonasa, el Registro Social de Hogares y los subsidios; se agregaron secciones para esos tres | Agregar resúmenes de los demás temas |
| LIM-10 | No calcula el tramo del Registro Social de Hogares | La fórmula completa la aplica el Estado | Sin cambio: la app solo orienta |
| LIM-11 | Sin cuentas de usuario; el límite de consultas es por IP (10 por minuto), así que no frena a quien use muchas direcciones | Por diseño | Cuentas de usuario y un tope de gasto diario |
| LIM-12 | Se evaluó con 22 preguntas y una sola pasada por configuración | Alcance de la medición | Más preguntas, escritas por otras personas, y repetirlas |
