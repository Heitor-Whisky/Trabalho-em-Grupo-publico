# Recuperação de janelas e componentes

A política de comparabilidade continua explícita. Datas de entrega diferentes não impedem uma derivação quando todos os operandos eram conhecidos no corte e os controles de identidade, conceito, período, regime, unidade, qualidade e base contábil permitem combiná-los. A política B continua identificada como hipótese, sem ser promovida a prova documental.

## Reconciliações e rotas

O controle adicional da política B verifica a subtração de acumulados quando os dois acumulados participam do resultado ou quando há contradição dentro do mesmo documento. Uma subtração entre documentos não utilizada não invalida trimestres diretamente reportados que passaram por seus controles. A alternativa rejeitada permanece na linhagem. Na derivação, reapresentações dos operandos, conflitos reais entre rotas, versões posteriores e restrições documentais permanecem bloqueadores. Na reintegração, o modo `accepted_series_complete` pode preencher o TTM bloqueado com a soma de quatro trimestres aceitos, como hipótese rotulada: a célula deixa de ficar vazia, mas o conflito continua na linhagem e nos alertas ([Consistência das séries](pesquisa/consistencia_das_series.md)). As 1.503 células com rotas divergentes ficam assim, por decisão do pesquisador de 30/10/2026.

O TTM conserva três rotas: valor reportado da janela exata; quatro trimestres conhecidos no corte; anual anterior mais acumulado atual menos comparativo correspondente. Recuperar uma segunda rota também pode revelar uma divergência, que restringe a derivação. Não se escolhe o maior resultado nem o resultado que aumenta cobertura.

## D&A

Na reconstrução do TTM, a abrangência da D&A pode ser verificada nas janelas dos seus operandos efetivamente selecionados. Para cada documento/janela, a DVA precisa reconciliar; D&A deve corresponder às retenções; construção própria e operações descontinuadas devem passar pelos controles; divergências conhecidas com a DFC permanecem restritivas. Isso evita exigir TTM e trimestres independentes de contas auxiliares que não são operandos do valor.

A rota não presume que toda DVA corresponda a despesa de resultado. Sem componentes suficientes, mantém a rota anterior e suas restrições. D&A, EBITDA calculado, divulgado e ajustado continuam distintos.

## Precisão

O limite de arredondamento depende de evidência por origem, disponível no corte. Para somas e diferenças, propaga-se o limite de cada parcela efetivamente usada, multiplicado pelo valor absoluto do coeficiente. Alternativas rejeitadas e controles de peso zero não aumentam o limite. A escala MIL, sozinha, não autoriza uma tolerância.

Parcelas publicadas em milhares e milhões podem integrar a mesma soma: o resultado não precisa ser múltiplo de um milhão. A validação usa a resolução comum possível dos operandos e mantém a precisão de cada origem para calcular seu limite de erro. Subtotais com composição de arredondamento comprovada conservam essa composição. Repetições algébricas da mesma origem são canceladas no limite, sem dispensar evidência e disponibilidade histórica. Isso não autoriza misturar moedas, bases contábeis ou versões incompatíveis.

## Mapeamento externo

A normalização ortográfica pode fazer duas aprovações equivalentes coincidirem sobre a mesma linha. O serviço mantém ambas na linhagem e usa a linha uma única vez. Divergência de conceito, composição, sinal ou status permanece ambígua.

O catálogo de recuperação de Capex adiciona localizadores exatos na seção de investimentos da DFC. A natureza de pagamentos por aquisição de imobilizado/intangível é distinta de alienações e aquisições societárias ([CPC 03, itens 16 e 21](https://conteudo.cvm.gov.br/export/sites/cvm/menu/regulados/normascontabeis/cpc/CPC_03_R2_rev_13.pdf)). O arquivo externo delimita descrições, contas, companhias, escopos e períodos; os números continuam vindo da fonte conhecida no corte. Não há regra por nome de companhia no motor nem preenchimento de intangível ausente com zero.

## Execução

CLI e interface de derivados usam `marketdata.services.derived_regeneration`. O caminho da configuração é fornecido pelo usuário, inclusive a política e o dicionário. Assinaturas incluem código, configurações, entradas e dependências. Uma saída com assinatura diferente não é retomada silenciosamente. O exportador documentado recebe a configuração de abas e rótulos separada do motor financeiro.
