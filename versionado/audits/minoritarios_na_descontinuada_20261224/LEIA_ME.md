# Lucro publicado sem a parte dos minoritários

O lucro consolidado (conta 3.11) soma duas partes: a dos sócios da companhia e a dos sócios minoritários das controladas. Quinze companhias lançaram a parte dos minoritários na conta 3.10, que é das operações descontinuadas, como dedução. A soma do quadro fecha, os controles não acusam, e o "lucro total" publicado é só a parte dos controladores.

Exemplo: Helbor, 2013. A companhia publica 460.277 nas operações continuadas (3.09), −156.156 em 3.10 e 304.121 em 3.11 (R$ mil). As contas dentro da 3.10 se chamam "Participantes em SCPs" e "Participações de Minoritários em controladas". O lucro total é 460.277. Os 304.121 são a parte dos controladores, e é esse o lucro da demonstração individual.

Pior caso em valor: AES Elpa, 2010. O lucro total é R$ 1.306 milhões, e o publicado, R$ 376 milhões.

## O critério

É o mesmo para todas as companhias. A janela muda quando, no próprio documento:

1. a 3.11 é a soma da 3.09 com a 3.10;
2. algo diz que a parcela é dos minoritários: o nome da conta, o valor adicionado (7.08.04.04), a mutação do patrimônio (5.05.01) ou a divisão entre os sócios (3.11.01 e 3.11.02), que repete a parcela;
3. outro quadro confirma o total certo ou a parte dos controladores: o lucro da demonstração individual, a mutação do patrimônio, o valor adicionado ou o fluxo de caixa.

Então a 3.10 fica sem a parcela, a 3.11 recebe a soma das duas partes, a 3.11.01 recebe o que estava em 3.11, e a 3.11.02, a parcela com o sinal certo. As regras valem desde a entrega do próprio documento, porque a prova está nele.

Quando outro quadro repete a 3.11 publicada, isso não a defende: ela é a parte dos controladores, e muitas companhias levam essa parte ao fluxo de caixa e ao valor adicionado. O que decide é a individual, que não tem minoritários.

Três freios:

- **Total sem prova.** Sem o item 3, quando a individual traz outro lucro ou quando dois outros quadros concordam num terceiro valor, a 3.10, a 3.11 e a 3.11.02 ficam vazias, com causa. A 3.11.01 recebe a parte dos controladores quando ela é o lucro da individual; senão, também fica vazia.
- **Operação descontinuada de verdade.** Quando a parte dos controladores e a dos minoritários já somam a 3.11 e a individual confirma a dos controladores, nada muda. É o caso da Alpargatas (2020 a 2022) e da Casas Bahia (03/2013). A divisão entre os sócios, sozinha, também não basta sem a individual: Marfrig (06/2012) e Dexxos nos trimestres de 2010.
- **Arredondamento.** Parcela de até R$ 2 mil não conta.

## O tamanho do erro

`buscar.py` aplica o critério a todas as linhas liberadas, com todas as versões. Na v17 ele acha 618 janelas, 292 delas em documentos com diferença de 1% ou mais (seis já corrigidas pelas regras de erros de conta).

A companhia entra quando alguma janela dela difere 1% ou mais do publicado, e então entram todas as janelas dela, em todos os documentos. Até 25/12/2026 o corte era por documento: a mesma janela ficava corrigida numa versão e publicada na outra, e a rodada definitiva mostrou o efeito, com 45 linhas de 12 companhias em que o comparativo devolvia o número errado e doze meses vazios porque as bases não batiam. Ficam de fora só as cinco companhias em que nenhuma janela chega a 1%: 020656, 022187, 020702, 011070 e 000701.

## O resultado

São 591 janelas em 241 documentos (2.207 regras `NCI_IN_DISCONTINUED_`), oito delas vazias.

| Companhia | Janelas |
| --- | ---: |
| Refinaria de Manguinhos (009989) | 211 |
| Cambuci (002100) | 101 |
| Eucatex (005770) | 61 |
| Dexxos (016632) | 52 |
| Helbor (020877) | 49 |
| Equatorial (020010) | 39 |
| Rumo, antiga ALL (017450) | 30 |
| Sinqia (022799) | 16 |
| Neoenergia (015539) | 8 |
| BHG (020907) | 5 |
| Padtec, antiga Ideiasnet (018414) | 6 |
| JSL (022020) | 5 |
| Direcional (021350) | 4 |
| AES Elpa (019313) | 2 |
| Inepar (007595) | 2 |

Ficam vazias:

- **Equatorial, 2009, na DFP 2010 (5913, 6178, 21893 e 21904).** O valor adicionado e o fluxo de caixa trazem 291.789. A soma das duas partes dá 299.201, porque a 3.10 tem também 7.412 de outra parcela. Nas duas últimas versões, a parte dos controladores (222.600) é a da individual e fica.
- **Equatorial, 2010, na DFP 2011 v1 (14391).** Cada quadro traz um lucro. A versão 2 (21894) prova 286.098 e vale desde a entrega dela.
- **Equatorial, terceiro trimestre de 2010, no ITR 09/2011 v1 (12197).** A coluna inteira está com o sinal invertido. A versão 2 (12311) está certa.
- **Dexxos, 2010, na DFP 2011 (16211 e 16214).** O publicado, −24.696, é a parte dos controladores, e o valor adicionado traz o total de −19.356, o mesmo da DFP 2010 (6250). A mutação do patrimônio troca as duas colunas, e a individual traz −26.364. O total de 2010 fica pela DFP 2010.

Em alguns documentos um quadro isolado traz outro número, sem segunda testemunha: a mutação do patrimônio da Padtec em 09/2010 (minoritários de −1.846, contra −2.882) e a da Refinaria de Manguinhos em 2012 (8.753 e 8.877, contra −776 e −651) e o valor adicionado da BHG em 2011 e 2012. Vale a 3.09, que é o resultado antes da divisão entre os sócios.

## O que fica de fora

- **Seis janelas, da Equatorial (12197, 12311, 32170 e 32219) e da Helbor (81750, 2018),** com o lucro já corrigido pelas regras de [erros de conta](../erros_de_conta_20261224/LEIA_ME.md). Uma linha só aceita uma regra, e estas não repetem aquelas.
- **Direcional, segundo trimestre de 2011 e de 2012, no ITR 06/2012 (20112).** O semestre está corrigido. O trimestre isolado tem outro erro: lucro de 134.279 no 2T12, maior que o do semestre inteiro (97.618), contra 48.351 na individual.
- **Oito janelas em que outra regra dividia o lucro** (Sinqia 09/2018, Eucatex 1T20, Refinaria de Manguinhos 1S18 e 1T23): a divisão partia do total publicado, sem os minoritários, ou deixava a parte deles vazia. A regra antiga saiu da janela inteira, e as duas partes vêm daqui (`REFEITAS` em `gerar_regras.py`).
- **O documento 5080** estava na primeira lista e não está nas tabelas da v17.

## Os arquivos

- `linhas.csv`: as linhas das tabelas que o motor lê, copiadas da v17.
- `gerar_regras.py`: aplica o critério e escreve as regras em `versionado/live/regras_curadas.json`.
- `buscar.py`: acha, nas linhas liberadas de uma rodada, o caso que ninguém leu.

## Conferir

```
python versionado/audits/minoritarios_na_descontinuada_20261224/gerar_regras.py
python versionado/audits/minoritarios_na_descontinuada_20261224/buscar.py --linhas "PASTA/accounting_released/*.parquet"
```

O primeiro, sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas, e lista a janela que não muda. O segundo sai com erro se sobrar caso sem leitura; rodar nas linhas da rodada nova. `tests/test_minoritarios_na_descontinuada.py` passa as linhas pelos controles do motor com todas as regras curadas do documento.
