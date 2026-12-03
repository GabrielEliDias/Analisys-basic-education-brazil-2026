"""Camada bronze: baixa os dados brutos exatamente como as fontes publicam.

Uso (na raiz do projeto):
    uv run python pipeline/bronze.py            # baixa só o que ainda não está na bronze
    uv run python pipeline/bronze.py --forcar   # baixa tudo de novo

Os arquivos vão para data/bronze/<fonte>/ (fora do git). Cada download é
registrado em manifestos/bronze.csv (no git) com URL, data de coleta e sha256.
Detalhes de cada fonte: docs/ficha_tecnica_datasets.md.
"""

import argparse
import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import requests
import truststore

# O INEP usa certificados da cadeia ICP-Brasil, que o requests não conhece por
# padrão; o truststore valida usando os certificados do sistema operacional.
truststore.inject_into_ssl()

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "data" / "bronze"
MANIFESTO = RAIZ / "manifestos" / "bronze.csv"

INEP_IND = "https://download.inep.gov.br/informacoes_estatisticas/indicadores_educacionais"
SIDRA = "https://apisidra.ibge.gov.br/values/t"

# (fonte, ano, url, nome do arquivo — None usa o nome que está na URL)
# As URLs do INEP mudam de formato de um ano para outro, por isso estão
# escritas uma a uma (registro de decisões nº 1).
ARQUIVOS = [
    # H1 — IDEB anos iniciais (o arquivo de 2023 traz a série 2005–2023)
    ("inep_ideb_municipios", None, "https://download.inep.gov.br/ideb/resultados/divulgacao_anos_iniciais_municipios_2023.zip", None),
    # H1 — PIB municipal e população (SIDRA, só municípios do Pará)
    ("ibge_pib_municipios", None, f"{SIDRA}/5938/n6/in%20n3%2015/v/37/p/all", "sidra_5938_pib_municipios_pa.json"),
    ("ibge_populacao_estimada", None, f"{SIDRA}/6579/n6/in%20n3%2015/v/9324/p/all", "sidra_6579_populacao_estimada_pa.json"),
    # H2 — taxas de rendimento (abandono) por município, 2013–2023
    ("inep_taxa_rendimento_municipios", 2013, f"{INEP_IND}/2013/taxa_rendimento/tx_rendimento_municipios_2013.zip", None),
    ("inep_taxa_rendimento_municipios", 2014, f"{INEP_IND}/2014/taxa_rendimento/tx_rendimento_municipios_2014.zip", None),
    ("inep_taxa_rendimento_municipios", 2015, f"{INEP_IND}/2015/taxa_rendimento/tx_rendimento_municipios_2015.zip", None),
    ("inep_taxa_rendimento_municipios", 2016, f"{INEP_IND}/2016/TAXA_REND_2016_MUNICIPIOS.zip", None),
    ("inep_taxa_rendimento_municipios", 2017, f"{INEP_IND}/2017/TAXA_REND_2017_MUNICIPIOS.zip", None),
    ("inep_taxa_rendimento_municipios", 2018, f"{INEP_IND}/2018/TX_REND_MUNICIPIOS_2018.zip", None),
    ("inep_taxa_rendimento_municipios", 2019, f"{INEP_IND}/2019/tx_rend_municipios_2019.zip", None),
    ("inep_taxa_rendimento_municipios", 2020, f"{INEP_IND}/2020/tx_rend_municipios_2020.zip", None),
    ("inep_taxa_rendimento_municipios", 2021, f"{INEP_IND}/2021/tx_rend_municipios_2021.zip", None),
    ("inep_taxa_rendimento_municipios", 2022, f"{INEP_IND}/2022/tx_rend_municipios_2022.zip", None),
    ("inep_taxa_rendimento_municipios", 2023, f"{INEP_IND}/2023/tx_rend_municipios_2023.zip", None),
    # H2 — composição da Região Metropolitana de Belém (o HTTPS do geoftp não responde)
    ("ibge_composicao_rm", None, "http://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/Situacao_2020a2029/Composicao_RM_2023.xlsx", None),
    # H3 — distorção idade-série por escola e infraestrutura das escolas (2023)
    ("inep_tdi_escolas", 2023, f"{INEP_IND}/2023/TDI_2023_ESCOLAS.zip", None),
    ("inep_censo_escolar", 2023, "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2023.zip", None),
]

COLUNAS = ["fonte", "ano", "arquivo", "url", "coletado_em", "sha256"]


def baixar(url: str, destino: Path) -> str:
    """Baixa para um .part e só renomeia no fim: uma queda de rede nunca deixa
    um arquivo pela metade com o nome do arquivo final. Devolve o sha256."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    sha = hashlib.sha256()
    with requests.get(url, stream=True, timeout=(30, 300)) as resp:
        resp.raise_for_status()
        with parcial.open("wb") as fh:
            for bloco in resp.iter_content(1024 * 1024):
                fh.write(bloco)
                sha.update(bloco)
    parcial.replace(destino)
    return sha.hexdigest()


def ler_manifesto() -> dict[str, dict]:
    if not MANIFESTO.exists():
        return {}
    with MANIFESTO.open(encoding="utf-8", newline="") as fh:
        return {linha["arquivo"]: linha for linha in csv.DictReader(fh)}


def gravar_manifesto(linhas: dict[str, dict]) -> None:
    MANIFESTO.parent.mkdir(parents=True, exist_ok=True)
    with MANIFESTO.open("w", encoding="utf-8", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(sorted(linhas.values(), key=lambda l: l["arquivo"]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Baixa os dados brutos da camada bronze.")
    parser.add_argument("--forcar", action="store_true", help="baixa de novo mesmo o que já existe")
    args = parser.parse_args()

    # caminho relativo a data/bronze; None no nome usa o nome que está na URL
    lista = [(fonte, ano, url, f"{fonte}/{nome or url.rsplit('/', 1)[-1]}") for fonte, ano, url, nome in ARQUIVOS]
    # Fontes que saíram de ARQUIVOS também saem do manifesto.
    atuais = {chave for *_, chave in lista}
    manifesto = {k: v for k, v in ler_manifesto().items() if k in atuais}
    falhas = 0

    for fonte, ano, url, chave in lista:
        destino = BRONZE / chave

        # "Já coletado" = está no disco E no manifesto. Se faltar um dos dois, baixa.
        if destino.exists() and chave in manifesto and not args.forcar:
            print(f"ok      {chave}")
            continue

        try:
            sha256 = baixar(url, destino)
        except requests.RequestException as erro:
            falhas += 1
            print(f"FALHOU  {chave}: {erro}")
            continue

        manifesto[chave] = {
            "fonte": fonte,
            "ano": ano or "",
            "arquivo": chave,
            "url": url,
            "coletado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sha256": sha256,
        }
        gravar_manifesto(manifesto)  # grava a cada arquivo para sobreviver a uma interrupção
        print(f"baixado {chave}")

    gravar_manifesto(manifesto)  # mesmo sem downloads, para tirar linhas de fontes removidas
    if falhas:
        raise SystemExit(f"\n{falhas} arquivo(s) falharam. Rode de novo para tentar só os que faltam.")
    print(f"\nBronze completa: {len(ARQUIVOS)} arquivos. Manifesto: {MANIFESTO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
