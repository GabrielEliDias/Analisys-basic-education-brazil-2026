"""Dashboard da camada gold: um painel por hipótese, só com estatística descritiva.

Uso (na raiz do projeto, depois de rodar pipeline/gold.py):
    uv run python -m streamlit run dashboard/app.py

Lê apenas data/gold/*.parquet, gerados por pipeline/gold.py. Não refaz recortes:
filtros e destaques são de exibição. Os critérios de cada hipótese estão em
notebooks/gold_analise.ipynb.
"""

from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

GOLD = Path(__file__).resolve().parents[1] / "data" / "gold"
TABELAS = {
    "h1": "h1_ideb_pib",
    "h2": "h2_abandono_escolar",
    "h2_resumo": "h2_resumo_anual",
    "h3": "h3_infraestrutura_distorcao",
}

# Paleta categórica de referência: os três primeiros tons continuam distinguíveis
# entre si para daltônicos. A cor segue o grupo, nunca a posição no gráfico.
AZUL, LARANJA, VERDE_AGUA, CINZA = "#257de0", "#f47230", "#00b894", "#8a8a8a"
COR_H2 = {"RMB": AZUL, "Interior": LARANJA}
ORDEM_H3 = ["Completa", "Parcial", "Sem internet e saneamento"]
COR_H3 = {"Completa": AZUL, "Parcial": VERDE_AGUA, "Sem internet e saneamento": LARANJA}  # na ordem de ORDEM_H3

# Números no padrão brasileiro (vírgula decimal, ponto de milhar) nos eixos e dicas.
PT_BR = alt.Locale(number=alt.NumberLocale(decimal=",", thousands=".", grouping=[3], currency=["R$ ", ""]))

HIPOTESES = {
    "H1": "Municípios paraenses com maior PIB per capita apresentam notas significativamente "
          "superiores no IDEB dos anos iniciais do ensino fundamental.",
    "H2": "Entre 2013 e 2023, a taxa de abandono escolar no ensino médio dos municípios do interior "
          "do Pará reduziu em ritmo mais lento do que na Região Metropolitana de Belém (RMB).",
    "H3": "Escolas públicas da zona rural do Pará sem acesso à internet e saneamento básico possuem "
          "taxas de distorção idade-série maiores do que escolas rurais com infraestrutura básica completa.",
}


def num(valor: float, casas: int = 1) -> str:
    """Formata no padrão brasileiro: 1234.5 -> '1.234,5'."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mediana_txt(valor: float) -> str:
    """Mediana com até duas casas: a mediana de dados com uma casa pode cair em x,x5 (25,85), e
    arredondar para uma casa aí é ambíguo. Assim os números batem com o notebook."""
    texto = num(valor, 2)
    return texto[:-1] if texto.endswith("0") else texto


def escala(cores: dict[str, str]) -> alt.Scale:
    return alt.Scale(domain=list(cores), range=list(cores.values()))


def grafico(chart: alt.TopLevelMixin) -> None:
    st.altair_chart(chart.configure(locale=PT_BR), width="stretch")


@st.cache_data
def carregar() -> dict[str, pd.DataFrame]:
    return {chave: pd.read_parquet(GOLD / f"{nome}.parquet") for chave, nome in TABELAS.items()}


def quedas_h2(resumo: pd.DataFrame, ano_final: int) -> pd.Series:
    """Queda da taxa média de 2013 até ano_final, em pontos percentuais, por região."""
    media = resumo.pivot(index="ano", columns="regiao", values="taxa_media_abandono")
    return media.loc[2013] - media.loc[ano_final]


# ---------------------------------------------------------------- visão geral

def visao_geral(t: dict[str, pd.DataFrame]) -> None:
    h1, resumo, h3 = t["h1"], t["h2_resumo"], t["h3"]
    st.markdown(
        "**Pergunta de pesquisa:** como fatores socioeconômicos e de infraestrutura influenciaram a "
        "evolução dos indicadores de desempenho e fluxo escolar da educação básica nos municípios do "
        "Pará (2013–2023)?")

    c1, c2, c3 = st.columns(3, border=True)
    ideb_q = h1.groupby("quintil_pib_per_capita")["ideb"].median()
    ideb_q1_4 = h1.loc[h1["quintil_pib_per_capita"] < 5, "ideb"].median()
    spearman = h1["pib_per_capita"].corr(h1["ideb"], method="spearman")
    with c1:
        st.markdown("**H1 · PIB per capita × IDEB (2019)**")
        st.metric("IDEB mediano dos 20% mais ricos", mediana_txt(ideb_q[5]),
                  f"{mediana_txt(ideb_q[5] - ideb_q1_4)} acima dos quintis 1–4 ({mediana_txt(ideb_q1_4)})",
                  delta_color="off", delta_arrow="off")
        st.caption(f"Correlação de Spearman: {num(spearman, 2)}. {HIPOTESES['H1']}")

    queda = 100 - resumo[resumo["ano"] == 2022].set_index("regiao")["indice_media_base_2013"]
    with c2:
        st.markdown("**H2 · Abandono no ensino médio (2013–2022)**")
        st.metric("Queda da taxa média na RMB", f"−{num(queda['RMB'], 0)}%",
                  f"Interior: −{num(queda['Interior'], 0)}%", delta_color="off", delta_arrow="off")
        st.caption(f"Até 2022, último ano sem a queda atípica de 2023. {HIPOTESES['H2']}")

    tdi = h3.groupby("infraestrutura")["tdi_ef"].median()
    with c3:
        st.markdown("**H3 · Infraestrutura × distorção idade-série (2023)**")
        st.metric("TDI mediana sem internet e saneamento", f"{mediana_txt(tdi['Sem internet e saneamento'])}%",
                  f"Infraestrutura completa: {mediana_txt(tdi['Completa'])}%", delta_color="off", delta_arrow="off")
        st.caption(HIPOTESES["H3"])

    st.info("Os números deste painel são **descritivos**: mostram diferenças e tendências. Os critérios "
            "que classificam cada hipótese estão no notebook `gold_analise.ipynb` e são resumidos em cada aba.",
            icon="ℹ️")

    st.subheader("Tabelas da camada gold")
    st.dataframe(pd.DataFrame([
        {"Tabela": TABELAS["h1"], "Hipótese": "H1", "Grão": "município, 2019", "Linhas": len(h1)},
        {"Tabela": TABELAS["h2"], "Hipótese": "H2", "Grão": "município × ano", "Linhas": len(t["h2"])},
        {"Tabela": TABELAS["h2_resumo"], "Hipótese": "H2", "Grão": "região × ano", "Linhas": len(resumo)},
        {"Tabela": TABELAS["h3"], "Hipótese": "H3", "Grão": "escola rural pública, 2023", "Linhas": len(h3)},
    ]), hide_index=True, width="stretch")
    st.caption("Fontes: INEP (IDEB, taxas de rendimento, distorção idade-série, Censo Escolar) e IBGE "
               "(PIB dos municípios, estimativas de população, composição das regiões metropolitanas).")


# ---------------------------------------------------------------- H1

INDICADORES_H1 = {"IDEB": "ideb", "Nota SAEB (N)": "nota_saeb", "Indicador de rendimento (P)": "indicador_rendimento"}


def aba_h1(h1: pd.DataFrame) -> None:
    st.caption(f"**H1.** {HIPOTESES['H1']}")
    c1, c2 = st.columns([1, 2])
    rotulo = c1.selectbox("Indicador", list(INDICADORES_H1),
                          help="O IDEB é a nota do SAEB (N) multiplicada pelo indicador de rendimento (P).")
    destaque = c2.selectbox("Destacar município", sorted(h1["no_municipio"]), index=None,
                            placeholder="Escolha um município para localizá-lo nos gráficos")
    y = INDICADORES_H1[rotulo]
    d = h1.assign(grupo=np.where(h1["rmb"], "RMB", "Interior"))

    eixo_y = alt.Y(f"{y}:Q", title=rotulo, scale=alt.Scale(zero=False))
    dicas = [alt.Tooltip("no_municipio:N", title="Município"),
             alt.Tooltip("pib_per_capita:Q", title="PIB per capita", format="$,.0f"),
             alt.Tooltip("ideb:Q", title="IDEB", format=".1f"),
             alt.Tooltip("nota_saeb:Q", title="Nota SAEB", format=".2f"),
             alt.Tooltip("indicador_rendimento:Q", title="Rendimento", format=".2f"),
             alt.Tooltip("quintil_pib_per_capita:O", title="Quintil")]

    # Escala log com folga de 10% nas pontas; compartilhada pelas camadas (senão o domínio se expande).
    escala_pib = alt.Scale(type="log", nice=False,
                           domain=[d["pib_per_capita"].min() * 0.9, d["pib_per_capita"].max() * 1.1])
    # Limites entre quintis: mostram onde começa cada faixa de PIB per capita.
    limites = d.groupby("quintil_pib_per_capita")["pib_per_capita"].min().iloc[1:].reset_index()
    linhas_quintil = alt.Chart(limites).mark_rule(color=CINZA, strokeDash=[4, 4]).encode(
        x=alt.X("pib_per_capita:Q", scale=escala_pib),
        tooltip=[alt.Tooltip("quintil_pib_per_capita:O", title="Início do quintil"),
                 alt.Tooltip("pib_per_capita:Q", title="PIB per capita", format="$,.0f")])
    pontos = alt.Chart(d).mark_circle(size=80, opacity=0.8).encode(
        x=alt.X("pib_per_capita:Q", scale=escala_pib, axis=alt.Axis(format="$,.0f"),
                title="PIB per capita em 2019 (escala logarítmica)"),
        y=eixo_y,
        color=alt.Color("grupo:N", scale=escala(COR_H2), legend=alt.Legend(title=None, orient="top")),
        tooltip=dicas)
    camadas = [linhas_quintil, pontos]
    if destaque:
        sel = alt.Chart(d[d["no_municipio"] == destaque]).encode(
            x=alt.X("pib_per_capita:Q", scale=escala_pib), y=f"{y}:Q")
        camadas += [sel.mark_circle(size=260, fillOpacity=0, stroke=CINZA, strokeWidth=2),
                    sel.mark_text(align="left", dx=12, fontWeight="bold", color=CINZA).encode(text="no_municipio:N")]

    caixas = alt.Chart(d).mark_boxplot(extent="min-max", size=32, color=AZUL).encode(
        x=alt.X("quintil_pib_per_capita:O", title="Quintil de PIB per capita (1 = 20% mais pobres)",
                axis=alt.Axis(labelAngle=0)),
        y=eixo_y)

    e, dd = st.columns([3, 2])
    with e:
        st.markdown(f"**{rotulo} × PIB per capita** — cada ponto é um município; tracejado = início de cada quintil")
        grafico(alt.layer(*camadas).properties(height=420))
    with dd:
        st.markdown(f"**{rotulo} por quintil de PIB per capita**")
        grafico(caixas.properties(height=420))

    q = d.groupby("quintil_pib_per_capita").agg(
        municipios=("co_municipio", "size"), pib_min=("pib_per_capita", "min"),
        pib_max=("pib_per_capita", "max"), mediana=(y, "median"), rmb=("rmb", "sum"))
    q["faixa"] = [f"R$ {num(a / 1000)} mil a R$ {num(b / 1000)} mil" for a, b in zip(q["pib_min"], q["pib_max"])]
    st.dataframe(
        q.reset_index()[["quintil_pib_per_capita", "faixa", "municipios", "rmb", "mediana"]],
        hide_index=True, width="stretch",
        column_config={"quintil_pib_per_capita": "Quintil", "faixa": "PIB per capita",
                       "municipios": "Municípios", "rmb": "Da RMB",
                       "mediana": st.column_config.NumberColumn(f"{rotulo} mediano", format="%.2f")})

    spearman = h1["pib_per_capita"].corr(h1["ideb"], method="spearman")
    with st.expander("Como ler, critério do notebook e limitações"):
        st.markdown(f"""
- **Recorte:** {len(h1)} municípios, IDEB dos anos iniciais da **rede municipal**, 2019. Baião, Cumaru do
  Norte e Curralinho não tiveram IDEB divulgado.
- **Critério do notebook:** correlação de Spearman ≥ 0,30 classifica a hipótese como corroborada. O valor
  encontrado é **{num(spearman, 4)}**.
- **Limitação:** o PIB per capita varia cerca de 53 vezes. Os valores mais altos vêm de mineração
  (Canaã dos Carajás, Parauapebas) e da hidrelétrica de Belo Monte (Vitória do Xingu): medem a produção
  do município, não a renda das famílias. Por isso o eixo está em escala logarítmica.
- Trocar o indicador para **Nota SAEB** ou **Indicador de rendimento** mostra se uma diferença vem do
  aprendizado ou do fluxo escolar.""")


# ---------------------------------------------------------------- H2

def faixas_atipicas(escala_x: alt.Scale, altura_texto: float, anos: list[int], texto: str) -> list[alt.Chart]:
    """Sombreia os anos atípicos (abandono perto de zero em todo o Pará).

    Usa a mesma escala do eixo dos anos: sem domínio explícito, o Vega-Lite incluiria o zero
    nesta camada e o eixo iria de 0 ao último ano."""
    faixa = pd.DataFrame({"x0": [a - 0.5 for a in anos], "x1": [a + 0.5 for a in anos], "meio": anos,
                          "y": altura_texto, "texto": texto})
    return [alt.Chart(faixa).mark_rect(color=CINZA, opacity=0.12).encode(x=alt.X("x0:Q", scale=escala_x), x2="x1:Q"),
            alt.Chart(faixa).mark_text(color=CINZA, fontSize=11, baseline="bottom", dy=-4).encode(
                x=alt.X("meio:Q", scale=escala_x), y="y:Q", text="texto:N")]


def aba_h2(municipal: pd.DataFrame, resumo: pd.DataFrame) -> None:
    st.caption(f"**H2.** {HIPOTESES['H2']}")
    c1, c2, c3 = st.columns([2, 2, 3])
    medida = c1.radio("Medida", ["Taxa média (%)", "Índice (2013 = 100)"], horizontal=True,
                      help="O índice mostra a queda relativa: 50 = metade do abandono de 2013.")
    taxa = medida.startswith("Taxa")
    mostrar_atipicos = c2.toggle("Mostrar 2020 e 2023", value=True,
                                 help="Nesses anos o abandono publicado cai para perto de zero em todo o Pará, "
                                      "efeito das regras de aprovação, não uma melhora real.")
    escolhidos = c3.multiselect("Comparar com municípios", sorted(municipal["no_municipio"].unique()),
                                max_selections=5, disabled=not taxa,
                                placeholder="Até 5 municípios (só na taxa)")

    atipicos = sorted(resumo.loc[resumo["ano_atipico"], "ano"].unique().tolist())
    r = resumo if mostrar_atipicos else resumo[~resumo["ano_atipico"]]
    m = municipal if mostrar_atipicos else municipal[~municipal["ano_atipico"]]

    primeiro, ultimo = int(resumo["ano"].min()), int(resumo["ano"].max())
    escala_x = alt.Scale(domain=[primeiro - 0.4, ultimo + 0.4], nice=False)
    eixo_x = alt.X("ano:Q", title=None, scale=escala_x,
                   axis=alt.Axis(format="d", values=list(range(primeiro, ultimo + 1))))
    # symbolOpacity=1: sem isso a legenda herda a transparência da faixa de quartis.
    cor = alt.Color("regiao:N", scale=escala(COR_H2), legend=alt.Legend(title=None, orient="top", symbolOpacity=1))
    base = alt.Chart(r).encode(x=eixo_x, color=cor)
    rotulo_faixa = "atípico" if mostrar_atipicos else "removido"

    if taxa:
        camadas = faixas_atipicas(escala_x, float(r["abandono_q3"].max()), atipicos, rotulo_faixa) + [
            base.mark_area(opacity=0.15).encode(y="abandono_q1:Q", y2="abandono_q3:Q"),
            base.mark_line(strokeWidth=2.5, point=alt.OverlayMarkDef(size=60)).encode(
                y=alt.Y("taxa_media_abandono:Q", title="Abandono no ensino médio (%)"),
                tooltip=[alt.Tooltip("regiao:N", title="Região"), alt.Tooltip("ano:Q", title="Ano", format="d"),
                         alt.Tooltip("taxa_media_abandono:Q", title="Média (%)", format=".2f"),
                         alt.Tooltip("taxa_mediana_abandono:Q", title="Mediana (%)", format=".2f"),
                         alt.Tooltip("abandono_q1:Q", title="1º quartil (%)", format=".1f"),
                         alt.Tooltip("abandono_q3:Q", title="3º quartil (%)", format=".1f"),
                         alt.Tooltip("municipios_analisados:Q", title="Municípios")])]
        if escolhidos:
            sel = m[m["no_municipio"].isin(escolhidos)]
            linha = alt.Chart(sel).encode(x=eixo_x, y="abandono_em:Q", detail="no_municipio:N")
            fim = sel.loc[sel.groupby("no_municipio")["ano"].idxmax()]
            camadas += [
                linha.mark_line(color=CINZA, strokeWidth=1.5, strokeDash=[5, 3], point=True).encode(
                    tooltip=[alt.Tooltip("no_municipio:N", title="Município"),
                             alt.Tooltip("ano:Q", title="Ano", format="d"),
                             alt.Tooltip("abandono_em:Q", title="Abandono (%)", format=".1f")]),
                alt.Chart(fim).mark_text(align="left", dx=6, fontSize=11, color=CINZA).encode(
                    x=eixo_x, y="abandono_em:Q", text="no_municipio:N")]
        titulo = "**Taxa média de abandono por região** — faixa sombreada = do 1º ao 3º quartil dos municípios"
    else:
        camadas = faixas_atipicas(escala_x, float(r["indice_media_base_2013"].max()), atipicos, rotulo_faixa) + [
            alt.Chart(pd.DataFrame({"y": [100]})).mark_rule(color=CINZA).encode(y="y:Q"),
            base.mark_line(strokeWidth=2.5, point=alt.OverlayMarkDef(size=60)).encode(
                y=alt.Y("indice_media_base_2013:Q", title="Taxa média de abandono (2013 = 100)"),
                tooltip=[alt.Tooltip("regiao:N", title="Região"), alt.Tooltip("ano:Q", title="Ano", format="d"),
                         alt.Tooltip("indice_media_base_2013:Q", title="Índice", format=".0f")])]
        titulo = "**Índice da taxa média (2013 = 100)** — a curva que cai mais rápido teve a maior redução relativa"

    st.markdown(titulo)
    grafico(alt.layer(*camadas).properties(height=400))

    # Resumo por região até 2022 (último ano usual), com 2023 ao lado para comparação.
    media = resumo.pivot(index="ano", columns="regiao", values="taxa_media_abandono")
    colunas = st.columns(2, border=True)
    for coluna, regiao in zip(colunas, ["RMB", "Interior"]):
        ini, fim22, fim23 = media.loc[2013, regiao], media.loc[2022, regiao], media.loc[2023, regiao]
        n = int(resumo.loc[resumo["regiao"] == regiao, "municipios_analisados"].iloc[0])
        coluna.metric(f"{regiao} ({n} municípios): taxa média 2013 → 2022",
                      f"{num(ini, 2)}% → {num(fim22, 2)}%",
                      f"{num(fim22 - ini, 2)} p.p. ({num((fim22 / ini - 1) * 100, 0)}%)", delta_color="inverse")
        coluna.caption(f"Em 2023 (atípico): {num(fim23, 2)}%")

    q23, q22 = quedas_h2(resumo, 2023), quedas_h2(resumo, 2022)
    st.markdown(
        f"**Diferença entre as quedas (RMB − interior):** {num(q23['RMB'] - q23['Interior'], 2)} p.p. até 2023 · "
        f"{num(q22['RMB'] - q22['Interior'], 2)} p.p. até 2022")

    st.markdown("**Variação de cada município, 2013 → 2022** (clique no cabeçalho para ordenar)")
    pares = municipal[municipal["ano"].isin([2013, 2022, 2023])].pivot_table(
        index=["no_municipio", "regiao"], columns="ano", values="abandono_em").reset_index()
    pares.columns = [str(c) for c in pares.columns]
    pares["variacao"] = pares["2022"] - pares["2013"]
    st.dataframe(pares.sort_values("variacao"), hide_index=True, width="stretch", height=280,
                 column_config={"no_municipio": "Município", "regiao": "Região",
                                "2013": st.column_config.NumberColumn("2013 (%)", format="%.1f"),
                                "2022": st.column_config.NumberColumn("2022 (%)", format="%.1f"),
                                "2023": st.column_config.NumberColumn("2023 (%, atípico)", format="%.1f"),
                                "variacao": st.column_config.NumberColumn("Variação 2013→2022 (p.p.)",
                                                                          format="%+.1f")})

    with st.expander("Como ler, critério do notebook e limitações"):
        st.markdown("""
- **Recorte:** taxa de abandono do ensino médio, localização total, **todas as redes** (dependência
  "Total"), média entre os municípios de cada região. A RMB tem 8 municípios (composição de 2023).
- **Critério do notebook:** a hipótese é corroborada se a queda da RMB entre 2013 e 2023 for pelo menos
  2 pontos percentuais maior que a do interior.
- **Anos atípicos:** em 2020 e 2023 o abandono publicado cai para perto de zero nas duas regiões, um efeito
  das regras de aprovação desses anos. Com 2023 como ponto final, a comparação mede quase só o nível de
  partida. Por isso o painel mostra também a comparação até 2022.
- **Limitações:** a dependência "Total" inclui a rede privada, que tem abandono perto de zero e pesa mais
  na RMB; a média dá o mesmo peso a municípios de tamanhos muito diferentes.""")


# ---------------------------------------------------------------- H3

SEGMENTOS_H3 = {"Ensino fundamental (total)": "tdi_ef", "Anos iniciais": "tdi_ef_ai", "Anos finais": "tdi_ef_af"}


def aba_h3(h3: pd.DataFrame) -> None:
    st.caption(f"**H3.** {HIPOTESES['H3']}")
    c1, c2, c3 = st.columns([1, 1, 1])
    segmento = c1.selectbox("Distorção idade-série", list(SEGMENTOS_H3))
    redes = c2.multiselect("Rede", sorted(h3["dependencia"].unique()), default=sorted(h3["dependencia"].unique()))
    c3.write("")
    sem_ti = c3.toggle("Excluir escolas em terra indígena",
                       help="Elas estão muito mais no grupo sem internet e saneamento; a distorção pode ter outras causas.")

    y = SEGMENTOS_H3[segmento]
    d = h3[h3["dependencia"].isin(redes)].dropna(subset=[y])
    if sem_ti:
        d = d[d["localizacao_diferenciada"] != "Terra indígena"]
    if d.empty:
        st.warning("Nenhuma escola com esses filtros.")
        return

    resumo = d.groupby("infraestrutura")[y].agg(["size", "median"]).reindex(ORDEM_H3)
    for coluna, grupo in zip(st.columns(3, border=True), ORDEM_H3):
        n, mediana = resumo.loc[grupo]
        coluna.metric(f"{grupo}: TDI mediana", "—" if pd.isna(mediana) else f"{mediana_txt(mediana)}%",
                      f"{int(n) if pd.notna(n) else 0:,} escolas".replace(",", "."),
                      delta_color="off", delta_arrow="off")

    e, dd = st.columns([3, 2])
    with e:
        st.markdown(f"**Distorção idade-série por grupo de infraestrutura** — {segmento.lower()}, sem os valores extremos")
        caixas = alt.Chart(d).mark_boxplot(extent=1.5, outliers=False, size=36, rule={"color": CINZA}).encode(
            y=alt.Y("infraestrutura:N", sort=ORDEM_H3, title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X(f"{y}:Q", title="Distorção idade-série (%)"),
            color=alt.Color("infraestrutura:N", scale=escala(COR_H3), legend=None))
        grafico(caixas.properties(height=300))
    with dd:
        st.markdown("**Composição dos grupos por localização diferenciada**")
        comp = d.groupby(["localizacao_diferenciada", "infraestrutura"]).size().rename("escolas").reset_index()
        comp["proporcao"] = comp["escolas"] / comp.groupby("localizacao_diferenciada")["escolas"].transform("sum")
        barras = alt.Chart(comp).mark_bar().encode(
            y=alt.Y("localizacao_diferenciada:N", title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("proporcao:Q", stack="normalize", title="Proporção das escolas", axis=alt.Axis(format="%")),
            color=alt.Color("infraestrutura:N", scale=escala(COR_H3),
                            legend=alt.Legend(title=None, orient="bottom", columns=2, labelLimit=220)),
            order=alt.Order("ordem:Q"),
            tooltip=[alt.Tooltip("localizacao_diferenciada:N", title="Localização"),
                     alt.Tooltip("infraestrutura:N", title="Grupo"),
                     alt.Tooltip("escolas:Q", title="Escolas"),
                     alt.Tooltip("proporcao:Q", title="Proporção", format=".0%")],
        ).transform_calculate(ordem=f"indexof({ORDEM_H3}, datum.infraestrutura)")
        grafico(barras.properties(height=300))

    with st.expander("Como ler, critério do notebook e limitações"):
        st.markdown("""
- **Recorte:** escolas rurais, públicas e em atividade em 2023 com TDI do ensino fundamental.
- **Grupos:** *Completa* = água potável, saneamento e internet; *Sem internet e saneamento* = sem os dois;
  *Parcial* = as demais. Saneamento = esgoto da rede pública **ou** fossa séptica.
- **Critério do notebook:** a hipótese é corroborada se a mediana da distorção nas escolas sem internet e
  saneamento for pelo menos 5 pontos percentuais maior que nas escolas completas.
- **Limitações:** a TDI de escolas muito pequenas é instável (uma turma de 5 alunos dá 0% ou 100%), e o
  Censo é de um único ano: compara grupos, não mostra evolução da infraestrutura.""")


# ---------------------------------------------------------------- página

def main() -> None:
    st.set_page_config(page_title="Educação básica no Pará", page_icon="📚", layout="wide")
    st.title("Educação básica nos municípios do Pará")
    st.caption("Camada gold do projeto · INEP e IBGE · 144 municípios · 2013–2023")

    faltando = [nome for nome in TABELAS.values() if not (GOLD / f"{nome}.parquet").exists()]
    if faltando:
        st.error("A camada gold não foi gerada. Na raiz do projeto, rode `uv run python pipeline/gold.py` "
                 f"(faltam: {', '.join(faltando)}).")
        st.stop()
    t = carregar()

    geral, h1, h2, h3 = st.tabs(["Visão geral", "H1 · PIB × IDEB", "H2 · Abandono no EM", "H3 · Infraestrutura rural"])
    with geral:
        visao_geral(t)
    with h1:
        aba_h1(t["h1"])
    with h2:
        aba_h2(t["h2"], t["h2_resumo"])
    with h3:
        aba_h3(t["h3"])


main()
