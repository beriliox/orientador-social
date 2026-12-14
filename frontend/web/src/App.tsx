import { useCallback, useEffect, useState } from 'react'
import { Accesibilidad } from './components/Accesibilidad'
import { Acerca } from './components/Acerca'
import { Consulta } from './components/Consulta'
import { PanelHistorial } from './components/PanelHistorial'

const CLAVE = 'codigo_historial' // sessionStorage: se borra al cerrar la pestaña
const PAGINAS = { consultar: 'Consultar', historial: 'Mi historial', acerca: 'Acerca' }
type Pagina = keyof typeof PAGINAS

// La página va en el "#" de la dirección: se puede recargar y volver atrás sin librería de rutas
const paginaActual = (): Pagina => {
  const nombre = location.hash.slice(2)
  return nombre in PAGINAS ? (nombre as Pagina) : 'consultar'
}

export default function App() {
  const [codigo, setCodigo] = useState(() => sessionStorage.getItem(CLAVE))
  const [pagina, setPagina] = useState(paginaActual)

  useEffect(() => {
    const alCambiarDireccion = () => setPagina(paginaActual())
    window.addEventListener('hashchange', alCambiarDireccion)
    return () => window.removeEventListener('hashchange', alCambiarDireccion)
  }, [])

  const cambiar = useCallback((nuevo: string | null) => {
    if (nuevo) sessionStorage.setItem(CLAVE, nuevo)
    else sessionStorage.removeItem(CLAVE)
    setCodigo(nuevo)
  }, [])

  return (
    <div className="marco">
      <aside className="lateral">
        <h1>Orientador Social</h1>
        <p className="lema">Fonasa, Registro Social de Hogares, bonos y vivienda</p>
        <nav aria-label="Páginas">
          {Object.entries(PAGINAS).map(([clave, nombre]) => (
            <a key={clave} href={`#/${clave}`} aria-current={clave === pagina ? 'page' : undefined}>{nombre}</a>
          ))}
        </nav>
        <Accesibilidad />
        <p className="nota">Orienta: no realiza trámites ni indica si tienes derecho a un beneficio.</p>
      </aside>
      <main>
        {/* Las páginas se ocultan en vez de desmontarse: al volver se conserva lo escrito y la respuesta */}
        <div hidden={pagina !== 'consultar'}><Consulta codigo={codigo} /></div>
        <div hidden={pagina !== 'historial'}><PanelHistorial codigo={codigo} alCambiar={cambiar} /></div>
        <div hidden={pagina !== 'acerca'}><Acerca /></div>
      </main>
    </div>
  )
}
