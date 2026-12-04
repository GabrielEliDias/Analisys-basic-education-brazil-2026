# Educação básica no Pará — pipeline de dados (bronze → silver → gold)

Pesquisa orientada a dados sobre desempenho, fluxo e infraestrutura da educação
básica nos municípios do Pará (2013–2023). A pergunta de pesquisa e as hipóteses
estão em [docs/guia_de_refer_ncia_pesquisa_de_ci_ncia_de_dados_educa_o_b_sica_no_par.md](docs/guia_de_refer_ncia_pesquisa_de_ci_ncia_de_dados_educa_o_b_sica_no_par.md).

## Estrutura

```
pipeline/bronze.py      baixa os dados brutos (lista de URLs no topo do arquivo)
pipeline/silver.py      limpa, tipa e valida: uma tabela Parquet por fonte, só o Pará
pipeline/gold.py        uma tabela por hipótese, pronta para análise e dashboard
notebooks/gold.ipynb    documentação da gold: recortes, descritivas, gráficos e próximas análises
dashboard/app.py        dashboard (Streamlit): um painel por hipótese, lendo só a gold
manifestos/bronze.csv   proveniência de cada arquivo: URL, data de coleta, sha256
data/bronze/<fonte>/    arquivos como a fonte publica (fora do git)
data/silver/            tabelas limpas (fora do git; recriadas pelo script)
data/gold/              tabelas das hipóteses (fora do git; ver docs/dicionario_gold.md)
docs/                   enunciado, hipóteses, ficha técnica e registro de decisões
```

## Fontes

| Fonte | Órgão | Hipótese | Arquivos |
|---|---|---|---|
| `inep_ideb_municipios` | INEP | H1 | 1 (série 2005–2023) |
| `ibge_pib_municipios` | IBGE (SIDRA 5938) | H1 | 1 |
| `ibge_populacao_estimada` | IBGE (SIDRA 6579) | H1 | 1 |
| `inep_taxa_rendimento_municipios` | INEP | H2 | 11 (2013–2023) |
| `ibge_composicao_rm` | IBGE | H2 | 1 |
| `inep_tdi_escolas` | INEP | H3 | 1 (2023) |
| `inep_censo_escolar` | INEP | H3 | 1 (2023) |

Detalhes em [docs/ficha_tecnica_datasets.md](docs/ficha_tecnica_datasets.md).

## Como reexecutar do zero

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e Python 3.13 instalado no
sistema (python.org ou `winget install Python.Python.3.13`).

```powershell
uv sync
```

```powershell
uv run python pipeline/bronze.py
```

```powershell
uv run python pipeline/silver.py
```

```powershell
uv run python pipeline/gold.py
```

```powershell
uv run python -m nbconvert --to notebook --execute --inplace notebooks/gold.ipynb
```

O notebook também abre no VS Code com o kernel da `.venv`.

Dashboard (abre em http://localhost:8501):

```powershell
uv run python -m streamlit run dashboard/app.py
```

No Windows com o Controle de Aplicativos Inteligente, chame as ferramentas pelo
módulo (`python -m nbconvert`, `python -m streamlit`): os executáveis `jupyter`
e `streamlit` criados na `.venv` são bloqueados.

O script só baixa o que ainda não está em `data/bronze` (~410 MB no total); se
algum download falhar, basta rodar de novo. `--forcar` baixa tudo outra vez.

A silver recria as seis tabelas em `data/silver` em cerca de um minuto e para
com erro se encontrar um valor que não sabe interpretar ou uma regra de
qualidade quebrada (ver `validar()` e o registro de decisões nº 13–19).
