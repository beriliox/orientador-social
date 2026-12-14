import { useEffect, useState } from 'react'

const TAMANOS = [100, 115, 130, 150] // % sobre la letra del navegador

export function Accesibilidad() {
  const [nivel, setNivel] = useState(() => Math.max(0, TAMANOS.indexOf(Number(localStorage.getItem('letra')))))
  const [contraste, setContraste] = useState(() => localStorage.getItem('contraste') === 'alto')

  // Se aplica en <html>: los tamaños en rem y los colores en variables siguen solos
  useEffect(() => {
    document.documentElement.style.fontSize = `${TAMANOS[nivel]}%`
    localStorage.setItem('letra', String(TAMANOS[nivel]))
  }, [nivel])

  useEffect(() => {
    document.documentElement.dataset.contraste = contraste ? 'alto' : 'normal'
    localStorage.setItem('contraste', contraste ? 'alto' : 'normal')
  }, [contraste])

  return (
    <div className="accesibilidad" role="group" aria-label="Accesibilidad">
      <button type="button" aria-label="Achicar la letra" disabled={nivel === 0} onClick={() => setNivel(nivel - 1)}>A−</button>
      <button type="button" aria-label="Agrandar la letra" disabled={nivel === TAMANOS.length - 1} onClick={() => setNivel(nivel + 1)}>A+</button>
      <button type="button" aria-pressed={contraste} onClick={() => setContraste(!contraste)}>Alto contraste</button>
    </div>
  )
}
