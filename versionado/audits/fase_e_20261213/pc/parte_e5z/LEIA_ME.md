# E5z: consulta da tesouraria (sem mudar código)

## Como rodou

- **Pacote lido:** a ligada da E5y (`ff3_pacote_v2_25_e5y2`, PR 127, head 238dcc85).
- **Scripts:** `scripts/e5z_consulta.py` (itens a–e) e `scripts/e5z_consulta2.py` (casos, fontes, composição). Rodaram pelo `conferir`, com a trava livre; o pico foi 0,24 GB.
- **Conferência contra o controle:** rodei os dois scripts também sobre o controle da E5y (`_e5y2_controle`, sem a regra nova).
  - Todos os CSVs são iguais.
  - O único que muda é `d_…`, e só pela ordem das linhas.
  - Logo, os três falsos positivos da E5y (000094, 021091, 021490) não tocam nenhum resultado desta consulta.
- **Saídas:** em `saidas/`.

Abaixo, para cada item: o que achei, a leitura dos casos e uma regra possível, igual para todas as companhias e sem decidir.

## (a) Tesouraria acima de 10% das emitidas

**Contagens**

- **Posições ITR/DFP novas, ou que sobem, acima de 10% das emitidas do mesmo documento:** 30 posições, de 20 companhias, usadas em 70 linhas (`a_tesouraria_acima_10pct.csv`, `a_linhas.csv`).
- **Linhas do painel com tesouraria acima de 10% das emitidas, de qualquer fonte:** 451 linhas, de 26 companhias (`a2_linhas_tesouraria_acima_10pct.csv`).

| fonte | linhas | companhias |
|---|---|---|
| FRE | 254 | 10 |
| ITR | 140 | 15 |
| DFP | 54 | 8 |
| sem fonte | 3 | 2 |

**Os 5 casos que li.** Comparei as fontes (ITR/DFP em milhares, corrigidos ×1000; FRE em unidades) e as posições vizinhas.

| companhia | posição | leitura | escala trocada ou real |
|---|---|---|---|
| 006505 | ITR 107539 (06/2021), ON 300 mi = 18,8% | Antes e depois, a mesma posição vale 300.000. O ×1000 (`escala_corrigida_x1000` = true) foi aplicado a um valor que já estava em unidades. | **escala trocada** (linhas 2021-08 a 10) |
| 019615 | ITR 88803 (09/2019), 130 mi = 14%; DFP 90940 (12/2019), 370 mi = 41% | Os vizinhos são 1,9 mi (09/2018) e 150.000 (03/2020). Os valores brutos (130.000 e 370.000) são da mesma ordem dos vizinhos; o ×1000 os infla. | **escala trocada** (linhas 2019-10 a 2020-04) |
| 011312 | ITR 58757 (06/2016), ON 148,3 mi = 22% | O FRE de 31/12/2015, em unidades, traz 148.282.004, a mesma quantidade. Em 2013 a mesma conferência fecha: ITR 84,25 mi e FRE 84.250.695. | **real** (duas fontes independentes concordam) |
| 002429 | PN 2,35 mi = 18% | O FRE traz 2.626.100 (2012) e 2.352.100 (2013 a 2018), e os ITR de 2020 trazem 2.352 mil. O saldo é estável por 8 anos. | **real** |
| 006173 | PN 9,6 mi = 10,2% | ITR, DFP e FRE trazem 9.608.901 de 2011 a 2015. | **real** |

**Casos conhecidos da revisão**

- **020028, 11/2010 a 04/2011:** a tesouraria de 462.100 vem do FRE com data de 31/12/2009, contra 1,5 mi emitidas (30,8%).
  - O FRE de 31/12/2010 traz 70.000. O ITR de 06/2011 traz 433.000, contra 56,65 mi emitidas (0,8%).
  - O que parece fora de escala são as **emitidas** de 1,5 mi em 2010, e não a tesouraria. Não fecho sem ler o FRE 1812.
- **021180, 08 a 11/2010:** as linhas não têm valor de mercado (`me` nulo), então não há efeito.
  - A tesouraria do FRE de 2009 vai de 511.100 para 3.769.934 (FRE 3899, de 20/12/2010), contra 168,9 mi emitidas (2,2%). Não passa de 10%.
- **011312, 05 a 07/2016:** é real (tabela acima).
- **022365, 12/2012:** só a linha de dezembro de formação usa o FRE 28444, com 3.588.956 de 10,4 mi (34,5%). As linhas mensais usam zero. A fonte é única; precisa ler o documento.

**Também para ler.**
- 027910, ITR 151730: as duas espécies têm exatamente 1/9 das emitidas, e o ITR seguinte põe na tesouraria ON o número das emitidas PN.
- 013986, ITR 156475: 280 mi entre 28,2 mi e 31,0 mi.
- 004537: 61%, sem fonte identificada.

**Regra proposta:** o ×1000 do ITR/DFP só vale se o resultado ficar na ordem das posições vizinhas de qualquer fonte. Se o valor sem correção é o que bate com a posição anterior e a seguinte (a 1%), a escala é a do documento, em unidades. Se nenhuma das duas bate, a posição acima de 10% fica NA até ser lida.

## (b) Mesmo saldo na outra espécie

- **Pelo ITR/DFP anterior:** são 9 posições, em 4 companhias, usadas em 30 linhas (`b_mesmo_saldo_outra_especie.csv`): 002453, 008656, 011258 e 019569.
- **Pela marca do FRE (`mesmo_saldo_na_outra_especie`):** 101 linhas, em 5 companhias.
- **024112:** a DFP 2020 põe 265.461 em ON. O ITR de 09/2020 tinha 265.462 em PN, e o FRE de 31/12/2020 traz 265.462 em PN.
  - A DFP trocou a espécie. Afeta as linhas de 2021-03 e 2021-04 (0,03% das ações).
  - O caso de 2026 é o mesmo padrão com escala: ITR 03/2026 com 88,679 mi em ON, contra 88.679 em PN no anterior.
- **012653:** a DFP 2013 põe 30,61 mi em ON. O ITR de 09/2013 tinha 30,11 mi em PN, e o FRE de 31/12/2013 traz 30,61 mi em PN.
  - Afeta as linhas de 2014-02 a 2014-06. Em 2014-03 a tesouraria ON de 166,7 mi vem desse saldo, multiplicado pelo desdobramento e pela bonificação.
- **Regra proposta:** quando a tesouraria do ITR/DFP muda de espécie com a mesma quantidade (a 1%, ou a 1000× disso), e a outra espécie fica zero, vale a espécie do anterior. Se houver um FRE da mesma data, vale a do FRE. Sem FRE, e sem outro documento que separe as espécies, a espécie é a do documento anterior.

## (c) Tesouraria negativa vinda do ITR

- **Na tabela de documentos:** 27 posições negativas.
  - 22 são de FRE: 017973, 020788, 021350 e 023221, que já vão para leitura pela causa `tesouraria_negativa`.
  - 5 são de ITR, e é delas que saem as 19 linhas com tesouraria ON negativa. Nenhuma linha tem tesouraria PN negativa.

| companhia | composição dos documentos | leitura |
|---|---|---|
| 022349 | ITR 03/2020: +65.000; ITR 06/2020: −65.000; ITR 09/2020: −4.000; DFP 2020: +4.000 (emitidas de 90,95 mi a 99,63 mi) | o mesmo saldo, com o sinal do balanço (conta redutora); o módulo segue a série |
| 023507 | ITR 03/2023: 0; ITR 06/2023 e 09/2023: −181.400; DFP 2023 v2 e ITR 03/2024 v2: +181.400 (emitidas de 53,95 mi) | o mesmo; a reapresentação corrige o sinal |

- **Efeito:** a tesouraria negativa soma às ações em circulação. São +0,07% em 022349 (2020-08 a 2021-02) e +0,34% em 023507 (2023-08 a 2024-06).
- **Regra proposta:** tesouraria negativa no ITR/DFP vale pelo módulo quando o módulo é igual (a 1%) a uma posição positiva vizinha, anterior ou seguinte, de qualquer fonte. Sem vizinha igual, fica NA, com causa.

## (d) As 83 linhas do exercício do próprio ano que repetem saldo antigo

**Não achei a fonte das 83.**

- Procurei nos arquivos de `docs/pesquisa/pendencias` (master e branch) e nos LEIA_ME da fase E, e nenhum cita essa contagem.
- Testei este critério: posição do FRE com referência no próprio ano do FRE cuja quantidade repete a de uma referência mais antiga e difere da imediatamente anterior.
  - Ele dá **3 posições, de 1 companhia (024716 ON, 30/06/2022: 7.926.608, igual a 31/12/2021).** O FRE mais recente repete o valor, e 1 linha usa essas posições (`d_fre_exercicio_repete_saldo_antigo.csv`).
  - Não é a mesma pergunta das 83.
- **Para refazer:** preciso da lista, ou do critério de onde ela saiu (qual auditoria ou PR).

## (e) 021180, DFP 131109 v2: por que a data efetiva vai para a reapresentação

- A DFP 2022 tem duas versões:
  - v1, 124791, entregue em 29/03/2023;
  - v2, 131109, entregue em 22/09/2023.
- As duas têm a mesma quantidade: 2.656 mil ON.
- O grupamento de 50:1 tem ex em 27/01/2023. A quantidade é pós-evento, e a referência (31/12/2022) é anterior ao ex. Por isso as duas versões caem em `pos_evento`, cuja data efetiva é a **entrega da própria versão**: 29/03 para a v1 e 22/09 para a v2.
- O código não usa a `pub_primeira` (29/03/2023), que a tabela já guarda para a v2. É por isso que a data efetiva salta 6 meses.
- **Efeito hoje:** nenhum valor muda, porque a quantidade das duas versões é igual. Só muda a atribuição do documento na linha de 2023-09.
- **Regra proposta:** numa reapresentação com a mesma quantidade da versão anterior (a 1%), a data efetiva de uma base pós-evento é a da primeira versão (`pub_primeira`). Se a quantidade muda, vale a entrega da nova versão.

## Resumo das regras propostas (nenhuma decidida)

1. **Escala ×1000 conferida pelos vizinhos:** quando a correção não bate e o valor sem correção bate, vale o valor sem correção. Se nenhum dos dois bate, NA.
2. **Espécie da tesouraria:** quando o saldo pula para a outra espécie com a mesma quantidade, vale a espécie do FRE da mesma data ou, sem ele, a do documento anterior.
3. **Tesouraria negativa:** vale o módulo quando ele coincide com uma posição vizinha; senão, NA.
4. **Data efetiva de reapresentação com a mesma quantidade:** a da primeira versão.
5. **Item (d):** aguarda a lista das 83 linhas.
