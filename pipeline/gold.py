import pandas as pd
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]

pasta_silver = raiz / "data" / "silver"
pasta_gold = raiz / "data" / "gold"

pasta_gold.mkdir(parents=True, exist_ok=True)

tabelas = {
    arquivo.stem: pd.read_parquet(arquivo)
    for arquivo in pasta_silver.rglob("*.parquet")
}

municipios = tabelas["municipios"]


def construir_h1():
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
    )

    gold = gold[
        [
            "co_municipio",
            "no_municipio",
            "ano",
            "rmb",
            "populacao",
            "pib_mil_reais",
            "pib_per_capita",
            "ideb",
            "nota_saeb",
            "indicador_rendimento"
        ]
    ]

    gold.to_parquet(
        pasta_gold / "h1_ideb_pib.parquet",
        index=False
    )

    correlacao = gold["pib_per_capita"].corr(
        gold["ideb"],
        method="spearman"
    )

    print(f"H1: {len(gold)} municipios")
    print(f"Correlacao: {correlacao:.4f}")


def construir_h2():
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

    gold = gold.dropna(subset=["abandono_em"])

    gold = gold[
        [
            "co_municipio",
            "no_municipio",
            "ano",
            "regiao",
            "abandono_em"
        ]
    ].sort_values(["ano", "no_municipio"])

    resumo = gold.groupby(
        ["ano", "regiao"]
    ).agg(
        taxa_media_abandono=("abandono_em", "mean"),
        municipios_analisados=("co_municipio", "nunique")
    ).reset_index()

    gold.to_parquet(
        pasta_gold / "h2_abandono_escolar.parquet",
        index=False
    )

    resumo.to_parquet(
        pasta_gold / "h2_resumo_anual.parquet",
        index=False
    )

    comparativo = resumo.pivot(
        index="ano",
        columns="regiao",
        values="taxa_media_abandono"
    )

    reducao_rmb = (
        comparativo.loc[2013, "RMB"]
        - comparativo.loc[2023, "RMB"]
    )

    reducao_interior = (
        comparativo.loc[2013, "Interior"]
        - comparativo.loc[2023, "Interior"]
    )

    diferenca = reducao_rmb - reducao_interior

    print(f"H2: {len(gold)} registros")
    print(f"Diferenca: {diferenca:.2f} p.p.")


def construir_h3():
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

    censo["infraestrutura"] = (
        censo["infraestrutura_completa"].map({
            True: "Completa",
            False: "Deficiente"
        })
    )

    gold = censo.merge(
        tdi[["co_entidade", "co_municipio", "tdi_ef"]],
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
            "in_internet",
            "in_agua_potavel",
            "saneamento_adequado",
            "infraestrutura",
            "tdi_ef"
        ]
    ]

    resumo = gold.groupby("infraestrutura").agg(
        quantidade_escolas=("co_entidade", "nunique"),
        media_distorcao=("tdi_ef", "mean"),
        mediana_distorcao=("tdi_ef", "median"),
        menor_distorcao=("tdi_ef", "min"),
        maior_distorcao=("tdi_ef", "max")
    ).reset_index()

    gold.to_parquet(
        pasta_gold / "h3_infraestrutura_distorcao.parquet",
        index=False
    )

    resumo.to_parquet(
        pasta_gold / "h3_resumo_infraestrutura.parquet",
        index=False
    )

    medianas = resumo.set_index(
        "infraestrutura"
    )["mediana_distorcao"]

    diferenca = medianas["Deficiente"] - medianas["Completa"]

    print(f"H3: {len(gold)} escolas")
    print(f"Diferenca: {diferenca:.2f} p.p.")


if __name__ == "__main__":
    construir_h1()
    construir_h2()
    construir_h3()

    print("Camada Gold finalizada.")