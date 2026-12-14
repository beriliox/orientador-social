import { useState } from 'react'

// Preguntas que el corpus responde; si se cambian los documentos, revisarlas
const TEMAS = {
  Fonasa: ['¿Qué es Fonasa?', 'Gano 700 mil pesos, ¿en qué tramo de Fonasa estoy?'],
  'Registro Social': ['¿Qué es el Registro Social de Hogares?', '¿Cómo actualizo mi Registro Social de Hogares?'],
  Bonos: ['¿Qué es el Subsidio Familiar SUF?', '¿Quién recibe el bono de 30 mil pesos por hijo?'],
  Vivienda: ['¿Cómo postulo al subsidio habitacional?', '¿Cuánto entrega el subsidio de arriendo?'],
}
type Tema = keyof typeof TEMAS

export function Sugerencias({ alElegir }: { alElegir: (pregunta: string) => void }) {
  const [tema, setTema] = useState<Tema>('Fonasa')

  return (
    <div className="sugerencias">
      <div className="temas" role="group" aria-label="Temas">
        {(Object.keys(TEMAS) as Tema[]).map((t) => (
          <button key={t} type="button" className="tema" aria-pressed={t === tema} onClick={() => setTema(t)}>{t}</button>
        ))}
      </div>
      <ul>
        {TEMAS[tema].map((p) => (
          <li key={p}><button type="button" className="sugerencia" onClick={() => alElegir(p)}>{p}</button></li>
        ))}
      </ul>
    </div>
  )
}
