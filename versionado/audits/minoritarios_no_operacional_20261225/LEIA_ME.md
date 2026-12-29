# Parte dos minoritários lançada dentro do resultado operacional

Quando a companhia controla outra sem ter 100% dela, uma parte do lucro da controlada é dos outros sócios, os minoritários (ou não controladores). No formulário da CVM, o lucro do período (3.11) é o de todos os sócios, e só depois dele o quadro mostra quanto é dos controladores (3.11.01) e quanto é dos minoritários (3.11.02).

Nove companhias seguiram o modelo antigo: descontaram a parte dos minoritários antes, numa conta de despesa operacional (3.04.xx). Com isso, a conta 3.11 traz só a parte dos controladores, e o resultado operacional (EBIT, 3.05) e o resultado antes dos impostos (3.07) saem menores ou maiores por um valor que não é despesa. A demonstração fecha, e os controles contábeis não acusam.

A revisão do PR 231 listou 58 janelas de 15 companhias em que o total publicado é só a parte dos controladores, sem a causa. A causa é esta.

## A regra

Decisão do pesquisador (cartão de 25/12/2026, 17:05 UTC): **"Tirar, com prova"**. Igual para todas as companhias, em cada janela do consolidado:

1. **Achar a parte.** É o valor da conta 3.04.xx que tem o nome dos minoritários ou não controladores. Sem conta com o nome, só serve se três coisas valerem juntas: o lucro publicado é o da individual e o dos controladores na mutação do patrimônio; a mutação traz a parte dos minoritários, e as duas somam o total dela; e o mesmo número (de R$ 100 mil ou mais) aparece numa conta 3.04.xx, no valor adicionado, ou na conta com nome de outro documento da mesma janela.
2. **Confirmar.** Precisa de outro quadro: o valor adicionado ou a mutação com a mesma parte ou com o lucro total que ela dá; o fluxo de caixa que parte desse lucro; ou o lucro da individual igual ao publicado, que mostra que o publicado é só a parte dos controladores.
3. **Corrigir.** O EBIT, o resultado antes dos impostos, as operações continuadas e o lucro total ganham a parte de volta. Os controladores ficam com o lucro publicado, e os minoritários, com a parte deles. O imposto não muda. Vale desde a entrega do documento.
4. **Se dois quadros concordam entre si contra a conta,** vale o número deles. Se os quadros se contradizem, o lucro total e o resultado antes dos impostos ficam vazios, com causa, e o EBIT fica como publicado.
5. **Trimestre isolado.** O documento não traz os outros quadros para ele. Vale a parte do acumulado menos a do acumulado anterior.
6. **Corte.** O documento entra quando alguma janela dele muda 1% ou mais do lucro.
7. **Janelas vizinhas.** Se só uma parte das janelas da companhia fosse corrigida, o trimestre deixaria de fechar com o acumulado, e os doze meses somariam números diferentes. Por isso a janela que termina a até um ano de uma corrigida, e que publica como total o lucro da individual, também é lida. A parte dos minoritários vem da primeira prova que ficar pronta:
   - o valor adicionado do próprio documento traz a parte e o total, a mutação está em branco, e nas vizinhas corrigidas o valor adicionado tem o sinal certo;
   - outro documento traz a mesma janela, com o mesmo lucro publicado, e nele a parte está provada;
   - a conta entre os acumulados e o trimestre isolado dá a parte e também o lucro publicado.

   Nos três casos a regra vale desde a entrega que completa a prova. Se a conta com o nome, o valor adicionado e a mutação trazem zero, a parte é zero e fica o publicado. Sem prova, o lucro total e o resultado antes dos impostos ficam vazios, com causa.

## O que entra

São 3.058 regras `NCI_IN_OPERATING_RESULT_`, em 546 janelas de 198 documentos de dez companhias: Hotéis Othon (006700), Inepar (007595), Lix da Cunha (004774), BHG (020907), Nadir Figueiredo (009040), Tecnisa (020435), PDG (020478), Minerva (020931), Direcional (021350) e Lojas Americanas (008087). Em 532 janelas o lucro total é corrigido, e em 14 fica vazio.

Exemplos, em R$ mil:

| Janela | EBIT publicado | EBIT certo | Lucro publicado | Lucro certo | Quem confirma |
| --- | ---: | ---: | ---: | ---: | --- |
| Tecnisa, 2010 (5495) | 213.029 | 241.110 | 200.048 | 228.129 | valor adicionado e mutação |
| Nadir, 2010 (11918) | 31.182 | 31.845 | 17.797 | 18.460 | valor adicionado e a DFP seguinte |

Nas janelas que têm a conta com o nome, a soma do quadro foi refeita com ela dentro das despesas operacionais, e fecha.

### As janelas vizinhas

Vinte janelas dos dados abertos entram pela regra 7, todas com prova, e mais duas da Lix (nove meses e terceiro trimestre de 2014, 42685) passam do corte porque o documento delas entrou. Nenhuma precisou ficar vazia. Em R$ mil:

| Companhia e janela | Documentos | Publicado | Parte dos minoritários | Certo | Prova |
| --- | --- | ---: | ---: | ---: | --- |
| Othon, 1T15 | 47068 e 56390 | 1.575 | −532 | 1.043 | valor adicionado |
| Othon, 1T16 | 56390 e 65448 | −3.327 | −758 | −4.085 | valor adicionado |
| Othon, 1T17 | 65448 e 74329 | −1.024 | −704 | −1.728 | valor adicionado |
| Othon, 1T18 | 74329 e 83427 | −15.747 | −397 | −16.144 | valor adicionado |
| Othon, 1T19 | 83427 | −3.098 | −477 | −3.575 | valor adicionado |
| Lix, 3T12 | 33098 | 87 | −5 | 82 | o 22659 |
| Lix, nove meses de 2013 | 33098 e 42685 | −4.272 | −392 | −4.664 | valor adicionado |
| Lix, 3T13 | 33098 e 42685 | 2.072 | −98 | 1.679 | acumulados |
| BHG, 1T12 | 26990 | −2.549 | −367 | −2.916 | o 17264 |
| Nadir, 1T12 | 27543 | 5.091 | 151 | 5.242 | valor adicionado |
| Inepar, 3T17 | 79301 | −55.570 | −795 | −56.365 | o 73575 |
| Inepar, nove meses de 2018 | 90047 | −103.094 | −3.914 | −107.008 | o 79301 |
| Inepar, 3T18 | 79301 e 90047 | 6.099 | −1.157 | 4.942 | acumulados |

- **Othon.** De 2015 a 2018, o semestre menos o segundo trimestre dá a mesma parte, com diferença de até R$ 2 mil.
- **Lix, 3T13.** O publicado não é nem o lucro da individual (1.779). A leitura do [trimestre isolado](../trimestre_isolado_20261225/LEIA_ME.md) o levava a 1.777, que são os nove meses menos o semestre sem a parte dos minoritários. Agora o total é 1.679, e os 1.777 são dos controladores. O EBIT fica como publicado, porque os acumulados não o confirmam.
- **BHG, 1T12.** O valor adicionado da BHG traz a parte com o sinal trocado nessa época, e por isso não serve de prova. No balanço, os minoritários caem os mesmos 367 no trimestre.
- **Inepar, nove meses de 2018.** O valor adicionado (−111.950 e −2.757) é uma cópia do semestre, e não desmente. O 79301 traz os 3.914 numa conta 3.04.04.02, e a mutação dos dois documentos traz a mesma parte.
- **BHG, 1T14 (37170 e 47137): fica o publicado.** A parte é zero na conta com o nome, no valor adicionado e na mutação. O balanço confirma: os minoritários vão de 5.432 a 5.439, e o 47137 mostra que os 7 são movimento de capital.

Ficam vazios: Hotéis Othon em 2022 (124797 e 135324) e no segundo trimestre e semestre de 2024 (142838 e 151448), em que cada quadro traz um valor para os minoritários; e a PDG em 2009 (6307), em que o valor adicionado e a mutação trazem outro lucro.

## As versões substituídas

Os dados abertos guardam só a última versão de cada documento. Quando a companhia reapresenta, a base usa a versão antiga até a data da nova, na visão da época. Se só a nova fosse corrigida, o ano antigo publicado se somaria ao acumulado corrigido. O site da CVM (RAD) ainda serve as versões antigas: 55 pacotes foram baixados pelo computador em 25/12/2026, com sha256 conferido, e `buscar.py` os lê com o mesmo critério.

- **42 pedem correção**, em 105 janelas de oito companhias: Lix (9 documentos), Minerva (9), Inepar (9), Othon (6), PDG (3), Lojas Americanas (2), Nadir (2) e BHG (2). São 596 regras. Cada uma vale desde a entrega da própria versão, porque a prova está nela; na DFP 2010 v1 da Inepar (6161) e nos comparativos de 2018 do ITR 09/2019 (90014), a prova vem de outro documento, e vale a data em que ela se completa.
- **O resultado é o mesmo da versão que ficou.** Nas janelas em que a versão nova não mudou o número publicado, o lucro certo é igual, com diferença de até R$ 2 mil. Na Lojas Americanas, a versão 3 da DFP 2010 (9803) publica os mesmos 324.201 e 203.003 a que a regra leva as versões 1 e 2.
- **Sete janelas ficam vazias.** Othon, segundo trimestre e semestre de 2024 (141023 e 151350), e PDG, 2009 (5435), pelo mesmo motivo da versão que ficou. Lix, segundo trimestre e semestre de 2017 (68267), porque a conta e a mutação da versão 1 discordam; a versão 2 (68341), entregue quatro dias depois, prova os números.
- **Já estavam certas:** BHG, DFP 2012 (24544 e 25972), Tecnisa, DFP 2013 (34899), e Minerva, DFP 2011 v2 (14698).
- **Já corrigida:** Direcional, DFP 2010 v1 (5402), pela leitura dos [minoritários na descontinuada](../minoritarios_na_descontinuada_20261224/LEIA_ME.md).
- **Sem efeito na base:** BHG, 1T11 v1 (7717), trocada no dia seguinte, e Lojas Americanas, 1T11 v2 (8201), trocada em 21/06/2011. Nenhum fim de trimestre cai entre a entrega e a troca. Na segunda, a parte está na conta 3.10.02.01.

## Leituras anteriores que mudam

- As 90 regras `TOTAL_IS_OWNERS_SHARE_` da [BHG](../total_da_individual_20261225/LEIA_ME.md) deixavam o total vazio por falta desta prova. Saem do catálogo, e o total passa a ter valor. Os controladores não mudam.
- Regras `OWNERS_PROVEN_BY_OTHER_DOCUMENT_` e `OWNERS_CONFIRMED_BY_DOCUMENT_`, e as `ISOLATED_QUARTER_` da Lix no 3T13, saem das mesmas janelas, porque a divisão agora vem daqui.
- [lidos_e_mantidos.csv](../erros_de_conta_20261224/lidos_e_mantidos.csv) mantinha 16 destas janelas, da Inepar e da BHG, como diferença só na parte dos minoritários. As linhas da conta 3.04.xx não tinham sido lidas. O documento seguinte repete o publicado porque repete o erro.

## O ITR 09/2026 da Hotéis Othon (26/12/2026)

O 162570 chegou com a safra, fora das tabelas liberadas que `buscar.py` lê. As linhas dele vêm dos dados abertos da CVM, pelo mesmo critério. A conta 3.04.06.02 traz a parte dos minoritários com o sinal contrário ao do valor adicionado, e a soma do quadro fecha com ela. Em R$ mil:

| Janela | EBIT publicado | EBIT certo | Lucro publicado | Parte dos minoritários | Lucro certo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nove meses de 2025 | 57.533 | 57.184 | 29.314 | −349 | 28.965 |
| 3T25 | 10.464 | 10.496 | 3.400 | 32 | 3.432 |
| Nove meses de 2026 | 58.181 | 57.981 | 24.439 | −200 | 24.239 |
| 3T26 | 18.369 | 18.221 | 3.068 | −148 | 2.920 |

O valor adicionado confirma as duas partes acumuladas; a mutação confirma a de 2025 (−349) e traz −168 em 2026. O fluxo de caixa de 2026 também traz −200; o −168 é, com diferença de 1, a conta 3.04.06 inteira com o sinal trocado (200 de minoritários menos 31 de equivalência). No trimestre, vale a parte do acumulado menos a do semestre. O 3T25 repete o que o ITR 09/2025 (153135) já tinha.

## O que fica de fora

- **Abaixo de 1%:** 13 janelas com a conta, e mais duas em que ela é de até R$ 2 mil. São da RNI (020451) e da Eternit (005762).
- **Publicado mantido, depois de ler.** Sultepa (013030), Nadir nos nove meses de 2013, Brasil Pharma (022500), Dotz (025836), Dexxos (016632), CEB (014451), CBD (014826), Odontoprev (020125), CPFL Transmissão (003204), JHSF (020605), Baumer (001562), Mundial (005312), Sinqia (022799) e Prumo (021482). O total publicado é a soma dos sócios, e a mutação é que está com as colunas trocadas ou em branco.
- **Lupatech (020060), 2017 a 2019:** os quadros não dizem qual dos números está certo, e as notas das três DFP (72566, 81939 e 91689), lidas no pacote do RAD, não repetem a divisão do lucro. Fica o publicado.
- **Versões substituídas que não pedem correção:** ver a seção acima.

## Como refazer

```
python versionado/audits/minoritarios_no_operacional_20261225/gerar_regras.py
```

Sem argumento, confere que `regras_curadas.json` tem as regras que o script gera. Com `--gravar`, escreve. As quatro leituras de 25/12/2026 se gravam nesta ordem: esta, [total contra os sócios](../total_contra_socios_20261225/LEIA_ME.md), [depreciação](../depreciacao_sinal_e_omitida_20261225/LEIA_ME.md) e [individual](../lucro_da_individual_20261225/LEIA_ME.md). `buscar.py` tira `linhas.csv` dos dados abertos e dos pacotes do RAD.
