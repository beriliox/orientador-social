"""El JSON que recibe y devuelve la API."""
from pydantic import BaseModel, ConfigDict, Field


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)  # la longitud se mide sin espacios en los extremos

    pregunta: str = Field(
        min_length=3,
        max_length=500,  # acota el costo de cada llamada al modelo
        description="Pregunta sobre trámites o beneficios, de 3 a 500 caracteres. Sin datos personales.",
        examples=["¿Cómo actualizo mi hogar en el Registro Social de Hogares?"],
    )


class Calculo(BaseModel):
    herramienta: str = Field(description="Herramienta de cálculo que se ejecutó.")
    resultado: str = Field(description="Lo que devolvió, o los datos que usó.")


class Respuesta(BaseModel):
    respuesta: str = Field(description="Orientación, con citas numeradas como [1].")
    fuentes: list[str] = Field(description="Fuentes citadas; vacía si no hay información.")
    estado: str = Field(description="ok, sin_contexto, fuera_de_tema, bloqueada o sin_respaldo.")
    ruta: str | None = Field(default=None, description="tramite, calculo, reclamo, conversacion o fuera_de_tema. "
                             "Se omite si se bloqueó antes de clasificarla.")
    herramientas: list[Calculo] | None = Field(default=None, description="Se omite si no hubo cálculo.")
    trace_id: str = Field(description="Identificador para seguir la consulta en el registro.")


class Fuente(BaseModel):
    fuente: str = Field(description="Archivo, número y título de la sección, como aparece en la cita.")
    texto: str = Field(description="Texto de la sección del corpus.")


class CampoInvalido(BaseModel):
    campo: str
    problema: str


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error.")
    mensaje: str = Field(description="Explicación para quien usa la API.")
    campos: list[CampoInvalido] | None = Field(default=None, description="Detalle por campo, si aplica.")
