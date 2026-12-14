import { useEffect, useRef, useState } from 'react'
import { llamar } from '../api'

// "[1] fonasa.txt, sección 1. Tramos de Fonasa" -> archivo y número de la sección
export const SECCION = /^\[\d+\] ([\w-]+\.txt), sección (\d+)\./

/** El texto de la sección citada, al costado de la conversación. */
export function PanelFuente({ fuente, alCerrar }: { fuente: string; alCerrar: () => void }) {
  const [cargada, setCargada] = useState({ fuente: '', texto: '' })
  const titulo = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    titulo.current?.focus() // quien usa teclado o lector de pantalla llega directo al panel
    const [, archivo, numero] = SECCION.exec(fuente)!
    let vigente = true // si se abre otra fuente antes de que llegue esta, se descarta
    llamar<{ texto: string }>('GET', `/fuentes/${archivo}/${numero}`, null).then((r) => {
      if (vigente) setCargada({ fuente, texto: r.ok ? r.datos.texto : r.mensaje })
    })
    return () => { vigente = false }
  }, [fuente])

  useEffect(() => {
    const alPulsar = (e: KeyboardEvent) => e.key === 'Escape' && alCerrar()
    window.addEventListener('keydown', alPulsar)
    return () => window.removeEventListener('keydown', alPulsar)
  }, [alCerrar])

  return (
    <aside className="panel-fuente" aria-labelledby="titulo-fuente">
      <header>
        <h2 id="titulo-fuente" ref={titulo} tabIndex={-1}>Fuente citada</h2>
        <button type="button" className="secundario" onClick={alCerrar}>Cerrar</button>
      </header>
      <p><strong>{fuente}</strong></p>
      <p className="seccion">{cargada.fuente === fuente ? cargada.texto : 'Cargando...'}</p>
    </aside>
  )
}
