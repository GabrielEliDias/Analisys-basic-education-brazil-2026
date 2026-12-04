"""Camada gold: uma tabela pronta por hipótese, para a análise final e o dashboard.

Uso (na raiz do projeto, depois da silver):
    uv run python pipeline/gold.py

Lê data/silver/*.parquet e grava data/gold/<tabela>.parquet. Sempre recria tudo.

Aqui entram os recortes de cada hipótese (ano, rede, grupo de escolas) e a
remoção dos dados que não servem para a análise (anos atípicos, linhas sem a
medida principal). Cada recorte é uma linha do registro de decisões (nº 21 em
diante). Colunas e análise sugerida de cada tabela: docs/dicionario_gold.md.
"""

import numpy as np
import pandas as pd

from silver import SILVER, RAIZ, confere

GOLD = RAIZ / "data" / "gold"
REDES_PUBLICAS = ["Federal", "Estadual", "Municipal"]

ANO_H1 = 2019                      # registro nº 12
ANOS_ATIPICOS_H2 = [2020, 2023]    # abandono perto de zero (registros nº 19 e nº 22)


def ler(tabela: str) -> pd.DataFrame:
    return pd.read_parquet(SILVER / f"{tabela}.parquet")


# ---------------------------------------------------------------- H1

def h1_ideb_pib_municipal() -> pd.DataFrame:
    """IDEB dos anos iniciais (rede pública) × PIB per capita, por município, em 2019."""
    ideb = ler("ideb_municipios").query("rede == 'Pública' and ano == @ANO_H1")
    pib = ler("pib_populacao").query("ano == @ANO_H1")
    df = (ler("municipios")[["co_municipio", "no_municipio", "rmb"]]
          .merge(ideb[["co_municipio", "ideb", "nota_saeb", "indicador_rendimento"]], on="co_municipio")
          .merge(pib[["co_municipio", "pib_mil_reais", "populacao"]], on="co_municipio"))

    # Municípios sem IDEB divulgado (participação insuficiente no SAEB) saem: não há o que comparar.
    df = df.dropna(subset=["ideb"])

    df["pib_per_capita"] = df["pib_mil_reais"] * 1000 / df["populacao"]
    # O PIB per capita varia ~50 vezes (mineração, hidrelétrica): o log deixa a escala comparável.
    df["log10_pib_per_capita"] = np.log10(df["pib_per_capita"].astype(float))
    df["quintil_pib_per_capita"] = pd.qcut(df["pib_per_capita"].astype(float), 5, labels=[1, 2, 3, 4, 5]).astype(int)

    confere(df[["pib_per_capita", "nota_saeb", "indicador_rendimento"]].notna().all().all(), "H1: município com IDEB mas sem PIB, população ou componentes")
    return df.sort_values("co_municipio").reset_index(drop=True)


# ---------------------------------------------------------------- H2

def h2_abandono_municipal() -> pd.DataFrame:
    """Abandono no ensino médio da rede pública, por município e ano, sem os anos atípicos."""
    taxa = ler("taxa_rendimento").query(
        "localizacao == 'Total' and dependencia == 'Pública' and ano not in @ANOS_ATIPICOS_H2")
    df = (ler("municipios")[["co_municipio", "no_municipio", "rmb"]]
          .merge(taxa[["co_municipio", "ano", "abandono_em"]], on="co_municipio"))
    df["grupo"] = np.where(df["rmb"], "RMB", "Interior")

    ausentes = df["abandono_em"].isna().sum()
    df = df.dropna(subset=["abandono_em"])  # município sem ensino médio público no ano
    print(f"H2: {ausentes} linhas município-ano sem taxa de abandono removidas")
    return df.drop(columns="rmb").sort_values(["co_municipio", "ano"]).reset_index(drop=True)


def h2_abandono_rmb_interior(municipal: pd.DataFrame) -> pd.DataFrame:
    """Mediana (e quartis) do abandono por grupo e ano; índice com base em 2013 = 100."""
    g = municipal.groupby(["grupo", "ano"])["abandono_em"]
    df = pd.DataFrame({
        "n_municipios": g.size(),
        "abandono_em_q1": g.quantile(0.25),
        "abandono_em_mediana": g.median(),
        "abandono_em_q3": g.quantile(0.75),
    }).reset_index()
    base = df[df["ano"] == df["ano"].min()].set_index("grupo")["abandono_em_mediana"]
    df["indice_base_2013"] = df["abandono_em_mediana"] / df["grupo"].map(base) * 100
    return df


# ---------------------------------------------------------------- H3

def h3_infraestrutura_distorcao() -> pd.DataFrame:
    """Escolas rurais públicas em atividade (2023): infraestrutura × distorção idade-série do fundamental."""
    censo = ler("censo_escolas").query(
        "localizacao == 'Rural' and dependencia in @REDES_PUBLICAS and situacao_funcionamento == 'Em atividade'")
    tdi = ler("tdi_escolas")[["co_entidade", "tdi_ef", "tdi_ef_ai", "tdi_ef_af"]]
    df = (censo.merge(tdi, on="co_entidade")
          .merge(ler("municipios")[["co_municipio", "no_municipio"]], on="co_municipio"))

    df = df.dropna(subset=["tdi_ef"])  # escola sem TDI do fundamental (não oferece a etapa)

    # Saneamento = rede pública ou fossa séptica (registro nº 20).
    df["saneamento"] = df["in_esgoto_rede_publica"] | df["in_esgoto_fossa_septica"]
    tem = df[["in_agua_potavel", "saneamento", "in_internet"]].astype(bool)
    df["infra_completa"] = tem.all(axis=1)
    # Grupos do enunciado da H3: completa × sem internet e sem saneamento; o resto é "parcial".
    sem_ambos = ~df["in_internet"].astype(bool) & ~df["saneamento"].astype(bool)
    df["grupo_infra"] = np.select([df["infra_completa"], sem_ambos], ["Completa", "Sem internet e saneamento"], "Parcial")

    colunas = ["co_entidade", "co_municipio", "no_municipio", "dependencia", "localizacao_diferenciada",
               "in_agua_potavel", "saneamento", "in_internet", "in_energia_inexistente", "infra_completa", "grupo_infra",
               "tdi_ef", "tdi_ef_ai", "tdi_ef_af"]
    return df[colunas].sort_values("co_entidade").reset_index(drop=True)


# ---------------------------------------------------------------- validação e saída

def validar(t: dict[str, pd.DataFrame]) -> None:
    h1 = t["gold_h1_ideb_pib_municipal"]
    confere(h1["co_municipio"].is_unique, "H1: município repetido")
    confere(len(h1) == 141, f"H1: esperava 141 municípios com IDEB 2019, achei {len(h1)}")

    h2 = t["gold_h2_abandono_municipal"]
    anos = sorted(h2["ano"].unique())
    confere(not set(anos) & set(ANOS_ATIPICOS_H2), "H2: ano atípico ficou na série")
    confere(len(anos) == 9, f"H2: esperava 9 anos, achei {anos}")
    confere(not h2.duplicated(["co_municipio", "ano"]).any(), "H2: município-ano repetido")
    rmb = h2[h2["grupo"] == "RMB"].groupby("ano")["co_municipio"].nunique()
    confere((rmb == 8).all(), f"H2: a RMB deveria ter 8 municípios em todos os anos: {rmb.to_dict()}")

    resumo = t["gold_h2_abandono_rmb_interior"]
    confere(len(resumo) == 18, f"H2: esperava 2 grupos × 9 anos no resumo, achei {len(resumo)}")

    h3 = t["gold_h3_infraestrutura_distorcao"]
    confere(h3["co_entidade"].is_unique, "H3: escola repetida")
    confere(h3[["in_agua_potavel", "in_internet", "saneamento"]].notna().all().all(), "H3: escola sem dado de infraestrutura")
    contagem = h3["grupo_infra"].value_counts()
    confere({"Completa", "Sem internet e saneamento"} <= set(contagem.index), "H3: um dos grupos comparados ficou vazio")


def tipos_simples(df: pd.DataFrame) -> pd.DataFrame:
    """Tipos comuns (float64, bool) para o notebook e o dashboard: sem os tipos anuláveis do pandas."""
    df = df.copy()
    for c in df.columns:
        if str(df[c].dtype) == "Float64":
            df[c] = df[c].astype("float64")
        elif str(df[c].dtype) == "boolean" and df[c].notna().all():
            df[c] = df[c].astype(bool)
        elif str(df[c].dtype) == "Int64" and df[c].notna().all():
            df[c] = df[c].astype("int64")
    return df


def main() -> None:
    h2_municipal = h2_abandono_municipal()
    tabelas = {
        "gold_h1_ideb_pib_municipal": h1_ideb_pib_municipal(),
        "gold_h2_abandono_municipal": h2_municipal,
        "gold_h2_abandono_rmb_interior": h2_abandono_rmb_interior(h2_municipal),
        "gold_h3_infraestrutura_distorcao": h3_infraestrutura_distorcao(),
    }
    tabelas = {nome: tipos_simples(df) for nome, df in tabelas.items()}
    validar(tabelas)
    GOLD.mkdir(parents=True, exist_ok=True)
    for nome, df in tabelas.items():
        df.to_parquet(GOLD / f"{nome}.parquet", index=False)
        print(f"{nome}: {len(df):,} linhas × {df.shape[1]} colunas")
    print(f"\nGold completa: {len(tabelas)} tabelas em {GOLD.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
