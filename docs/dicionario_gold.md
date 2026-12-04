# Dicionário de dados da gold

Tabelas em `data/gold/*.parquet`, geradas por `pipeline/gold.py` a partir da
silver. Cada tabela responde a uma hipótese; os recortes estão no registro de
decisões (nº 12, 20 e 21–24). Testes estatísticos ficam fora deste projeto:
a última seção de cada tabela indica a análise que viria em seguida. O
dashboard (`dashboard/app.py`) lê estas tabelas sem alterá-las.

Chave de integração em todas as tabelas: `co_municipio`, código IBGE do
município com 7 dígitos.

---

## `gold_h1_ideb_pib_municipal` — H1 (fator econômico)

**Grão:** um município do Pará, em 2019. **Linhas:** 141 (144 municípios menos
os 3 sem IDEB divulgado em 2019: Baião, Cumaru do Norte e Curralinho).

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `co_municipio` | int | Código IBGE do município | SIDRA |
| `no_municipio` | texto | Nome do município | SIDRA |
| `rmb` | bool | Pertence à Região Metropolitana de Belém | IBGE, composição das RMs 2023 |
| `ideb` | float | IDEB dos anos iniciais do fundamental, rede pública, 2019 (0–10) | INEP |
| `nota_saeb` | float | Nota média padronizada do SAEB (componente N do IDEB) | INEP |
| `indicador_rendimento` | float | Indicador de rendimento (componente P do IDEB, 0–1) | INEP |
| `pib_mil_reais` | float | PIB municipal 2019, mil reais correntes | SIDRA 5938 |
| `populacao` | int | População estimada 2019 | SIDRA 6579 |
| `pib_per_capita` | float | **Derivada:** `pib_mil_reais × 1000 / populacao`, em reais | — |
| `log10_pib_per_capita` | float | **Derivada:** log₁₀ do PIB per capita | — |
| `quintil_pib_per_capita` | int | **Derivada:** quintil do PIB per capita entre os 141 municípios (1 = 20% mais pobres) | — |

**Análise sugerida:** gráfico de dispersão de `ideb` × `log10_pib_per_capita`
e correlação de postos de **Spearman**. O PIB per capita varia cerca de 53
vezes (de R$ 5,4 mil a R$ 289 mil); os valores mais altos são de municípios
de mineração (Canaã dos Carajás, Parauapebas) e da hidrelétrica de Belo Monte
(Vitória do Xingu), que dominariam uma correlação linear (Pearson) na escala
original. Para o dashboard: box plot do `ideb` por `quintil_pib_per_capita`.
`nota_saeb` e `indicador_rendimento` ajudam a ver se a relação vem do
aprendizado ou do fluxo.

---

## `gold_h2_abandono_municipal` — H2 (evolução temporal), por município

**Grão:** município × ano. **Linhas:** 1.296 (144 municípios × 9 anos).
**Anos:** 2013–2019, 2021 e 2022. 2020 e 2023 foram removidos porque o abandono
cai para perto de zero (registro nº 22).

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `co_municipio` | int | Código IBGE do município | INEP |
| `no_municipio` | texto | Nome do município | SIDRA |
| `ano` | int | Ano de referência do Censo Escolar | INEP |
| `abandono_em` | float | Taxa de abandono do ensino médio (%), rede pública, localização total | INEP, taxas de rendimento |
| `grupo` | texto | `RMB` (8 municípios) ou `Interior` (136) | IBGE, composição das RMs 2023 |

**Análise sugerida:** inclinação da tendência de `abandono_em` por município
(regressão linear simples no tempo) e comparação das inclinações entre `RMB`
e `Interior` (teste de Mann-Whitney, já que a RMB tem só 8 municípios). Para o
dashboard: linhas por município, coloridas por grupo.

## `gold_h2_abandono_rmb_interior` — H2, resumo por grupo

**Grão:** grupo × ano. **Linhas:** 18 (2 grupos × 9 anos).

| Coluna | Tipo | Descrição |
|---|---|---|
| `grupo` | texto | `RMB` ou `Interior` |
| `ano` | int | Ano |
| `n_municipios` | int | Municípios no grupo naquele ano |
| `abandono_em_q1` | float | 1º quartil da taxa de abandono entre os municípios do grupo |
| `abandono_em_mediana` | float | **Mediana** da taxa de abandono (medida principal; registro nº 23) |
| `abandono_em_q3` | float | 3º quartil |
| `indice_base_2013` | float | **Derivada:** mediana do ano ÷ mediana de 2013 × 100 (queda percentual desde 2013) |

**Análise sugerida:** gráfico de linhas de `indice_base_2013` dos dois grupos.
É a "curva de redução percentual" do enunciado da H2: a hipótese se sustenta
se a curva da RMB cair mais rápido que a do interior. Sem matrículas, a
mediana trata todos os municípios com o mesmo peso. Isso é uma limitação
declarada: Belém conta como um município.

---

## `gold_h3_infraestrutura_distorcao` — H3 (infraestrutura)

**Grão:** escola. **Linhas:** 6.396 escolas **rurais, públicas (federal,
estadual ou municipal), em atividade** em 2023 e com TDI do ensino fundamental
(registro nº 24).

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `co_entidade` | int | Código INEP da escola | INEP |
| `co_municipio`, `no_municipio` | int, texto | Município da escola | INEP, SIDRA |
| `dependencia` | texto | Rede: `Federal`, `Estadual` ou `Municipal` | Censo Escolar |
| `localizacao_diferenciada` | texto | Assentamento, terra indígena, quilombola, povos tradicionais ou `Não` | Censo Escolar |
| `in_agua_potavel` | bool | Tem água potável | Censo Escolar |
| `saneamento` | bool | **Derivada:** esgoto da rede pública **ou** fossa séptica (registro nº 20) | Censo Escolar |
| `in_internet` | bool | Tem acesso à internet | Censo Escolar |
| `in_energia_inexistente` | bool | Não tem energia elétrica (contexto) | Censo Escolar |
| `infra_completa` | bool | **Derivada:** água potável **e** saneamento **e** internet | — |
| `grupo_infra` | texto | **Derivada:** `Completa`; `Sem internet e saneamento` (sem os dois); `Parcial` (o restante) | — |
| `tdi_ef` | float | Taxa de distorção idade-série do ensino fundamental (%) | INEP, TDI por escola |
| `tdi_ef_ai`, `tdi_ef_af` | float | TDI dos anos iniciais e dos anos finais; nulo se a escola não oferece o segmento | INEP |

Tamanho dos grupos: `Completa` 801, `Parcial` 3.065, `Sem internet e
saneamento` 2.530.

**Análise sugerida:** comparar a **mediana** de `tdi_ef` entre `Completa` e
`Sem internet e saneamento`, como pede o enunciado, com o teste de
Mann-Whitney. Para o dashboard: box plot de `tdi_ef` pelos três grupos.
Limitações: a TDI de escolas muito pequenas é instável (uma turma de 5 alunos
dá 0% ou 100%). As escolas em terra indígena (311) estão muito mais no grupo
sem internet e saneamento (65%, contra 39% nas escolas fora de área
diferenciada) e podem ter distorção por outros motivos (escolarização em
outra língua, calendário próprio). `localizacao_diferenciada` permite refazer
a comparação sem elas para ver se o resultado se mantém.
