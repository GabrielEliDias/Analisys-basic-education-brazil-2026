# Projeto de Ciência de Dados: Educação Básica no Pará
**Documento de Referência para Estruturação da Pesquisa e Hipóteses**

---

## 1. Alinhamento com os Requisitos Obrigatórios

Para atender às regras do projeto, é fundamental ajustar o escopo inicial para a realidade paraense:

* **Recorte Espacial:** O projeto exige foco no **Pará** (estado, mesorregiões ou municípios). Comparações entre capitais nacionais ou o Brasil como um todo fogem do escopo obrigatório.
* **Formato das Hipóteses:** Devem ser **afirmações testáveis** (passíveis de refutação) que explicitem as variáveis envolvidas e a relação esperada entre elas, e não apenas temas genéricos de análise.
* **Integração de Dados:** Mínimo de **2 datasets públicos e citáveis** conectados por uma chave comum (recomenda-se fortemente o **Código IBGE do Município** de 7 dígitos).

---

## 2. Sugestão de Pergunta de Pesquisa Central

> *"Como fatores socioeconômicos e de infraestrutura influenciaram a evolução dos indicadores de desempenho e fluxo escolar da educação básica nos municípios do Pará ao longo da última década (2013–2023)?"*

*(Nota: O recorte temporal pode ser ajustado conforme a disponibilidade dos anos fechados nas bases do INEP e do IBGE).*

---

## 3. Quadro de Hipóteses Estruturadas

Abaixo está a adaptação das suas ideias iniciais (H1 e H2) e uma sugestão para a terceira hipótese (H3), já formatadas no padrão exigido para a entrega do documento de pesquisa:

| Hipótese | Enunciado da Hipótese | Variáveis Envolvidas | Dataset(s) | O que a sustentaria | O que a refutaria |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **H1** *(Fator Econômico)* | Municípios paraenses com maior PIB per capita apresentam notas significativamente superiores no IDEB dos anos iniciais do ensino fundamental. | • Nota do IDEB (Anos Iniciais)<br>• PIB per capita municipal<br>• Código IBGE do Município | • **INEP** (Resultados IDEB)<br>• **IBGE / SIDRA** (PIB dos Municípios) | Correlação positiva forte e estatisticamente relevante entre o aumento do PIB per capita e a média do IDEB municipal. | Ausência de correlação, correlação fraca ou municípios de baixo PIB apresentando notas equivalentes/superiores aos de alto PIB. |
| **H2** *(Evolução Temporal)* | Entre 2013 e 2023, a taxa de abandono escolar no ensino médio dos municípios do interior do Pará reduziu em ritmo mais lento do que na Região Metropolitana de Belém (RMB). | • Taxa de abandono escolar (Ensino Médio)<br>• Ano de referência<br>• Classificação regional (RMB vs. Interior) | • **INEP** (Indicadores Educacionais / Taxas de Rendimento)<br>• **IBGE** (Divisão Regional / Malha Municipal) | A curva de redução percentual do abandono escolar na RMB apresentar inclinação (queda) mais acentuada que a média dos municípios do interior no período. | O interior apresentar queda igual ou mais acelerada que a RMB, ou ambas as regiões apresentarem estagnação/aumento semelhante. |
| **H3** *(Sugestão: Infraestrutura)* | Escolas públicas da zona rural do Pará sem acesso à internet e saneamento básico possuem taxas de distorção idade-série maiores do que escolas rurais com infraestrutura básica completa. | • Taxa de distorção idade-série<br>• Localização (Urbana/Rural)<br>• Indicadores de água, esgoto e internet | • **INEP** (Microdados do Censo Escolar e Indicadores de Fluxo)<br>• **SINISA / IBGE** (Dados complementares de saneamento/território, se agregado por município) | Diferença positiva expressiva na mediana da distorção idade-série em escolas rurais com déficit de infraestrutura em comparação às que possuem estrutura completa. | Taxas de distorção idade-série semelhantes entre os dois grupos de escolas rurais, indicando que outros fatores predominam. |

---

## 4. Arquitetura Sugerida para o Pipeline (Bronze $\rightarrow$ Silver $\rightarrow$ Gold)

Para garantir a reexecutabilidade exigida no projeto, utilize a seguinte lógica de organização:

1. **Camada Bronze (Dados Brutos):**
   * Download direto das tabelas/microdados originais do **INEP** e do **IBGE (SIDRA)**.
   * Salvar sem alterações estruturais, registrando data de coleta, URL de origem e versão.
2. **Camada Silver (Dados Limpos e Padronizados):**
   * Filtrar registros apenas para a Unidade Federativa **Pará (`UF = 'PA'` ou código `15`)**.
   * Padronizar o **Código IBGE do Município** (garantir que ambos os datasets usem o código de 7 dígitos como chave primária/estrangeira).
   * Tratar valores ausentes (ex: municípios sem divulgação do IDEB por falta de participantes mínimos) e documentar no *Registro de Decisões*.
3. **Camada Gold (Tabelas Analíticas):**
   * Criar tabelas desnormalizadas prontas para responder às hipóteses (ex: `gold_h1_ideb_pib_municipal`, `gold_h2_evolucao_abandono_rmb_interior`, `gold_h3_infraestrutura_distorcao`).
   * Gerar o dicionário de dados explicando cada coluna derivada e qual análise estatística/visual deve ser aplicada em seguida.

---

## 5. Checklist de Documentação Obrigatória

Antes da entrega final, certifique-se de que a equipe preencheu:
- [ ] **Ficha técnica dos Datasets:** Órgão responsável, link direto, data de acesso, licença, período coberto, granularidade (escola ou município), volume (linhas/colunas) e limitações conhecidas.
- [ ] **Registro de Decisões (Hipóteses Operacionais):** Tabela documentando cada limpeza, filtro ou remoção de dados feita na camada Silver (o que acreditavam, como verificaram e o que decidiram).
- [ ] **Código Reexecutável:** Scripts ou notebooks organizados que rodam do zero até a geração da camada Gold.