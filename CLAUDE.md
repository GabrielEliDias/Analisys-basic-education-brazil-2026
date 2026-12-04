# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Contexto do projeto

Projeto acadêmico de ciência de dados sobre a **educação básica nos municípios do Pará (2013–2023)**. Ele vai da pergunta de pesquisa até uma camada gold pronta para análise (bronze → silver → gold). As regras do projeto estão em `docs/Projeto de Ciência de Dados — Pesquisa orientada a dados paraenses.docx`; a pergunta e as hipóteses H1–H3, em `docs/guia_de_refer_ncia_...md`.

**O projeto deve continuar simples.** Ele já foi reduzido uma vez (registro de decisões nº 7–11). Não reintroduza catálogos em YAML, pastas configuráveis, versionamento com histórico ou retentativas, a menos que o usuário peça. Um script por camada.

As exigências que orientam o código:
- **Recorte obrigatório: Pará** (UF 15). Os arquivos do INEP são nacionais e só são filtrados na silver; as consultas ao SIDRA já pedem só o Pará.
- **Chave de integração**: código IBGE do município com 7 dígitos (`CO_MUNICIPIO` no INEP, `D1C` no SIDRA).
- **Reexecutável do zero**: outra pessoa precisa chegar à mesma gold.
- Testes estatísticos e modelos estão fora do escopo do projeto. A gold só precisa indicar qual análise viria em seguida, e deve ser documentada em um notebook. A apresentação dos resultados é um dashboard **descritivo** (sem testes).
- **Toda ação relevante sobre os dados** (filtrar, remover, juntar, agregar, preencher ausentes, mudar o escopo) vira uma linha em `docs/registro_decisoes.md`, com a hipótese escrita antes e a verificação depois. Decisões revistas **não são apagadas**: a linha antiga recebe "Revista na nº X". Mudanças de fonte também atualizam `docs/ficha_tecnica_datasets.md`.

Código, comentários, documentação e mensagens de commit são escritos em **português**.

## Comandos

```powershell
uv sync
uv run python pipeline/bronze.py            # baixa só o que falta em data/bronze
uv run python pipeline/bronze.py --forcar   # baixa tudo de novo
uv run python pipeline/silver.py            # recria data/silver/*.parquet (~1 min)
uv run python pipeline/gold.py              # recria data/gold/*.parquet a partir da silver
uv run python -m nbconvert --to notebook --execute --inplace notebooks/gold.ipynb   # reexecuta o notebook
uv run python -m streamlit run dashboard/app.py                                     # dashboard em localhost:8501
```

O `pyproject.toml` usa `python-preference = "only-system"` porque, nesta máquina, o Controle de Aplicativos do Windows bloqueia os Pythons baixados pelo uv. O ambiente usa o Python 3.13 oficial (instalado via winget). Não instale Pythons pelo uv aqui. Pelo mesmo motivo o pandas está limitado a `<3`: o pandas 3.1.2 tem uma DLL bloqueada. Se um pacote com código nativo falhar com "Uma política de Controle de Aplicativo bloqueou este arquivo", teste uma versão anterior. Os lançadores `.exe` que o pip cria na `.venv` (`jupyter.exe`, `jupyter-nbconvert.exe`, `streamlit.exe`) também são bloqueados: chame sempre pelo módulo (`python -m nbconvert`, `python -m streamlit`), nunca pelo comando.

Não há testes nem linter. As validações de qualidade ficam dentro de `pipeline/silver.py` e `pipeline/gold.py` (`validar()`) e param a execução se falharem.

## Arquitetura

- `pipeline/bronze.py`: a lista `ARQUIVOS` no topo, com (fonte, ano, url, nome), é a única definição do que é coletado. As URLs do INEP mudam de formato entre os anos, então ficam escritas uma a uma, nunca geradas por template. Um arquivo conta como coletado quando existe em `data/bronze/<fonte>/<arquivo>` **e** está no manifesto; se faltar um dos dois, ele é baixado (em `.part`, renomeado no fim).
- `manifestos/bronze.csv` (no git): fonte, ano, arquivo, url, coletado_em e sha256 de cada arquivo. Os dados em `data/` ficam fora do git.
- A bronze guarda os bytes como a fonte publica: os zips não são extraídos. Extração, tipagem e filtro pertencem à silver.
- `pipeline/silver.py`: uma função por tabela, lendo direto dos zips da bronze; grava `data/silver/<tabela>.parquet` (municipios, pib_populacao, ideb_municipios, taxa_rendimento, tdi_escolas, censo_escolas), só com o Pará. A silver **não escolhe recorte de hipótese** (ano, rede, grupo de escolas): só limpa, tipa e valida.
  - `numero()` converte para número: os marcadores `-`, `--` e `...` viram nulo; qualquer outro texto para o script. Isso é proposital: valor que não se sabe interpretar não passa em silêncio.
  - As taxas de rendimento são lidas pela **posição** das colunas (`COLUNAS_RENDIMENTO`), com conferência do texto do cabeçalho, porque os nomes mudam entre os três layouts (2013–15, 2016–19, 2020–23).
  - A tabela `municipios` é a referência da chave: todo `co_municipio` das outras tabelas tem de existir nela.
- `pipeline/gold.py`: lê a silver (importa `SILVER`, `RAIZ` e `confere` de `silver.py`) e grava uma tabela por hipótese em `data/gold/` (só Parquet, com tipos comuns `float64`/`bool`, sem os anuláveis do pandas). É aqui que entram os recortes de cada hipótese e a remoção dos dados imprecisos. Colunas, derivações e análise sugerida: `docs/dicionario_gold.md`.
- `notebooks/gold.ipynb`: documentação da gold exigida pelo projeto (funil de linhas por camada; para cada hipótese, recorte, estatísticas descritivas, gráficos, análise que viria em seguida e limitações). Fica no git **com as saídas**, para ser lido no GitHub sem executar. Sem testes estatísticos. A última seção ("Leitura descritiva") é do autor.
- `dashboard/app.py`: Streamlit + Altair (o Altair já vem com o Streamlit), uma aba por hipótese mais a visão geral. Lê **só** `data/gold/*.parquet` e não refaz recortes; filtros e destaques são de exibição. Números no padrão brasileiro (`PT_BR` nos gráficos, `num()` no texto); medianas com até duas casas (`mediana_txt()`), porque caem em x,x5 e precisam bater com o notebook. Nas camadas de um mesmo gráfico, passe a mesma `alt.Scale` a todas: uma camada sem domínio explícito faz o Vega-Lite incluir o zero no eixo.

## Recorte de cada hipótese (já decidido)
- **H1** (IDEB anos iniciais × PIB per capita): corte transversal em **2019** (registro nº 12). É o ano mais recente antes da pandemia com IDEB, PIB (tabela SIDRA 5938) e estimativa de população (tabela 6579). O IDEB de 2021 foi descartado porque o INEP o marca como afetado pela pandemia e ele cobre só 129 dos 144 municípios. O PIB vem em mil reais correntes.
- **H2** (abandono no ensino médio, RMB × interior): taxas de rendimento da **rede pública**, localização total, **sem 2020 e 2023** (abandono perto de zero; registros nº 19 e 22), resumidas pela **mediana** entre municípios (registro nº 23). A RMB é definida por `ibge_composicao_rm` (situação de 2023).
- **H3** (infraestrutura × distorção idade-série em escolas rurais): só **2023**, juntando o Censo Escolar e o TDI por escola pelo código da escola. Escolas rurais públicas em atividade. Saneamento = esgoto da rede pública **ou** fossa séptica (registro nº 20). Na prática compara o ensino fundamental: a TDI do ensino médio existe em poucas escolas rurais. Grupos: `Completa` × `Sem internet e saneamento`; o restante é `Parcial` (registro nº 24).
