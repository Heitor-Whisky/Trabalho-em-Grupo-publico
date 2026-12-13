# Erro do EBITDA calculado contra o EBITDA divulgado (frente 6a), 06/12/2026

## Resposta curta

Quando a companhia divulga o EBITDA **sem ajuste**, o `ebitda_ttm` (nível validado) bate com ele dentro de 1% em cerca de 92% do peso dos casos medidos, que representam a base de estudo. O erro mediano é zero nas duas rodadas, `bloco8_3` e `dfc2`. O `ebitda_estimated_ttm` bate dentro de 1% em 76% (`bloco8_3`) e 70% (`dfc2`), com mediana zero e uma cauda de poucos casos grandes. Contra o EBITDA **ajustado**, a diferença mediana fica entre 10% e 20%. Isso é esperado, porque o ajustado tira itens que a definição do projeto mantém. O ajustado não serve para medir o erro do motor.

A conclusão não muda com os pesos: W1 (principal), W2, só titulares, peso próprio das reservas e sem pesos dão a mesma leitura. Ela também não muda com ou sem as companhias de administração de participações.

O limite principal é a prova. Dos 62 valores sem ajuste coletados, só 8 provam que seguem a definição da CVM (6 por declaração e 2 pela conta). Os outros 54 são "EBITDA" sem qualificador e estão na referência `cvm_sem_prova`. O resultado com prova (`cvm`) tem de 1 a 6 casos por célula. Ele concorda com o resto, mas sozinho não sustenta nenhuma taxa.

## Números principais (W1, com todas as companhias)

Erro = (calculado − divulgado) / |divulgado|. As faixas entre colchetes são intervalos aproximados (bootstrap por estrato, 2.000 réplicas).

| Rodada | Medida no próprio nível | Referência | Casos | Erro mediano | Dentro de 1% | Dentro de 5% |
|---|---|---|---|---|---|---|
| bloco8_3 | validado (`ebitda_ttm`) | cvm_sem_prova | 21 | 0,0% [0,0; 0,0] | 92,2% | 93,1% |
| bloco8_3 | validado | cvm | 0 | — | — | — |
| bloco8_3 | estimado (`ebitda_estimated_ttm`) | cvm_sem_prova | 18 | 0,0% [0,0; 0,0] | 76,3% | 81,1% |
| bloco8_3 | estimado | cvm | 3 | 0,0% | 100% | 100% |
| dfc2 | validado | cvm_sem_prova | 25 | 0,0% [0,0; 0,0] | 92,5% | 93,7% |
| dfc2 | validado | cvm | 6 | 0,0% | 100% | 100% |
| dfc2 | estimado | cvm_sem_prova | 8 | 0,0% [−0,4; 0,5] | 69,9% | 69,9% |
| dfc2 | estimado | cvm | 1 | 0,1% | 100% | 100% |
| bloco8_3 | validado | ajustado | 20 | −0,4% [−15,9; 9,5] | 14,1% | 33,8% |
| dfc2 | validado | ajustado | 23 | −0,4% [−6,5; 9,5] | 13,7% | 37,8% |

**Nível vazio.** Nas células que o painel deixa vazias, EBIT mais D&A da DVA bate com o divulgado sem ajuste dentro de 1% em cerca de 54% do peso, nas duas rodadas (15 e 21 casos). EBIT mais D&A da DFC bate em 29% (`bloco8_3`) e 38% (`dfc2`). Ou seja, cerca de metade das células vazias teria o valor certo pela DVA, e a outra metade não. Esses números servem de insumo para a regra de bloqueio, mas não a decidem.

**Os casos acima de 1% contra o sem ajuste** são poucos e se repetem entre as rodadas:
- **Validado:** 010472/2013 (+2,0%), 003069/2021 (+2,5%, só no `dfc2`) e 021636/2015 (−6,1%, nas duas rodadas).
- **Estimado:** 021440/2020 (−739%), 016292/2018 (+269%, só no `dfc2`), 021180/2012 (−42,6%), 020788/2012 (−7,4%), 023574/2022 (−8,7%), 020605/2015 e 020087/2018 (+6,7%) e 003069/2021 (+2,5%).

A lista completa está em `medicao/detalhe_por_vaga.csv`. Esses casos são o ponto de partida para revisar o motor.

Tabelas completas: `medicao/ponderado_resumo.csv` (todos os estimadores, recortes, medidas e referências), `medicao/erro_por_estrato.csv` (sem pesos, por estrato), `medicao/contagens.csv` e `medicao/ponderado_faltas.csv`.

## A coleta

- **População:** a base de estudo, com 2.516 linhas em seis estratos. A unidade é companhia e exercício, com no máximo um exercício por companhia. O erro medido é só o de **quem divulga EBITDA**.
- **Amostra:** 100 titulares sorteados. As 28 vagas com titular em falta foram substituídas pela reserva seguinte do mesmo estrato, na ordem do sorteio, em três rodadas: 28, 4 e 1 reservas.
- **Resultado das vagas:** 72 titulares lidos, 18 reservas lidas e 10 vagas sem reserva. As vagas sem reserva estão em `controle_validado`, `ganhou_validacao`, `perdeu_valor`, `vazio_dva_difere_dfc` e `vazio_outras_causas`, porque o estrato não tinha mais reserva livre.
- **Leitura:** cada exercício foi lido duas vezes, por leitores independentes, sob o contrato congelado (`ferramentas/FORMATO_COLETA.md`, com S01 a S37). Um comparador independente conferiu cada exercício nas páginas, e a coleta final segue a regra das divergências (J16a a J16e, N1 a N5, K1). Ninguém desempatou nada: o campo que diverge sai.
- **Conferência do programa:** o Fable refez as 133 linhas com um programa próprio, sem divergência (`coleta_final/conferencia/NOTA.md`).

### Valores que saíram, por causa

| Causa | cvm (sem ajuste) | ajustado |
|---|---|---|
| Divergência entre as leituras (valor, presença ou linha diferentes; o ajustado fica `sem_prova`) | 4 | 6 |
| G7 confirmado no exame das dúvidas (remoção aprovada) | 3 | 1 |

Por causa disso, três linhas lidas viraram falta `outro`: duas reservas e o titular 009512/2020.

**Prova (sem ajuste):** 54 valores ficaram com `rotulo_sem_qualificador`, 6 com `declarado` e 2 com `conciliacao`. Cinco valores perderam a prova por regra:
- quatro porque as leituras divergiam só na prova (J16a);
- um por G7 (003980/2021).

Em outras duas linhas as contas copiadas eram diferentes, e a conta saiu. O valor já estava sem prova.

**Faltas, pelo motivo final:** escopo não identificado 21, `outro` 10, sem EBITDA 9, unidade não identificada 2 e valor ilegível 1. A tabela por estrato está em `medicao/contagens.csv`.

## Desvios e limites

- **Prova fraca.** 87% dos valores sem ajuste não provam a definição da CVM. Eles medem o "EBITDA" que a companhia chama assim. Na amostra, ele coincide com o calculado em mais de 90% dos casos validados.
- **Poucos casos por célula.** O n efetivo vai de 1 a 23. Os intervalos são largos, sobretudo no estimado do `dfc2`, com 8 casos. `vazio_outras_causas`, com 5 titulares, é só exemplo.
- **W2 sem holdings não foi calculado.** Dez linhas da base não têm setor do FCA na data (D2). O W2 com todas está calculado.
- **Faltas não ignoráveis.** Os pesos não são recalibrados depois das faltas. Se quem não divulga ou não prova o escopo erra diferente, o resultado não vê isso.
- **Sem titular de 2014.** A precisão é baixa por ano, setor ou norma.
- **Amostra do controle.** Nenhum dos 25 controles está no quarto de linhas com menor chance de sair, o que acontece em 2,9% dos sorteios. A calibração acerta o total, mas não traz essas linhas.
- **Embpar 2012.** É a Battistella com outro nome. O PDF foi entregue no código CVM 15458, cujo cadastro atual é a EMBPAR, com endereço "Acesso Battistella". A leitura vale. A reserva ficou em falta por unidade não identificada.
- **PDFs truncados.** As DFPs da Even 2023 e da MPM Corpóreos 2024 vieram truncadas, e uma nova tentativa deu o mesmo tamanho. Ficaram como `truncado` em `pacote_reservas/candidatos_sem_arquivo.csv`, e a busca seguiu nos outros documentos.
- **Decisão V15-01 (06/12).** A frase dos controladores vale pelo que o documento mostra. O validar foi mudado para aceitar esse caso (`DECISAO_V15_01.md`). Só a Sinqia 2019 usa a mudança, e nenhum valor mudou.
- **Dúvidas registradas e não decididas** (nenhuma muda valor nesta coleta):
  - V11 a V15, nos `duvidas.csv` das comparações das reservas;
  - V15-02 e V15-03 (Sinqia);
  - a proposta C03 do exame para 020087/2018 (só registro, fica pela N2);
  - o espaço antes de marcas de nota em `ajustes_literal` da 020745/2023;
  - `conciliacao_pagina` tratada como dado obrigatório.
- **Desvios dos agentes**, todos sem efeito em arquivo de dados:
  - um comparador rodou `git status`;
  - um leitor moveu 4 imagens da raiz para a pasta dele;
  - um leitor parou um processo próprio;
  - um comparador listou a pasta do lote antes de ler a proibição;
  - a conferência abriu `pacote_leitor/lotes.csv`, que só tem chaves, e rodou uma vez `python` sem `-I`, sem efeito.
- **Lacunas do programa e dos testes** listadas pela conferência (seção 8 de `coleta_final/conferencia/NOTA.md`). Nenhuma tem caso real hoje.

## Arquivos

- `coleta_final/coleta.csv`: a coleta final, 133 linhas, no contrato de `ferramentas/FORMATO_COLETA.md`. sha256 e61d7972…
- `coleta_final/decisoes.csv`: cada regra aplicada por linha. sha256 f00cc1c7…
- `coleta_final/remocoes.csv`: as remoções aprovadas no exame das dúvidas.
- `medicao/`: a saída de `medir_erro.py medir … --ponderar .`, rodada em 06/12/2026 com `medir_erro.py` 8a71bf3c….
- `LEIA_ME.md`: como usar a coleta e o formato.
