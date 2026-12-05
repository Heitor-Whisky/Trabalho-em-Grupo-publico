# Revisão final dos resultados (29/11/2026)

Só leitura e medição, sem rede. Nada foi corrigido. Recebi quatro resultados: três vieram preenchidos. **`revisar-amostra` falhou (resultado nulo).** Por isso, não há mudança de amostra chamada de "obrigatória" para julgar, e não fiz uma revisão da amostra no lugar dele.

## O que refiz

| Script (cópia nesta pasta) | Resultado |
|---|---|
| `medir.py` e `medir_casos.py` | os 8 CSVs saíram idênticos, byte a byte, aos originais |
| `diagnosticar.py` | `causas.csv` e `documentos.csv` saíram idênticos |
| `conferencia_refeita/conferir.py` | três CSVs idênticos; `filtros_1957.csv` tem as mesmas linhas em outra ordem. 35 confirmadas, 1 a corrigir, 2 não verificáveis, 8 complementos |
| `ferramentas_6a/autoteste_sintetico.py` | as 85 conferências passaram. Na primeira tentativa parou depois de 84, porque faltava a cópia do `FORMATO_COLETA.md`, que ele lê |
| `conferir_fre.py`, `conferir_extra.py`, `ferramentas_6a/provas.py`, `ferramentas_6a/prova_pdf_real.py` | testes meus, abaixo |

Repetir um script prova que o resultado se repete, não que a regra está certa. Apaguei desta pasta as cópias idênticas dos CSVs de `medir.py`, `medir_casos.py` e `diagnosticar.py`.

## 1. Diagnóstico do FRE: a causa imediata se sustenta

- **96 linhas, 19 companhias.** A divisão 34 + 12 + 22 + 6 + 17 + 4 + 1 se repete. **Testei com código próprio** a distribuição dos 22 descartes e a escolha da 022454 (provado). "Nenhum documento usável no motor" vem só da repetição do script do agente sobre os arquivos que o motor gravou; não fiz um teste próprio desse ponto.
- **Tentei derrubar a distribuição usada (não consegui).** O `e02` junta a distribuição por companhia e `ano_fre`, não por documento, depois de um `.unique()` sem ordem. Há 12 chaves com mais de uma linha, 9 delas com totais implícitos diferentes. **Isso não atinge os 22 descartes do grupo:** nos 22, a distribuição é do próprio documento, e o total implícito recalculado é igual ao gravado. Não medi o efeito das 9 chaves fora do grupo.
- **Correção na leitura dos 54 infinitos (provado).** São 40 com percentual zero, **11 com zero no 17.1** (o 020516 é um deles) e 3 com quantidade em circulação zero e percentual maior que zero. Assim, **239 dos 346 descartes não permitem a comparação por causa da distribuição** (196 NaN + 40 + 3), e 11 têm o zero no 17.1. O caso dos 3 não aparece na redação da decisão 1 do agente e precisa entrar nela.
- **022454 (provado).** O 13981 (27/01/2012) e o 26199 (19/04/2013) têm `ano_fre` 2012. O 26199 ganha porque sua linha Integralizado tem aprovação mais recente (07/08/2012). **O 13981 passaria pelo filtro da distribuição** (|ln| = 0,0001; o corte é 2). Isso não prova que a linha ganharia valor, porque o resto do motor não foi refeito. O último FRE até 31/03/2012 é o 14600 (28/02/2012), que está só no índice. Em todos os anos, 11 de 5.182 pares companhia-`ano_fre` têm mais de um FRE com capital emitido, subscrito ou integralizado. Não medi quantas linhas mudam.
- **"10 de 96" e "8 de 76" não se contradizem (provado).** São 8 mensais e 2 de dezembro. As 11 linhas da base de estudo estão fora dessas 10.
- **Consultas avulsas refeitas (provado):**
  - 020370: 64.000 e 55.088.644 estão no mesmo quadro. Além disso, 55.088.644 + 83.876 + 29.343 = **55.201.863, exatamente o total da distribuição**. Isso reforça que as linhas pequenas são aumentos. Não prova se o total certo inclui os últimos 64.000 (55.265.863).
  - 022365: as três parcelas somam 265.806.905.
  - EMAE4 em 2011: 245 pregões, de R$ 5,90 a R$ 8,45, fator 1.
- **Qual lado destoa:** no máximo **provável** (`LADO` está fixo no script). Na 016993, na 019771 e na 020931, a diferença gravada fica perto de ln(1000) em módulo (6,9078; 6,9078; 6,9009). A diferença de cerca de mil vezes está provada; o lado errado, não.
- **Se a quantidade serve como total:** o zero do 020516 está provado. Na 020370 e na 022365, as somas estão provadas, mas chamar a linha escolhida de aumento é leitura **provável**. O total certo continua aberto. Que o 6579 da 022330 esteja desatualizado é hipótese.

"Regra do programa" explica por que a quantidade não entrou. **Não prova que ela estivesse certa, nem que tirar a regra traria um valor válido.** Nas 86 linhas em que o FRE com tabela não é o último, o último também não tem quantidade na tabela.

## 2. LEIA_ME da frente 7d

Nenhum número conferido precisa de correção. Três textos precisam mudar, e a lista de FRE precisa de um complemento:

1. **Centro-Atlântica (provado que a redação precisa mudar).** "Fator errado no arquivo" é uma hipótese entre outras. Com preço por milhão, os 66.900 títulos de 26/10/2016 (R$ 47.008) somariam R$ 0,047. É implausível, mas não impossível, porque há um pregão de R$ 1,50 em 21/11/2016. A quantidade também pode estar em milhões. As duas hipóteses dão o mesmo valor de mercado. Cite os cinco FRE que dizem "Reais por ação". O preço por milhão é **provável**; o fator não está provado.
2. **"FRE com tabela não tem causa medida" está desatualizado.** A causa imediata foi medida, com os limites da seção 1. A proposta 1, que manda primeiro dar causa a essas linhas, também precisa ser atualizada.
3. **A decisão 1 diz "até a data", sem dizer se é `d` ou `a` (aberto).** Em 4 linhas de dezembro, a aprovação da linha escolhida é posterior a `d` e anterior a `a`: 015253, 019771, 020370 e 022330. É preciso definir a data antes de aplicar a regra.

**Complemento novo: a lista de 411 documentos não cobre toda a visão de dezembro (provado).** `medir_casos.py` só usa as linhas mensais, que vão até 31/03/2012. Dezembro de 2011 usa `a` = 30/06/2012. Das 49 linhas de dezembro com FRE, **8, todas de 2011-12, têm o último FRE fora da lista**:
- só no índice: 002100 (19496), 013030 (18237) e 014176 (19374);
- com tabela: 018309 (18300), 019313 (18577), 021148 (18978), 022330 (18210) e 022365 (19314).

O 18300 já tem tabela, mas com a quantidade que o filtro descartou. Os 411 documentos e 192 companhias estão certos para a visão mensal. Se a decisão também valer para dezembro, faltam até 8 documentos. Se valer só para a mensal, falta só dizer isso.

Continuam sem origem "20 de 180" e 1.957 de 8.668. O filtro `exit_traded_b3_3m` é coincidência possível, não explicação. Conferi no código as linhas principais de `formation_panel.py`, `panel_release.py` e `symbols.py` que usam `ticker`: antes de tirar a coluna, é preciso ajustá-las. A remoção não foi testada. `orientacoes.json:68` ainda traz 7.653 de 19.229, mas no `bloco8_3` são 7.961 de 19.537 (provado).

## 3. Ferramentas da etapa 6a: corrigir antes da primeira leitura

As 85 conferências passam, mas não cobrem os casos abaixo. Os casos sintéticos estão em `ferramentas_6a/saida_provas.txt`. Também rodei as funções do localizador nos 16 PDFs completos de reservas em `fontes/`. Só gravei contagens e variantes do rótulo, em `saida_prova_pdf_real.txt`.

**Erros novos, que o agente não declarou**

| Erro | Prova |
|---|---|
| **O localizador perde "EBITDA¹".** A nota vira `ebitda1`, e o padrão exige fim de palavra | **6 linhas em 2 dos 16 PDFs:** 4 em `020524…37211-57` e 2 em `025984…63512-99`. **As 6 ficam fora de `_candidatos.csv`** (`saida_prova_linha_perdida.txt`). As páginas continuam na lista por causa de outras linhas. A busca de rótulo do medidor não tem esse problema |
| **Espaço entre números é apagado pelo medidor** | "300 1234" vira 3001234, e "10 20" vira 1020. Ele deveria recusar |
| **O medidor aceita "EBITDAR"** | `validar()` não devolve problema. O localizador não o marca como EBITDA |

**Limites que o agente já tinha declarado ou deixado em aberto, agora com teste**

| Limite | Prova |
|---|---|
| **Lista fechada de termos de ajuste: "Adjusted EBITDA" não é marcado** | **62 de 75 linhas** com EBITDA e "adjusted", em 6 dos 16 PDFs, incluindo duas versões do mesmo documento. O medidor usa o mesmo padrão |
| **Mesma lista: "EBITDA Aj." é aceito no campo `cvm`** | `validar()` não devolve problema. "EBITDA após ajustes" e "EBITDA ex-itens" também não são marcados |
| **`outros_*` pode fazer a conta fechar e entrar como `cvm`** (estava A CONFIRMAR) | a linha sintética "Itens nao recorrentes" de 100,0 fecha a conta, é aceita e entra na referência `cvm`. A norma salva agora permite definir a regra |
| **Unidade que o texto não decide** (previsto para "R$ M") | com "R$ 000", "(R$ x 1.000)" e "R$ milhão", `ler_unidade` devolve vazio, e qualquer `unidade` válida passa nessa conferência |
| **`declarado` só procura "CVM"** | uma nota sintética que diz *não* seguir a Resolução 156 é aceita |

- **Inglês:** pelo assunto, o primeiro press-release de 31/12 é só em inglês em **3 dos 103** exercícios que têm esse documento (1 titular e 2 reservas). O medidor recusa `1,234.5`, e a regra manda registrar `valor_ilegivel`. Isso pode criar uma falta mesmo com outra versão em português. O assunto não mostra todos os casos, e a ordem da leitura só muda com a decisão do pesquisador. Um exercício titular (025763, 2023) não tem documento com referência em 31/12. Pela regra atual, a falta é `sem_documento`. Isso não é, sozinho, motivo para mudar a amostra.
- **Alinhamento (uma página):** comparei uma página de uma reserva com a imagem. As linhas de dados das duas tabelas batem com os rótulos, mas os títulos de coluna em várias linhas saem misturados. **A coluna precisa ser lida no PDF.** Uma página não mede o acerto geral.
- **`pdftotext`:** no PDF sintético, o `-layout` do 4.00 desloca os números, e o do Poppler 25.07 acerta. **Nesse teste, a diferença vem do programa, não do modo `-layout`.** O Git Bash acha primeiro o 4.00, e o PowerShell acha primeiro o Poppler. Que scripts antigos tenham sido afetados continua hipótese.
- **Outras afirmações do agente:** não refiz a busca de bibliotecas, o teste do QtPdf, a igualdade com EBIT + DVA, os 266 níveis nem a exportação das chaves. Elas não estão confirmadas nem derrubadas aqui.

### Pontos A CONFIRMAR que a norma salva responde

Li `fontes_norma/resol156.pdf` e os artigos 3º a 10 de `inst527.pdf`. Não comparei os PDFs com outra fonte. Os arquivos não provam que não houve mudança posterior.
- **Definição (Res. 156, art. 3º, I):** resultado líquido mais tributos sobre o lucro, despesas financeiras líquidas das receitas e depreciações, amortizações e exaustões. Não podem ser excluídos itens não recorrentes, não operacionais ou de operações descontinuadas. Os números vêm das demonstrações contábeis, com conciliação (art. 2º).
- **Ajustes (arts. 4º e 5º):** o valor sem operações descontinuadas ou com outros ajustes precisa do termo "ajustado" e sai junto com o valor do art. 3º. Um ajuste em `outros_*` **não prova a definição**. O texto não cita impairment nem equivalência; o que já está no resultado líquido não é uma quinta parcela. Antes de usar `outros_*`, é preciso separar parcelas detalhadas das quatro linhas de ajustes.
- **Lugar (art. 8º):** a divulgação fica fora do conjunto completo de demonstrações. O PDF de demonstrações ainda pode trazer o relatório da administração, então isso não proíbe usá-lo.
- **Datas:** a Instrução 527 vale para divulgações a partir de 01/01/2013. A Resolução 156 entrou em vigor em 01/08/2022 e revogou a 527 (art. 10). **Conta a data da divulgação, não só o exercício.** Cumprir a norma no papel não prova que o número de uma companhia a seguiu.
- **Continua aberto:** se o EBITDA só individual ou só do trimestre serve para a coleta. É uma regra do projeto.

## Refutado ou corrigido

- Ler todos os 54 infinitos como problema da distribuição: 11 vêm do zero no 17.1.
- Tratar a norma como indisponível: o texto está em `fontes_norma/` e responde parte dos pontos A CONFIRMAR.
- Culpar o modo `-layout` em geral: no teste, o erro aparece no 4.00 e não no Poppler 25.07.
- Manter no LEIA_ME "não tem causa medida": o texto está desatualizado.

## 4. O que fazer antes de seguir

1. **7d:** corrigir os três textos, decidir `d` ou `a` e decidir se os até 8 documentos de dezembro entram. Não mudar o filtro só com base neste diagnóstico.
2. **6a:** corrigir as ferramentas, acrescentar estes casos ao autoteste e atualizar o formato com a norma. Depois, o pesquisador aprova as regras, inclusive a dos documentos em inglês, antes da primeira leitura.
3. **Amostra:** refazer a revisão que falhou, se ela for necessária. Sem ela, nenhuma mudança tem base nesta rodada.

## Limites

- O motor do FF3 não foi refeito. Não abri pacote do RAD, ITR ou DFP nem medi o efeito de mudar regras. A lista de companhias, `LADO` e `SERVE` vêm do agente.
- Não abri o documento da B3 que provaria o fator da Centro-Atlântica. Ele não foi encontrado. Não revisei `limite_escala/`, que não estava entre os quatro resultados.
- As contagens nos PDFs só cobrem linhas em que o Poppler extraiu EBITDA ou LAJIDA. Elas não mostram o que ficou em imagem. São 16 PDFs de reservas, não uma amostra de todos os documentos, e há versões repetidas.
- **Cegueira da 6a:** vi valores divulgados em uma página de uma reserva (020745) e duas linhas de `amostra.csv`, de titulares (004030 e 008656), com valores calculados. Não registrei esses valores aqui e não os comparei. Quem tiver acesso a esta revisão não deve ler esses casos às cegas. Os nomes das variantes acima também mostram rótulos de duas reservas.
- **Regras da tarefa que não cumpri:** em uma etapa, enviei três comandos com Python na mesma chamada, e eles podem ter rodado ao mesmo tempo. Não vi erro de memória. Um deles rodou os 16 PDFs em sequência, com limite de 100 s por PDF, mas sem limite de 110 s para o conjunto. Ele terminou, mas não medi o tempo. Gravei três arquivos temporários no scratchpad e os apaguei, inclusive a imagem da página. Rodei `git status`, que não muda conteúdo nem o que está preparado para commit, mas pode atualizar o índice interno do git. No repositório, só gravei nesta pasta.
- A pasta está em `/data/`, que o git ignora. Para versionar, é preciso `git add -f`.
