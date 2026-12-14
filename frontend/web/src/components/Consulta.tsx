import { type FormEvent, useEffect, useRef, useState } from 'react'
import { llamar, type Respuesta, type Resultado } from '../api'
import { Fuente } from './Fuente'

interface Turno {
  pregunta: string
  conCodigo: boolean
  resultado?: Resultado<Respuesta> // sin definir mientras se espera
}

export function Consulta({ codigo }: { codigo: string | null }) {
  const [pregunta, setPregunta] = useState('')
  const [turnos, setTurnos] = useState<Turno[]>([])
  const final = useRef<HTMLDivElement>(null)
  const consultando = turnos.some((t) => !t.resultado)

  // Lleva la vista al último mensaje (jsdom no trae scrollIntoView)
  useEffect(() => {
    if (turnos.length) final.current?.scrollIntoView?.({ block: 'end', behavior: 'smooth' })
  }, [turnos])

  async function enviar(texto: string) {
    const turno: Turno = { pregunta: texto, conCodigo: codigo !== null }
    setTurnos((antes) => [...antes, turno])
    const resultado = await llamar<Respuesta>('POST', '/consultas', codigo, { pregunta: texto })
    // si entre tanto se limpió la conversación, el turno ya no está y la respuesta se descarta
    setTurnos((antes) => antes.map((t) => (t === turno ? { ...t, resultado } : t)))
  }

  function consultar(e: FormEvent) {
    e.preventDefault()
    const texto = pregunta.trim()
    if (!texto || consultando) return
    setPregunta('')
    enviar(texto)
  }

  return (
    <section className="chat" aria-labelledby="titulo-consulta">
      <header className="chat-cabecera">
        <h2 id="titulo-consulta">Consulta</h2>
        {turnos.length > 0 && (
          <button type="button" className="secundario" onClick={() => setTurnos([])}>Nueva conversación</button>
        )}
      </header>

      <div className="mensajes" role="log" aria-live="polite">
        {turnos.length === 0 && (
          <div className="bienvenida">
            <p><strong>Hola. ¿En qué te puedo orientar?</strong></p>
            <p>Pregunta sobre Fonasa, el Registro Social de Hogares, bonos o vivienda. Cada dato lleva su fuente.</p>
          </div>
        )}
        {turnos.map((t, i) => (
          <div key={i} className="turno">
            <p className="burbuja propia"><span className="oculto">Tú preguntaste: </span>{t.pregunta}</p>
            <div className="burbuja">
              {t.resultado ? <Contestacion turno={t} /> : <p className="escribiendo">Consultando...</p>}
            </div>
          </div>
        ))}
        <div ref={final} />
      </div>

      <form className="redactar" onSubmit={consultar}>
        <label htmlFor="q">Tu pregunta</label>
        <div className="redactar-fila">
          <input id="q" value={pregunta} maxLength={500} autoComplete="off" onChange={(e) => setPregunta(e.target.value)}
            placeholder="Ej. ¿Hasta qué ingreso es el tramo B?" />
          <button type="submit" disabled={consultando}>Consultar</button>
        </div>
        <small>{codigo
          ? 'El orientador recuerda la conversación con tu historial.'
          : 'Sin historial, cada pregunta se responde por separado.'}</small>
      </form>
    </section>
  )
}

function Contestacion({ turno }: { turno: Turno }) {
  const r = turno.resultado!
  if (!r.ok) {
    return (
      <p className="error">
        {r.mensaje}
        {r.estado === 404 && turno.conCodigo && ' Deja de usar ese código o crea un historial nuevo.'}
      </p>
    )
  }
  const { estado, respuesta, herramientas, fuentes, guardada } = r.datos
  return (
    <>
      {estado === 'bloqueada' && (
        <p className="aviso" role="alert">Consulta bloqueada por seguridad: parece un intento de cambiar las instrucciones.</p>
      )}
      <p className="respuesta">{respuesta}</p>
      {herramientas?.map((h) => (
        <div key={h.herramienta + h.resultado} className="herramienta">
          Herramienta ejecutada: <code>{h.herramienta}</code>
          <p className="respuesta">{h.resultado}</p>
        </div>
      ))}
      {fuentes.length > 0 && (
        <>
          <h3>Fuentes</h3>
          <ul className="fuentes">{fuentes.map((f) => <Fuente key={f} texto={f} />)}</ul>
        </>
      )}
      {turno.conCodigo && <small>{guardada ? 'Guardada en tu historial.' : 'No se pudo guardar en tu historial.'}</small>}
    </>
  )
}
