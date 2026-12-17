# Orientador Social

Asistente que responde preguntas sobre **Fonasa, el Registro Social de Hogares, bonos para familias y vivienda** en Chile. Responde solo con los documentos que tiene cargados y muestra la fuente de cada dato.

**No hace trámites ni confirma derechos:** orienta con información publicada. No pide RUT ni correo.

## Qué hace

- Responde en forma de conversación, con citas numeradas; cada cita abre su texto en un panel al costado.
- Sugiere preguntas por tema y permite agrandar la letra o usar alto contraste.
- Calcula el tramo de Fonasa, el ingreso por integrante del hogar y el ingreso corregido del Registro Social de Hogares.
- Orienta reclamos, indicando el canal de atención.
- Guarda un historial opcional, identificado por un alias y un código, que se puede borrar.
- Bloquea intentos de cambiar sus instrucciones (*prompt injection*).

## Instalar y ejecutar

Necesitas [Docker](https://docs.docker.com/get-docker/) y una clave de la API de Gemini. No hace falta instalar Python ni Node.

```bash
git clone https://github.com/beriliox/orientador-social.git
cd orientador-social
cp .env.example .env
```

Abre `.env` y completa dos valores: `GEMINI_API_KEY` y `POSTGRES_PASSWORD` (inventa una contraseña). Luego:

```bash
docker compose up -d --build --wait
```

| Dirección | Qué es |
|---|---|
| http://localhost:8080 | La aplicación |
| http://localhost:8000/docs | Documentación de la API |
| http://localhost:8000/salud | Estado del servicio |
| `localhost:5434` | PostgreSQL, para un cliente como DBeaver (base, usuario y contraseña de `.env`) |

Al arrancar, la API prepara la base de datos e indexa los documentos. Para apagar todo: `docker compose stop`.

## Publicar en el servidor

En el VPS la aplicación se publica en https://orientador-social.cecheverria.dev. El Apache del servidor recibe las visitas y las pasa al contenedor `frontend`, que solo escucha en `127.0.0.1:8095`. La API y PostgreSQL no se publican.

Con el dominio apuntando al servidor y el `.env` completo:

```bash
docker compose -f compose.yml -f compose.production.yml up -d --build --wait
```

La primera vez, además, se instalan los sitios de Apache y el certificado. El sitio HTTPS va al final porque necesita que el certificado exista:

```bash
mkdir -p /opt/orientador-social-certbot/data/webroot/.well-known
cp docker/apache/orientador-social-proxy*.conf /etc/apache2/sites-available/
a2enmod proxy proxy_http headers rewrite ssl deflate
a2ensite orientador-social-proxy
apache2ctl configtest && systemctl restart apache2

certbot certonly --webroot -w /opt/orientador-social-certbot/data/webroot \
  -d orientador-social.cecheverria.dev --deploy-hook "systemctl reload apache2"

a2ensite orientador-social-proxy-ssl
apache2ctl configtest && systemctl reload apache2
```

Certbot renueva el certificado solo. Cada IP puede hacer 10 consultas por minuto; se cambia con `CONSULTAS_POR_MINUTO` en `.env`.

En el servidor hay que usar siempre los dos archivos `-f`: con `docker compose up` a secas se levantaría otra copia, con los puertos de desarrollo.

## Respaldar y restaurar la base de datos

```bash
scripts/respaldo_bd.sh crear                # guarda un respaldo
scripts/respaldo_bd.sh restaurar ARCHIVO    # reemplaza la base por la del respaldo
```

En el servidor se respalda además cada 3 días, a medianoche, y cada respaldo se conserva ahí unas 2 semanas. Además se sube a un repositorio privado, donde se conservan todos. Guías: [docs/respaldos.md](docs/respaldos.md), [docs/restauracion.md](docs/restauracion.md) y [docs/respaldos_github.md](docs/respaldos_github.md). Cómo está hecho: [docs/implementacion_respaldos.md](docs/implementacion_respaldos.md).

## Arquitectura

```mermaid
flowchart LR
    P["Persona"] --> F["frontend :8080<br/>React + FastAPI"]
    F --> A["api :8000<br/>FastAPI + LangChain"]
    A --> C[("Chroma<br/>índice de documentos")]
    A --> D[("PostgreSQL<br/>historial")]
    A --> L["logs/consultas.jsonl"]
    A --> G["Gemini<br/>chat y embeddings"]
    T["docs/corpus/*.txt"] --> A
```

La interfaz no tiene acceso a la base de datos. Los puertos se publican solo en tu equipo (`127.0.0.1`).

## Recorrido de una consulta

```mermaid
flowchart TD
    Q["Pregunta"] --> O["Oculta RUT y correo"]
    O --> I{"¿Intenta cambiar<br/>las instrucciones?"}
    I -- Sí --> B["Se bloquea sin llamar al modelo"]
    I -- No --> M["Si hay conversación previa,<br/>reescribe la pregunta"]
    M --> K{"Clasifica"}
    K -- "trámite o reclamo" --> R["RAG: busca 3 secciones<br/>y responde con ellas"]
    K -- "cálculo" --> AG["Agente: busca y calcula<br/>con herramientas de Python"]
    K -- "saludo" --> S["Conversación"]
    K -- "fuera de tema" --> X["Indica qué temas atiende"]
    R --> V{"¿Las cifras están<br/>en las fuentes?"}
    AG --> V
    V -- Sí --> OK["Respuesta con fuentes"]
    V -- No --> N["No responde:<br/>sin respaldo suficiente"]
```

Si la búsqueda no encuentra nada suficientemente parecido, responde que no tiene información.

## Decisiones principales

| Decisión | Por qué |
|---|---|
| **RAG** para trámites y reclamos | Las respuestas salen de documentos que se pueden revisar y citar |
| **Agente** para cálculos | Elige la herramienta; las cuentas las hace Python y no el modelo |
| **Cadenas LangChain** (`plantilla \| modelo`) | Cada paso tiene su propia instrucción y se prueba por separado |
| Modelo `gemini-3.5-flash-lite` | Es económico: cada consulta medida costó menos de 0,002 USD |
| Un fragmento por sección del documento | Cada sección es un tema completo y sirve como cita |
| 3 secciones por consulta | Encuentran la sección correcta en 43 de 43 preguntas y cuestan cerca de 21 % menos que con 5 |
| Reglas antes que el modelo para clasificar saludos y cálculos | Evita una llamada en los casos evidentes |

Detalle y alternativas descartadas: [docs/decisiones.md](docs/decisiones.md).

### Protección contra *prompt injection*

1. Las instrucciones van en el mensaje de sistema, separadas de lo que escribe la persona.
2. Los documentos y la conversación van delimitados y se tratan como información, no como órdenes.
3. Se buscan patrones sospechosos antes de llamar al modelo.

## Documentos cargados

Cuatro archivos en `docs/corpus/`, con 55 secciones. Resumen información pública y no contienen datos personales. Cada sección empieza con `## ` y un número.

Después de editarlos, `docker compose restart api` actualiza el índice: solo recalcula lo que cambió.

```bash
docker compose exec api python -m src.rag_indexer --inspeccionar          # qué hay guardado
docker compose exec api python -m src.rag_indexer --buscar "copago cero"  # qué encuentra
```

## Registro de consultas

Cada consulta agrega una línea con fecha, pregunta (con RUT y correo ocultos), ruta, fuentes, tiempo por etapa, tokens y costo estimado.

```bash
docker compose exec api tail -n 3 logs/consultas.jsonl
```

## Pruebas

No llaman a Gemini: usan modelos simulados.

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python -m pytest -v
```

Las de la interfaz se ejecutan dentro de Docker:

```bash
docker compose --profile dev up -d frontend-dev
# espera a que http://localhost:5173 cargue (la primera vez instala las librerías)
docker compose --profile dev exec frontend-dev sh -c "npm run lint && npm test"
docker compose --profile dev stop frontend-dev
```

Mientras ese servicio está encendido, http://localhost:5173 muestra la interfaz con recarga automática.

## Demo y verificación del Gate 3

Con la aplicación levantada:

```bash
venv/bin/python ensayo_demo.py --respaldo     # ensaya los 7 pasos, mide el tiempo y escribe el plan B
venv/bin/python verificar_gate3.py --escribir # puntaje estimado y condiciones que no se compensan
```

El ensayo usa Gemini. Resultados: [docs/demo_respaldo.md](docs/demo_respaldo.md) y [docs/gate3.md](docs/gate3.md).

## Resultados medidos

Con 22 preguntas, el 14 de diciembre de 2026:

- **Respuestas correctas:** 21 de 22.
- **Preguntas ajenas al tema bloqueadas:** 6 de 6 en la búsqueda.
- **Costo:** menos de 0,002 USD por consulta.
- **Tiempo:** entre 2 y 33 segundos; casi todo es espera a Gemini.

Qué comprueba cada prueba: [docs/matriz_pruebas.md](docs/matriz_pruebas.md). Riesgos y lo que se hizo con ellos: [docs/matriz_riesgos.md](docs/matriz_riesgos.md).

## Limitaciones conocidas

- La información es la de los documentos cargados: fechas y montos pueden haber cambiado.
- El tiempo de respuesta depende de Gemini, que además limita cuántas consultas se hacen por minuto.
- El filtro de ataques no reconoce textos disfrazados, por ejemplo letra por letra (`i-g-n-o-r-a`).
- La comprobación de cifras no revisa números escritos con palabras.

La lista completa, con cómo se detectó cada una: [docs/limitaciones.md](docs/limitaciones.md).

## Video de demostración

Pendiente.
