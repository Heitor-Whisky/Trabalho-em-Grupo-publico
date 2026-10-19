# Plano de execução: versão v11 (revisão completa da base v9)

> Aprovado em 04/10/2026, com os contrapontos como propostos. A execução e as evidências ficam em `data/audits/revisao_v11_20261004`.
>
> **Executado em 04/10/2026.** Resultado: painel contábil v11 (18.572 observações, 368 companhias), base didática v11 (9.203 observações, 306 companhias; amostra comum 9.015; construção 4.049, teste 5.154). A faixa estimada abaixo (cerca de 8.990 a 9.050) não incluía a regra de liquidez pela COTAHIST (E14), adotada na principal depois da medição. Ver [a base](../historico/entregas_removidas/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md) e [a revisão](../../data/audits/revisao_v11_20261004/LEIA_ME.md).

## Contexto

O pesquisador aprovou as recomendações da revisão da base v9 (decisões D1 a D11, todas com a opção recomendada) e pediu duas coisas:
- trazer para esta execução também o que estava em "pode ficar para depois";
- adotar um número de versão novo, que deixe claro o que é cada coisa.

A investigação que sustenta os números e as classificações está no plano anterior, resumido abaixo. Ela é somente leitura e foi checada por verificadores adversariais e por um crítico.

**Critérios mantidos:**
- lucro obrigatório;
- financeiras excluídas;
- históricos utilizáveis muito curtos excluídos;
- empresas em RJ incluídas.

O mínimo de 20 observações entra como cenário, não como critério principal (D1).

**Ponto de partida:** base v9, com 8.679 obs. e 277 companhias (amostra comum de 8.504). Painel contábil v10g, com 335 companhias. Formação v9.

## Versão proposta: v11 unificada

Hoje três numerações se cruzam:
- painel contábil v10a a v10g;
- base didática v4 a v9;
- formações v5 a v9.

A "base v9" usa o "painel v10g". Proposta:
- **v11 para o conjunto inteiro desta revisão:** painel contábil v11, formação v11 e base didática v11, com as pastas `data/exports/v11_<data>`, `data/exports/mestrado_didatico_v11_<data>`, `data/audits/formacao_v11_<data>` e `data/audits/revisao_v11_<data>`, e a configuração `examples/prepare_didactic_panel_v11.json`.
- **A base didática pula o "v10"**, para não colidir com o painel v10x. Daqui em diante, um número só identifica um conjunto coerente.
- **Marcos internos, não oficiais:**
  - `v11-a`: correções sobre o painel v10g;
  - `v11-b`: depois da rodada contábil;
  - `v11`: a entrega final.
- **Correções posteriores pequenas:** v11.1, v11.2.
- **Tabela de correspondência** em `docs/`: v9 = painel v10g + formação v9; v11 = painel v11 + formação v11 + base v11.
- **Nada antigo é renomeado.**

## Escopo da v11

### A. Já aprovado (D1 a D11)

- **Registro do universo:**
  - as 32 companhias (12 como correção de contagem; 20 pela safra 2025), com motivo original e corrigido;
  - motivos de Habitasul, Fictor e ADH;
  - reclassificação dos motivos de perda: falta de preço, ausência de negócio, quebra de ajuste.
- **Correção temporal:** disponibilidade até a formação, inclusive. Entram valores da rota adiada e de versões reapresentadas (+47).
- **Falsas ausências:** as 13 linhas corrigidas pelo preço B3 (+8). Vale como validação o registro bruto da COTAHIST mais a série B3.
- **Retornos:**
  - via documental para CPFE3, MEAL3 e TAEE11;
  - suspensão de JFEN3, PCAR3, VAMO3, AZEV3, AXIA3, CYRE3 e OPCT3.
- **GOLL54:** entra por lista explícita de sucessões. GOL 30/09/2025 entra; GOL 30/06/2025 entra com alerta e com sensibilidade sem a linha.
- **Winsorização:**
  - máscara completa;
  - NA ou 0/1 de admissibilidade nas colunas winsorizadas;
  - NA nos giros da Padtec de 2017;
  - recálculo por último.
- **Receita:**
  - Tenda: metadado do documento 125703, na rodada contábil;
  - RNI e Schulz: metadado e alerta.
- **Comparabilidade:**
  - alertas por linha;
  - `data_evento_economico` (Allos no 1T23, Americanas, Marfrig);
  - cenário `sem_quebra_comparabilidade`.
- **Cenários:**
  - `minimo_20_obs` e `minimo_16_obs`, por último, contados em cada amostra;
  - reutilizações (`same_statement == 0`);
  - R2 como sensibilidade.

### B. Trazido de "depois" (incluído, com os contrapontos abaixo)

1. **Rodada contábil única do painel v11.**
   - **Conteúdo:** as 32 companhias (extração contábil); Tenda; CVC e Padtec, se os PDFs confirmarem; TIM com escopo individual (ver contraponto 6); regime Atom do Fictor, se o FRE mostrar atividade não financeira.
   - **Ambiente:** staging em `C:\motor_execucoes`, 4 workers. Depois, copiar, conferir pelo sha256, reapontar e apagar o staging.
2. **Coleta de mercado das companhias novas** (padrão da etapa 7c): candidatos e linhagens, COTAHIST, proventos B3, Yahoo, séries B3 e alertas de janela.
   - Linhagens LVTC3→WDCN3 e MEGA3→SRNA3 e o fim do TRAD3.
   - Sem a linhagem SMLE3→SMLS3, que liga emissores diferentes.
3. **Retornos:**
   - JFEN3 substituída depois da fonte primária (fato relevante ou edital da AGE);
   - as 5 janelas com distribuição sem fator reconstruídas com o preço observado do ativo distribuído; se não houver preço observado, continuam suspensas;
   - varredura completa das omissões de proventos (17 de 1 a 5 pp, NATU3, JHSF3 e tickers renomeados), corrigidas pela via documental;
   - os 5 inconclusivos e as 4 omissões parciais, decididos pelos avisos aos acionistas;
   - LUPA3 30/06/2014.
4. **Instrumentos:**
   - sucessão da Azul com conversão compulsória de classe (+1 em 30/06/2026);
   - retorno de saída por OPA (ver contraponto 3);
   - subscrições pelo preço observado dos direitos (ver contraponto 4).
5. **Regra geral COTAHIST × Yahoo** nos dois sentidos, inclusive na presença da liquidez, respeitando a política de BDI de cada grupo. Entra só se passar pela comparação (ver contraponto 2).
6. **Regra R1** (demonstração mais recente com todos os componentes publicados até a formação) como chave opcional, desligada na principal e com um cenário próprio.
7. **Lucros nulos:** as 7 formações de ITR com `source_value_null_or_conflict` e as outras 44. Só se corrige com evidência documental; nunca há preenchimento automático.
8. **Universo:**
   - cadastro CVM datado para as 486;
   - as quase-aprovadas (Brisanet, Notre Dame Intermédica e Vitru) conferidas só por sucessão documentada, dentro de 2011–2025 (ver contraponto 5);
   - medida da presença do HBTS5 em 2012–2022.
9. **Datas externas:** Americanas no 2T21, Marfrig no 2T22, fato relevante de 01/2023 e documentos da Azul. O ofício da GOL e as fontes de CPFL, IMC e Taesa são copiados para o projeto com sha256.
10. **Script de estimação e avaliação fora da amostra**, rodado só depois de a v11 ser congelada (ver contraponto 9):
    - mínimo de observações contado no treino;
    - efeitos fixos;
    - erro-padrão agrupado por companhia.

### Contrapontos e pontos a confirmar

1. **Período de dados fixo.** O corte continua em 01/10/2026, como na v9. Nenhuma coleta estende o período, nem a COTAHIST de 2026 nem uma nova coleta do Yahoo. A coleta de mercado é só das companhias e janelas novas, com os `chart_sha256` das séries antigas conferidos como inalterados. Do contrário, tudo muda junto e a comparação com a v9 perde sentido.
2. **Regra geral COTAHIST × Yahoo.**
   - **O risco:** nos dois sentidos e na presença da liquidez, ela pode trocar o papel escolhido e a presença de muitas linhas. A regra de classe por volume trocava 1.089 linhas para ganhar 4.
   - **Proposta:** implementar atrás de uma chave, rodar a comparação contra a v11-a e só adotar na principal se o efeito for limitado e explicado. Do contrário, ela vira um cenário.
   - **Requisito:** antes, unificar ou explicitar a política de BDI (v1 para as 277, v2 para as recuperadas).
3. **Retorno por OPA.** Usar a OPA só na GOL seria casuístico. Se entrar, deve ser uma regra geral para as saídas de bolsa por OPA em dinheiro, com edital como fonte e data de liquidação como data de saída. A v9 tem cerca de 50 perdas por saída de bolsa.
   - **Ganho:** reduz o viés de sobrevivência, coerente com manter RJ.
   - **Custo:** coleta manual dos editais.
   - **Fora:** incorporações com troca de ações, que exigiriam o valor da ação recebida.
   - **Proposta:** primeiro levantar quantas saídas foram por OPA em dinheiro e depois incluí-las.
4. **Subscrições.** A reconstrução teórica dos direitos exige a proporção e o preço de cada aviso: são 219 quebras nas recuperadas, quase todas em RJ. A proposta é reconstruir só onde o direito negociou na COTAHIST e usar esse preço observado. Sem negócio, a janela continua fora como quebra de ajuste.
5. **Janela do universo.** A regra escrita é 2011–2025. Aceitar as 20 pela safra 2025 segue a regra. Usar o ITR 2026 ou o DFP 2010 para as quase-aprovadas, ou para as 7 de 2011–2015, mudaria a regra. A proposta é não estender a janela e admitir só sucessões documentadas.
6. **TIM e o escopo individual.** Essa regra alcança 18 companhias e 55 documentos. A proposta é usar o individual só quando o consolidado estiver ausente e documentado e o individual for equivalente, isto é, sem controladas relevantes. Fora disso, misturaria escopos na série.
7. **Fictor por regime e Habitasul.**
   - **Fictor:** se o FRE mostrar atividade financeira no regime Atom, a companhia continua fora (0 linhas); se não, o regime entra por `company_periods` (cerca de 15 a 22 linhas, inferido). Setor por período só por regra documentada, para não abrir precedente casuístico.
   - **Habitasul:** mesmo reclassificada, deve render 0 linhas (presença média de cerca de 36%). Faz-se só a medição e o registro.
8. **Validações que não fecharem.**
   - **O risco:** com rede, PDFs e a rodada pesada, a v11 pode não fechar.
   - **Proposta:** cada item de validação tem um critério de fechamento. Sem fonte primária, ou com evidência ambígua, ele entra como limitação documentada, com a janela suspensa ou o valor NA, e não atrasa a entrega.
9. **Estimação depois do congelamento.** Rodar modelos antes de fechar a base convida a ajustar a base pelos resultados. O script entra no plano, mas roda só sobre a v11 congelada. A especificação precisa ser confirmada:
   - **Modelos propostos:** MQO agrupado com efeito de data, efeitos fixos por companhia e Fama-MacBeth.
   - **Avaliação:** retorno de 3 meses; janela expansiva com o teste a partir de 2020; R² fora da amostra contra a média histórica; EQM; erro-padrão agrupado por companhia.
10. **As 32 companhias.** Nenhuma chega a 20 observações, e as linhas caem quase todas no período de teste (de 2023 em diante). Isso muda a composição do teste fora da amostra; o efeito será reportado separadamente (cenário `sem_novas_v11`).

## Sequência de execução

| Fase | O que entra | Pesado? | Saída |
|---|---|---|---|
| 0 | Congelar v9, painel v10g e insumos (sha256); escrever o esquema do registro por empresa e período e a lista de diferenças permitidas | Não | `revisao_v11/` |
| 1 | Validações e coletas documentais: JFEN3, PDFs da CVC e da Padtec, FRE do Fictor, avisos dos inconclusivos, editais de OPA, datas externas, varredura de omissões, lucros nulos, HBTS5, quase-aprovadas | Rede, leve | Evidências com sha256 |
| 2 | Universo v11 (`round15`): as 32, as sucessões confirmadas, os motivos e o cadastro datado | Não | `round15/` |
| 3 | Marco `v11-a`: formação e preparação sobre o painel v10g, com as correções que não exigem a rodada contábil; trava contra a v9 | Leve | `v11-a`: cerca de 8.729 obs. |
| 4 | Coleta de mercado das companhias novas (com rede; séries antigas conferidas como inalteradas) | Rede | Candidatos e séries |
| 5 | Rodada contábil única do painel v11 (as 32 e as correções contábeis), em staging, depois copiada e conferida | Sim, cerca de 2 a 3 h | Painel v11 |
| 6 | Marco `v11-b`: formação v11 e base v11 completas, com cenários, regras opcionais e winsorização por último; comparação contra a `v11-a` | Leve | Base v11 |
| 7 | Verificação: trava, testes, travas v4–v9, Gretl e Excel v11 | Leve | |
| 8 | Documentação: LEIA_ME v11, correspondência de versões, catálogo e memória; commit na v10a, sem push | Não | |
| 9 | Script de estimação e avaliação fora da amostra sobre a v11 congelada | Leve | Resultados |

Rede: só leitura de fontes públicas (CVM, B3, RI das companhias) e as coletas aprovadas (Yahoo e o endpoint de proventos da B3). O Status Invest continua manual.

## Impacto esperado (a confirmar pelas rodadas)

| Marco | Obs. | Companhias |
|---|---:|---:|
| v9 | 8.679 | 277 |
| v11-a (correções leves) | cerca de 8.729 | 277 |
| v11 (com a rodada contábil e as 32) | cerca de 8.990 a 9.050 | até cerca de 306 |
| Cenário `minimo_20_obs` sobre a v11 | cerca de 7.610 | cerca de 183 |

Detalhe da faixa da v11: Tenda +1; CVC até +8; Padtec até +6; TIM ≥ +5; Fictor 0 ou cerca de +15 a 22; Azul +1; as 32 cerca de +262; OPA e subscrições ainda sem estimativa.

## Preservação (vale para todas as fases)

- **Pastas novas para tudo.** Nada da v9, da round5, da aba, da round14, da `formacao_v9` ou da `revisao_v9` é sobrescrito.
- **Manifesto** com sha256 de insumos e saídas, e `method_version` novo.
- **Registro por empresa e formação**, com:
  - o motivo na v9 e o motivo na v11;
  - o ponto, o item e a classificação;
  - a regra e a versão;
  - a evidência (arquivo, sha256, URL, data da consulta e data de disponibilidade);
  - o valor original e o corrigido.
- **Retornos:**
  - o original do provedor, a correção, a evidência e a suspensão também em `base_principal` e `base_gretl`;
  - `return_known_date` em todas as linhas;
  - na janela expansiva, só linhas com retorno conhecido até t.
- **Ordem fixa de aplicação:**
  1. correções de dado;
  2. retornos e suspensões;
  3. regras opcionais só nas linhas que ainda falham;
  4. winsorização;
  5. cenários.
- **Chaves novas desligadas por padrão.** As configurações v4 a v9 continuam reproduzindo suas saídas.

## Verificação

- **`v11-a` contra a v9:** valores originais idênticos, salvo a lista de diferenças permitidas. Conferir 8.729 / 277, comum 8.553, construção 3.884 e teste 4.845.
- **v11 contra a `v11-a`:** toda diferença atribuída à rodada contábil, às companhias novas ou a uma regra da parte B.
- **Testes e travas:** suíte completa e travas v4–v9 idênticas.
- **Gretl e Excel:** o script do Gretl roda e o Excel v11 é gerado.
- **Por companhia:** n antes e depois de cada passo.
