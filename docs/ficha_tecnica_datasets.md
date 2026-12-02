# Ficha técnica dos datasets

Data de acesso de todas as fontes: **2026-12-02** (data exata de cada arquivo em
`manifestos/bronze.csv`). Campos marcados *pendente* são preenchidos quando a
silver medir o volume real ou quando a licença for confirmada no portal.

## INEP — Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira

| Dataset (id) | Hipótese | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|---|
| IDEB por município — anos iniciais (`inep_ideb_municipios`) | H1 | [Resultados IDEB](https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb/resultados) | 2005–2023, bienal (H1 usa 2021) | município × rede | zip (xlsx + ods) | ~22 MB; *linhas pendente* | Municípios sem participantes suficientes no SAEB ficam sem IDEB. |
| Taxas de rendimento (`inep_taxa_rendimento_municipios`) | H2 | [Taxas de rendimento](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-rendimento-escolar) | 2013–2023, anual | município × localização × rede × etapa | zip por ano | ~324 MB (11 zips) | Layout de colunas muda entre anos; 2020–2021 afetados pela pandemia (regras de aprovação flexibilizadas). |
| Distorção idade-série por escola (`inep_tdi_escolas`) | H3 | [TDI](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie) | 2023 | escola × etapa | zip | ~34 MB | Escolas pequenas podem ter taxas instáveis. |
| Censo Escolar — microdados (`inep_censo_escolar`) | H3 | [Microdados](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar) | 2023 | escola | zip (CSV + dicionário) | ~31 MB | Retrato de um único ano: não permite falar em evolução da infraestrutura. |

Licença/termos INEP: *pendente — confirmar no portal de dados abertos.*

## IBGE — Instituto Brasileiro de Geografia e Estatística

| Dataset (id) | Hipótese | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|---|
| PIB dos Municípios (`ibge_pib_municipios`) | H1 | [SIDRA 5938](https://sidra.ibge.gov.br/tabela/5938) | 2002–2023 (H1 usa 2021) | município × ano | JSON (API SIDRA) | 3.168 linhas (144 municípios × 22 anos) | Valores correntes em mil R$, sem deflação; revisados a cada divulgação. |
| Estimativas de população (`ibge_populacao_estimada`) | H1 | [SIDRA 6579](https://sidra.ibge.gov.br/tabela/6579) | 2001–2026 (H1 usa 2021) | município × ano | JSON | *pendente* | Sem 2007, 2010, 2022 e 2023 (anos de censo e 2023). |
| Composição das RMs (`ibge_composicao_rm`) | H2 | [geoftp IBGE](http://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/) | situação 2023 | município × RM | xlsx | *pendente* | Composição da RMB muda por lei estadual; usamos a do fim do período. |

Licença/termos IBGE: *pendente — confirmar no portal.*

**Chave de integração:** código IBGE do município (7 dígitos): `CO_MUNICIPIO`
no INEP, `D1C` no SIDRA.
