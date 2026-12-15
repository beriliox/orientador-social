# Matriz de riesgos

Puntaje = probabilidad (1 a 5) × impacto (1 a 5). **Crítico** 15 o más, **alto** 9 a 14, **medio** 4 a 8, **bajo** 1 a 3. Las notas son una estimación propia.

"Antes" es el riesgo sin protección; "queda" es el riesgo con lo ya construido. Están ordenados por lo que queda.

| ID | Riesgo | Antes (P×I) | Qué se hizo | Queda (P×I) | Qué falta |
|---|---|---|---|---|---|
| R-01 | Información desactualizada (fechas, montos, plazos) | 4×4 = 16 crítico | Cada respuesta cita su fuente; el índice se actualiza al editar un documento | 4×3 = **12 alto** | Revisar las fuentes cada cierto tiempo (LIM-07) |
| R-02 | El modelo no responde a tiempo o se agota la cuota | 4×4 = 16 crítico | Tiempo máximo, un reintento y error claro (503 o 504) | 4×3 = **12 alto** | Más cuota (LIM-01, LIM-02) |
| R-03 | Datos personales en el registro | 4×4 = 16 crítico | Se ocultan RUT y correo; la app no los pide | 3×3 = **9 alto** | Nombres y direcciones quedan (LIM-05) |
| R-04 | Manipulación de las instrucciones (*prompt injection*) | 4×4 = 16 crítico | Roles separados, contexto delimitado y detección de patrones | 2×4 = **8 medio** | El filtro no ve todas las formas (LIM-03) |
| R-05 | Respuesta que confunde o no corresponde al caso | 4×4 = 16 crítico | Solo con documentos, citas, instrucción especial para reclamos | 2×4 = **8 medio** | Cobros de Fonasa (LIM-06) |
| R-06 | Cifra inventada | 3×5 = 15 crítico | Los cálculos los hace Python; si una cifra no está en las fuentes, no se responde | 1×5 = **5 medio** | Cifras escritas con palabras (LIM-04) |
| R-07 | La persona cree que la app confirma su derecho | 3×5 = 15 crítico | La instrucción lo prohíbe, indica dónde confirmar y la interfaz lo declara | 1×5 = **5 medio** | Depende de que el modelo obedezca |
| R-08 | Otra persona ve un historial | 2×4 = 8 medio | Código aleatorio, consentimiento y borrado | 1×4 = **4 medio** | No hay cuentas de usuario (LIM-11) |
| R-09 | Una clave se publica en Git | 2×5 = 10 alto | `.env` fuera de Git y de las imágenes; historial revisado | 1×5 = **5 medio** | Revisar antes de cada push |
| R-10 | Gasto excesivo en el modelo | 3×3 = 9 alto | Pregunta de máximo 500 caracteres, agente de máximo 4 pasos, costo registrado, 10 consultas por minuto por IP | 2×2 = **4 medio** | El límite es por IP, no por persona (LIM-11) |

Las limitaciones (LIM) están en [limitaciones.md](limitaciones.md).

## Los tres que siguen altos

1. **R-01, información desactualizada.** La app no puede saber si una fecha cambió; por eso muestra la fuente.
2. **R-02, dependencia de Gemini.** Para la demostración hay un plan B con respuestas ya obtenidas.
3. **R-03, datos personales.** La app no los pide, pero no puede impedir que alguien escriba su nombre.
