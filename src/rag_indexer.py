"""Indexa el corpus en Chroma. Cada sección "## " es un fragmento (chunk) completo, así un requisito no queda
separado del nombre de su beneficio.

    python -m src.rag_indexer                      indexa docs/corpus (gasta embeddings solo en lo nuevo o cambiado)
    python -m src.rag_indexer --inspeccionar       lista los fragmentos guardados
    python -m src.rag_indexer --buscar "pregunta"  muestra los fragmentos más cercanos a la pregunta
"""
import argparse
import re
import sys
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document

from src import config
from src.llm import obtener_embeddings

COLECCION = "orientador"


class VectorStoreVacio(Exception):
    """Todavía no hay nada indexado."""


def leer_txt(ruta):
    """Un Document por sección. La cita dice dónde leerla: archivo, número y título de la sección."""
    cabecera, *secciones = re.split(r"^## ", ruta.read_text(encoding="utf-8-sig"), flags=re.MULTILINE)
    tema = re.search(r"^# TEMA: *(.+)$", cabecera, re.MULTILINE)
    tema = tema[1].strip() if tema else ruta.stem
    documentos = []
    for posicion, seccion in enumerate(secciones, 1):
        titulo, _, cuerpo = seccion.partition("\n")
        escrito, titulo = re.match(r"(?:(\d+)\.)?\s*(.*)", titulo.strip()).groups()  # se cita el número escrito
        documentos.append(Document(
            page_content=f"TEMA: {tema}\n## {titulo}\n{cuerpo.strip()}",
            metadata={"fuente": f"{ruta.name}, sección {escrito or posicion}. {titulo}",
                      "origen": ruta.name, "posicion": posicion}))
    return documentos


def leer_corpus(carpeta=config.CARPETA_CORPUS):
    return [d for ruta in sorted(Path(carpeta).glob("*.txt")) for d in leer_txt(ruta)]


def buscar_fuente(archivo, numero, corpus=config.CARPETA_CORPUS):
    """La sección que cita una respuesta, o None. No usa el modelo ni el índice."""
    ruta = Path(corpus) / Path(archivo).name  # solo archivos de la carpeta del corpus
    prefijo = f"{ruta.name}, sección {numero}. "
    return next((d for d in (leer_txt(ruta) if ruta.is_file() else []) if d.metadata["fuente"].startswith(prefijo)), None)


def abrir_indice(carpeta=config.CARPETA_VECTORSTORE, embeddings=None):
    return Chroma(persist_directory=str(carpeta), collection_name=COLECCION,
                  embedding_function=embeddings or obtener_embeddings())


def indexar_corpus(corpus=config.CARPETA_CORPUS, carpeta=config.CARPETA_VECTORSTORE, embeddings=None):
    """Deja el índice igual al corpus. Devuelve cuántos fragmentos se calcularon, se borraron y hay en total."""
    documentos = leer_corpus(corpus)
    if not documentos:  # una carpeta vacía o mal copiada no debe vaciar el índice
        raise ValueError(f"No hay secciones para indexar en {corpus}")
    nuevos = {f"{d.metadata['origen']}:{d.metadata['posicion']}": d for d in documentos}  # id estable: no duplica
    indice = abrir_indice(carpeta, embeddings)
    guardado = indice.get(include=["documents", "metadatas"])
    antes = dict(zip(guardado["ids"], zip(guardado["documents"], guardado["metadatas"])))
    cambiados = [i for i, d in nuevos.items() if antes.get(i) != (d.page_content, d.metadata)]
    if cambiados:
        indice.add_documents([nuevos[i] for i in cambiados], ids=cambiados)
    sobran = sorted(set(antes) - set(nuevos))
    if sobran:  # se borra al final: si el embedding falla, el índice anterior queda intacto
        indice.delete(ids=sobran)
    return {"calculados": len(cambiados), "borrados": len(sobran), "total": len(nuevos)}


def cargar_vectorstore(carpeta=config.CARPETA_VECTORSTORE, embeddings=None):
    indice = abrir_indice(carpeta, embeddings)
    if not indice.get(limit=1)["ids"]:
        raise VectorStoreVacio("No hay nada indexado. Ejecuta primero: python -m src.rag_indexer")
    return indice


def buscar_similares(pregunta, indice, k=config.K_POR_DEFECTO):
    """Los k fragmentos más cercanos con su distancia (menor = más parecido). No usa el modelo de chat."""
    return indice.similarity_search_with_score(pregunta, k=k)


def main(argumentos=None):
    parser = argparse.ArgumentParser(description="Indexa el corpus del orientador en Chroma")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--inspeccionar", action="store_true", help="lista los fragmentos guardados")
    grupo.add_argument("--buscar", metavar="PREGUNTA", help="muestra los fragmentos más cercanos")
    opciones = parser.parse_args(argumentos)
    try:
        if opciones.inspeccionar:
            guardado = cargar_vectorstore().get()
            for id_, meta in zip(guardado["ids"], guardado["metadatas"]):
                print(f"{id_}  {meta['fuente']}")
            print(f"Total: {len(guardado['ids'])} fragmentos")
        elif opciones.buscar:
            for documento, distancia in buscar_similares(opciones.buscar, cargar_vectorstore()):
                marca = "" if distancia <= config.UMBRAL_DISTANCIA else " (sobre el umbral)"
                print(f"\n[{distancia:.3f}]{marca} {documento.metadata['fuente']}\n{documento.page_content[:200]}...")
        else:
            r = indexar_corpus()
            print(f"Calculados: {r['calculados']} | Borrados: {r['borrados']} | Total: {r['total']} fragmentos")
    except (VectorStoreVacio, config.ConfiguracionError, ValueError) as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
