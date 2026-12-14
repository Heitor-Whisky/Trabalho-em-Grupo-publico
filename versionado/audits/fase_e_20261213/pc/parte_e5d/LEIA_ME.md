# E5d: linhas do registro para a Wetzel PN e para os 6 documentos com posição superada

Rodei a E5d no código do master público 145c3c90, num worktree novo. As linhas usam a camada `conferencia_e5d_20261214`. A fórmula é a da T2 (`t2_2_propostas.py`): **depois = antes + soma(preço × (tesouraria da tabela − verdadeira))**, com o preço me_classe/q_classe.

Uma linha só recebe proposta quando cumpre as três condições abaixo:

- reconcilia: q = emitidas − tesouraria e me_documental = soma dos me_classe;
- as duas tabelas da T1 (v15.3 e 2.24 bruta) dão o mesmo antes e a mesma variação;
- se o mês já está no registro, o antes é o último depois da cadeia.

O script é `scripts/e5d_linhas.py`. Ele roda com `python -I` pelo lançador `e5d_isolado.py`, porque lê zips baixados. Não baixei nada: tudo o que ele usa já estava nas pastas da T1, da E5 e do RAD. Também não apaguei nada.

## Resultado

- `erro_provado_proposto_e5d.csv` tem **36 linhas**, todas de posição superada, e nenhuma da Wetzel.
- `erro_provado_datas_proposto_e5d.csv` traz a data da prova de cada linha. Em nenhuma das 36 a data da prova cai depois da data da linha.
- O leitor do pacote aceita a cópia do registro somado (`validacao_e5d.json`):
  - `ler_erro_provado`: 1026 + 36 = 1062 linhas;
  - `ler_erro_provado_datas`: 1089 linhas, com sha_linha e datas escritas conferidos;
  - `erro_provado_base_inteira`: corrige as 36 linhas nas duas tabelas, sem divergência nova (8 na v15.3 e 4 na 2.24, as mesmas do master);
  - o controle da tesouraria não para em nenhuma das duas tabelas.

## 1. Wetzel 011991 PN: nenhuma linha, porque a PN não entra no valor de mercado

A PN da Wetzel está mesmo mil vezes maior: 217.000 na tabela contra 217 no item 15.1 dos FRE RAD 95205 e 105335, a mesma prova da ON. Os 7 documentos (94067, 96545, 98614, 101036, 104051, 107588 e 109735) aparecem em 21 meses, de 2020-06 a 2022-02.

Mesmo assim, a correção não muda nada:

- em todas as 21 linhas, q_PN = 0 e me_PN = 0;
- emitidas − tesouraria dá 1.372.000 − 217.000 = 1.155.000, que é diferente de q;
- então a PN está fora do valor de mercado da linha.

A T2 tratou o mesmo caso assim: classe com q = 0 e emitidas > tesouraria fica fora do valor de mercado e não muda nada. Os 21 meses estão em `linhas_sem_proposta_e5d.csv` com a causa `sem_efeito_no_valor`.

A linha da ON da T2 (`conferencia_t2_20261211`) já resolve esses meses no controle, que é por companhia e mês. Por isso não é preciso encadear nem substituir.

Quanto à forma da linha: o leitor aceita uma linha por companhia, mês e camada, e cadeias de camadas no mesmo mês. Em `_cadeias`, cada antes tem de ser o depois da camada anterior, e as camadas novas seguem a ordem do arquivo. Se um dia a PN entrar no valor (q > 0), a forma aceita é encadear: uma linha nova com antes = depois da ON. O script já faz isso para qualquer mês que esteja no registro.

## 2. Os 6 documentos com posição superada: 36 linhas

Para cada mês, a tesouraria verdadeira é a posição de data mais recente entre os documentos entregues até a data a da linha (a regra da T2). Se duas posições têm a mesma data, vale a de entrega mais recente. As posições vêm de quatro lugares:

- a movimentação da tesouraria dos FRE nos dados abertos (data = fim do exercício);
- os mesmos FRE nos pacotes do RAD (data_posicao);
- a composição dos ITR/DFP nos dados abertos, que só existe a partir de 2020;
- antes de 2020, o número que a própria tabela lê de cada documento. Só entra o documento com uma única leitura e sem linha de tesouraria no erro provado do master. Sem isso, a posição do próprio ITR 42113 da 022454 (30/09/2014) não seria vista.

O arquivo `posicoes_mes_a_mes.csv` traz, para cada mês, a posição usada: fonte, documento, versão, data, entrega e quantidade.

| documento | meses usados (por tabela) | já certos na posição vigente | corrigidos | tesouraria da tabela → verdadeira |
|---|---:|---:|---:|---|
| 014460 FRE 46459 ON | 3 | 0 | 3 | 10.203.649 → 16.807.244 (FRE de 31/12/2014, RAD 48285, 48753 e 49056) |
| Contax 019100 FRE 7683 ON | 3 | 0 | 3 | 676.880 → 169.220 (FRE de 31/12/2010, RAD 8138, 9850 e 10119) |
| CSU 020044 FRE 16266 ON | 13 | 1 (2012-04) | 12 | 1.092.800 → 905.308 (31/12/2011, RAD 18534 a 26458) |
| CSU 020044 FRE 37266 ON | 11 | 2 (2014-05 e 06) | 9 | 1.962.008 → 911.208 (31/12/2013, RAD 39874 a 44875) |
| CSU 020044 FRE 46279 ON | 7 | 1 (2015-04) | 6 | 911.208 → 553.208 (31/12/2014, RAD 48262 a 50774) |
| 022454 ITR 42113 ON | 12 | 9 (2014-11 a 2015-07, o próprio ITR de 30/09/2014) | 3 | 1.686.000 → 1.842.400 (31/12/2014, RAD 49693 e 50821) |

Nenhuma linha deixou de reconciliar, e as duas tabelas concordam em todas. A variação vai de −1,7% (014460) a +2,6% (CSU 2014).

O sinal varia com o caso. Mais ações em tesouraria quer dizer menos ações em circulação, e o valor de mercado cai. Menos ações em tesouraria fazem o valor subir.

### Contax 7683: não é troca de classe no FRE, então proponho

Li o FRE 7683 nos dados abertos (fre_cia_aberta_2010.zip) e o pacote RAD 8138:

- **Movimentação da tesouraria no FRE 7683:** só ações ordinárias. O exercício de 2009 vai de 166.020 para 169.220, com a aquisição de 3.200.
- **Tabela de "último exercício" do FRE 7683:** 169.220 ON a R$ 63,27, que dá 8,67% da circulação.
- **Posição acionária (item 15.1) do FRE 7683:** "Ações Tesouraria" igual a 0.
- **RAD 8138 (FRE 2011 v1):**
  - ON: 166.020 em 31/12/2009 e 169.220 em 31/12/2010;
  - PN: saldo final 0 em 2009, com 861.664 adquiridas e canceladas no mesmo exercício;
  - "valor mantido em tesouraria": 169.220 ON.

Nenhum dos dois documentos declara 676.880 em classe nenhuma. Também não há PN em tesouraria que pudesse ter sido trocada de classe.

676.880 é exatamente 4 × 169.220, o número de PN que 169.220 units CTAX11 (1 ON + 4 PN cada) conteriam. Mas o FRE não registra units nem PN em tesouraria nessas datas. A origem do 4 está na leitura da tabela, não no documento.

Por isso proponho a correção para 169.220, o número que os dois documentos declaram, nos 3 meses (2011-05 a 2011-07, de +0,88% a +0,90%). O registro conferia 676.880 como "certa" porque a T1 só testou a escala: a fração 0,7% de 169.220 está na mesma grandeza. Se preferir não propor, basta tirar as 3 linhas da 019100 do CSV.

### Limite

Antes de 2020, as posições dos ITR/DFP que a tabela não lê não entram, porque não há composição nos dados abertos. Um ITR que declarasse a tesouraria e fosse entregue entre a data do FRE e a da linha poderia superar a posição usada.

Nos 6 documentos, a tabela usou o FRE justamente porque não leu tesouraria nos ITR/DFP desses períodos.

## Arquivos

- `erro_provado_proposto_e5d.csv`: as linhas, nas colunas do `erro_provado.csv`;
- `erro_provado_proposto_e5d_resumo.csv`: caso, data a e antes/depois de cada linha;
- `erro_provado_datas_proposto_e5d.csv`: a data da prova, no formato do `erro_provado_datas.csv`;
- `posicoes_mes_a_mes.csv`: a posição usada em cada mês, por tabela;
- `linhas_sem_proposta_e5d.csv`: os 21 meses da Wetzel PN, sem efeito no valor;
- `validacao_e5d.json`: a conferência com os leitores;
- `log_rodadas.txt` e `scripts/` (`e5d_linhas.py`, `e5d_isolado.py`, `rodar.sh`).

Cada passo rodou por `python -m marketdata conferir --esperar --teto 4`, um de cada vez. A última rodada levou 3,5 s com pico de 0,58 GB. Os leitores da CVM vêm do cache da E5c (`fase_e_20261214/e5c/data/cache_leitores_08459a7d02ec.pkl`), e a pasta de trabalho é `C:/motor_execucoes/fase_e_20261214/e5d`.
