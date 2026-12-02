"""Download e verificação de integridade dos arquivos brutos.

Regras da bronze aplicadas aqui:
  * o conteúdo é gravado byte a byte como veio da fonte (zips não são extraídos);
  * a gravação é atômica (.part -> rename), então uma queda de rede nunca deixa
    um arquivo pela metade com cara de arquivo válido;
  * cada download devolve os metadados de proveniência que vão para o manifesto.
"""

from __future__ import annotations

import hashlib
import json
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests
import truststore

# O servidor do INEP usa cadeia de certificados ICP-Brasil, que nem sempre está
# no pacote `certifi` usado pelo requests. O truststore delega a validação ao
# repositório de certificados do sistema operacional — sem desligar o TLS.
truststore.inject_into_ssl()

USER_AGENT = "educacao-basica-para-pipeline/0.1 (+pesquisa academica)"
TIMEOUT = (30, 300)  # (conexão, leitura) em segundos
TENTATIVAS = 3
BLOCO = 1024 * 1024


@dataclass(frozen=True)
class InfoRemota:
    """O que o servidor diz sobre o arquivo sem baixá-lo (requisição HEAD)."""

    status: int | None
    tamanho_bytes: int | None
    etag: str | None
    last_modified: str | None
    content_type: str | None


@dataclass(frozen=True)
class ResultadoDownload:
    caminho: Path
    tamanho_bytes: int
    sha256: str
    coletado_em: str
    remoto: InfoRemota


def _sessao() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


SESSAO = _sessao()


def _info_dos_headers(resp: requests.Response) -> InfoRemota:
    h = resp.headers
    tamanho = h.get("Content-Length")
    return InfoRemota(
        status=resp.status_code,
        tamanho_bytes=int(tamanho) if tamanho and tamanho.isdigit() else None,
        etag=h.get("ETag"),
        last_modified=h.get("Last-Modified"),
        content_type=h.get("Content-Type"),
    )


def consultar_remoto(url: str) -> InfoRemota:
    """HEAD na URL. APIs que não aceitam HEAD (ex.: IBGE localidades) voltam vazias."""
    try:
        resp = SESSAO.head(url, allow_redirects=True, timeout=TIMEOUT)
    except requests.RequestException:
        return InfoRemota(None, None, None, None, None)
    if resp.status_code >= 400:
        return InfoRemota(resp.status_code, None, None, None, None)
    return _info_dos_headers(resp)


def _conferir_md5_interno(z: zipfile.ZipFile, nome_zip: str) -> None:
    """Os zips do INEP trazem um md5_*.txt (formato `md5sum`) com o hash de cada
    planilha interna. Se existir, conferimos — é a garantia do próprio órgão."""
    por_nome = {Path(i.filename).name: i for i in z.infolist() if not i.is_dir()}
    for nome, info in por_nome.items():
        if not (nome.lower().startswith("md5") and nome.lower().endswith(".txt")):
            continue
        for linha in z.read(info).decode("latin-1").splitlines():
            partes = linha.strip().split(maxsplit=1)
            if len(partes) != 2:
                continue
            esperado, alvo = partes[0].lower(), partes[1].lstrip("*").strip()
            membro = por_nome.get(Path(alvo).name)
            if membro is None:
                continue
            h = hashlib.md5()
            with z.open(membro) as fh:
                for bloco in iter(lambda: fh.read(BLOCO), b""):
                    h.update(bloco)
            if h.hexdigest() != esperado:
                raise ValueError(f"{nome_zip}: md5 de {alvo} não confere com {nome}")


def _validar_conteudo(caminho: Path) -> None:
    """Checagem de integridade/tipo do arquivo baixado — não altera nada."""
    sufixo = caminho.suffix.lower()
    if sufixo in {".zip", ".xlsx"} and not zipfile.is_zipfile(caminho):
        raise ValueError(f"{caminho.name}: esperado {sufixo}, mas o conteúdo não é um zip válido")
    if sufixo == ".zip":
        with zipfile.ZipFile(caminho) as z:
            if z.testzip() is not None:
                raise ValueError(f"{caminho.name}: zip corrompido")
            _conferir_md5_interno(z, caminho.name)
    if sufixo == ".json":
        with caminho.open(encoding="utf-8") as fh:
            dados = json.load(fh)
        if not dados:
            raise ValueError(f"{caminho.name}: JSON vazio")


def baixar(url: str, destino: Path) -> ResultadoDownload:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(destino.name + ".part")

    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with SESSAO.get(url, stream=True, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                info = _info_dos_headers(resp)
                # Com gzip/deflate o Content-Length é do corpo comprimido, mas o
                # requests entrega o corpo descomprimido: não dá para comparar.
                comprimido = bool(resp.headers.get("Content-Encoding"))
                h = hashlib.sha256()
                tamanho = 0
                with temporario.open("wb") as fh:
                    for bloco in resp.iter_content(BLOCO):
                        fh.write(bloco)
                        h.update(bloco)
                        tamanho += len(bloco)

            if not comprimido and info.tamanho_bytes is not None and tamanho != info.tamanho_bytes:
                raise IOError(f"download truncado: {tamanho} de {info.tamanho_bytes} bytes")

            _validar_conteudo(temporario)
            temporario.replace(destino)
            return ResultadoDownload(
                caminho=destino,
                tamanho_bytes=tamanho,
                sha256=h.hexdigest(),
                coletado_em=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                remoto=info,
            )
        except (requests.RequestException, IOError, ValueError) as erro:
            ultimo_erro = erro
            temporario.unlink(missing_ok=True)
            if tentativa < TENTATIVAS:
                time.sleep(5 * tentativa)

    raise RuntimeError(f"falha ao baixar {url} após {TENTATIVAS} tentativas: {ultimo_erro}")


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as fh:
        for bloco in iter(lambda: fh.read(BLOCO), b""):
            h.update(bloco)
    return h.hexdigest()
