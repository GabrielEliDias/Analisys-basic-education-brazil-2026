"""Camada Gold: uma tabela por hipótese, pronta para o notebook e o dashboard.

Uso (na raiz do projeto, depois da silver):
    uv run python pipeline/gold.py

Lê data/silver/*.parquet e grava data/gold/*.parquet. Os recortes são os
mesmos de notebooks/gold_analise.ipynb; aqui entram também as colunas que o
dashboard usa (quintis, quartis, marcação dos anos atípicos, segmentos da TDI),
para que ele só precise ler a gold, sem refazer contas.
"""

import numpy as np
import pandas as pd
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]

pasta_silver = raiz / "data" / "silver"
pasta_gold = raiz / "data" / "gold"

# Em 2020 e 2023 o abandono publicado cai para perto de zero em todo
# o Pará (efeito das regras de aprovação desses anos). Os anos ficam
# na tabela, marcados, para o dashboard poder mostrá-los ou escondê-los.
anos_atipicos_h2 = [2020, 2023]

ordem_infra = [
    "Completa",
    "Parcial",
    "Sem internet e saneamento"
]


def confere(condicao, mensagem):
    """Para a execução se uma verificação de qualidade falhar."""
    if not condicao:
        raise ValueError(f"Gold inválida: {mensagem}")


def construir_h1(tabelas):
    municipios = tabelas["municipios"]
    pib = tabelas["pib_populacao"]
    ideb = tabelas["ideb_municipios"]

    pib = pib[
        (pib["ano"] == 2019) &
        (pib["populacao"] > 0)
    ].copy()

    ideb = ideb[
        (ideb["ano"] == 2019) &
        (ideb["rede"] == "Municipal")
    ].copy()

    pib["pib_per_capita"] = (
        pib["pib_mil_reais"] * 1000
        / pib["populacao"]
    )

    gold = municipios.merge(
        pib,
        on="co_municipio",
        how="left",
        validate="one_to_one"
    )

    gold = gold.merge(
        ideb,
        on=["co_municipio", "ano"],
        how="left",
        validate="one_to_one"
    )

    gold = gold.dropna(
        subset=["pib_per_capita", "ideb"]
    ).copy()

    # O PIB per capita varia cerca de 50 vezes (mineração, hidrelétrica):
    # o log e os quintis deixam a escala comparável nos gráficos.
    pib_per_capita = gold["pib_per_capita"].astype(float)

    gold["log10_pib_per_capita"] = np.log10(pib_per_capita)

    gold["quintil_pib_per_capita"] = pd.qcut(
        pib_per_capita,
        5,
        labels=[1, 2, 3, 4, 5]
    ).astype(int)

    gold = gold[
        [
            "co_municipio",
            "no_municipio",
            "ano",
            "rmb",
            "populacao",
            "pib_mil_reais",
            "pib_per_capita",
            "log10_pib_per_capita",
            "quintil_pib_per_capita",
            "ideb",
            "nota_saeb",
            "indicador_rendimento"
        ]
    ].sort_values("co_municipio").reset_index(drop=True)

    confere(
        gold["co_municipio"].is_unique,
        "H1 com município repetido"
    )
    confere(
        gold[["nota_saeb", "indicador_rendimento"]].notna().all().all(),
        "H1 com IDEB mas sem os componentes"
    )

    correlacao = gold["pib_per_capita"].corr(
        gold["ideb"],
        method="spearman"
    )

    print(f"H1: {len(gold)} municipios")
    print(f"Correlacao: {correlacao:.4f}")

    return {"h1_ideb_pib": gold}


def construir_h2(tabelas):
    municipios = tabelas["municipios"]
    rendimento = tabelas["taxa_rendimento"]

    rendimento = rendimento[
        (rendimento["ano"].between(2013, 2023)) &
        (rendimento["localizacao"] == "Total") &
        (rendimento["dependencia"] == "Total")
    ][["co_municipio", "ano", "abandono_em"]]

    anos = pd.DataFrame({
        "ano": range(2013, 2024)
    })

    gold = municipios[
        ["co_municipio", "no_municipio", "rmb"]
    ].merge(anos, how="cross")

    gold = gold.merge(
        rendimento,
        on=["co_municipio", "ano"],
        how="left",
        validate="one_to_one"
    )

    gold["regiao"] = gold["rmb"].map({
        True: "RMB",
        False: "Interior"
    })

    gold["ano_atipico"] = gold["ano"].isin(anos_atipicos_h2)

    gold = gold.dropna(subset=["abandono_em"])

    gold = gold[
        [
            "co_municipio",
            "no_municipio",
            "ano",
            "ano_atipico",
            "regiao",
            "abandono_em"
        ]
    ].sort_values(["ano", "no_municipio"]).reset_index(drop=True)

    # Média (medida do notebook) e mediana com quartis (para o
    # dashboard mostrar a dispersão entre municípios de cada grupo).
    taxa = gold.groupby(["ano", "regiao"])["abandono_em"]

    resumo = pd.DataFrame({
        "taxa_media_abandono": taxa.mean(),
        "taxa_mediana_abandono": taxa.median(),
        "abandono_q1": taxa.quantile(0.25),
        "abandono_q3": taxa.quantile(0.75),
        "municipios_analisados": taxa.size()
    }).reset_index()

    resumo["ano_atipico"] = resumo["ano"].isin(anos_atipicos_h2)

    # Índice da média com base em 2013 = 100: mostra o ritmo de queda
    # de cada grupo na mesma escala, mesmo partindo de níveis diferentes.
    base_2013 = resumo[resumo["ano"] == 2013].set_index(
        "regiao"
    )["taxa_media_abandono"]

    resumo["indice_media_base_2013"] = (
        resumo["taxa_media_abandono"]
        / resumo["regiao"].map(base_2013) * 100
    )

    confere(
        not gold.duplicated(["co_municipio", "ano"]).any(),
        "H2 com município-ano repetido"
    )
    rmb_por_ano = resumo.loc[
        resumo["regiao"] == "RMB", "municipios_analisados"
    ]
    confere(
        (rmb_por_ano == 8).all(),
        "H2: a RMB deveria ter 8 municípios em todos os anos"
    )

    comparativo = resumo.pivot(
        index="ano",
        columns="regiao",
        values="taxa_media_abandono"
    )

    for ano_final in [2023, 2022]:
        reducao = comparativo.loc[2013] - comparativo.loc[ano_final]
        diferenca = reducao["RMB"] - reducao["Interior"]
        print(f"H2 2013-{ano_final}: diferenca de {diferenca:.2f} p.p.")

    print(f"H2: {len(gold)} registros")

    return {
        "h2_abandono_escolar": gold,
        "h2_resumo_anual": resumo
    }


def construir_h3(tabelas):
    municipios = tabelas["municipios"]
    censo = tabelas["censo_escolas"]
    tdi = tabelas["tdi_escolas"]

    censo = censo[
        (censo["localizacao"] == "Rural") &
        (censo["situacao_funcionamento"] == "Em atividade") &
        (censo["dependencia"].isin(
            ["Federal", "Estadual", "Municipal"]
        ))
    ].copy()

    censo = censo.dropna(subset=[
        "in_internet",
        "in_agua_potavel",
        "in_esgoto_rede_publica",
        "in_esgoto_fossa_septica"
    ]).copy()

    censo["saneamento_adequado"] = (
        censo["in_esgoto_rede_publica"] |
        censo["in_esgoto_fossa_septica"]
    )

    censo["infraestrutura_completa"] = (
        censo["in_internet"] &
        censo["in_agua_potavel"] &
        censo["saneamento_adequado"]
    )

    # Grupos do enunciado da H3: completa × sem internet e sem
    # saneamento. As demais escolas formam o grupo parcial.
    sem_internet_e_saneamento = (
        ~censo["in_internet"] &
        ~censo["saneamento_adequado"]
    )

    censo["infraestrutura"] = "Parcial"

    censo.loc[
        censo["infraestrutura_completa"],
        "infraestrutura"
    ] = "Completa"

    censo.loc[
        sem_internet_e_saneamento,
        "infraestrutura"
    ] = "Sem internet e saneamento"

    gold = censo.merge(
        tdi[["co_entidade", "co_municipio", "tdi_ef", "tdi_ef_ai", "tdi_ef_af"]],
        on=["co_entidade", "co_municipio"],
        how="left",
        validate="one_to_one"
    )

    gold = gold.merge(
        municipios[["co_municipio", "no_municipio"]],
        on="co_municipio",
        how="left",
        validate="many_to_one"
    )

    gold["ano"] = 2023

    gold = gold.dropna(subset=["tdi_ef"])

    gold = gold[
        [
            "co_entidade",
            "co_municipio",
            "no_municipio",
            "ano",
            "dependencia",
            "localizacao",
            "localizacao_diferenciada",
            "in_internet",
            "in_agua_potavel",
            "saneamento_adequado",
            "infraestrutura",
            "tdi_ef",
            "tdi_ef_ai",
            "tdi_ef_af"
        ]
    ].sort_values("co_entidade").reset_index(drop=True)

    resumo = gold.groupby("infraestrutura").agg(
        quantidade_escolas=("co_entidade", "nunique"),
        media_distorcao=("tdi_ef", "mean"),
        mediana_distorcao=("tdi_ef", "median"),
        menor_distorcao=("tdi_ef", "min"),
        maior_distorcao=("tdi_ef", "max")
    ).reindex(ordem_infra).reset_index()

    confere(
        gold["co_entidade"].is_unique,
        "H3 com escola repetida"
    )
    confere(
        resumo["quantidade_escolas"].notna().all(),
        "H3 com um grupo de infraestrutura vazio"
    )

    medianas = resumo.set_index(
        "infraestrutura"
    )["mediana_distorcao"]

    diferenca = (
        medianas["Sem internet e saneamento"]
        - medianas["Completa"]
    )

    print(f"H3: {len(gold)} escolas")
    print(f"Diferenca: {diferenca:.2f} p.p.")

    return {
        "h3_infraestrutura_distorcao": gold,
        "h3_resumo_infraestrutura": resumo
    }


def tipos_simples(df):
    """Troca os tipos anuláveis do pandas (Float64, boolean, Int64)
    por tipos comuns quando a coluna não tem ausentes. Assim o
    dashboard e os gráficos leem a gold sem conversões."""
    df = df.copy()

    for coluna in df.columns:
        tipo = str(df[coluna].dtype)

        if tipo == "Float64":
            df[coluna] = df[coluna].astype("float64")
        elif tipo == "boolean" and df[coluna].notna().all():
            df[coluna] = df[coluna].astype(bool)
        elif tipo == "Int64" and df[coluna].notna().all():
            df[coluna] = df[coluna].astype("int64")

    return df


def main():
    tabelas = {
        arquivo.stem: pd.read_parquet(arquivo)
        for arquivo in pasta_silver.glob("*.parquet")
    }

    gold = {
        **construir_h1(tabelas),
        **construir_h2(tabelas),
        **construir_h3(tabelas)
    }

    pasta_gold.mkdir(parents=True, exist_ok=True)

    for nome, df in gold.items():
        tipos_simples(df).to_parquet(
            pasta_gold / f"{nome}.parquet",
            index=False
        )

    print("Camada Gold finalizada.")


if __name__ == "__main__":
    main()
