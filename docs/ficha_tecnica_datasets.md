# Ficha técnica dos datasets

Data de acesso de todas as fontes: **2026-12-02** (data exata de cada arquivo em
`manifestos/bronze.csv`). Campos marcados *pendente* são preenchidos quando a
silver medir o volume real ou quando a licença for confirmada no portal.

## INEP — Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira

| Dataset (id) | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|
| IDEB por município — anos iniciais (`inep_ideb_municipios`) | [Resultados IDEB](https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb/resultados) | 2005–2023, bienal | município × rede | zip (xlsx + ods) | ~22 MB zip; *linhas pendente* | Municípios sem participantes suficientes no SAEB ficam sem IDEB. |
| Taxas de rendimento (`inep_taxa_rendimento_municipios`) | [Taxas de rendimento](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-rendimento-escolar) | 2013–2023, anual | município × localização × rede × etapa | zip por ano | ~343 MB (11 zips) | Layout de colunas muda entre anos; 2020–2021 afetados pela pandemia (regras de aprovação flexibilizadas). |
| Distorção idade-série por escola (`inep_tdi_escolas`) | [TDI](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie) | 2013–2023, anual | escola × etapa | zip por ano | ~334 MB (11 zips) | Escolas pequenas podem ter taxas instáveis. |
| Censo Escolar — microdados (`inep_censo_escolar`) | [Microdados](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar) | 2013–2023, anual | escola | zip por ano (CSV + dicionário) | ~281 MB (11 zips) | Variáveis de infraestrutura mudam de nome/definição ao longo dos anos. |

Licença/termos INEP: *pendente — confirmar no portal de dados abertos.*

## IBGE — Instituto Brasileiro de Geografia e Estatística

| Dataset (id) | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|
| PIB dos Municípios (`ibge_pib_municipios`) | [SIDRA 5938](https://sidra.ibge.gov.br/tabela/5938) | 2002–2023 | município × ano | JSON (API SIDRA) | 3.168 linhas (144 municípios × 22 anos) | Valores correntes em mil R$, sem deflação; revisados a cada divulgação. |
| Estimativas de população (`ibge_populacao_estimada`) | [SIDRA 6579](https://sidra.ibge.gov.br/tabela/6579) | 2001–2026 | município × ano | JSON | *pendente* | Sem 2007, 2010, 2022 e 2023. |
| Censo 2022 — população (`ibge_populacao_censo2022`) | [SIDRA 4709](https://sidra.ibge.gov.br/tabela/4709) | 2022 | município | JSON | 144 linhas | — |
| Municípios do Pará (`ibge_municipios_pa`) | [API Localidades](https://servicodados.ibge.gov.br/api/docs/localidades) | atual | município | JSON | 144 municípios | Divisão regional vigente, não histórica. |
| Composição das RMs (`ibge_composicao_rm`) | [geoftp IBGE](http://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/) | situação 2023 | município × RM | xlsx | *pendente* | Composição da RMB muda por lei estadual; usar a do fim do período. |

Licença/termos IBGE: *pendente — confirmar no portal.*

**Chave de integração:** código IBGE do município (7 dígitos), presente em INEP
(`CO_MUNICIPIO`) e IBGE (`D1C` no SIDRA, `id` na API de Localidades).
