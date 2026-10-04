# Revisão v11 (04/10/2026): evidências, decisões e insumos das correções

Esta pasta reúne a revisão completa da base v9 aprovada pelo pesquisador ([plano](../../../docs/pesquisa/PLANO_V11.md)). A regra de todas as correções é a mesma: **uma correção só entra com fonte primária ou evidência mecânica conclusiva, confirmada por um verificador adversarial independente**. Sem isso, a janela fica suspensa ou o valor vira NA, como limitação documentada (contraponto 8). Nada é imputado. As saídas oficiais anteriores não foram alteradas.

## Como a pasta se organiza

| Pasta | O que tem |
|---|---|
| [evidencias/](evidencias) | Um tema por pasta (E01 a E16). Cada tema tem coleta (`resultado.json`, `LEIA_ME.md`, `fontes.json` com url, sha256 e data de disponibilidade de cada documento, `fontes/` e `textos/` locais) e, quando muda valores, a verificação adversarial (`verificacao.json`, com o veredito e a decisão final de cada item). |
| [retornos/](retornos) | [montar_correcoes.py](retornos/montar_correcoes.py) junta as correções de retorno verificadas por marco: `correcoes_v11a.parquet` e `correcoes_v11.parquet` (inputs.return_corrections da formação), e `decisoes_retorno_*.csv` com todas as janelas tratadas, inclusive as mantidas. |
| [correcoes/](correcoes) | [montar_correcoes_valor.py](correcoes/montar_correcoes_valor.py): correções de valor do painel (só NA). |
| [alertas/](alertas) | Alertas por janela de retorno ([montar_alertas_janela.py](alertas/montar_alertas_janela.py)) e de comparabilidade por linha ([montar_alertas_comparabilidade.py](alertas/montar_alertas_comparabilidade.py)), por marco. |
| [travas/](travas) | [rodar_travas.py](travas/rodar_travas.py): com o código da v11 e sem as chaves novas, as formações v5 a v9 e as bases v4 a v9 reproduzem as saídas oficiais (`todas_identicas = true`). |
| [referencias/](referencias) | sha256 da base v9, do painel v10g e dos insumos congelados no início. |

## Temas

| Tema | Assunto | Verificação | Decisão aplicada |
|---|---|---|---|
| E01 | JFEN3: grupamento 5:1 ignorado pelo Yahoo | 5 confirmados, 2 corrigidos | retorno pela série B3 da janela |
| E02 | Distribuições de outro ativo sem fator | 9 confirmados, 4 corrigidos | 7 documentais, 2 suspensas, 4 mantidas (harmonização de convenção) |
| E03 | Varredura das omissões de proventos pelo Yahoo | 18 confirmados, 6 corrigidos, 3 insuficientes | 28 janelas pela série B3 |
| E03b | Pendências do E03 decididas pelos avisos | 40 confirmados | 26 série B3, 9 documentais, 1 mantida (dividendo cancelado da CSN), 4 remetidas ao E10 |
| E04 | Inconclusivos, omissões parciais e LUPA3 | 10 confirmados | 8 série B3, LUPA3 2014 suspensa |
| E05 | CVC e Padtec (regras documentais) | 15 confirmados | regras do catálogo documental v3 |
| E06 | Escopo individual, Tenda, RNI e Schulz, Padtec | 15 confirmados, 45 corrigidos | política de escopo v11 (10 documentos com ausência documentada do consolidado), inventário sem o DFP 125703 da Tenda, economic_starts de RNI e Schulz, NA nos giros (e no FCO) da Padtec em 2017 |
| E07 | Lucros nulos | 47 confirmados, 4 insuficientes | regras de controles e de metadados de período do catálogo v3; os insuficientes ficam como estão |
| E08 | Saídas de bolsa por OPA em dinheiro (regra geral) | 65 confirmados, 2 corrigidos | 13 retornos pelo preço da OPA, 5 suspensas, 49 mantidas fora (incorporações com troca de ações) |
| E09 | Sucessões de código da GOL e da Azul | 17 confirmados | GOLL4 > GOLL54 e AZUL4 > AZUL54 > AZUL53 > AZUL3 por lista explícita; GOL 30/06/2025 (com alerta) e 30/09/2025 e Azul 30/06/2026 entram; GOL 31/12/2025 e Azul 30/09/2025 suspensas |
| E10 | Subscrições com direitos negociados | 130 confirmados, 10 corrigidos, 29 refutados, 4 insuficientes | 71 reconstruídas pelo preço observado do direito, 82 suspensas (inclusive a regra do piso: direito no preço mínimo com tique acima de 1 pp), 4 marcadas para o cenário sem_subscricoes_incertas |
| E11 | Cadastro datado, quase-aprovadas e Habitasul | só registro | nenhuma companhia entra; [mantidas_fora_v11.csv](../../research/round15/mantidas_fora_v11.csv) |
| E12 | Fictor/Atom por regime | 9 confirmados, 1 corrigido, 1 insuficiente | regime Atom de 2020-06-30 a 2024-12-10 por company_periods, com o setor do FCA do período; bonificação de 2022 pela via documental |
| E13 | Eventos societários e comparabilidade | 79 confirmados, 3 corrigidos, 2 insuficientes | alertas por linha com data_evento_economico (+7 linhas da Cosan Logística) |
| E13b | Ampliação da curadoria de eventos | 118 confirmados, 5 corrigidos, 1 insuficiente | 67 eventos; 25 correções de linha do verificador (Oi, Méliuz, MMX, IGB, AES Brasil) |
| E14 | COTAHIST × Yahoo na liquidez | medição reproduzida na formação v11 | liquidez (presença e volume médio) pela COTAHIST, BDI v2 para todas; pontas e retorno pela fonte de preço |
| E15 | Fontes primárias de CPFE3, MEAL3 e TAEE11 | conferência mecânica | confirma as correções do E03 dessas janelas (evidência acrescentada) |
| E16 | Janelas novas da v11 com divergência Yahoo × B3 | ver `verificacao.json` | ver o tema |

## Limitações registradas

- **Comparabilidade:** a curadoria de eventos é ampla, mas não exaustiva. Ficam sem curadoria, por exemplo, saltos de ativo sem evento no índice IPE, a faixa de |Δln| de 0,10 a 0,40 nas companhias da v10g e alguns eventos apontados pelo verificador do E13b (Azevedo & Travassos 4T21, Ambipar 2T21, Brasil Pharma 1T12, Nexpe 1T22, cisão do Assaí no GPA, venda do Bankly pela Méliuz). Por isso, o cenário `sem_quebra_comparabilidade` é parcial.
- **Subscrições:** 33 eventos com direito negociado ficaram sem documento da proporção e continuam fora. Direitos a debêntures ou bônus sem proporção por ação também não foram valorados.
- **Lucros nulos (E07):** 4 itens insuficientes continuam como estavam, sem correção.
- **Rótulos das sucessões (E09):** nas linhas históricas, a Azul aparece como ON (`AZUL3`) e a GOL como `GOLL54`, porque o candidato é o código vigente no fim da cadeia; o papel negociado era a PN AZUL4 e o GOLL4. Só o rótulo muda: presença, volume, seleção, preços e retornos são os da v9.
- **Celesc (CLSC6 > CLSC4, 20/01/2012):** o verificador do E09 achou uma sucessão documentada que passaria no mesmo teste e não está ligada; a Celesc perde a saída de 31/12/2011 e quatro formações de 2012. Fica para uma v11.1.
- **Fictor:** a linha de 2024-06-30 tem IR/CS diferido revertido depois (ROA inflado); a 13ª linha depende da correção da bonificação de 2022.
