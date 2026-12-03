# Por que falta a quantidade no grupo "FRE com tabela" (29/11/2026)

Só medição: nada foi corrigido, não houve download e nenhum pacote do RAD foi aberto.

## Resultado

São 96 linhas de 19 companhias: 76 mensais e 20 de dezembro (14 + 6). **Nas 96, o veredito é "regra do programa".** Não há linha com veredito "dado ausente de fato", "erro do meu filtro" ou "sem causa provada".

O FRE com tabela entrou no cálculo, mas uma regra o tirou antes da escolha da quantidade. O cálculo não tinha outro documento que pudesse usar: nas 96, nenhum estava em vigor na data `a` para a classe ausente.

| Motivo | Linhas | Mensais | Companhias (código CVM) |
|---|---:|---:|---|
| Distribuição com percentual zero: a conta dá infinito | 34 | 27 | 004820, 008672, 019313, 019909, 020621, 021946 |
| Distribuição toda zerada: 0/0 dá NaN | 12 | 9 | 013439, 021148, 022330 |
| Diferença real, com a distribuição destoando | 22 | 18 | 008575, 015253, 019771, 020931 |
| Diferença real, sem prova de qual lado destoa | 6 | 4 | 018309 |
| Diferença real, com a linha escolhida do quadro 17.1 destoando | 17 | 14 | 016993, 020370, 022365 |
| A linha escolhida do quadro 17.1 tem zero | 4 | 3 | 020516 |
| Outro documento do mesmo `ano_fre` foi escolhido | 1 | 1 | 022454 |

O programa registrou o descarte por regra em todos os motivos, menos o último. A separação entre "distribuição destoando" e "linha escolhida destoando" é minha leitura e está fixa no script (`LADO`). Ela não muda o veredito.

## As regras

O cálculo fica fora do repositório, na pasta irmã `Trabalho Fama 3 Fatores` (FF3 v2.23, variante `contemporanea`), que foi só lida. Caminhos a partir dela:

1. **Uma linha por companhia e `ano_fre`** (`ff3_v2_23/scripts/e02_documentos_acoes.py:44-48`). Integralizado vem antes de Emitido, e Emitido antes de Subscrito. Dentro do tipo, vale a aprovação mais recente. Isso ocorre **antes** do corte por data.
   - **022454:** o FRE 26199, entregue em 19/04/2013, tira o FRE 13981, entregue em 27/01/2012. Um documento futuro apaga um que já existia na data. Os dois constam em `fre_capital`, e não há registro de descarte do 13981.
   - **020516:** o Integralizado escolhido tem zero. O Emitido do mesmo FRE tem 113.000.000. `medir.py` marcou a linha pelo Emitido.
2. **Comparação com a distribuição de capital** (`e02_documentos_acoes.py:49-54`). O total implícito é a quantidade em circulação dividida pelo percentual. Se |ln(total do 17.1 / total implícito)| passa de 2, o FRE sai. Percentual zero dá infinito, e 0/0 dá NaN. No Polars, `NaN > 2` é verdadeiro (testado na 2.1.0, não na versão da rodada), e o `fill_null(False)` não trata NaN. Nesses casos, o FRE sai sem que a distribuição permita a comparação. **De 346 descartes em todos os anos, 196 são NaN e 54 são infinitos.** Os 54 incluem o 020516, em que o zero está no 17.1. Não achei documentação que diga se isso era intencional.
3. **Estado da classe** (`e04_capitalizacao.py:968-971`). Sem documento, a classe fica `ausente` se há papel negociado no cadastro do motor ou documento publicado. Senão, fica `classe_inexistente`, com zero. O limite de 200 dias (`:31` e `:71`) não é a causa: esses FRE já tinham saído antes.

## A marca "com tabela"

- **É literalmente verdadeira nas 96 linhas**, mas só em 10 o FRE com tabela é o último entregue até `a`. **Nas outras 86, ele é mais antigo, e o último não tem quantidade na tabela.** A marca não prova que a quantidade ainda valia na data.
- **Nem toda quantidade serve como total** (`quantidade_serve_como_total`). Em 21 linhas, a linha escolhida não serve:
  - **020370:** 64.000 é um aumento. O mesmo quadro traz 55.088.644 em 24/11/2010.
  - **022365:** 10.401.002 é um aumento. As três parcelas do quadro (10.401.002 + 69.340.017 + 186.065.886) somam 265.806.905, o total do próximo FRE aceito. Não provei que essa soma vale como regra.
  - **016993:** 36.947.082.787 é mil vezes o total implícito na distribuição. O preço de 2011 (EMAE4) ficou entre R$ 5,90 e R$ 8,45, com fator 1, e esse total daria mais de R$ 200 bilhões. O motivo da escala não foi provado.
  - **020516:** a linha escolhida tem zero.
- **Há dúvida em 4 linhas (022330, FRE 6579):** são 1.000 ações, com aprovação de 2006. Que o valor esteja desatualizado é hipótese. **As outras 71 não foram avaliadas.** Nem a 021148 nem a 018309 batem com o próximo FRE aceito (razões 11,72 e 0,033), e não procurei o motivo.
- **Aprovação depois de `d`:** 4 linhas, todas de dezembro (015253, 019771 e 020370 em 2010-12; 022330 em 2011-12). Nelas, a aprovação da linha escolhida é posterior a `d`, mas a entrega foi até `a`. Essa data não é a causa da falta.
- **Classe ausente:** só ON em 57 linhas, ON e PN em 33 e só PN em 6. As 6 são da 013439: o FRE traz 343.000 ON e 240.000 PN, mas a ON ficou `classe_inexistente`, com zero. A `base_mestre_diaria` do FF3 só tem RSUL4 (não li como o motor monta a lista de papéis), e o FRE tinha sido descartado. Ou seja, a falta de uma só classe não quer dizer que o FRE só trazia a outra. Nesse caso, o zero da ON não vem do documento.
- **Código da companhia:** não é a causa. Nas 96, a entidade usada é a própria companhia. O CNPJ do ZIP é o do motor em todos os FRE de 2010 a 2012 dessas companhias.
- **Próximo FRE aceito:** comparar com ele só serve de diagnóstico, porque o documento é posterior. A razão também muda com desdobramento ou emissão e não prova a quantidade na data.

## Conferências

- `ff3_capitalizacao_20261016` é cópia idêntica da saída do FF3 (sha256 igual). `estado_ON`, `estado_PN`, `q_ON` e `q_PN` não mudaram nas 96 linhas até a capitalização atual.
- Os 23 documentos têm a mesma companhia, o mesmo `ID_DOC` e a mesma data de entrega no ZIP e em `fre_capital`.
- Os ZIPs do FRE de 2010, 2011 e 2012 têm o sha256 registrado pelo FF3.
- Os sha256 atuais de `e02` e `e04` estão nos manifestos da v2.23 e da variante. Eles não aparecem em `congelamento_v2_23.json`, e não verifiquei o que esse arquivo cobre. O de `v2_04_fontes_cvm.py` está no manifesto da v2.
- Todo documento "com tabela" das 96 linhas tem o motivo identificado em `documentos.csv` (23 documentos). O motor não foi reexecutado: usei as decisões que ele gravou e refiz só a escolha da linha por `ano_fre`.

## Efeito na base de estudo e o que decidir

Das 37 linhas sem valor até 06/2012, 11 são deste grupo, todas de 2012-03. São 5 de percentual zero, 2 com a distribuição destoando, 3 com a linha escolhida destoando e a 022454. **Nas 11, o último FRE entregue não tem quantidade na tabela.** Tirar o filtro traria uma quantidade mais antiga, não a do último FRE.

Para o pesquisador decidir, com a mesma regra para todas as companhias (nada foi aplicado):

1. **Distribuição zerada ou com percentual zero:** se ela deve contar como "sem comparação", sem excluir o FRE. Isso também muda outros anos. O efeito não foi medido, e aceitar o FRE não prova que a quantidade esteja certa (022330).
2. **Escolha por `ano_fre`:** se deve ser feita só com documentos entregues até a data (022454).
3. **Diferença finita, aumento no lugar do total ou zero:** recomendo manter NA até ler o documento. A leitura do último FRE entregue até a data, já proposta na frente 7d, também vale para as 86 linhas. Nas outras 10, o último FRE já tem tabela, e é preciso conferir o quadro 17.1 dele.

## Arquivos

- `diagnosticar.py`: `python -I -X utf8 diagnosticar.py <raiz do repositório>`. Precisa da pasta irmã e refaz os dois CSVs.
- `causas.csv`: uma linha por caso, com veredito, regra, documento e conferências. Em `subcausa` e `quantidade_total`, vale o FRE com tabela mais recente até `a`.
- `documentos.csv`: a decisão do programa sobre cada um dos 23 documentos.
- As parcelas da 022365, os totais da 020370 e a faixa de preço da EMAE4 vieram de consultas avulsas aos mesmos ZIPs e ao COTAHIST. Elas não são refeitas pelo script.
