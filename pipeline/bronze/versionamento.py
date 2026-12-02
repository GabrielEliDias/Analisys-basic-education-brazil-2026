"""Política de reexecução da bronze: o que fazer quando o arquivo JÁ existe.

Na primeira execução não há dúvida — tudo é baixado. A pergunta aparece quando
alguém roda o pipeline de novo (semana que vem, outro computador, a banca):

  * o INEP às vezes republica um arquivo corrigido na MESMA URL;
  * o IBGE revisa o PIB dos anos anteriores a cada nova divulgação, e a API do
    SIDRA não informa ETag, Last-Modified nem tamanho;
  * arquivos grandes (Censo Escolar, ~30 MB/ano) custam tempo para rebaixar.

Quando a política manda BAIXAR por cima de um arquivo existente, o pipeline
move o anterior para <raiz_dados>/bronze/_historico/ antes — nada é perdido.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from .download import InfoRemota


class Acao(Enum):
    PULAR = "pular"    # mantém o arquivo local como está
    BAIXAR = "baixar"  # baixa de novo; o anterior vai para _historico/


def decidir_acao(
    destino: Path,
    registro_anterior: dict[str, str] | None,
    remoto: InfoRemota,
) -> Acao:
    """Decide se um arquivo que já existe em `destino` deve ser baixado de novo.

    Parâmetros
    ----------
    destino:
        Caminho do arquivo local (sempre existe quando esta função é chamada).
    registro_anterior:
        Linha do manifesto da última coleta desse arquivo, ou None se o arquivo
        está no disco mas não no manifesto (ex.: copiado à mão). Campos úteis:
        "tamanho_bytes", "sha256", "http_etag", "http_last_modified", "coletado_em".
    remoto:
        Resultado do HEAD feito agora: remoto.tamanho_bytes, remoto.etag,
        remoto.last_modified. Qualquer um pode ser None — a API do SIDRA, por
        exemplo, não devolve nenhum deles.

    TODO: implementar a política (5–10 linhas).
    """
    raise NotImplementedError("defina a política de reexecução em decidir_acao()")
