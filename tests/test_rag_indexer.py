"""Indexación y búsqueda (R6). Embeddings falsos: no usa la clave ni gasta cuota."""
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from src import rag_indexer as ri


class Contador(DeterministicFakeEmbedding):
    textos: int = 0

    def embed_documents(self, textos):
        self.textos += len(textos)
        return super().embed_documents(textos)


def corpus_de_prueba(carpeta, **archivos):
    carpeta.mkdir(exist_ok=True)
    for viejo in carpeta.glob("*.txt"):
        viejo.unlink()
    for nombre, secciones in archivos.items():
        cuerpo = "".join(f"## {n}. {titulo}\nTexto de {titulo}.\n" for n, titulo in enumerate(secciones, 1))
        (carpeta / f"{nombre}.txt").write_text(f"# TEMA: {nombre}\n\n{cuerpo}", encoding="utf-8")
    return carpeta


def test_el_corpus_real_da_un_fragmento_por_seccion_con_su_fuente():
    documentos = ri.leer_corpus()
    assert len({d.metadata["origen"] for d in documentos}) >= 3
    for d in documentos:
        assert d.metadata["fuente"].startswith(f"{d.metadata['origen']}, sección ")
        assert d.page_content.startswith("TEMA: ")


def test_indexar_dos_veces_no_duplica_ni_recalcula(tmp_path):
    corpus = corpus_de_prueba(tmp_path / "c", a=["Uno", "Dos"])
    emb = Contador(size=32)
    ri.indexar_corpus(corpus, tmp_path / "i", emb)
    assert ri.indexar_corpus(corpus, tmp_path / "i", emb) == {"calculados": 0, "borrados": 0, "total": 2}
    assert emb.textos == 2
    assert len(ri.cargar_vectorstore(tmp_path / "i", emb).get()["ids"]) == 2


def test_reindexar_actualiza_lo_cambiado_y_borra_lo_que_sobra(tmp_path):
    emb = Contador(size=32)
    corpus = corpus_de_prueba(tmp_path / "c", a=["Uno", "Dos"], b=["Tres"])
    ri.indexar_corpus(corpus, tmp_path / "i", emb)
    corpus_de_prueba(corpus, a=["Uno cambiado"])
    assert ri.indexar_corpus(corpus, tmp_path / "i", emb) == {"calculados": 1, "borrados": 2, "total": 1}
    assert "Uno cambiado" in ri.abrir_indice(tmp_path / "i", emb).get()["documents"][0]


def test_la_busqueda_trae_primero_el_fragmento_identico(tmp_path):
    corpus = corpus_de_prueba(tmp_path / "c", a=["Uno", "Dos", "Tres"])
    emb = DeterministicFakeEmbedding(size=32)
    ri.indexar_corpus(corpus, tmp_path / "i", emb)
    buscado = ri.leer_corpus(corpus)[1]
    resultados = ri.buscar_similares(buscado.page_content, ri.cargar_vectorstore(tmp_path / "i", emb), k=2)
    assert len(resultados) == 2
    assert resultados[0][0].metadata["fuente"] == "a.txt, sección 2. Dos"


def test_una_carpeta_vacia_no_vacia_el_indice(tmp_path):
    emb = DeterministicFakeEmbedding(size=32)
    corpus = corpus_de_prueba(tmp_path / "c", a=["Uno"])
    ri.indexar_corpus(corpus, tmp_path / "i", emb)
    with pytest.raises(ValueError):
        ri.indexar_corpus(corpus_de_prueba(corpus), tmp_path / "i", emb)
    assert len(ri.cargar_vectorstore(tmp_path / "i", emb).get()["ids"]) == 1


def test_sin_indexar_avisa_como_hacerlo(tmp_path):
    with pytest.raises(ri.VectorStoreVacio, match="src.rag_indexer"):
        ri.cargar_vectorstore(tmp_path, DeterministicFakeEmbedding(size=32))
