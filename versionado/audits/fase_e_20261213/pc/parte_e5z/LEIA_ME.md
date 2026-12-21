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
  - A tesouraria do FRE de 2009 vai de 511.100 para 3.769.934 (FRE 3899, de 20/12/2010), contra 168,9 mi emitidas (2,2%). **Corrigido no complemento:** contra as emitidas dos FRE da mesma época (671.784), é 76%.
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
  - **Corrigido no complemento:** são 23 de FRE e 4 de ITR, e não 22 e 5.
  - De FRE: 017973, 020788, 021350 e 023221, que já vão para leitura pela causa `tesouraria_negativa`.
  - De ITR (96021 e 98404 da 022349, 129981 e 132020 da 023507); é delas que saem as 19 linhas com tesouraria ON negativa. Nenhuma linha tem tesouraria PN negativa.

| companhia | composição dos documentos | leitura |
|---|---|---|
| 022349 | ITR 03/2020: +65.000; ITR 06/2020: −65.000; ITR 09/2020: −4.000; DFP 2020: +4.000 (emitidas de 90,95 mi a 99,63 mi) | o mesmo saldo, com o sinal do balanço (conta redutora); o módulo segue a série |
| 023507 | ITR 03/2023: 0; ITR 06/2023 e 09/2023: −181.400; DFP 2023 v2 e ITR 03/2024 v2: +181.400 (emitidas de 53,95 mi) | o mesmo; a reapresentação corrige o sinal |

- **Efeito:** a tesouraria negativa soma às ações em circulação. São +0,07% em 022349 (2020-08 a 2021-02) e +0,34% em 023507 (2023-08 a 2024-06).
- **Regra proposta:** tesouraria negativa no ITR/DFP vale pelo módulo quando o módulo é igual (a 1%) a uma posição positiva vizinha, anterior ou seguinte, de qualquer fonte. Sem vizinha igual, fica NA, com causa.

## (d) As 83 linhas do exercício do próprio ano que repetem saldo antigo

**Reproduzido no complemento** (fim do arquivo): a fonte é a E5m. O texto abaixo é o do primeiro commit.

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

**Superado:** as regras (a), (b), (c) e (d) foram revistas no complemento; vale o resumo revisto no fim do arquivo.

1. **Escala ×1000 conferida pelos vizinhos:** quando a correção não bate e o valor sem correção bate, vale o valor sem correção. Se nenhum dos dois bate, NA.
2. **Espécie da tesouraria:** quando o saldo pula para a outra espécie com a mesma quantidade, vale a espécie do FRE da mesma data ou, sem ele, a do documento anterior.
3. **Tesouraria negativa:** vale o módulo quando ele coincide com uma posição vizinha; senão, NA.
4. **Data efetiva de reapresentação com a mesma quantidade:** a da primeira versão.
5. **Item (d):** aguarda a lista das 83 linhas.

## Complemento (segundo commit): casos lidos, correções e o item (d)

**Como rodou**
- Scripts: `scripts/e5z_complemento.py`, `e5z_complemento2.py` e `e5m_abertos_em_curso_copia.py`. Este último é a cópia do script da E5m; a fila é `fila_compl.sh`.
- Rodaram pelo `conferir` depois da E5y3, com a trava livre. O pico ficou abaixo de 0,3 GB.
- Fonte: a ligada da E5y2. Para tudo o que é lido aqui, ela é igual ao controle.
- Saídas: em `complemento/`.

### (a) Os casos que faltavam: qual escala bate com os vizinhos

| companhia | o que os documentos mostram | veredito |
|---|---|---|
| 020028 | A tesouraria é coerente em todas as fontes: FRE 2009 com 462.100, FRE 2010 com 70.000, ITR 06/2011 com 433 × 1000, e DFP 2011 com 401 × 1000, que bate com o FRE (401.190). O problema está nas **emitidas**: os FRE 1812, 3836 e 4519 (08/2010 a 02/2011) trazem 1,5 mi e o FRE 8410 (05/2011) traz 56,65 mi. A razão é 37,8 e não há evento no ledger; o único é a bonificação de 2017. | A tesouraria está certa. As emitidas de 1,5 mi estão fora de linha, sem explicação. As 6 linhas de 11/2010 a 04/2011 dividem por elas. |
| 021180 | Mesmo padrão. Os FRE 2259, 3264 e 3623 (08 a 11/2010) trazem 671.784 emitidas, e o FRE 3899 (12/2010) traz 168,9 mi. Contra essas emitidas, a tesouraria de 511.100 é **76%**, e não 2,2% como escrevi no primeiro commit. | O mesmo defeito de emitidas. Sem efeito hoje: essas linhas não têm valor de mercado. |
| 022365 | A tesouraria do FRE 28444 (3.588.956 em 2012) segue 5.709.275 (2013) e 7.954.632 (ITR 06/2014, sem ×1000). Contra as 265,8 mi do próprio documento, é 1,35%. As emitidas de 10,4 mi vêm dos FRE de 03/2011 a 12/2012. Em 02/2011 eram 186,1 mi, depois 265,8 mi, sem evento. | A tesouraria é real e está na escala certa. O problema são as emitidas de 10,4 mi. Elas afetam também as linhas mensais de 2012-10 a 2013-03, que têm tesouraria zero. |
| 027910 | Nos ITR 06/2025 e 09/2025 os números estão nos campos errados. O ITR 06 traz emitidas de 739,8 mi ON e 315 mi PN, e tesouraria de 82,2 mi ON e 35 mi PN. O ITR 09 traz emitidas de 82,2 mi PN e tesouraria de 315 mi ON. O FRE de 10/2025 traz 168,6 mi ON e 149,0 mi PN; a DFP 2025 traz tesouraria de 13,1 e 13,7 mi. | Nenhuma escala bate, nem o bruto (82.200 e 315.000) nem o ×1000. É erro de campo: fica NA. |
| 013986 | O ITR 03/2026 traz 280.207.650, sem ×1000. A DFP 2025 tinha 28.208.827, e o ITR 06/2026 traz 30.980.893. 280.207.650 = 10 × 28.020.765. | Erro de um dígito (×10), nem escala nem recompra. Os ITR 06 e 09/2025 (28.209 × 1000) estão certos. |
| 004537 | A linha 2020-06 usa o ITR 94518 (entregue em 30/06/2020), com 582.361 ON e 7.350.361 PN. Esse documento não está na tabela de tesouraria (fonte nula). O ITR 94671, da mesma data e entregue 9 dias depois, traz 23.100 e 297.600, iguais à DFP 2019 e aos ITR seguintes. | Não é escala; a razão é cerca de 25. No corte, só existia o documento errado. Afeta 1 linha. |
| 019615 (reconferido) | A DFP 2019 traz 370.000 no bruto, **igual** ao FRE de 31/12/2019 (370.000). O ITR 09/2019 traz 130.000 no bruto, entre 1.905.000 (12/2018) e 370.000 (12/2019). | A DFP está em unidades: está provado que o ×1000 está errado. O ITR é a mesma coisa, mas só pela ordem de grandeza, porque nenhum vizinho bate a 1%. |
| 006505 (reconferido) | Todos os ITR de 2019 a 2021 trazem 300 no bruto (× 1000 = 300.000), e o FRE traz 300.000. O ITR 06/2021 traz 300.000 no bruto. | Está em unidades: está provado que o ×1000 está errado. |

**Correção da regra (a).** A regra do primeiro commit ("vale o bruto se bater a 1% com o vizinho") dava NA para o ITR 09/2019 da 019615, e eu o tinha chamado de unidades. A proposta revista, sem decidir:

1. Se o bruto é igual (a 1%) a uma posição da **mesma data** em outra fonte, vale o bruto. Caso da DFP 2019 da 019615.
2. Se o resultado com ×1000 salta mais de 10× contra a posição anterior, e o bruto é igual (a 1%) a ela, vale o bruto. Caso da 006505.
3. Se a posição salta mais de 10× contra a anterior, que não é zero, e nada a concilia, fica NA. Cai aqui o ITR 09/2019 da 019615, a 027910 e o ×10 da 013986.
- No corte, só a posição anterior está disponível. Uma recompra real grande, partindo de um saldo pequeno, também cairia em NA; é o custo da regra.

**Achado novo, fora da tesouraria.** As emitidas dos primeiros FRE de 020028, 021180 e 022365 diferem por 25× a 250× do documento seguinte, sem evento. Regra possível: quando as emitidas de um FRE diferem mais de 10× das do documento seguinte da companhia, e não há evento entre os dois, ficam NA. É a mesma mecânica do item (a), aplicada às emitidas.

### (b) Correção: contagem pelo detector proposto e a tolerância

- **No primeiro commit, os números estavam errados.** Os "9 posições e 30 linhas" vinham de um teste de igualdade exata, e as "101 linhas" eram linhas do FRE para leitura, não linhas do painel.
- **O detector proposto:** posição ITR/DFP em que a espécie X recebe v > 0, a outra espécie do mesmo documento é zero, e no documento anterior a outra espécie tinha v (ou v × 1000) e X era zero. A contagem é sobre as linhas do painel (`complemento/b_detector_*.csv`):

| tolerância | posições | companhias | linhas | inclui |
|---|---|---|---|---|
| 1% | 11 | 5 | 36 | 002453, 008656, 011258, 019569, 024112 (2020 e 2026) |
| 2% | 12 | 6 | 42 | + 012653 (30,61 mi contra 30,11 mi, a 1,65%) |
| 5% | 13 | 7 | 44 | + 014826 (239 mil contra 233 mil, que pode ser compra real) |

- **012653 escapa da regra a 1%.** O FRE que confirma a espécie PN (30,61 mi) só foi entregue em 30/05/2014, depois de as linhas começarem. A tolerância de 2% pega o caso sem incluir o 014826.
- A 019569 troca a espécie a cada trimestre de 2024 e 2025 (ON, PN, ON).
- A linha de 2018 da 024112 não aparece pelo detector, porque vem do FRE.

### (c) Correção: contagem e o que se sabe no corte

- **São 27 posições negativas: 23 de FRE, em 4 companhias, e 4 de ITR, em 2 companhias.** No primeiro commit eu escrevi 22 e 5. Os 4 ITR são o 96021 e o 98404 da 022349 e o 129981 e o 132020 da 023507.
- **No corte**, olhando só para trás:
  - 023507: a posição positiva anterior é a DFP 2022, com 181.400, entregue em 02/03/2023. É igual ao módulo, então a regra vale sem olhar à frente.
  - 022349 ITR 06/2020 (−65.000): a anterior é o ITR 03/2020, com 65.000. A regra vale.
  - 022349 ITR 09/2020 (−4.000): a anterior é 65.000, e só a DFP 2020 (+4.000, entregue em 03/2021) confirma o módulo. No corte, fica NA nas linhas de 2020-11 a 2021-02.

### (d) Os 83: reproduzidos

- Rodei o script da E5m (`e5m_abertos_em_curso.py`, cópia sem mudança) sobre o controle e a ligada da E5y2.
- **O resultado é o mesmo da E5m:** 83 linhas da tabela aberta `fre_tesouraria` (de 4.983), em 76 documentos e 60 companhias. São posições do exercício do próprio ano do FRE com data no fim do exercício; 82 delas foram entregues depois do fim.
- Ligada e controle são iguais.
- No painel, 17 posições, de 16 companhias, são usadas em 91 linhas (`complemento/d_abertos_em_curso_e5y2.csv`). Para cada uma, comparo com o outro documento da mesma data (ITR/DFP, ou o FRE seguinte):

| situação | linhas | companhias e posição |
|---|---|---|
| confere | 54 meses + 4 dezembros | 019763, 019909, 020842, 021342, 022136, 022357, 022365 (2022), 024260 |
| difere, e o documento divergente já estava entregue | 2 meses | 016292 (02/2022: FRE com 4,06 mi, DFP com 5,05 mi, 0,09%); 026034 (04/2022: FRE com 9,00 mi, DFP com 7,89 mi, 0,13%) |
| difere, e só um documento posterior corrige | 13 meses + 1 dezembro | 020338 (04/2011, 0,04%); 020494 (2013-02/03 com 0,05%, e 2013-12 a 2014-10 com **0,39%**: 160.000 contra 852.800); 022055 (04/2020, 0,004%); 022691 (2019-02 a 04, 0,02%) |
| sem outro documento | 17 meses | 006505 (2014-05 a 09, zero); 022187 (2011-05 a 2012-04, zero) |

- **"A posição mais recente corrige?":** a posição mais recente é a do outro documento da mesma data.
  - Ela corrige 4 companhias (14 linhas), mas só depois do corte.
  - Já estava disponível e não foi usada em 2 companhias (2 linhas).
  - Acima de 0,1% das emitidas ficam só o 020494 (0,39%) e o 026034 (0,13%).
- **Regra possível:** quando, na mesma data, há posição de ITR/DFP entregue antes da linha, ela tem prioridade sobre a posição do exercício em curso do FRE. É o caso de 016292 e 026034. Para os que só um documento posterior corrige, nada muda no corte.

## Revisão do complemento (terceiro commit): regras simuladas no corte

**Como rodou.** Script `scripts/e5z_revisao.py`, rodado pelo `conferir` sobre a ligada da E5y2. Esperou a rodada do PR 128 terminar; o pico foi 0,26 GB. Saídas em `revisao/`.

### (a) As três cláusulas como detector, no corte

Simulei as três cláusulas como um detector. Cada posição só enxerga o que já estava entregue na data dela (`revisao/a_regras_simuladas.csv`, linhas marcadas ou com fração acima de 10%).

| cláusula | posições | casos citados |
|---|---|---|
| 1. o bruto é igual a outra fonte da mesma data, já entregue | 0 | A DFP 2019 da 019615 **não** entra: o FRE de 31/12/2019 só foi entregue em 31/07/2020. No corte, ela cai na cláusula 3. |
| 2. o ×1000 salta mais de 10× e o bruto é igual à posição anterior | 3 | 006505 ITR 06/2021 (provado). Também entram 014826 PN ITR 06/2013 (233 mil, contra 233 no bruto anterior) e 019909 ITR 09/2019 (29,6 mi, contra 29.604). Nesses dois, o que estava em unidades é a posição **anterior**, e não está provado qual está certa. |
| 3 (revista). Fração acima de 10% das emitidas do documento, posição nova ou que sobe mais de 1% sobre a anterior, e nenhuma fonte entregue a concilia: NA | 26 posições, em 19 companhias | Pega todos os citados: 019615 (ITR 09/2019 e DFP 2019), 027910 (ITR 06/2025 ON e PN, ITR 09/2025 ON) e 013986 (ITR 03/2026). |

- **Mudança na cláusula 3.** O critério de "salto de 10×" do complemento deixava de fora a 013986 (9,93×) e a 027910 (anterior zero). Por isso, a cláusula 3 passou a usar o próprio critério do item: fração acima de 10%, sem conciliação.
- **Custo:** a regra também marca posições que parecem reais.
  - 006173 ITR 09/2011 (9,6 mi). É o primeiro ITR, sem posição anterior, e os FRE confirmam depois.
  - 027910 ITR 06/2026 (17,9 mi, 10,6%).
  - Outras 15 posições, de 12 companhias, ainda não foram lidas.
- **Casos reais conferidos que a regra não marca, como deve ser:**
  - 002429 e 006173 ficam fora a partir do segundo documento: a posição anterior concilia.
  - 011312 2013 e 2016: o FRE anterior concilia.

### (b) Detector em cadeia

A referência passa a ser a espécie **já corrigida** do documento anterior, e não a espécie bruta (`revisao/b_cadeia.csv`).

| tolerância | posições trocadas | companhias | linhas que usam essas posições |
|---|---|---|---|
| 1% | 12 | 5 | 116 |
| 2% | 13 | 6 | 122 (+012653) |

- **Os documentos que voltam à espécie anterior não são mais trocados:** 008656 ITR 64659, 002453 ITR 151353 e 019569 ITR 147877. O detector do complemento os trocava para o lado errado.
- **A cadeia pega documentos que o complemento perdia**, porque o documento anterior também estava na espécie trocada:
  - 002453 ITR 03/2025 (147164);
  - 019569 ITR 03/2014 (37633);
  - 019569 ITR 09/2025 e 12/2025.
- **Risco:** se a companhia realmente mudou a espécie da tesouraria, a cadeia propaga a troca até aparecer um documento que a quebre. Na 019569 de 2025 são 4 documentos seguidos.
- **A contagem de linhas mudou de base.** No complemento eram as linhas que usam o documento só na espécie detectada (36). Agora são todas as linhas que usam os documentos trocados (116).

### Emitidas dos primeiros FRE (achado do complemento): agora com prova

| companhia | emitidas do FRE | o que explica |
|---|---|---|
| 020028 | 1,5 mi (FRE 1812, 3836 e 4519) | O 17.2 do FRE 8410 traz um aumento de 5,15 mi em 11/05/2011, e as emitidas passam a 56,65 mi. Isso só fecha com 51,5 mi antes do aumento. Falta um dígito ("51.500.000" lido como "1.500.000"). |
| 021180 | 671.784 (FRE 2259, 3264 e 3623) | É exatamente o aumento de 16/06/2009 no 17.2 do FRE 5863. O campo do total traz o último aumento, e não o capital. |
| 022365 | 10.401.002 (FRE 5396 a 23105) | É exatamente o aumento de 02/03/2011 no 17.2. O controle `acoes_docs_descartados` já descarta o FRE 5396 v4 por "total do capital incompatível" (implícito de 263,5 mi), mas não os FRE seguintes com o mesmo número. |

**Regra possível:** estender o descarte "total do capital incompatível" a todo FRE cujo total é igual à quantidade de um fluxo do seu próprio 17.2 e incompatível com o total implícito. É o caso de 021180 e 022365. A 020028, com o dígito faltando, só cai por incompatibilidade com o fluxo seguinte; fica para leitura.

### (d) RAD e a lista das 83

- **RAD.** A tabela `acoes_docs_versoes_rad` só tem a decisão de inclusão de cada id RAD, sem quantidades.
  - Dos 17 documentos usados pelas linhas e dos documentos que os contradizem, só aparece o FRE 58441 (da 021342, decisão `incluido`). Ele não traz posição.
  - Por isso, respondi "a posição mais recente corrige?" com o outro documento da mesma data (ITR, DFP ou o FRE seguinte), e não com o RAD.
- **As 83 posições por companhia**, inclusive as 44 companhias sem linha no painel, estão em `revisao/d_83_posicoes.csv`.

## Resumo revisto das regras (nenhuma decidida)

1. **(a) Escala e salto.**
   - O bruto vale quando bate (a 1%) com outra fonte da mesma data já entregue, ou quando o ×1000 salta mais de 10× e o bruto bate com a posição anterior.
   - Fora isso, fica NA a posição acima de 10% das emitidas que é nova ou sobe, sem conciliação. No corte, são 26 posições; o custo inclui algumas reais.
2. **(b) Espécie em cadeia.** Quando o saldo pula para a outra espécie com a mesma quantidade (a 2%, ou ×1000), vale a espécie corrigida do documento anterior. São 13 posições em 6 companhias.
3. **(c) Negativa.** Vale o módulo quando ele é igual a uma posição positiva **anterior** já entregue. Senão, NA até haver confirmação (022349 ITR 09/2020).
4. **(d) Exercício em curso.** Na mesma data, a posição de ITR/DFP entregue antes da linha tem prioridade sobre a do exercício em curso do FRE (016292, 026034).
5. **(e) Reapresentação com a mesma quantidade:** vale a data da primeira versão.
6. **Emitidas (achado):** estender o descarte "total incompatível" aos FRE que trazem um fluxo no lugar do total.
