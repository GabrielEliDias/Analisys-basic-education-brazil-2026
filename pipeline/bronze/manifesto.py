"""Manifesto de proveniência da bronze (manifestos/bronze.csv).

Uma linha por arquivo bruto atualmente presente na bronze. Fica DENTRO do
repositório (versionado no git), enquanto os dados ficam fora: quem clonar sabe
exatamente o que foi coletado, de onde, quando e com qual hash — e pode conferir
se a própria reexecução chegou aos mesmos bytes.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .catalogo import RAIZ_BRONZE, RAIZ_PROJETO

CAMINHO_MANIFESTO = RAIZ_PROJETO / "manifestos" / "bronze.csv"

COLUNAS = [
    "fonte_id",
    "orgao",
    "ano",
    "arquivo",
    "caminho",
    "url",
    "coletado_em",
    "tamanho_bytes",
    "sha256",
    "http_etag",
    "http_last_modified",
    "http_content_type",
]


def chave(fonte_id: str, caminho: str) -> tuple[str, str]:
    return (fonte_id, caminho)


def ler() -> dict[tuple[str, str], dict[str, str]]:
    if not CAMINHO_MANIFESTO.exists():
        return {}
    with CAMINHO_MANIFESTO.open(encoding="utf-8", newline="") as fh:
        return {chave(r["fonte_id"], r["caminho"]): r for r in csv.DictReader(fh)}


def gravar(registros: dict[tuple[str, str], dict[str, str]]) -> None:
    CAMINHO_MANIFESTO.parent.mkdir(parents=True, exist_ok=True)
    ordenados = sorted(registros.values(), key=lambda r: (r["fonte_id"], r["caminho"]))
    with CAMINHO_MANIFESTO.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUNAS)
        w.writeheader()
        w.writerows(ordenados)


def caminho_relativo(caminho: Path) -> str:
    """Caminho relativo à raiz da bronze, com '/'.

    Relativo à bronze (e não ao disco) para o manifesto valer em qualquer
    máquina, onde quer que cada pessoa tenha posto a raiz de dados.
    """
    return caminho.resolve().relative_to(RAIZ_BRONZE.resolve()).as_posix()
