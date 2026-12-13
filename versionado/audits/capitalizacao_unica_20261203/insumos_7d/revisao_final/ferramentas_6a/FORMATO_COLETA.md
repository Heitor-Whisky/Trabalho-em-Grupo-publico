# Formato da coleta do EBITDA divulgado

Este é o contrato do CSV que o leitor preenche e o `medir_erro.py` confere. É uma proposta: as regras precisam ser aprovadas antes da primeira leitura e não podem mudar depois que o primeiro erro for visto.

**A CONFIRMAR** marca tudo o que depende do texto da Resolução CVM 156. O texto não estava disponível offline, e nada aqui afirma o que a norma diz.

## Arquivo

- CSV em UTF-8 (com ou sem BOM), separado por vírgula. Todo campo com vírgula vai entre aspas, inclusive número: `"1.234,5"`.
- Uma linha por companhia e exercício. Chave repetida interrompe a medição.
- Todas as colunas abaixo existem, mesmo vazias. Célula vazia quer dizer "não há"; nunca use zero no lugar.
- Os campos `_literal` e `_impresso` copiam o documento, sem corrigir acento, sinal ou pontuação.
- Os campos `_reais` são números em R$, com ponto decimal quando preciso e sem separador de milhar (exemplo sintético: `1234500`).

## Leitura cega

1. O leitor trabalha com `chaves.csv`, feito por `medir_erro.py chaves`, e com `documentos_candidatos.csv`. Ele **não abre `amostra.csv`**, que tem os valores calculados, nem o painel.
2. O `estrato` fica visível porque faz parte da chave. Ele não mostra valor, mas indica se o cálculo existe ou diverge. A cegueira, portanto, vale para o valor, não para o estrato.
3. Quem lê não roda o `medir_erro.py`. Sem `--parcial`, ele só mede quando todas as vagas estão resolvidas. O `--parcial` mostra erros e não deve ser usado antes do fim da coleta.

## Regra de escolha, só pelos rótulos

Siga a ordem. Nenhum passo usa o tamanho do número nem a proximidade de outro valor.

1. **Documento:** primeiro o press-release com `referencia_ipe` em 31/12 do exercício. Sem ele, ou sem EBITDA nele, as demonstrações financeiras anuais com a mesma referência. No mesmo tipo, leia o primeiro entregue; com a mesma data de entrega, siga a ordem de `documentos_candidatos.csv`. Release de outro trimestre não serve. Se houver reapresentação, anote em `observacao`.
2. **Escopo:** consolidado. O individual só serve quando o documento mostra que a companhia não tem consolidado (`individual_unico`). Se houver consolidado, mas o EBITDA for só individual, é falta `sem_consolidado`.
3. **Período:** a coluna de doze meses do exercício. Não some trimestres, não calcule por diferença e não use a coluna comparativa de outro ano. Se só houver trimestre, é falta `so_trimestre`.
4. **Rótulo:** o valor precisa estar ao lado de "EBITDA" ou "LAJIDA". Margem, múltiplo, gráfico sem número e meta não servem.
5. **Com ou sem ajuste:** rótulo com ajustado, recorrente, normalizado, pro forma, gerencial, proporcional, ex-IFRS 16, covenant, comparável, "excluindo", "sem efeito" ou parecido vai para os campos `ajustado_*`. Confira também a linha de cima e a de baixo, porque o rótulo pode quebrar. Sem esses termos, vai para `cvm_*`. Um nunca substitui o outro. Se houver os dois, registre os dois.
6. **Mais de um ajustado:** fique com o rótulo mais curto. Se empatar, fique com o primeiro por página e linha. Anote os outros em `observacao`.
7. **Valores diferentes para o mesmo rótulo**, escopo e período: não escolha. É falta `valores_conflitantes`. Diferença só de arredondamento não é conflito: use o valor com mais casas.
8. **Dúvida sem resposta no documento:** é falta, com o motivo. Não complete com outra fonte.

### O que prova que o valor segue a definição da CVM

O campo `cvm_fundamento` separa três casos. O `medir_erro.py` não mistura os dois primeiros com o terceiro.

| Valor | Quando usar | Na medição |
|---|---|---|
| `declarado` | o próprio rótulo, com uma nota ligada a ele se houver, cita a CVM. Copie o rótulo em `cvm_rotulo_literal` e a nota em `cvm_nota_literal` | `cvm` |
| `conciliacao` | o documento mostra as quatro linhas e a conta refeita fecha | `cvm` |
| `rotulo_sem_qualificador` | só "EBITDA" ou "LAJIDA", sem declaração nem conta que feche | `cvm_sem_prova` |

Pontos **A CONFIRMAR** com o texto da Resolução CVM 156:

- **A CONFIRMAR:** se a soma das quatro linhas (lucro líquido, tributos sobre o lucro, resultado financeiro líquido, e depreciação, amortização e exaustão) é a definição da norma e se basta como prova.
- **A CONFIRMAR:** como tratar operações descontinuadas. Até lá, rótulo com "continuadas" ou "descontinuadas" só aceita `rotulo_sem_qualificador`.
- **A CONFIRMAR:** se o resultado financeiro precisa ser líquido e o que entra em tributos sobre o lucro.
- **A CONFIRMAR:** se impairment, equivalência patrimonial e participação de não controladores podem entrar no número sem ajuste. Até lá, linha extra na conta vai em `outros_*`, e a conta continua mostrando se fecha.
- **A CONFIRMAR:** o que a norma exige do número ajustado (nome, conciliação e lugar) e se a separação por rótulo acima basta.
- **A CONFIRMAR:** qual norma valia em cada exercício da amostra (2012 a 2024), desde quando vale a Resolução 156 e se rótulos que citam outra norma equivalem a ela. O teste de `declarado` só procura "CVM" no rótulo e na nota; ele não decide isso.
- **A CONFIRMAR:** se a norma permite divulgar o EBITDA só individual ou só do trimestre.

A definição de D&A do projeto (`../../ebitda_dfc_20261128/LEIA_ME.md`) é outra coisa. Ela exclui, por exemplo, impairment e amortização financeira. Não corrija a D&A impressa para caber nela: copie a linha e anote a diferença.

## Colunas

### Chave e situação

| Coluna | Conteúdo |
|---|---|
| `company_id`, `companhia`, `exercicio` | copiados de `chaves.csv`; exercício com quatro dígitos |
| `estrato`, `papel` | copiados de `chaves.csv`; o programa confere |
| `situacao` | `lido` ou `falta`. Quem não foi coletado não tem linha |
| `motivo_falta` | só em falta, da lista abaixo |
| `substitui_company_id`, `substitui_exercicio` | só em reserva: o titular substituído |

### Documento e posição

| Coluna | Conteúdo |
|---|---|
| `tipo_documento` | o `tipo` de `documentos_candidatos.csv` |
| `protocolo` | o protocolo do IPE. Se vier vazio na lista (62 das 426 linhas), use `numProtocolo=` e o número que está no link |
| `sha256` | o do PDF, calculado pelo `localizar.py` |
| `pagina` | página do valor `cvm`, contada no PDF a partir de 1, e não o número impresso. Com só o ajustado, use `ajustado_pagina` |
| `escopo` | `consolidado` ou `individual_unico` |
| `periodo` | `exercicio` (doze meses), o único aceito em `lido` |
| `coluna_literal` | título da coluna, como "2098" no exemplo sintético |
| `unidade_literal` | texto da unidade, como "R$ mil" ou "R$ milhões" |
| `unidade` | `reais`, `mil`, `milhoes` ou `bilhoes`. Se o texto não decide ("R$ M"), procure a unidade em outro ponto do documento. Sem resposta, é falta |

### Valor sem ajuste

| Coluna | Conteúdo |
|---|---|
| `cvm_rotulo_literal` | rótulo completo. O nome `cvm` é só o do campo: a prova fica em `cvm_fundamento` |
| `cvm_nota_literal` | nota que define o número, se houver. O filtro de termos de ajuste não vale para ela, mas, se a nota disser que o valor é ajustado, use os campos `ajustado_*` |
| `cvm_valor_impresso`, `cvm_valor_reais` | como impresso, e o mesmo valor vezes a unidade |
| `cvm_fundamento` | ver a tabela acima |

### Valor ajustado

| Coluna | Conteúdo |
|---|---|
| `ajustado_presenca` | em `lido`, `sim` ou `nao` |
| `ajustado_pagina`, `ajustado_rotulo_literal` | posição e rótulo completo |
| `ajustado_valor_impresso`, `ajustado_valor_reais` | como impresso, e em R$ |
| `ajustado_unidade` | só quando difere de `unidade` |
| `ajustes_literal` | cada ajuste com rótulo e valor como impressos, separados por ` ; ` |

### Conciliação

Copie a mesma coluna, escopo e unidade do valor `cvm`. Se a conciliação usar outra unidade, deixe os campos dela vazios, marque `nao_apresentada` e explique em `observacao`.

| Coluna | Conteúdo |
|---|---|
| `conciliacao_pagina` | página da conciliação no PDF |
| `conciliacao_convencao` | `somada_como_impressa`: as parcelas entram com o sinal impresso. `sinal_da_dre`: toda parcela, menos o lucro, entra com o sinal contrário, porque a despesa aparece negativa. `mista`: nenhuma das duas |
| `lucro_liquido_rotulo_literal`, `lucro_liquido_impresso`, `lucro_liquido_reais` | lucro líquido ou prejuízo |
| `tributos_rotulo_literal`, `tributos_impresso`, `tributos_reais` | tributos sobre o lucro |
| `resultado_financeiro_rotulo_literal`, `resultado_financeiro_impresso`, `resultado_financeiro_reais` | resultado financeiro |
| `dda_rotulo_literal`, `dda_impresso`, `dda_reais` | depreciação, amortização e exaustão |
| `outros_rotulo_literal`, `outros_impresso`, `outros_reais` | qualquer outra linha até o valor sem ajuste |
| `conciliacao_fecha` | `sim`, `nao`, `nao_apresentada` ou `nao_verificavel` (convenção mista) |

- Se uma parcela vier em mais de uma linha, separe rótulos e valores por ` ; `. A coluna `_reais` leva a soma.
- `_reais` é quanto a parcela **soma** ao EBITDA, já com o sinal da convenção. Decida a convenção pela forma da tabela, nunca testando qual delas faz a conta fechar.
- O programa refaz a conta. A tolerância é o maior passo de arredondamento vezes (número de linhas + 1) dividido por 2, isto é, meio passo para cada linha e para o total.
- Na convenção `mista`, os sinais são do leitor. Por isso a conta não serve de prova.
- Só nas parcelas, um traço sozinho vale zero.

### Leitura e conferência

| Coluna | Conteúdo |
|---|---|
| `lido_por`, `lido_em` | quem leu (pessoa ou modelo) e quando (AAAA-MM-DD) |
| `conferido_por` | quem conferiu. Pode ser a mesma pessoa, mas o programa conta esses casos |
| `conferencia` | `segunda_leitura_na_pagina` ou `imagem_da_pagina`. Só o texto extraído não basta: abra a página do PDF |
| `observacao` | o que não coube nos outros campos. Obrigatória no motivo `outro` |

## Números

- Ponto separa milhar e vírgula separa decimal. Parênteses, `-` ou `−` antes do número indicam negativo.
- O programa recusa formato inglês (`1,234.5`), porcentagem e `1234.5`. Também recusa `1,234` fora de bilhões, porque a vírgula pode ser decimal ou de milhar. Nesses casos não corrija o impresso: registre a falta `valor_ilegivel` e explique em `observacao`.

## Motivos de falta

| Motivo | Quando usar |
|---|---|
| `sem_documento` | nenhum documento que sirva na lista, ou documento indisponível |
| `arquivo_nao_e_pdf` | o arquivo baixado não é PDF |
| `pdf_sem_texto` | sem texto extraível, e também não foi possível ler a imagem da página. Só a falta de texto não é falta |
| `sem_ebitda` | documentos lidos por inteiro, sem EBITDA nem LAJIDA |
| `so_margem` | só margem ou múltiplo |
| `so_trimestre` | só trimestre |
| `sem_consolidado` | há consolidado, mas o EBITDA é só individual |
| `escopo_nao_identificado`, `periodo_nao_identificado`, `unidade_nao_identificada` | o documento não esclarece |
| `valores_conflitantes` | passo 7 da regra |
| `valor_ilegivel` | número ilegível ou em formato ambíguo |
| `outro` | com `observacao` |

Em uma falta, preencha a chave, o motivo, `lido_por`, `lido_em` e o que se souber do documento. Os campos de valor ficam vazios. Se os documentos tiverem motivos diferentes, use o do último lido e liste os outros em `observacao`.

## Substituição

1. A linha do titular em falta **continua no arquivo**, com o motivo.
2. A vaga vai para a reserva livre do mesmo estrato com menor `ordem_no_estrato`. A linha da reserva indica o titular substituído.
3. Se a reserva também faltar, ela fica registrada e a próxima entra para o mesmo titular. Pular a ordem reprova a reserva.
4. Titulares em falta são atendidos pela ordem de `ordem_no_estrato`. O programa não confere este ponto.
5. Um titular lido não é trocado, mesmo que só tenha EBITDA ajustado ou sem prova. Isso aparece como `sem_referencia`.
6. Sem reserva livre, a vaga fica como `falta_sem_reserva` e continua na conta.

Quem divulga EBITDA pode ser diferente de quem não divulga, e a substituição não corrige isso. Mostre sempre as faltas dos titulares junto com o erro.
