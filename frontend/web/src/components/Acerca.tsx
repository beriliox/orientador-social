/** Qué cubre el orientador, qué no hace y qué pasa con lo que se escribe. */
export function Acerca() {
  return (
    <section aria-labelledby="titulo-acerca">
      <h2 id="titulo-acerca">Acerca de este orientador</h2>
      <h3>Qué cubre</h3>
      <ul>
        <li>Registro Social de Hogares</li>
        <li>Fonasa</li>
        <li>Bonos para familias e infancia</li>
        <li>Vivienda</li>
      </ul>
      <h3>Qué no hace</h3>
      <ul>
        <li>No realiza trámites.</li>
        <li>No confirma si tienes derecho a un beneficio: confírmalo en la institución que corresponde.</li>
        <li>No calcula tu tramo del Registro Social de Hogares; solo el ingreso corregido.</li>
        <li>Responde con los documentos que tiene cargados: la información puede haber cambiado.</li>
      </ul>
      <h3>Tus datos</h3>
      <ul>
        <li>Tu pregunta se envía a Google Gemini para responderla, con el RUT y el correo ocultos.</li>
        <li>Cada consulta queda en un registro técnico con la pregunta (sin RUT ni correo), sin la respuesta.</li>
        <li>El historial es opcional y puedes borrarlo cuando quieras.</li>
        <li>No escribas nombres ni otros datos personales.</li>
      </ul>
    </section>
  )
}
