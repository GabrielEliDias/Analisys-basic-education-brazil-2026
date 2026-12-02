"""Ingestão da camada bronze.

Uso (na raiz do projeto):
    uv run python -m pipeline.bronze                       # coleta tudo do catálogo
    uv run python -m pipeline.bronze --simular             # só consulta tamanhos (HEAD)
    uv run python -m pipeline.bronze --fontes ibge_pib_municipios,inep_ideb_municipios
    uv run python -m pipeline.bronze --anos 2019-2023
    uv run python -m pipeline.bronze --forcar              # rebaixa tudo, ignorando a política
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime, timezone

from . import manifesto
from .catalogo import RAIZ_BRONZE, Arquivo, Fonte, carregar_catalogo
from .download import baixar, consultar_remoto
from .versionamento import Acao, decidir_acao


def _intervalo_anos(texto: str) -> set[int]:
    if "-" in texto:
        ini, fim = (int(x) for x in texto.split("-"))
        return set(range(ini, fim + 1))
    return {int(x) for x in texto.split(",")}


def _selecionar(fontes: list[Fonte], ids: set[str] | None, anos: set[int] | None) -> list[tuple[Fonte, Arquivo]]:
    if ids:
        desconhecidos = ids - {f.id for f in fontes}
        if desconhecidos:
            sys.exit(f"fontes inexistentes no catálogo: {', '.join(sorted(desconhecidos))}")
    selecionados = []
    for f in fontes:
        if ids and f.id not in ids:
            continue
        for a in f.arquivos:
            # Arquivos sem ano (séries completas, APIs) sempre entram.
            if anos and a.ano is not None and a.ano not in anos:
                continue
            selecionados.append((f, a))
    return selecionados


def _mb(n: int | str | None) -> str:
    return "?" if n in (None, "") else f"{int(n) / 1024**2:,.1f} MB"


def _arquivar(arquivo: Arquivo, registro: dict[str, str] | None) -> None:
    """Move a versão atual para _historico/ antes de sobrescrever."""
    atual = arquivo.destino()
    carimbo = (registro or {}).get("coletado_em") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    carimbo = carimbo.replace(":", "").replace("+0000", "Z")
    alvo = RAIZ_BRONZE / "_historico" / arquivo.fonte_id / arquivo.particao / f"{carimbo}__{arquivo.nome}"
    alvo.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(atual, alvo)


def simular(selecao: list[tuple[Fonte, Arquivo]]) -> None:
    total = 0
    print(f"{'fonte':34} {'ano':>5} {'status':>6} {'tamanho':>10}  arquivo")
    for f, a in selecao:
        info = consultar_remoto(a.url)
        total += info.tamanho_bytes or 0
        print(f"{f.id:34} {a.ano or '-':>5} {info.status or '-':>6} {_mb(info.tamanho_bytes):>10}  {a.nome}")
    print(f"\nTotal conhecido: {_mb(total)} (APIs sem Content-Length aparecem como '?')")


def executar(selecao: list[tuple[Fonte, Arquivo]], forcar: bool) -> int:
    registros = manifesto.ler()
    falhas = 0

    for f, a in selecao:
        destino = a.destino()
        rel = manifesto.caminho_relativo(destino)
        k = manifesto.chave(f.id, rel)
        anterior = registros.get(k)
        rotulo = f"[{f.id} {a.ano or ''}]".replace(" ]", "]")

        if destino.exists() and not forcar:
            acao = decidir_acao(destino, anterior, consultar_remoto(a.url))
            if acao is Acao.PULAR:
                print(f"{rotulo} mantido ({a.nome})")
                continue

        if destino.exists():
            _arquivar(a, anterior)

        try:
            r = baixar(a.url, destino)
        except RuntimeError as erro:
            falhas += 1
            print(f"{rotulo} FALHOU: {erro}", file=sys.stderr)
            continue

        registros[k] = {
            "fonte_id": f.id,
            "orgao": f.orgao,
            "ano": "" if a.ano is None else str(a.ano),
            "arquivo": a.nome,
            "caminho": rel,
            "url": a.url,
            "coletado_em": r.coletado_em,
            "tamanho_bytes": str(r.tamanho_bytes),
            "sha256": r.sha256,
            "http_etag": r.remoto.etag or "",
            "http_last_modified": r.remoto.last_modified or "",
            "http_content_type": r.remoto.content_type or "",
        }
        # Grava a cada arquivo: se o processo cair no meio, o manifesto
        # continua fiel ao que já está no disco.
        manifesto.gravar(registros)
        print(f"{rotulo} baixado {_mb(r.tamanho_bytes)} sha256={r.sha256[:12]}…")

    return falhas


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m pipeline.bronze", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fontes", help="ids do catálogo separados por vírgula")
    p.add_argument("--anos", help="ex.: 2013-2023 ou 2019,2021,2023")
    p.add_argument("--simular", action="store_true", help="só consulta os servidores, não baixa")
    p.add_argument("--forcar", action="store_true", help="rebaixa mesmo se já existir")
    args = p.parse_args()

    ids = set(args.fontes.split(",")) if args.fontes else None
    anos = _intervalo_anos(args.anos) if args.anos else None
    selecao = _selecionar(carregar_catalogo(), ids, anos)

    if args.simular:
        simular(selecao)
        return

    falhas = executar(selecao, args.forcar)
    print(f"\n{len(selecao) - falhas}/{len(selecao)} arquivos ok. Manifesto: {manifesto.CAMINHO_MANIFESTO}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
