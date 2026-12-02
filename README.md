# Educação básica no Pará — pipeline de dados (bronze → silver → gold)

Pesquisa orientada a dados sobre desempenho, fluxo e infraestrutura da educação
básica nos municípios do Pará (2013–2023). Contexto, pergunta e hipóteses em
[docs/guia_de_refer_ncia_pesquisa_de_ci_ncia_de_dados_educa_o_b_sica_no_par.md](docs/guia_de_refer_ncia_pesquisa_de_ci_ncia_de_dados_educa_o_b_sica_no_par.md).

## Estrutura

```
config/fontes_bronze.yaml   catálogo de fontes: o QUE a bronze coleta (URLs por ano)
config/local.yaml           onde ficam os dados nesta máquina (fora do git)
pipeline/bronze/            COMO coletar: download, verificação, manifesto, versionamento
manifestos/bronze.csv       proveniência: URL, data de coleta, tamanho, sha256 (no git)
docs/                       documento de pesquisa, ficha técnica, registro de decisões

<raiz_dados>/bronze/        arquivos brutos (fora do repositório, reproduzíveis)
  <fonte_id>/ano=<AAAA>/    um arquivo por ano, exatamente como publicado
  <fonte_id>/unico/         séries completas ou respostas de API
  _historico/               versões anteriores substituídas em reexecuções
```

### Onde ficam os dados

Os dados brutos (~940 MB) não ficam dentro do repositório. A raiz é definida,
nesta ordem, pela variável de ambiente `EDU_PARA_DADOS`, por `raiz_dados` em
`config/local.yaml` (copie de [config/local.exemplo.yaml](config/local.exemplo.yaml))
ou, na falta dos dois, por `<projeto>/data`. Evite pastas sincronizadas
(OneDrive, Google Drive).

## Fontes da bronze

| id | órgão | hipótese | período |
|---|---|---|---|
| `inep_ideb_municipios` | INEP | H1 | 2005–2023 (arquivo único) |
| `inep_taxa_rendimento_municipios` | INEP | H2 | 2013–2023 |
| `inep_tdi_escolas` | INEP | H3 | 2013–2023 |
| `inep_censo_escolar` | INEP | H3 | 2013–2023 |
| `ibge_pib_municipios` | IBGE/SIDRA 5938 | H1 | 2002–2023 |
| `ibge_populacao_estimada` | IBGE/SIDRA 6579 | H1 | 2001–2026 (com lacunas) |
| `ibge_populacao_censo2022` | IBGE/SIDRA 4709 | H1 | 2022 |
| `ibge_municipios_pa` | IBGE/Localidades | todas | atual |
| `ibge_composicao_rm` | IBGE | H2 | situação 2023 |

Detalhes em [docs/ficha_tecnica_datasets.md](docs/ficha_tecnica_datasets.md).

## Como reexecutar do zero

Pré-requisito: [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
```

```powershell
uv run python -m pipeline.bronze --simular
```

```powershell
uv run python -m pipeline.bronze
```

Opções: `--fontes id1,id2`, `--anos 2019-2023`, `--forcar` (rebaixa tudo).
O download completo tem ~940 MB.

### Windows com Controle de Aplicativos Inteligente

Se `uv run` falhar com *"Uma política de Controle de Aplicativo bloqueou este
arquivo"*, o Windows está barrando o `python.exe` do `.venv`. Rode o
interpretador base apontando para os pacotes do ambiente:

```powershell
$env:PYTHONPATH = ".venv\Lib\site-packages"; & (uv python find 3.13 --system) -m pipeline.bronze
```
