# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Contexto do projeto

Projeto acadêmico de ciência de dados sobre a **educação básica nos municípios do Pará (2013–2023)**. Ele vai da pergunta de pesquisa até uma camada gold pronta para análise (bronze → silver → gold). As regras do projeto estão em `docs/Projeto de Ciência de Dados — Pesquisa orientada a dados paraenses.docx`; a pergunta e as hipóteses H1–H3, em `docs/guia_de_refer_ncia_...md`.

**O projeto deve continuar simples.** Ele já foi reduzido uma vez (registro de decisões nº 7–11). Não reintroduza catálogos em YAML, pastas configuráveis, versionamento com histórico ou retentativas, a menos que o usuário peça. Um script por camada.

As exigências que orientam o código:
- **Recorte obrigatório: Pará** (UF 15). Os arquivos do INEP são nacionais e só são filtrados na silver; as consultas ao SIDRA já pedem só o Pará.
- **Chave de integração**: código IBGE do município com 7 dígitos (`CO_MUNICIPIO` no INEP, `D1C` no SIDRA).
- **Reexecutável do zero**: outra pessoa precisa chegar à mesma gold.
- Testes estatísticos, modelos e dashboards estão fora do escopo do projeto. A gold só precisa indicar qual análise viria em seguida, e deve ser documentada em um notebook.
- **Toda ação relevante sobre os dados** (filtrar, remover, juntar, agregar, preencher ausentes, mudar o escopo) vira uma linha em `docs/registro_decisoes.md`, com a hipótese escrita antes e a verificação depois. Decisões revistas **não são apagadas**: a linha antiga recebe "Revista na nº X". Mudanças de fonte também atualizam `docs/ficha_tecnica_datasets.md`.

Código, comentários, documentação e mensagens de commit são escritos em **português**.

## Comandos

```powershell
uv sync
uv run python pipeline/bronze.py            # baixa só o que falta em data/bronze
uv run python pipeline/bronze.py --forcar   # baixa tudo de novo
```

O `pyproject.toml` usa `python-preference = "only-system"` porque, nesta máquina, o Controle de Aplicativos do Windows bloqueia os Pythons baixados pelo uv. O ambiente usa o Python 3.13 oficial (instalado via winget). Não instale Pythons pelo uv aqui.

Ainda não há testes nem linter.

## Arquitetura

- `pipeline/bronze.py`: a lista `ARQUIVOS` no topo, com (fonte, ano, url, nome), é a única definição do que é coletado. As URLs do INEP mudam de formato entre os anos, então ficam escritas uma a uma, nunca geradas por template. Um arquivo conta como coletado quando existe em `data/bronze/<fonte>/<arquivo>` **e** está no manifesto; se faltar um dos dois, ele é baixado (em `.part`, renomeado no fim).
- `manifestos/bronze.csv` (no git): fonte, ano, arquivo, url, coletado_em e sha256 de cada arquivo. Os dados em `data/` ficam fora do git.
- A bronze guarda os bytes como a fonte publica: os zips não são extraídos. Extração, tipagem e filtro pertencem à silver.

## Recorte de cada hipótese (já decidido)
- **H1** (IDEB anos iniciais × PIB per capita): corte transversal em **2021**. É o ano mais recente com IDEB, PIB (tabela SIDRA 5938) e estimativa de população (tabela 6579). O PIB vem em mil reais correntes.
- **H2** (abandono no ensino médio, RMB × interior): série 2013–2023 das taxas de rendimento. A RMB é definida por `ibge_composicao_rm` (situação de 2023). As colunas mudam de nome entre os anos; 2020–2021 foram afetados pela pandemia.
- **H3** (infraestrutura × distorção idade-série em escolas rurais): só **2023**, juntando o Censo Escolar e o TDI por escola pelo código da escola.
