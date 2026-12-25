# Lucro publicado sem a parte dos minoritários

O lucro consolidado (conta 3.11) soma duas partes: a dos sócios da companhia e a dos sócios minoritários das controladas. Oito companhias lançaram a parte dos minoritários na conta 3.10, que é das operações descontinuadas, com o sinal trocado. A soma do quadro fecha, os controles não acusam, e o "lucro total" publicado é só a parte dos controladores.

Exemplo: Helbor, 2013. A companhia publica 460.277 nas operações continuadas (3.09), −156.156 em 3.10 e 304.121 em 3.11 (R$ mil). As contas dentro da 3.10 se chamam "Participantes em SCPs" e "Participações de Minoritários em controladas". O lucro total é 460.277. Os 304.121 são a parte dos controladores, e é esse o lucro da demonstração individual.

## O critério

É o mesmo para todas as companhias. A janela muda quando, no próprio documento:

1. a 3.11 é a soma da 3.09 com a 3.10;
2. algo diz que a parcela é dos minoritários: o nome da conta, o valor adicionado (7.08.04.04), a mutação do patrimônio (5.05.01) ou a divisão entre os sócios (3.11.01 e 3.11.02), que repete a parcela;
3. outro quadro confirma o total certo ou a parte dos controladores: o lucro da demonstração individual, a mutação do patrimônio, o valor adicionado ou o fluxo de caixa.

Então a 3.10 fica sem a parcela, a 3.11 recebe a soma das duas partes, a 3.11.01 recebe o que estava em 3.11, e a 3.11.02, a parcela com o sinal certo. As regras valem desde a entrega do próprio documento, porque a prova está nele.

Sem o item 3, ou quando dois outros quadros concordam num terceiro valor, a 3.10, a 3.11 e a 3.11.02 ficam vazias, com causa: o publicado está errado, e o certo não tem prova. A 3.11.01 recebe a parte dos controladores quando ela é o lucro da demonstração individual; senão, também fica vazia.

## O resultado

Das 150 janelas, em 60 documentos, 144 foram corrigidas e 6 ficaram vazias (551 regras `NCI_IN_DISCONTINUED_`). Na Base 3.0, ao menos 27 formações de seis companhias mudam 1% ou mais.

| Companhia | Janelas |
| --- | ---: |
| Dexxos (016632) | 42 |
| Helbor (020877) | 32 |
| Equatorial (020010) | 29 |
| Rumo, antiga ALL (017450) | 26 |
| Neoenergia (015539) | 8 |
| Sinqia (022799) | 8 |
| JSL (022020) | 3 |
| Inepar (007595) | 2 |

Ficam vazias:

- **Equatorial, 2009, na DFP 2010 (5913, 6178, 21893 e 21904).** O valor adicionado e o fluxo de caixa trazem 291.789. A soma das duas partes dá 299.201, porque a 3.10 tem também 7.412 de outra parcela.
- **Equatorial, 2010, na DFP 2011 v1 (14391).** Cada quadro traz um lucro. A versão 2 (21894) prova 286.098 e vale desde a entrega dela.
- **Equatorial, terceiro trimestre de 2010, no ITR 09/2011 v1 (12197).** A coluna inteira está com o sinal invertido. A versão 2 (12311) está certa.

## O que fica de fora

- **Cinco janelas da Equatorial (12197, 12311, 32170 e 32219)** já tinham o lucro corrigido pelas regras de [erros de conta](../erros_de_conta_20261224/LEIA_ME.md). Uma linha só aceita uma regra, e estas não repetem aquelas.
- **O documento 5080** estava na lista de busca e não está nas tabelas da v17.
- **Companhias em que toda diferença é menor que 1%.** A busca, nos dados abertos da CVM, partiu desse corte. Nos documentos achados, todas as janelas com prova foram corrigidas, também as pequenas.

## Os arquivos

- `linhas.csv`: as linhas das tabelas que o motor lê, copiadas da v17.
- `gerar_regras.py`: aplica o critério e escreve as regras em `versionado/live/regras_curadas.json`.

## Conferir

```
python versionado/audits/minoritarios_na_descontinuada_20261224/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das linhas, e lista a janela que não muda. `tests/test_minoritarios_na_descontinuada.py` passa as linhas pelos controles do motor com todas as regras curadas do documento.
