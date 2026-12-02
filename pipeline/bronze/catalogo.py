"""Leitura do catálogo de fontes (config/fontes_bronze.yaml).

O catálogo é a única fonte de verdade sobre *o que* a bronze coleta. O código
só sabe *como* coletar. Assim, adicionar um ano ou dataset não exige mexer em
Python — e o próprio YAML vira parte da documentação de proveniência.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
CAMINHO_CATALOGO = RAIZ_PROJETO / "config" / "fontes_bronze.yaml"
CAMINHO_CONFIG_LOCAL = RAIZ_PROJETO / "config" / "local.yaml"


def _raiz_dados() -> Path:
    """Onde ficam os arquivos de dados (bronze/silver/gold).

    Ordem de precedência:
      1. variável de ambiente EDU_PARA_DADOS (útil em CI ou num uso pontual);
      2. `raiz_dados` em config/local.yaml (fora do git — cada máquina tem o seu);
      3. <projeto>/data (padrão para quem clona o repositório).

    Os dados ficam fora da pasta sincronizada (OneDrive/Google Drive) porque são
    centenas de MB reproduzíveis a partir do catálogo: sincronizá-los só gasta
    banda e pode travar arquivos enquanto o pipeline escreve.
    """
    if env := os.environ.get("EDU_PARA_DADOS"):
        return Path(env).expanduser()
    if CAMINHO_CONFIG_LOCAL.exists():
        local = yaml.safe_load(CAMINHO_CONFIG_LOCAL.read_text(encoding="utf-8")) or {}
        if raiz := local.get("raiz_dados"):
            return Path(raiz).expanduser()
    return RAIZ_PROJETO / "data"


RAIZ_DADOS = _raiz_dados()
RAIZ_BRONZE = RAIZ_DADOS / "bronze"


@dataclass(frozen=True)
class Arquivo:
    fonte_id: str
    url: str
    ano: int | None = None
    nome_arquivo: str | None = None

    @property
    def nome(self) -> str:
        """Nome do arquivo em disco: o declarado no catálogo ou o da própria URL."""
        if self.nome_arquivo:
            return self.nome_arquivo
        return Path(unquote(urlparse(self.url).path)).name

    @property
    def particao(self) -> str:
        """Partição estilo Hive (ano=2019) — legível e entendida por DuckDB/Spark."""
        return f"ano={self.ano}" if self.ano is not None else "unico"

    def destino(self, raiz: Path = RAIZ_BRONZE) -> Path:
        return raiz / self.fonte_id / self.particao / self.nome


@dataclass(frozen=True)
class Fonte:
    id: str
    orgao: str
    titulo: str
    pagina: str
    granularidade: str
    hipoteses: tuple[str, ...]
    arquivos: tuple[Arquivo, ...] = field(default_factory=tuple)
    observacao: str | None = None


def carregar_catalogo(caminho: Path = CAMINHO_CATALOGO) -> list[Fonte]:
    bruto = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    fontes: list[Fonte] = []
    ids_vistos: set[str] = set()

    for f in bruto["fontes"]:
        if f["id"] in ids_vistos:
            raise ValueError(f"id de fonte duplicado no catálogo: {f['id']}")
        ids_vistos.add(f["id"])

        arquivos = tuple(
            Arquivo(
                fonte_id=f["id"],
                url=a["url"],
                ano=a.get("ano"),
                nome_arquivo=a.get("nome_arquivo"),
            )
            for a in f["arquivos"]
        )
        destinos = [a.destino() for a in arquivos]
        if len(set(destinos)) != len(destinos):
            raise ValueError(f"{f['id']}: dois arquivos cairiam no mesmo caminho")

        fontes.append(
            Fonte(
                id=f["id"],
                orgao=f["orgao"],
                titulo=f["titulo"],
                pagina=f["pagina"],
                granularidade=f["granularidade"],
                hipoteses=tuple(f.get("hipoteses", [])),
                arquivos=arquivos,
                observacao=f.get("observacao"),
            )
        )
    return fontes
