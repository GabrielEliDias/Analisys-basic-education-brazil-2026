"""Camada silver: uma tabela limpa por fonte, só com o Pará.

Uso (na raiz do projeto):
    uv run python pipeline/silver.py

Lê os arquivos de data/bronze (de dentro dos zips, sem extrair) e grava
data/silver/<tabela>.parquet. Sempre recria tudo.

O que a silver faz: filtra o Pará, escolhe as colunas usadas pelas hipóteses,
dá nomes estáveis, tipa os valores, transforma os marcadores de "sem dado" em
nulo e confere a qualidade. Se encontrar um valor que não sabe interpretar ou
uma regra de qualidade quebrada, para com erro: nada de silêncio.
O que não faz: escolher ano, rede ou grupo de cada hipótese (isso é da gold).
Decisões: docs/registro_decisoes.md (nº 13 em diante).
"""

import io
import json
import zipfile
from pathlib import Path

import pandas as pd
from python_calamine import CalamineWorkbook

RAIZ = Path(__file__).resolve().parents[1]
BRONZE = RAIZ / "data" / "bronze"
SILVER = RAIZ / "data" / "silver"

# Marcadores que as fontes usam para "sem dado" (INEP: "-", "--"; SIDRA: "...").
# Qualquer outro texto numa coluna numérica é tratado como inválido e para o script.
AUSENTES = {"", "-", "--", "..."}

DEPENDENCIA = {  # rótulos das taxas de rendimento mudam de grafia entre os anos
    "Total": "Total", "Federal": "Federal", "Estadual": "Estadual", "Municipal": "Municipal",
    "Publico": "Pública", "Pública": "Pública",
    "Privada": "Privada", "Particular": "Privada",
}
LOCALIZACAO = {"Total", "Urbana", "Rural"}
REDES_IDEB = {"Pública", "Municipal", "Estadual", "Federal"}


class ErroQualidade(Exception):
    pass


def confere(condicao: bool, mensagem: str) -> None:
    if not condicao:
        raise ErroQualidade(mensagem)


# ---------------------------------------------------------------- conversões

def numero(valores: pd.Series, coluna: str) -> pd.Series:
    """Converte para float. Marcadores de ausência viram nulo; qualquer outro
    texto não numérico é inválido e interrompe o script mostrando os valores."""
    texto = valores.astype("string").str.strip()
    ausente = texto.isna() | texto.isin(AUSENTES)
    convertido = pd.to_numeric(texto.where(~ausente), errors="coerce")
    invalidos = texto[~ausente & convertido.isna()]
    confere(invalidos.empty, f"{coluna}: valores inválidos {invalidos.value_counts().head(10).to_dict()}")
    return convertido.astype("Float64")


def inteiro(valores: pd.Series, coluna: str) -> pd.Series:
    """Códigos e anos: obrigatórios e inteiros (o INEP grava 1500107 como 1500107.0)."""
    n = numero(valores, coluna)
    confere(n.notna().all(), f"{coluna}: {n.isna().sum()} valores ausentes num campo obrigatório")
    confere((n % 1 == 0).all(), f"{coluna}: valores não inteiros {n[n % 1 != 0].head().tolist()}")
    return n.astype("int64")


def indicador(valores: pd.Series, coluna: str) -> pd.Series:
    """Colunas IN_* do Censo: 0/1 → booleano (nulo fica nulo)."""
    n = numero(valores, coluna)
    confere(n.dropna().isin([0, 1]).all(), f"{coluna}: valores fora de 0/1 {n[~n.isin([0, 1]) & n.notna()].unique()[:5]}")
    return n.map({0: False, 1: True}).astype("boolean")


# ---------------------------------------------------------------- leitura

def planilha(caminho_zip: Path) -> list[list]:
    """Primeira aba do único .xlsx dentro do zip (o zip também traz .ods, md5 e lixo como Thumbs.db)."""
    with zipfile.ZipFile(caminho_zip) as z:
        xlsx = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
        confere(len(xlsx) == 1, f"{caminho_zip.name}: esperava 1 xlsx, achei {xlsx}")
        wb = CalamineWorkbook.from_filelike(io.BytesIO(z.read(xlsx[0])))
    return wb.get_sheet_by_index(0).to_python()


def linha_que_comeca_com(linhas: list[list], texto: str) -> int:
    return next(i for i, l in enumerate(linhas) if l and str(l[0]).strip() == texto)


def sidra(arquivo: str, valor: str, unidade: str) -> pd.DataFrame:
    dados = json.loads((BRONZE / arquivo).read_text(encoding="utf-8"))
    df = pd.DataFrame(dados[1:])  # a primeira linha da API é o cabeçalho descritivo
    outras = set(df["MN"]) - {unidade}
    confere(not outras, f"{arquivo}: esperava a unidade {unidade!r}, veio também {outras}")
    return pd.DataFrame({
        "co_municipio": inteiro(df["D1C"], "D1C"),
        "no_municipio": df["D1N"].str.removesuffix(" - PA"),
        "ano": inteiro(df["D3N"], "D3N"),
        valor: numero(df["V"], valor),
    })


# ---------------------------------------------------------------- tabelas

def municipios() -> pd.DataFrame:
    base = sidra("ibge_pib_municipios/sidra_5938_pib_municipios_pa.json", "v", "Mil Reais")
    df = base[["co_municipio", "no_municipio"]].drop_duplicates("co_municipio")

    linhas = CalamineWorkbook.from_path(str(BRONZE / "ibge_composicao_rm/Composicao_RM_2023.xlsx")) \
        .get_sheet_by_index(0).to_python()
    rm = pd.DataFrame(linhas[1:], columns=linhas[0])
    rm = rm[rm["SIGLA_UF"] == "PA"]
    rm = pd.DataFrame({"co_municipio": inteiro(rm["COD_MUN"], "COD_MUN"), "rm": rm["NOME_CATMETROPOL"]})
    confere(rm["co_municipio"].isin(df["co_municipio"]).all(), "composição RM: município do PA fora da lista do SIDRA")

    df = df.merge(rm, on="co_municipio", how="left")
    df["rmb"] = df["rm"].eq("Região Metropolitana de Belém")
    return df.sort_values("co_municipio").reset_index(drop=True)


def pib_populacao() -> pd.DataFrame:
    pib = sidra("ibge_pib_municipios/sidra_5938_pib_municipios_pa.json", "pib_mil_reais", "Mil Reais")
    pop = sidra("ibge_populacao_estimada/sidra_6579_populacao_estimada_pa.json", "populacao", "Pessoas")
    df = pib.drop(columns="no_municipio").merge(pop.drop(columns="no_municipio"), on=["co_municipio", "ano"], how="outer")
    pop_ok = df["populacao"].dropna()
    confere((pop_ok % 1 == 0).all(), "população não inteira")
    df["populacao"] = df["populacao"].astype("Int64")
    return df.sort_values(["co_municipio", "ano"]).reset_index(drop=True)


def ideb_municipios() -> pd.DataFrame:
    linhas = planilha(BRONZE / "inep_ideb_municipios/divulgacao_anos_iniciais_municipios_2023.zip")
    i = linha_que_comeca_com(linhas, "SG_UF")
    bruto = pd.DataFrame(linhas[i + 1:], columns=linhas[i])
    bruto = bruto[bruto["SG_UF"] == "PA"]

    partes = []
    for ano in range(2005, 2024, 2):
        partes.append(pd.DataFrame({
            "co_municipio": inteiro(bruto["CO_MUNICIPIO"], "CO_MUNICIPIO"),
            "rede": bruto["REDE"].str.strip(),
            "ano": ano,
            "ideb": numero(bruto[f"VL_OBSERVADO_{ano}"], f"VL_OBSERVADO_{ano}"),
            "nota_saeb": numero(bruto[f"VL_NOTA_MEDIA_{ano}"], f"VL_NOTA_MEDIA_{ano}"),
            "indicador_rendimento": numero(bruto[f"VL_INDICADOR_REND_{ano}"], f"VL_INDICADOR_REND_{ano}"),
        }))
    df = pd.concat(partes, ignore_index=True)
    redes = set(df["rede"]) - REDES_IDEB
    confere(not redes, f"IDEB: rede desconhecida {redes}")
    publica = df.loc[df["rede"] == "Pública", "co_municipio"].nunique()
    confere(publica == 144, f"IDEB: a rede Pública deveria ter os 144 municípios, tem {publica}")
    return df.sort_values(["co_municipio", "rede", "ano"]).reset_index(drop=True)


def _rotulo(linhas: list[list], ih: int, col: int) -> str:
    """Texto do cabeçalho de uma coluna. Células mescladas só têm valor na
    primeira coluna, então nas duas linhas de cima vale a última célula
    preenchida à esquerda."""
    partes = []
    for k in (0, 1):
        linha = linhas[ih + k]
        partes.append(next((str(linha[c]) for c in range(col, -1, -1) if str(linha[c]).strip()), ""))
    partes.append(str(linhas[ih + 2][col]))
    return " ".join(partes)


# Posição das colunas nas taxas de rendimento, igual nos 11 anos (registro nº 15).
# Cada coluna tem as palavras que o cabeçalho precisa conter.
COLUNAS_RENDIMENTO = {
    "aprovacao_ef": (7, ["Aprova", "Fundamental", "Total"]),
    "aprovacao_em": (19, ["Aprova", "Médio", "Total"]),
    "reprovacao_ef": (25, ["Reprova", "Fundamental", "Total"]),
    "reprovacao_em": (37, ["Reprova", "Médio", "Total"]),
    "abandono_ef": (43, ["Abandono", "Fundamental", "Total"]),
    "abandono_em": (55, ["Abandono", "Médio", "Total"]),
}


def taxa_rendimento() -> pd.DataFrame:
    partes = []
    for caminho in sorted((BRONZE / "inep_taxa_rendimento_municipios").glob("*.zip")):
        linhas = planilha(caminho)
        ih = linha_que_comeca_com(linhas, "Ano")
        for nome, (col, palavras) in COLUNAS_RENDIMENTO.items():
            rotulo = _rotulo(linhas, ih, col)
            confere(all(p in rotulo for p in palavras), f"{caminho.name}: coluna {col} ({nome}) tem cabeçalho inesperado: {rotulo!r}")

        dados = pd.DataFrame([l for l in linhas[ih + 1:] if len(l) > 3 and str(l[2]).strip() == "PA"])
        df = pd.DataFrame({
            "ano": inteiro(dados[0], "Ano"),
            "co_municipio": inteiro(dados[3], "Código do Município"),
            "localizacao": dados[5].astype(str).str.strip(),
            "dependencia": dados[6].astype(str).str.strip(),
        })
        for nome, (col, _) in COLUNAS_RENDIMENTO.items():
            df[nome] = numero(dados[col], f"{caminho.name}:{nome}")

        confere(df["ano"].nunique() == 1, f"{caminho.name}: mais de um ano no arquivo")
        confere(df["localizacao"].isin(LOCALIZACAO).all(), f"{caminho.name}: localização desconhecida {set(df['localizacao']) - LOCALIZACAO}")
        desconhecidas = set(df["dependencia"]) - set(DEPENDENCIA)
        confere(not desconhecidas, f"{caminho.name}: dependência desconhecida {desconhecidas}")
        df["dependencia"] = df["dependencia"].map(DEPENDENCIA)
        partes.append(df)

    df = pd.concat(partes, ignore_index=True)
    # Aprovação + reprovação + abandono = 100% em cada etapa (tolerância de arredondamento).
    # Aprovação e reprovação só servem a esta conferência e não ficam na tabela.
    for etapa in ("ef", "em"):
        soma = df[[f"aprovacao_{etapa}", f"reprovacao_{etapa}", f"abandono_{etapa}"]].sum(axis=1, skipna=False)
        fora = df[soma.notna() & ((soma - 100).abs() > 0.2)]
        confere(fora.empty, f"taxas ({etapa}) não somam 100 em {len(fora)} linhas:\n{fora.head()}")
    df = df.drop(columns=["aprovacao_ef", "aprovacao_em", "reprovacao_ef", "reprovacao_em"])
    return df.sort_values(["ano", "co_municipio", "localizacao", "dependencia"]).reset_index(drop=True)


def tdi_escolas() -> pd.DataFrame:
    linhas = planilha(BRONZE / "inep_tdi_escolas/TDI_2023_ESCOLAS.zip")
    i = linha_que_comeca_com(linhas, "NU_ANO_CENSO")
    bruto = pd.DataFrame(linhas[i + 1:], columns=linhas[i])
    bruto = bruto[bruto["SG_UF"] == "PA"]
    df = pd.DataFrame({
        "co_entidade": inteiro(bruto["CO_ENTIDADE"], "CO_ENTIDADE"),
        "co_municipio": inteiro(bruto["CO_MUNICIPIO"], "CO_MUNICIPIO"),
        "localizacao": bruto["NO_CATEGORIA"].str.strip(),
        "dependencia": bruto["NO_DEPENDENCIA"].str.strip(),
        "tdi_ef": numero(bruto["FUN_CAT_0"], "FUN_CAT_0"),
        "tdi_ef_ai": numero(bruto["FUN_AI_CAT_0"], "FUN_AI_CAT_0"),
        "tdi_ef_af": numero(bruto["FUN_AF_CAT_0"], "FUN_AF_CAT_0"),
        "tdi_em": numero(bruto["MED_CAT_0"], "MED_CAT_0"),
    })
    confere(df["localizacao"].isin({"Urbana", "Rural"}).all(), "TDI: localização desconhecida")
    confere(df["dependencia"].isin({"Federal", "Estadual", "Municipal", "Privada"}).all(), "TDI: dependência desconhecida")
    return df.sort_values("co_entidade").reset_index(drop=True)


INFRA = ["IN_AGUA_POTAVEL", "IN_ESGOTO_REDE_PUBLICA", "IN_ESGOTO_FOSSA_SEPTICA", "IN_ESGOTO_FOSSA_COMUM",
         "IN_ESGOTO_INEXISTENTE", "IN_INTERNET", "IN_BANDA_LARGA", "IN_ENERGIA_INEXISTENTE", "IN_BANHEIRO"]
CODIGOS_CENSO = {  # dicionário de dados do Censo Escolar 2023 (anexo I do zip)
    "TP_LOCALIZACAO": {1: "Urbana", 2: "Rural"},
    "TP_DEPENDENCIA": {1: "Federal", 2: "Estadual", 3: "Municipal", 4: "Privada"},
    "TP_SITUACAO_FUNCIONAMENTO": {1: "Em atividade", 2: "Paralisada", 3: "Extinta", 4: "Extinta em anos anteriores"},
    "TP_LOCALIZACAO_DIFERENCIADA": {0: "Não", 1: "Assentamento", 2: "Terra indígena", 3: "Quilombola", 8: "Povos e comunidades tradicionais"},
}


def censo_escolas() -> pd.DataFrame:
    with zipfile.ZipFile(BRONZE / "inep_censo_escolar/microdados_censo_escolar_2023.zip") as z:
        nome = next(n for n in z.namelist() if n.endswith("microdados_ed_basica_2023.csv"))
        with z.open(nome) as fh:
            bruto = pd.read_csv(fh, sep=";", encoding="latin-1", dtype=str, keep_default_na=False,
                                usecols=["CO_UF", "CO_MUNICIPIO", "CO_ENTIDADE", *CODIGOS_CENSO, *INFRA])
    bruto = bruto[bruto["CO_UF"] == "15"]

    df = pd.DataFrame({
        "co_entidade": inteiro(bruto["CO_ENTIDADE"], "CO_ENTIDADE"),
        "co_municipio": inteiro(bruto["CO_MUNICIPIO"], "CO_MUNICIPIO"),
    })
    for coluna, codigos in CODIGOS_CENSO.items():
        n = numero(bruto[coluna], coluna)
        desconhecidos = set(n.dropna()) - set(codigos)
        confere(not desconhecidos, f"{coluna}: códigos fora do dicionário {desconhecidos}")
        df[coluna.removeprefix("TP_").lower()] = n.map(codigos)
    for coluna in INFRA:
        df[coluna.lower()] = indicador(bruto[coluna], coluna)

    # Banda larga é "não aplicável" (vazio) para escolas sem internet: vira False.
    sem_internet = df["in_internet"].eq(False)
    vazio = df["in_banda_larga"].isna()
    confere(not (vazio & ~sem_internet & df["in_internet"].notna()).any(), "banda larga vazia em escola com internet")
    df.loc[vazio & sem_internet, "in_banda_larga"] = False
    return df.sort_values("co_entidade").reset_index(drop=True)


# ---------------------------------------------------------------- validação

def validar(t: dict[str, pd.DataFrame]) -> None:
    codigos = set(t["municipios"]["co_municipio"])
    confere(len(codigos) == 144, f"esperava 144 municípios, achei {len(codigos)}")
    confere(all(len(str(c)) == 7 and str(c).startswith("15") for c in codigos), "código de município fora do padrão do PA")
    confere(t["municipios"]["rmb"].sum() == 8, "a RM de Belém deveria ter 8 municípios")
    for nome, df in t.items():
        fora = set(df["co_municipio"]) - codigos
        confere(not fora, f"{nome}: municípios fora da lista do PA {sorted(fora)[:5]}")

    chaves = {
        "municipios": ["co_municipio"],
        "pib_populacao": ["co_municipio", "ano"],
        "ideb_municipios": ["co_municipio", "rede", "ano"],
        "taxa_rendimento": ["ano", "co_municipio", "localizacao", "dependencia"],
        "tdi_escolas": ["co_entidade"],
        "censo_escolas": ["co_entidade"],
    }
    for nome, chave in chaves.items():
        dup = t[nome].duplicated(chave).sum()
        confere(dup == 0, f"{nome}: {dup} linhas com chave duplicada {chave}")

    faixas = {
        "taxa_rendimento": (["abandono_ef", "abandono_em"], 0, 100),
        "tdi_escolas": (["tdi_ef", "tdi_ef_ai", "tdi_ef_af", "tdi_em"], 0, 100),
        "ideb_municipios": (["ideb", "nota_saeb"], 0, 10),
        "pib_populacao": (["pib_mil_reais"], 0, float("inf")),
    }
    confere((t["pib_populacao"]["populacao"].dropna() > 0).all(), "população zero ou negativa")
    for nome, (colunas, minimo, maximo) in faixas.items():
        for c in colunas:
            v = t[nome][c].dropna()
            confere(v.between(minimo, maximo).all(), f"{nome}.{c}: valores fora de [{minimo}, {maximo}]: {v[~v.between(minimo, maximo)].head().tolist()}")
    ir = t["ideb_municipios"]["indicador_rendimento"].dropna()
    confere(ir.between(0, 1).all(), "indicador de rendimento fora de [0, 1]")

    # IDEB = nota padronizada × indicador de rendimento (definição do INEP).
    i = t["ideb_municipios"].dropna(subset=["ideb", "nota_saeb", "indicador_rendimento"])
    diferenca = (i["ideb"] - i["nota_saeb"] * i["indicador_rendimento"]).abs()
    confere((diferenca <= 0.051).all(), f"IDEB diferente de nota × rendimento em {(diferenca > 0.051).sum()} linhas")

    por_ano = t["taxa_rendimento"].groupby("ano")["co_municipio"].nunique()
    confere(len(por_ano) == 11 and (por_ano == 144).all(), f"taxas de rendimento sem os 144 municípios em algum ano: {por_ano.to_dict()}")

    so_tdi = set(t["tdi_escolas"]["co_entidade"]) - set(t["censo_escolas"]["co_entidade"])
    confere(not so_tdi, f"{len(so_tdi)} escolas da TDI não existem no Censo")

    # A TDI do fundamental fica entre a dos anos iniciais e a dos anos finais.
    tdi = t["tdi_escolas"].dropna(subset=["tdi_ef", "tdi_ef_ai", "tdi_ef_af"])
    menor = tdi[["tdi_ef_ai", "tdi_ef_af"]].min(axis=1) - 0.1
    maior = tdi[["tdi_ef_ai", "tdi_ef_af"]].max(axis=1) + 0.1
    confere(tdi["tdi_ef"].between(menor, maior).all(), "TDI do fundamental fora do intervalo entre anos iniciais e finais")

    # A mesma escola tem a mesma localização, rede e município na TDI e no Censo.
    juntas = t["tdi_escolas"].merge(t["censo_escolas"], on="co_entidade", suffixes=("_tdi", "_censo"))
    for c in ["localizacao", "dependencia", "co_municipio"]:
        diverge = (juntas[f"{c}_tdi"] != juntas[f"{c}_censo"]).sum()
        confere(diverge == 0, f"{diverge} escolas com {c} diferente na TDI e no Censo")

    # "Sem esgoto" não pode vir junto com algum tipo de esgoto.
    c = t["censo_escolas"].dropna(subset=["in_esgoto_inexistente"])
    algum = c[["in_esgoto_rede_publica", "in_esgoto_fossa_septica", "in_esgoto_fossa_comum"]].any(axis=1)
    confere(not (c["in_esgoto_inexistente"] & algum).any(), "escola marcada sem esgoto e com algum tipo de esgoto")


def relatorio(t: dict[str, pd.DataFrame]) -> None:
    for nome, df in t.items():
        print(f"\n{nome}: {len(df):,} linhas × {df.shape[1]} colunas")
        nulos = df.isna().sum()
        for coluna, n in nulos[nulos > 0].items():
            print(f"    nulos em {coluna:24s} {n:7,} ({n / len(df):6.1%})")


def main() -> None:
    tabelas = {
        "municipios": municipios(),
        "pib_populacao": pib_populacao(),
        "ideb_municipios": ideb_municipios(),
        "taxa_rendimento": taxa_rendimento(),
        "tdi_escolas": tdi_escolas(),
        "censo_escolas": censo_escolas(),
    }
    validar(tabelas)
    SILVER.mkdir(parents=True, exist_ok=True)
    for nome, df in tabelas.items():
        df.to_parquet(SILVER / f"{nome}.parquet", index=False)
    relatorio(tabelas)
    print(f"\nSilver completa: {len(tabelas)} tabelas em {SILVER.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
