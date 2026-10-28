"""Embeddings detrás de una interfaz: el índice guarda qué modelo se usó."""
from typing import Protocol

from openai import OpenAI


class Embeddings(Protocol):
    modelo: str
    dimensiones: int

    def vectorizar(self, textos: list[str]) -> list[list[float]]: ...


class OpenAIEmbeddings:
    def __init__(self, modelo="text-embedding-3-small", dimensiones=1536):
        self.modelo = modelo
        self.dimensiones = dimensiones
        self.cliente = OpenAI()  # lee OPENAI_API_KEY del entorno

    def vectorizar(self, textos: list[str]) -> list[list[float]]:
        return [d.embedding for d in self.cliente.embeddings.create(model=self.modelo, input=textos).data]
