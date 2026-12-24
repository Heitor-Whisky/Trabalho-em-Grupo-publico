# Momento e betas pela série da B3 em todo mês completo (24/12/2026)

## A regra

O momento de 12 meses e os betas são feitos de retornos mensais. Até a v17, o mês saía do Yahoo e só passava à B3 quando as duas fontes diferiam mais de 5 pontos. O corte fazia sentido quando a série da B3 tinha falhas. Com a série canônica completa, ele deixa erro menor passar e cria outro: um fechamento de fim de mês errado no Yahoo erra dois meses em sentidos opostos, e a troca de um só deles deixa o outro no momento.

O pesquisador decidiu em 24/12/2026, em cartão: **"B3 em todo mês completo"**. Igual para todas as companhias:

- O mês usa a B3 quando os dois fechamentos dele, o do mês e o do anterior, estão no mesmo trecho da série, sem quebra entre eles. O Yahoo fica só no resto, com as regras de antes.
- O momento cujos dois fechamentos (m-12 e m-1) estão no mesmo trecho é a razão deles, com o rótulo `b3_completo`. Com quebra no meio, a conta parte do Yahoo e troca os meses que a B3 fecha (`b3_mensal`).
- Uma janela corrigida por documento não entra de novo em mês que já veio da B3, para a correção não contar duas vezes.
- Exceção: se a série da B3 está completa na janela e contradiz o documento em mais de 1%, ela perdeu o evento, e ali vale o documento. Na v17 é um caso só, a IFCM3 de 06/2022: 16,09% na B3 e 18,98% no documento, por uma subscrição que a B3 não marcou. Pega quatro formações.
- O papel que só tem série na B3 passa a ler a série canônica também aqui, para os dois lados ficarem na mesma fórmula do dia ex.
- `signal_adjusted` deixa de marcar o mês que vem da B3, que agora é a regra. Fica para correção por documento, trecho encadeado e mês restrito.

No motor é a chave `market_signals.event_corrections.b3_complete_months`, desligada por padrão.

## A medição na v17

`medir.py` refaz os sinais das 12.627 linhas da formação da v17 que têm papel. Saídas em `saidas/`: `resumo.json` e `sinais_que_mudam.csv` (momento que muda mais de 1 ponto, beta que muda mais de 0,05, e os que ganham valor).

Com a chave desligada, todas as colunas da v17 voltam iguais. Com a regra e as séries canônicas:

| | Formação | Base principal (11.768) |
|---|---|---|
| Momento muda mais de 0,01 ponto | 6.480 | 6.123 |
| Mais de 1 ponto | 565 | 509 |
| Mais de 5 pontos | 69 | 58 |
| Momento vazio que ganha valor | 176 | 149 |
| Beta do CAPM muda mais de 0,05 | 969 | 921 |
| Mais de 0,2 | 141 | 136 |
| Beta vazio que ganha valor | 13 | 12 |
| Momento ou beta que se perde | 0 | 0 |

A maior parte vem da regra, e não das séries novas: só com as séries, 37 momentos mudam mais de 1 ponto e 34 betas mais de 0,05.

São 11.117 momentos completos na B3, 593 mensais, 143 com janela corrigida, 52 com trechos encadeados e 174 restritos, sem valor.

**Prova por outro caminho.** A conferência do passo recalcula o momento direto da série, sem usar o código do motor: os 11.117 batem, com as mesmas duas datas. Outras nove formações têm os dois fechamentos no mesmo trecho e não usam a série, todas com causa: em cinco o papel ainda não era o da companhia, e quatro são a IFCM3. Nenhum mês da série de referência da v17 falta na nova.

**De onde vêm as maiores mudanças do momento.** Foram lidos cinco papéis:

- **MDNE3 (03/2026, de 151% para 184%).** O erro era da série de referência antiga, que não tinha o dividendo de R$ 4,16 de 02/01/2026 e trocava um mês certo do Yahoo por um errado. O Yahoo e a série nova concordam.
- **BRAP3 (04/2017, 12/2017 e 04/2018).** O Yahoo desconta os três proventos em dobro. A B3 os traz uma vez, e o caixa confirma: pelos valores da B3, a Bradespar pagaria perto de R$ 197 milhões em 2017 e de R$ 758 milhões brutos em 2018, e a DFC das DFPs mostra 192,0 e 719,4 milhões pagos.
- **CLSC4 (05/2015).** O contrário: o Yahoo desconta metade do provento de R$ 3,93. A ação caiu R$ 4,00 no dia ex.
- **SYNE3 (12/2021) e SCAR3 (12/2025).** Mesmo provento nas duas fontes, com fórmulas diferentes para o dia ex. A distribuição é grande diante do preço (R$ 8,19 numa ação de R$ 16,84), e aí a decidida em B4, (P + D) / P anterior, se afasta da do Yahoo, P / (P anterior − D).

**De onde vêm as maiores mudanças dos betas.** DMMO3, LUPA3, AZEV3, RLOG3, VIVR3 e GFSA3: meses que antes saíam da regressão por estarem numa janela corrigida agora têm retorno da B3 e entram nela.

## O passo da Base 4.0

`"sinais_b3": true` na configuração da cadeia liga, depois dos retornos novos, `configurar-sinais`, as duas `formation`, `conferir-formacao-sinais`, o `prepare-estimation` e `conferir-sinais` (`marketdata/cadeia_base/sinais.py`). As séries são as mesmas de `retornos_novos`. A formação só passa se nada além dos sinais mudar, se nenhum sinal se perder e se o momento completo for o da série; a base, se nenhuma linha entrar ou sair e cada célula mudada vier de um sinal mudado. O antes e o depois de cada sinal ficam em `sinais/mudancas_{A,B}.csv`, para o relatório da F4.

A v17 não muda.
