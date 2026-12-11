# Parte P10, primeira parte: os FREs da coleta contra as linhas da trava ainda sem prova

Data: 11/12/2026, no PC. A segunda parte, as units pendentes, vem num commit à parte.

**Fontes:**
- código e registros do master público 5cfa6883 (`motor_p9m`: `liquidez_conferida.json` com 158 entradas, `erro_provado.csv` com 424 linhas);
- as linhas da trava do estado A da P9, que é esse master;
- os trechos dos FREs da coleta do RAD (`C:/motor_execucoes/fre_versoes_rad_20261207/trechos`, 24.439 conferidos contra o zip), lidos só como texto;
- a lista da coleta (`coleta_fre_retomada_20261210/lista.csv`), para a versão e a data de entrega.

**Como rodou:** pelo `conferir --teto 4`, com pico de 0,3 GB. Sem RAD, sem baixar nada, nada gravado em `data/live`.

## Lista

| tabela | alta e queda acima do limite | com erro provado no master | sem prova |
|---|---:|---:|---:|
| v15.3 | 63 | 20 | 43 |
| 2.24 bruta | 65 | 20 | 45 |

A 2.24 bruta tem a mais a 012696 de 2026-10 e 2026-11.

Para cada linha, li no FRE vigente no fim do mês (o último entregue até lá):
- a quantidade de cada classe, do `CapitalSocial.xml`, que divide a PN entre as classes;
- o direito de cada classe, do `DireitoClasseEspecieAcao.xml`;
- a tesouraria;
- os eventos.

O formato novo (2023 em diante) não tem o trecho de direito nem a divisão das classes.

## Resultado (`classificacao_p10.csv`)

| destino | linhas | companhias |
|---|---:|---|
| erro provado mínimo proposto | 14 | 007544, 008427 2024-03, 014362 (5), 014869, 016993 (4), 017949 (2) |
| b2: o FRE não prova liquidez | 7 | 007544 (também mínima), 008605 (2), 013854 (2), 014451 2016-05, 020648 |
| nenhum FRE entregue até o mês | 7 | 005207 (3), 006629, 011215 (2), 012262 |
| quantidade igual, direito sem prova no trecho | 10 | 008427 (9: o FRE remete ao item 18.2), 014397 (o FRE só descreve a ON) |
| o FRE não resolve conflito de documentos | 3 | 014451 2017-09, 014605 2014-06, 016993 2025-07 |
| formato novo: sem leitura ou sem direito | 3 | 011223 2024-02, 012696 (2) |
| outro | 2 | 008192 2015-04, 010880 2026-03 |

A 007544 conta em duas linhas da tabela, por isso a soma dá 46.

### Erro provado mínimo (`erro_provado_proposto_p10.csv`, 14 linhas)

**O que acontece nessas linhas.** O FRE vigente dá a quantidade exata de cada classe. A linha tem outra quantidade por um de dois motivos:

- o ITR em milhares vezes mil (66.303.000 contra 66.302.693, por exemplo);
- a PN dividida entre PNA e PNB por estimativa (014362, 014869, 017949).

**O valor muda pouco.** O valor segue a regra da O2: troca a quantidade e mantém o preço da classe na linha.
- A maior variação é de +0,028% (007544).
- Na 014869, a quantidade muda muito (PNB 989.984 na linha, 1.534.662 no FRE), mas PNA e PNB têm o mesmo preço na linha, e o valor não muda.

**Validação:** passa no `validar_erro_provado` do master, sozinho e junto das 424 linhas (438 no total). Nenhuma companhia e mês já está no registro, e o antes é igual nas duas tabelas.

**Tesouraria:**
- a 017949 tem movimento de tesouraria no FRE (27.180 compradas e canceladas no exercício), com saldo final zero;
- as demais não declaram tesouraria.

**Decisão do pesquisador:** como as mínimas da O3, entram no registro ou ficam só anotadas.

### Os casos que pedem atenção

- **008192, 2015-04: não é erro de quantidade.**
  - A bonificação foi aprovada em 28/04/2015. A ON (LUXM3) já negociou ex em 30/04, com "ON EDB", a 10,00. A linha tem a ON de depois (1.532.000), coerente com esse preço.
  - O último negócio da PN no mês, a mais líquida, foi em 14/04, a 18,87, antes do evento. A linha tem a PN de antes (964.800 = 975.000 − 10.200 de tesouraria), coerente com esse preço.
  - O defeito é a troca, que daria à ON o preço de antes da PN, e a trava segura isso (critério h). Fica na trava.
  - O FRE 2015 v1 (1.532.000 ON e 1.932.000 PN) não corrige nada no mês.
- **010880, 2026-03.** O FRE 2025 v1 dá 1.601.900 PN e a linha 1.575.000. A divisão PNA/PNB é estimada, e a diferença pode ser tesouraria (o ITR não divide). Não proposto.
- **014451 2017-09, 014605 2014-06 e 016993 2025-07.** O FRE fica do lado da linha nos conflitos que a O3 achou entre documentos: o estatuto contra o FRE, e o ITR contra o IPE. O FRE não desempata.
- **008427.** A quantidade confere em todos os 9 meses. O direito, no FRE, remete ao item 18.2, que não está no trecho, e não há estatuto no IPE. Com o PDF do FRE do RAD (item 18.2), as 9 linhas poderiam sair; isso exige pedir ao RAD.

### Controle do direito

O direito lido no FRE só pôde ser comparado com a leitura do estatuto da O3 numa companhia, a 014451, e as duas leituras são iguais:
- PNA: prioridade de 10% sobre o capital;
- PNB: dividendo 10% maior que o da ON.

As outras companhias da O3 não têm o trecho de direito nesses FREs.

**Nenhuma linha nova sai da trava por regra nesta parte.** As linhas que passariam nos critérios de direito e de quantidade param no b2, num conflito de documentos ou no item 18.2.

## Arquivos

- `classificacao_p10.csv`;
- `linhas_p10.csv` (FRE vigente e seguinte, leitura, sha256 do zip);
- `classes_p10.csv`;
- `direitos_p10.csv`;
- `quadro_erro_provado_p10.csv` (as duas tabelas);
- `erro_provado_proposto_p10.csv`;
- `validacao_p10.json`;
- `sem_prova_*.csv`;
- os scripts em `scripts/`.
