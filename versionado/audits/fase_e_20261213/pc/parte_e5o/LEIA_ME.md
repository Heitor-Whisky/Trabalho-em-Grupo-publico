# Parte E5o: PR 114 (83eecb52) contra a r3

Cópia limpa da r3 (188 de 188 sha256 iguais antes da rodada e a r3 intacta depois), cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (19/12/2026, 500 s, pico 2,97 GB, saída 0). Código: `83eecb52` sem alteração. Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5o`. Nada foi baixado nem apagado.

A E5n (`ed50c007`) foi parada no primeiro minuto, porque o código mudou. Não tem resultado; a cópia parcial `ff3_pacote_v2_25_e5n` não serve como medição.

As regras da tesouraria impossível seguem a opção recomendada do cartão, **ainda sem resposta do pesquisador**.

## Resultado

**Quase limpo: duas das três mudanças funcionam, e a da conversão sem razão não dispara em nenhuma linha.**

1. **Mesmo documento para as duas espécies: funciona.** O 004170 de 06/2018 volta ao valor exato da r3 (R$ 257,74 bi), com 87.043.000 na ON e zero na PN, da DFP. É a única linha que essa mudança altera.
2. **Conversão sem razão: sem efeito.** O 002429 (12/2020 e 01/2021) e o 014826 (03/2020) ficam como na E5m, 0,9% e 0,09% altos. A condição procura a conversão em `conversoes_classe`, que tem 15 linhas e não traz nenhuma das duas (o 014826 só aparece com PNA para PN, de 2011). Detalhe na seção seguinte.
3. **Posição sem data perde para a datada: funciona.** O dezembro de 2011 do 020931 passa a 1.177.800, e os 6 meses de empate do 021016, 003980 e 019763 ficam certos.

Contra a E5m mudam 9 meses e 2 dezembros, só nesses casos e no 021482 (troca de documento, mesma quantidade). Nenhuma linha ganha ou perde valor.

## A conversão que falta

A razão está nos próprios documentos, nas ações emitidas antes e depois:

| companhia | ON antes + PN antes | ON depois | conclusão |
|---|---|---|---|
| 002429 | 243.909.975 + 12.810.260 = 256.720.235 | 256.720.235 | 1 para 1; o saldo de 2.352.000 foi para a ON (o ITR seguinte traz 2.376.000 = 24.000 + 2.352.000) |
| 014826 | 99.679.851 + 168.355.350 = 268.035.201 | 268.035.201 | 1 para 1; 233.000 na ON (o ITR seguinte traz 239.000) |
| 017892 | 454.629.482 + 211.457.072 = 666.086.554 | 666.086.554 | 1 para 1; 4.910.996 na ON (o ITR seguinte traz 6.139.000 = 1.227.749 + 4.910.996, em milhares) |
| 006211 | 66.174.350 + 36.206.650 = 102.381.000 | 99.981.000 | faltam 2.400.000, a tesouraria inteira: foi cancelada, e zero está certo |

O mesmo problema já existia na r3 em 10 meses: 017892 de 08/2016 a 04/2017 (0,7% alto) e 014826 de 04/2020 (0,09%). Ali a tesouraria da PN é descartada como superada, por ser mais de 90 dias anterior às emitidas.

**Sugestão:** incluir 002429, 014826 e 017892 em `conversoes_classe` com razão 1, com o FRE de antes e o de depois como prova. A reclassificação que já existe leva o saldo para a ON e os 13 meses ficam certos (002429, 2; 014826, 2; 017892, 9). **Corrigido em 20/12/2026:** aqui eu dizia que, no 018465, o ITR de 30/06/2011 já trazia o saldo somado na ON. Não traz (são 26.468); a soma vem da conversão já cadastrada em `conversoes_curadas.csv`, que é por onde estas três devem entrar. O 019100 tem o mesmo problema (05/2016 a 04/2017). Ver `parte_e5o_conversoes`. Não passou pela cadeia.

## Linhas sem valor por tesouraria_para_leitura

Iguais às da E5m:

| causa | meses | companhias | tinham valor na r3 | dezembros | companhias | tinham valor na r3 |
|---|---|---|---|---|---|---|
| alcança as emitidas | 113 | 2 | 17 | 9 | 1 | 1 |
| FRE contraditório entre versões | 24 | 3 | 24 | 2 | 2 | 2 |
| mesmo saldo na outra espécie | 5 | 2 | 5 | 0 | 0 | 0 |
| espécie convertida sem razão | 0 | 0 | 0 | 0 | 0 | 0 |
| **total** | **142** | **7** | **46** | **11** | **3** | **3** |

Perdem valor 46 meses (R$ 226,7 bi na r3) e 3 dezembros (R$ 3,4 bi), todos com causa. **A r3 estava certa em 15 dos 46 meses:** 006173 (9), 021180 (3) e 024112 (3, R$ 168,6 bi). Nos 3 dezembros não há prova. O julgamento por companhia está no LEIA_ME da E5m e não mudou.

## Posições sem data

As 58 mantêm a quantidade e são usadas em 62 meses e 3 dezembros. Dos 36 meses e 1 dezembro com saldo antigo na E5l, 31 meses e o dezembro estão corrigidos. Ficam 5 meses, sem posição datada na mesma data até então: 003980 (11/2011 a 01/2012), 019763 (09/2011) e 019909 (02/2013), com efeito de até 0,003%. Os 14 meses em que a posição sem data é a mais nova continuam com ela.

## Os 83 casos dos dados abertos

Iguais aos da E5m. São linhas do exercício do próprio ano do FRE, já com a data do fim do exercício:

| linhas que usam uma dessas posições | r3 | E5o |
|---|---|---|
| confere com outro documento | 144 meses, 18 dezembros | 54 meses, 4 dezembros |
| difere, e o outro documento já estava entregue | 17 meses | 2 meses |
| difere, e só um documento posterior mostra | 66 meses, 10 dezembros | 13 meses, 1 dezembro |
| sem outro documento para comparar | 27 meses, 4 dezembros | 17 meses |

Acima de 0,1% das emitidas: 026034 (04/2022, 8.998.919 no FRE contra 7.891.885 na DFP já entregue, 0,13%) e 020494 (6 meses de 2014 e o dezembro de 2013, 0,39%, só mostrado por documento posterior).

## Fora da tesouraria

**Não aparece efeito.** 51 das 57 tabelas da r3 são idênticas; as 6 diferentes são as de tesouraria e a capitalização, e há uma tabela nova, `acoes_docs_tesouraria_fre_sem_data`. Na capitalização, 183 meses e 15 dezembros mudam em outras colunas porque a espécie ficou sem valor ou voltou a ter, como na E5m; contra a E5m não há nenhuma mudança nova nessas colunas.

## Comparação

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base ou sem valor | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5o | 6.311 | 2.615 | 1.923 | 909 | 587 | 93 | 184 | −R$ 121,9 bi |
| dezembro, r3 para E5o | 552 | 236 | 162 | 89 | 38 | 12 | 15 | −R$ 4,7 bi |
| mensal, E5m para E5o | 9 | 2 | 6 | 0 | 1 | 0 | 0 | −R$ 2,75 bi |
| dezembro, E5m para E5o | 2 | 1 | 0 | 0 | 1 | 0 | 0 | +R$ 0,01 bi |

O efeito soma só linhas com valor dos dois lados.

**Conferências iguais às da E5m:** lista com 502 posições de 50 companhias; E5d 36 de 36; E5g com 4 meses e 4 dezembros travados; controles C e D sem mudança; 28 meses e 5 dezembros usam posição que só depois se mostra contraditória; 18 meses e 1 dezembro com tesouraria negativa do ITR (022349, 023507).

## À parte, para depois: emitidas do 014320 (2016)

De 06 a 09/2016 as emitidas são as de uma emissão, não o total. O FRE 57690 (14/06/2016) traz só 39.292.918 PN e o 58324 (28/07/2016) só 200.000.000 ON; antes eram 505.260.684 ON e 508.525.506 PN, e depois 705.260.684 e 547.818.424. A capitalização cai de R$ 3,27 bi em maio para R$ 0,03 bi em junho e volta a R$ 8,56 bi em outubro. **É igual na r3**, e é das emitidas, não da tesouraria, como o 021180. Documentos em `saidas/leitura/razao_conversao.txt`.

## Arquivos

`scripts/`: novos, `e5o_extintas.py` e `e5o_razao_conversao.py`; `e5o_restantes.py` mudou para medir toda espécie sem ação com tesouraria; os outros são os da E5m. Nas colunas dos scripts E5i e E5j, "e5i" ou "e5j" quer dizer a rodada nova (E5o) e "definitiva", a r3. `saidas/tudo.sh` e `saidas/medir.sh` têm a ordem e os argumentos.
