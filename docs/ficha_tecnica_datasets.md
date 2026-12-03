# Ficha técnica dos datasets

Data de acesso de todas as fontes: **2026-12-02** (data exata de cada arquivo em
`manifestos/bronze.csv`). Os volumes de linhas referem-se ao recorte do Pará,
contados na revisão da bronze. Campos marcados *pendente* aguardam a
confirmação da licença no portal.

## INEP — Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira

| Dataset (id) | Hipótese | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|---|
| IDEB por município — anos iniciais (`inep_ideb_municipios`) | H1 | [Resultados IDEB](https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb/resultados) | 2005–2023, bienal (H1 usa 2019) | município × rede | zip (xlsx + ods) | ~23 MB; Pará: 336 linhas (144 municípios × redes Pública, Municipal, Estadual, Federal) | Municípios sem participantes suficientes no SAEB ficam sem IDEB (`-`): na rede pública do Pará faltam 3 em 2019 e 15 em 2021. O INEP marca o IDEB 2021 como afetado pela pandemia (nota 2 da planilha). |
| Taxas de rendimento (`inep_taxa_rendimento_municipios`) | H2 | [Taxas de rendimento](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-rendimento-escolar) | 2013–2023, anual | município × localização × rede × etapa | zip por ano (xlsx; ods a partir de 2015) | ~340 MB (11 zips); Pará: ~1.810–1.930 linhas por ano, 144 municípios em todos os anos | Três layouts de cabeçalho (2013–15, 2016–19, 2020–23), com rótulos de rede que variam (`Publico`/`Pública`, `Privada`/`Particular`); 2020–2021 afetados pela pandemia (regras de aprovação flexibilizadas). Em 2020 e 2023 o abandono do EM no Pará fica perto de zero (mediana 0,2%; registro nº 19). Os zips de 2013 e 2014 não trazem md5. |
| Distorção idade-série por escola (`inep_tdi_escolas`) | H3 | [TDI](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/indicadores-educacionais/taxas-de-distorcao-idade-serie) | 2023 | escola × etapa | zip (xlsx + ods) | ~35 MB; Pará: 9.517 escolas (6.567 rurais públicas) | Escolas pequenas podem ter taxas instáveis. Só 236 escolas rurais públicas têm TDI do ensino médio. |
| Censo Escolar — microdados (`inep_censo_escolar`) | H3 | [Microdados](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar) | 2023 | escola | zip (CSV `;` latin-1 + dicionário) | ~32 MB zipado (CSV de 210 MB, 408 colunas); Pará: 12.092 escolas (10.646 em atividade) | Retrato de um único ano: não permite falar em evolução da infraestrutura. Inclui escolas paralisadas e extintas. |

Licença/termos INEP: *pendente — confirmar no portal de dados abertos.*

## IBGE — Instituto Brasileiro de Geografia e Estatística

| Dataset (id) | Hipótese | Link | Período | Granularidade | Formato bruto | Volume | Limitações conhecidas |
|---|---|---|---|---|---|---|---|
| PIB dos Municípios (`ibge_pib_municipios`) | H1 | [SIDRA 5938](https://sidra.ibge.gov.br/tabela/5938) | 2002–2023 (H1 usa 2019) | município × ano | JSON (API SIDRA) | 3.168 linhas (144 municípios × 22 anos) | Valores correntes em mil R$, sem deflação; revisados a cada divulgação. Mojuí dos Campos (instalado em 2013) sem valor até 2012 (`...`). |
| Estimativas de população (`ibge_populacao_estimada`) | H1 | [SIDRA 6579](https://sidra.ibge.gov.br/tabela/6579) | 2001–2026 (H1 usa 2019) | município × ano | JSON | 3.168 linhas (144 municípios × 22 anos) | Sem 2007, 2010, 2022 e 2023 (anos de contagem/censo e 2023). Mojuí dos Campos sem valor até 2011 (`...`). |
| Composição das RMs (`ibge_composicao_rm`) | H2 | [geoftp IBGE](http://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/) | situação 2023 | município × RM | xlsx | Pará: 11 linhas (RM de Belém com 8 municípios; RM de Santarém com 3) | Composição da RMB muda por lei estadual; usamos a do fim do período. |

Licença/termos IBGE: *pendente — confirmar no portal.*

**Chave de integração:** código IBGE do município (7 dígitos): `CO_MUNICIPIO`
no INEP (vem como número decimal, ex. `1500107.0`), `D1C` no SIDRA.
