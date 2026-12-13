# Ferramentas de coleta do EBITDA divulgado (etapa 6a)

**O que vale hoje está nas quatro últimas seções: "Decisões antes dos titulares (A, B e D)", "Últimas decisões (F1 a F8)", "Regra de desempate e decisões G1 a G7" e "Decisões depois do lote 1 (D01 a D14)". Se elas divergirem, vale a mais nova.** D1 e D2 (holdings) não são D01 e D02 (leitura). O autoteste atual tem **838** conferências. As seções anteriores contam cada etapa, com os números e as regras daquele dia. **O leitor não abre esta nota:** o que ele precisa está no `FORMATO_COLETA.md` e em `../pacote_leitor/LEIA_ME_LEITOR.md` (B9).

Em 29/11/2026, corrigi os oito pontos da seção 3 da revisão final (`../../valor_mercado_ticker_7d_20261129/revisao_final/REVISAO.md`). **As 381 conferências sintéticas daquela versão passaram. Depois foram 427 e, com as regras do piloto, 489 (seção "Regras aprovadas depois do piloto"). Com o resumo ponderado, são 580 (seção "Resumo ponderado").** Também rodei o localizador nos 16 PDFs completos de reservas, só para contar linhas. Nenhum valor divulgado foi coletado, e ainda não há medida do erro.

## O que mudou

| Ponto | Agora |
|---|---|
| 1. Nota colada | "EBITDA¹" e "EBITDA1" entram na lista. "EBITDA(1)" já entrava. Uma nota de um algarismo colada ao rótulo (`1` ou `(1)`) sai da lista de números e vai para `marca_de_nota`. `EBITDA (5)`, com espaço, continua na lista porque pode ser um valor |
| 2. Espaço no número | `300 1234`, `10 20`, `1 234,5` e `- 7` são recusados. Espaço nas bordas, depois de R$ e junto aos parênteses continua aceito |
| 3. EBITDAR | é recusado nos dois campos, assim como EBITDA-R, EBITDAX e outras siglas com letra colada. O localizador lista as siglas com letra colada como `sigla_parecida`, fora da contagem de EBITDA |
| 4. Ajuste | a definição fica só em `rotulos.py`, usada pelos dois programas. Ela inclui Adjusted, Aj., "após ajustes", ex-itens, recurring, "sem itens extraordinários" e operações continuadas ou descontinuadas. Rótulo marcado não entra em `cvm_*`, com nenhum fundamento |
| 5. `outros_*` | a conta soma só as quatro linhas do art. 3º. Se a conta puder ser refeita, uma linha de `outros_*` diferente de zero dá `nao`. Qualquer linha assim também impede `declarado`. Cada valor precisa de um rótulo. Um rótulo com ajuste, impairment ou texto não reconhecido nas quatro linhas não serve de prova |
| 6. Unidade | "R$ 000", "(R$ x 1.000)" e "R$ milhão" são reconhecidos. Texto que não decide, ou cita outra moeda, vira problema em `validacao.csv`. O ajustado tinha a mesma falha, por isso há a coluna nova `ajustado_unidade_literal` |
| 7. `declarado` | exige uma afirmação da norma. Negação, ressalva, ajuste ou outro ato no rótulo ou na nota impede a declaração. A única negação aceita é ", não ajustado" no fim da nota |
| 8. Contrato | o `FORMATO_COLETA.md` cita os artigos e as datas das duas normas. As escolhas do projeto estavam como A DECIDIR PELO PESQUISADOR e foram aprovadas em 29/11/2026 |

**Duas expectativas do autoteste antigo mudaram, e as duas ficaram mais rígidas:**

- "EBITDA das operações continuadas" era aceito como `rotulo_sem_qualificador`. Agora é recusado em `cvm_*` (arts. 3º a 5º).
- Dois valores com um só rótulo eram aceitos. Agora isso reprova. O caso válido passou a ter dois rótulos.

Rodei o autoteste antigo com o código novo em uma cópia temporária. Ele parou no primeiro desses casos e não executou o resto. Comparando os arquivos, essas são as duas únicas linhas antigas trocadas.

## Contagem nos PDFs de piloto

Os 16 PDFs terminaram com código 0, com o Poppler 25.07.0. Não usei o arquivo `.truncado`. Há versões do mesmo documento entre eles, então **as linhas não são casos independentes**.

| Contagem | Total |
|---|---:|
| Páginas | 1.119 |
| Páginas sem texto / com texto suspeito | 16 / 4 |
| Páginas com EBITDA | 141 |
| Linhas candidatas | 2.585 |
| Candidatas com marca de ajuste no texto da linha | 995 (596 com a lista antiga) |
| Linhas com EBITDA | 538 |
| Dessas, com marca de ajuste na própria linha | 328 (225 com a lista antiga) |
| Dessas, com ajuste só na linha vizinha | 70 |
| Linhas com a sigla no texto extraído, mas fora da lista | 0 (o padrão antigo não reconhece 6) |
| Linhas com EBITDA e "adjusted" sem marca | 0 de 75 (62 com a lista antiga) |
| Linhas com a sigla que também casam com `sigla_parecida` | 0 |

- A contagem antiga aplica a lista antiga às candidatas de agora. Ela não repete a seleção antiga de linhas.
- As 103 marcas novas em linhas com EBITDA vêm de: "adjust" (62), "recurr" (21), continuadas ou descontinuadas, em português e inglês (9), "aj" (4), "desconsider" (4), "adj" (2) e "expurg" (1).
- Nas outras linhas candidatas há mais 296 marcas novas. Elas podem incluir excesso: "ex" aparece em 19, e "ajuste" ou "adjust" podem ser texto comum. A marca pede atenção, mas não exclui nenhuma linha. **Não conferi cada uma na página.**
- O `contar_piloto.py` mediu as 6 linhas e as 62 marcas com as regras antigas. Das 6 linhas, 4 são de `020524…37211-57` e 2 de `025984…63512-99`, como na revisão.
- Com a normalização antiga, a sigla aparece 571 vezes nas 538 linhas: 565 como `ebitda` e 6 como `ebitda#` (# = algarismo, que nesses casos é nota sobrescrita). Não apareceu EBITDAR nem nota colada como algarismo comum. Esses dois casos só foram testados com dados sintéticos.
- O PDF `020524IPE311220230204537211-00` não tem nenhuma linha com a sigla no texto extraído. Isso não prova que o documento não tem EBITDA.
- Dois PDFs, versões do mesmo documento, geraram avisos do extrator. Os avisos estão nos `_resumo.json`, e não analisei a causa.

`piloto_contagens/` tem três arquivos do localizador por PDF, além de `contagens.csv`, `termos_novos.json` e `variantes_do_rotulo.json`. **Os `_candidatos.csv` têm os números impressos nos PDFs. Use-os só na leitura cega.** A saída de tela do localizador foi descartada, e só mostrei contagens e termos.

## Arquivos

| Arquivo | Para quê |
|---|---|
| `rotulos.py` | regras de texto dos dois programas: sigla, ajuste, quatro linhas, unidade e declaração. Precisa ficar nesta pasta |
| `contar_piloto.py` | conta as saídas do localizador e refaz a extração para achar linhas perdidas. Não mostra valores |
| `piloto_contagens/` | saídas do localizador nos 16 PDFs e as contagens |
| `localizar.py` | recebe um PDF, calcula o sha256 e lista páginas e linhas candidatas. Não escolhe valor |
| `FORMATO_COLETA.md` | colunas da coleta, regra de escolha pelos rótulos, o que a norma responde e o que falta decidir |
| `chaves.csv` | as 133 chaves reais (100 titulares e 33 reservas), sem nenhum valor calculado. Tem o estrato e é só do coordenador (B9). O leitor usa `lotes.csv` |
| `medir_erro.py` | exporta as chaves, confere a coleta e mede o erro |
| `ponderar.py` | resumo ponderado (W1, W2 e os outros ao lado), chamado pelo `medir_erro.py` com `--ponderar` |
| `populacao_estrato_nivel.py` e `.csv` | população da base por rodada, estrato e nível, usada no W2. O CSV só tem contagens |
| `populacao_holdings.py` | população da base por rodada, estrato, nível e situação de holding (D2). Para se houver linha sem setor do FCA |
| `populacao_sem_setor.csv` e `linhas_sem_setor_fca.csv` | contagens e chaves das 10 linhas da base sem setor do FCA na data |
| `setores_da_amostra.py` e `.csv` | setor CVM das 133 chaves. O medidor só usa `setor_fca_na_data` (D1). O cadastro fica só para mostrar onde as fontes discordam |
| `insumos_ponderacao.json` | hashes desses CSV e dos arquivos de origem. O medidor confere os hashes dos CSV registrados |
| `autoteste_sintetico.py` | cria os dados sintéticos e faz as conferências. No fim, chama o `autoteste_abd.py` e o `autoteste_ponderar.py` |
| `autoteste_ponderar.py` | as conferências do resumo ponderado, com as contas feitas à mão. Não roda sozinho |
| `autoteste_abd.py` | as conferências de A, B, D, F, D01 a D14 e do pacote do leitor. Não roda sozinho |
| `../pacote_leitor/` | instruções, lotes, documentos com arquivo e candidatos sem arquivo, para os leitores |
| `_temporarios/` | arquivos de trabalho desta etapa. Não fazem parte das ferramentas |
| `sintetico/` | entradas e saídas do autoteste, todas inventadas. A saída da última execução está em `SINTETICO_saida_do_autoteste.txt` |

## Como usar

Rode a partir desta pasta, no Git Bash. Os PDFs e a saída do localizador ficam em outra pasta, sem scripts.

```bash
export MKL_THREADING_LAYER=sequential POLARS_MAX_THREADS=2
PY="C:/Users/hcarr/anaconda3/envs/P314/python.exe -I -X utf8"
$PY autoteste_sintetico.py
$PY localizar.py <arquivo.pdf> --saida <pasta_de_candidatos>   # mostra as linhas com números na tela
$PY contar_piloto.py ../fontes piloto_contagens <caminho_do_pdftotext_do_Poppler>
# com pesos. O setor é sempre o do FCA na data (D1)
$PY medir_erro.py medir <coleta.csv> ../amostra.csv --saida <pasta_de_resultado> --ponderar ..
# chaves.csv já foi feito com: $PY medir_erro.py chaves ../amostra.csv chaves.csv
```

1. Aprove a regra e o limite de perto de zero antes da primeira leitura.
2. Rode o `localizar.py` em cada PDF e abra as páginas indicadas **no PDF**.
3. Preencha a coleta conforme o `FORMATO_COLETA.md`, sem abrir `amostra.csv`.
4. Rode a medição. Se houver pendência, ela para com código 3 e não mostra erro. `validacao.csv` e `contagens.csv` dizem o que falta.

## Localizador

Para cada PDF, saem três arquivos, com os 16 primeiros caracteres do sha256 no nome:

- `_paginas.csv`: todas as páginas, com o estado do texto e a contagem de cada tipo de linha;
- `_candidatos.csv`: as linhas na ordem da página, com os números como impressos, as marcas e as duas linhas antes e depois;
- `_resumo.json`: sha256, programa e versão usados, páginas sem texto e avisos.

As linhas com EBITDA, LAJIDA ou sigla parecida sempre aparecem. As outras (conciliação, unidade, escopo, período e ajuste) só aparecem nas páginas com EBITDA e nas vizinhas. Fora delas, o `_paginas.csv` mostra a contagem de conciliação, unidade e escopo, mas não a de período nem a de ajuste. Se a unidade ou o escopo estiverem longe, o leitor precisa procurar no PDF.

### Programa que lê o PDF

**O P314 não tem uma biblioteca de PDF que funcione para extrair texto.** Foi isto que verifiquei:

- pypdf, PyPDF2, pdfplumber, pdfminer, PyMuPDF e pypdfium2 não estão instalados. O pdf2image está, mas não extrai texto.
- O QtPdf (PySide6 6.12.0) está instalado, mas não carrega por erro de DLL. Testei com o PATH normal, com o PATH mínimo e com DLLs pré-carregadas só no processo. Hipótese, não testada: conflito entre o PySide6 6.12.0 do pip e o Qt 6.11.2 do conda. Não mexi no ambiente.
- O PyMuPDF 1.28.2 está no ambiente `base`. Não usei porque a tarefa pede o P314.

O `localizar.py` roda no P314 e chama o **`pdftotext` do Poppler 25.07**, que já estava instalado **fora do P314**. Isso difere do que a tarefa pediu. O caminho e a versão ficam em cada `_resumo.json`. O script ignora versões que não são do Poppler e, se não achar uma que sirva, para sem extrair nada.

O primeiro `pdftotext` do PATH no Git Bash é o 4.00. No PDF sintético do autoteste, desenhado coluna por coluna, o `-layout` dele **pôs números ao lado do rótulo errado**: a linha "EBITDA (Res. CVM 156)" recebeu 300,0 e 1.000,5, que são os valores do EBITDA Ajustado (o certo é 316,0 e 1.234,5). O Poppler informa a posição de cada palavra (`-tsv`), e o script remonta as linhas pela altura. No PDF do autoteste, também desenhado por colunas, os rótulos e números testados ficaram na mesma linha. Os scripts antigos do repositório que usam `-layout` podem ter o mesmo problema. É uma hipótese: não conferi nenhum deles.

## Medidor

- **Vagas:** cada titular é uma vaga. A reserva aceita ocupa a vaga do titular em falta. Cada vaga tem uma só situação: `titular_lido`, `reserva_lida`, `nao_coletado`, `reprovada`, `reserva_reprovada`, `substituicao_pendente` ou `falta_sem_reserva`. `contagens.csv` também mostra as reservas não usadas, com falta ou reprovadas e os motivos das faltas.
- **Resultados:** `erro_por_estrato.csv` tem uma linha por estrato, rodada (`bloco8_3` e `dfc2`), medida e referência. `detalhe_por_vaga.csv` mostra a conta de cada vaga.
- **Medidas:** `validado`, `estimado` (só onde não há validado), `validado_ou_estimado`, `ebit_mais_dva` e `ebit_mais_dfc`. As versões `_pareado` das duas últimas usam só as vagas em que EBIT, DVA e DFC existem, para comparar as duas fontes nas mesmas companhias.
- **Referências:** `cvm`, `cvm_sem_prova` e `ajustado`, sempre separadas. Em `cvm`, entram os valores declarados ou com conta que fecha pelo art. 3º. Isso não prova que a companhia calculou certo.
- **Erro:** (calculado − divulgado) / |divulgado|. Positivo quer dizer calculado acima do divulgado, também quando o EBITDA é negativo. O resumo traz mediana, p10 e p90 com sinal, mediana e p90 do valor absoluto, e a parcela até 1% e até 5%, com os limites incluídos. Essas parcelas são sobre as vagas **medidas**.
- **Perto de zero:** |divulgado| menor que o maior entre R$ 1 milhão e 50 passos de arredondamento. Se o documento usa "R$ milhões" sem casas decimais, 50 passos são R$ 50 milhões. O fator 50 impede que só o arredondamento do divulgado passe de 1%. Esses casos saem dos percentis, mas são contados com a diferença mediana em R$. **O limite de R$ 1 milhão é proposta minha** e muda com `--limite-reais`.
- **Sinais opostos:** ficam nos percentis e são contados à parte.
- **Cobertura:** é a parcela das vagas com aquela referência que também tem valor calculado. Faltas e leituras sem a referência ficam fora dessa divisão, mas aparecem na mesma linha. O programa confere que vagas = sem leitura + sem referência + sem calculado + perto de zero + medidas; se a soma não fechar, ele para.
- **Total:** `TODOS_NAO_PONDERADO` junta estratos com cotas diferentes. Ele não estima o erro da população.

## O que foi testado

Naquela versão, as 381 conferências do autoteste passaram (antes eram 85). A versão atual tem 711, e a saída dela está em `sintetico/SINTETICO_saida_do_autoteste.txt`. Elas cobrem:

- os formatos `1.234,5` e `(234,0)`, as unidades "R$ mil" e "R$ milhões" e a recusa de formatos ambíguos;
- páginas sem texto, tabela desenhada por colunas, EBITDA Ajustado (inclusive com o rótulo em duas linhas) e HTML com nome de PDF;
- erros calculados à mão, com EBITDA negativo, sinais opostos, valor perto de zero e erro de exatamente 1%;
- substituição, reserva não usada, faltas, conciliação nas duas convenções de sinal e bloqueio da coleta incompleta;
- os oito pontos da revisão, com casos recusados e casos válidos que precisam continuar aceitos.

Na localização do PDF sintético, um gancho no Python não viu abertura de arquivo com "amostra" ou "coleta" no caminho, nem de `.parquet`. Ele não vê o que o `pdftotext` abre, mas o script só passa o PDF a esse programa.

Repeti os dois scripts com a versão atual. Rodei-os pela linha de comando com os arquivos sintéticos: a coleta completa terminou com código 0, a pendente com 3 e o HTML com nome de PDF com 1.

**O teste deste parágrafo é da versão anterior e não foi repetido**, porque exige abrir `amostra.csv`. Com as colunas reais, testei só a estrutura. Com uma coleta vazia, o medidor bloqueou e contou 100 vagas não coletadas. Nas 133 linhas e nas duas rodadas (266 casos), o nível combina com as colunas preenchidas. As 62 linhas sem protocolo em `documentos_candidatos.csv` têm `numProtocolo` no link, e todos os 133 exercícios sorteados têm ao menos um documento na lista. Isso não garante que seja um documento que a regra aceite.

## Limites

- Passar no teste sintético não mede o acerto em PDFs reais. Comece por alguns e confira a lista contra as páginas, sem usar os valores calculados.
- Página girada, texto inclinado, tabela em imagem, fonte sem mapa de letras e colunas lado a lado podem atrapalhar. O ` | ` marca um vão largo, que nem sempre é uma coluna da tabela. Uma página pode ter algum texto e mesmo assim trazer a tabela como imagem; nesse caso, ela não aparece como `sem_texto`.
- Os cortes de `sem_texto` (menos de 20 caracteres) e `texto_suspeito` são escolhas minhas, sem calibração. Não há OCR.
- Letra comum colada como nota ("EBITDAa") parece outra sigla: o localizador a lista como `sigla_parecida`, e o medidor a recusa.
- As regras de declaração e das quatro linhas preferem recusar. Uma declaração legítima com outra negação, ou um rótulo vago como "Impostos", pode ir para `cvm_sem_prova`. O padrão não entende o texto: uma negação com palavras fora da lista ainda pode passar. A segunda leitura continua necessária.
- "Medida não contábil" e "Lucro Antes dos Juros..." também impedem `declarado`, mesmo que o rótulo cite a norma. O autoteste confirma isso. Se essas frases forem comuns, poucos valores terão a prova `declarado`. O pesquisador precisa decidir se elas serão aceitas.
- No localizador, `rotulo_declara_cvm` só indica que a linha cita a CVM, uma instrução ou uma resolução. Também marca linhas que negam a norma.
- O programa não recebe a data da divulgação e não confere se 527 ou 156 era a norma em vigor.
- Os rótulos de conciliação em inglês são poucos no medidor e quase não existem no localizador. "EBITDA margin" não tem marca de margem. Não mudei isso, e números em formato inglês continuam recusados.
- Os termos de busca e de ajuste são uma lista fechada. Um sinônimo fora dela pode escapar. Não aparecer na lista não prova que o documento não tem EBITDA: a falta `sem_ebitda` exige ler o documento.
- O programa confere a forma e as contas da coleta, mas não compara o que foi copiado com o PDF. O sha256 também só é conferido na forma. Documento, protocolo, escopo e convenção de sinais dependem de quem lê e de quem confere.
- O programa não verifica se os titulares foram substituídos na ordem, e a trava de cegueira depende de ninguém abrir `amostra.csv` nem usar `--parcial`.
- O documento lido pode não ser a mesma versão de `observation_document`. Uma reapresentação pode criar diferença que não é erro da regra. A amostra também não informa o escopo do valor calculado; por isso, o resumo conta os individuais medidos.
- A definição de EBITDA da companhia pode diferir da D&A do projeto. Uma diferença medida não prova, sozinha, que DVA ou DFC está errada.

## Para o pesquisador decidir antes da coleta

**Lista da primeira versão.** As regras do formato foram aprovadas em 29/11/2026. As perguntas novas estão no fim da nota.

1. **Regra de escolha:** aprovar a ordem dos documentos, o escopo, o período e a substituição para toda falta.
2. **Perto de zero:** aprovar R$ 1 milhão e 50 passos. A alternativa é só o limite em R$, mas aí o arredondamento pode passar por erro.
3. **Escolhas abertas no `FORMATO_COLETA.md`:** frases comuns nas notas de `declarado`, idioma, EBITDA só individual, EBITDA só do trimestre, `declarado` com conta que não fecha e lucro atribuído aos controladores.
4. **Programa de PDF:** aceitar o Poppler fora do P314 ou autorizar outra opção.

## Depois da conferência (29/11/2026, sessão principal)

A conferência independente (`../ferramentas_conferencia/NOTA.md`) achou uma regressão e outras falhas. Feito:

- **Sigla em duas versões** (`rotulos.py`): `EBITDA`, ampla, é usada pelo localizador para listar linhas ("EBIT DA" pode ser quebra do PDF). `EBITDA_ESTRITO` é usada pelo medidor para validar. "EBIT da Companhia" voltou a ser recusado.
- O medidor recusa também EBITDAR com outros traços ou colchete, "EBITDA AL", "EBITDA + Aluguéis", "E B I T D A X" e rótulos de proporção: margem, `%` e dívida/EBITDA. `SIGLA_PARECIDA` mudou nos dois programas.
- `FORMATO_COLETA.md`: o programa faz triagem e a decisão vem de duas leituras da página.
- O autoteste passou em 427 de 427 (381 + 46 casos do grupo d9). Ele é sintético e foi escrito junto com a correção. **Esta última mudança não teve conferência independente, e as contagens do piloto não foram refeitas.**

Não corrigido e coberto só pela leitura da página: variações de ajuste ("Ajus.", "s/ efeitos", "continuing ops"), rótulos misturados nas quatro linhas da conta, notas que negam a norma com outras palavras, unidades como "Valores expressos em reais" e notas com vários algarismos. Também continua a tolerância que cresce com partes em traço ou zero. A lista completa está em `../ferramentas_conferencia/NOTA.md`.

## Regras aprovadas depois do piloto (29/11/2026)

O Heitor aprovou P1 a P11 e Q1 a Q3 (`../PROPOSTAS_POS_PILOTO.md`). Todas estão no `FORMATO_COLETA.md`, cada uma no ponto em que o leitor precisa dela. O trecho "a leitura da página decide" agora diz o mesmo que a tabela de `cvm_fundamento` (P1). P10 não cria colunas: continuam 54.

| Regra | O que o programa faz |
|---|---|
| Q1 | Nenhuma mudança no código. O termo "ex" já impedia a prova, e agora há casos de teste. Sem ele, 6 dos 7 casos de Q1 falham; o outro é um controle |
| Q2 | Mudou `rotulos.py`: "mais-valia" na D&A, com variações de hífen, espaço e plural, dá `nao_verificavel` se os números fecham. Não impede `declarado` |
| P6 | Mudou `medir_erro.py`: se faltar uma das quatro linhas e algum campo da conciliação estiver preenchido, é problema. Página, convenção e `outros_*` contam |
| P9 | Mudou `medir_erro.py`: `conciliacao` era recusada quando o texto passava no teste de declaração (**essa recusa saiu com A7**). Reserva sem titular em falta ou fora da ordem já era recusada, inclusive a do piloto. O resto de P9 depende da leitura |
| P5 | Nenhuma mudança. O programa lê o texto de `unidade_literal` sem saber a página. Ele aceita a unidade de outra página se o texto for claro e combinar com `unidade`. Não exige o registro em `observacao`: o modelo desse registro está no formato |
| P1, P2, P3, P4, P7, P8, P11, Q3 | Não confere: dependem da leitura ou de quem organiza as leituras |

**Limite de P9:** o teste de declaração é uma triagem e pode aceitar uma nota que nega a norma com outras palavras. Nesse caso, o programa recusa `conciliacao`, mas isso **não** torna `declarado` correto. Com dúvida sobre a norma, vale P1. As duas provas entram na mesma referência `cvm`.

**Limite de Q1 e Q2:** o programa procura palavras. Outra forma de dizer "ex-X" (como "exceto X") ou "mais-valia" pode passar.

### Testes

- **Autoteste:** 427 de 427 antes das mudanças e **489 de 489** depois, com código 0 e o Poppler 25.07.0. A saída que está hoje em `sintetico/SINTETICO_saida_do_autoteste.txt` já é a de 711. São 62 casos novos: Q1 7, Q2 15, P5 4, P6 27, P9 6, P10 1 e contrato 2.
- **Expectativa antiga que mudou:** uma só. No grupo d4, os rótulos sem ajuste que citam a CVM agora são testados com `declarado`, e não com `conciliacao`, por causa de P9. São dois rótulos, e o total do grupo não mudou.
- **Cada regra desligada, uma por vez, numa cópia:** sem Q2, 14 falhas; sem P6, 14; sem P9, 2. Sem o termo "ex", são 14: 6 em Q1 e 8 em d4. Com tudo ligado, nenhuma falha. Isso foi antes dos últimos ajustes de texto no formato; o código não mudou depois. Dos 27 casos de P6, 13 passam mesmo sem a regra: são controles ou já eram recusados por outra conferência.
- **Os casos novos foram escritos junto com o código.** Não houve conferência independente. O teste do contrato só procura textos. A conferência antiga de que não há decisão pendente (d8) só procura "A CONFIRMAR" e "A DECIDIR". Ela passa mesmo com as perguntas abaixo, então **não prova que o contrato está fechado**.
- **Não testado aqui:** nenhum PDF real. P5 na Even, na CBA e na Ferbasa e a aplicação das regras às 12 leituras não faziam parte desta tarefa. Pelo código, espero que P6 recuse a leitura A1 da SLC e as leituras A2 e B2 da Even até que os campos fiquem vazios. Não rodei isso.
- **Pesos:** não faziam parte daquela etapa. Foram feitos depois: veja "Resumo ponderado".
- **Temporários:** estão em `_temporarios/` e não foram apagados. Os scripts usavam caminhos da raiz de `ferramentas/` e não rodam de lá sem ajuste. Um script que mostrou rótulos e notas das leituras do piloto, as cópias dos arquivos antigos e a saída do primeiro autoteste ficaram, por engano, na pasta temporária da sessão. A regra pedia tudo nesta pasta.

## Perguntas abertas depois do piloto: respondidas

O Heitor respondeu às doze em 29/11/2026 (18:19 UTC). O texto completo delas está em `../versoes/antes_ABD/NOTA.md`.

| Pergunta | Resposta |
|---|---|
| 1. "Em reais" na tabela | B1 |
| 2. Motivo da falta de escopo | B2 |
| 3. P6 e `declarado` | A6 |
| 4. Conflito só no ajustado | A3 |
| 5. Arredondamento entre versões | B8 |
| 6. P1 e `conciliacao` | A5 |
| 7. Sinal impresso | B7 |
| 8. P7 e `outros_*` | B5 |
| 9. O leitor e `rotulos.py` | B9 |
| 10. Reserva do piloto | B10 |
| 11. Fonte do setor | D1 |
| 12. Tamanho no W2 sem holdings | D2 |

## Resumo ponderado (29/11/2026)

Segue `../REGRA_PONDERACAO.md` (W1 principal e W2 ao lado). Fica em `ponderar.py`. **Não houve medição com dados reais nem conferência independente deste código.**

### Como liga ao medidor

- As mudanças no `medir_erro.py` estão marcadas com `PESOS` (a passagem dos argumentos fica junto da linha marcada; a opção `--setor` saiu com D1). O numpy só é carregado com `--ponderar`.
- **Os quatro arquivos sem pesos não mudam.** A única diferença na tela é uma linha que diz se houve ponderação.
- **O ponderado só sai com todas as vagas resolvidas.** Com qualquer pendência, ele não sai, **nem com `--parcial`**. Toda medição começa apagando os arquivos `ponderado_*` da pasta de saída, para não sobrar resultado antigo.

### O que sai

| Arquivo | Conteúdo |
|---|---|
| `ponderado_resumo.csv` | por recorte (com e sem holdings), estimador, rodada, nível, medida e referência: contagens, pesos, cobertura, n efetivo (Kish), estatísticas e intervalos |
| `ponderado_celulas.csv` | cada estrato que compõe o nível: população da base, casos lidos e medidos, peso e `sem_cobertura` quando não há caso medido |
| `ponderado_faltas.csv` | contagem e peso por estrato. `vaga` dá a situação e o motivo da falta, inclusive quando uma reserva ocupou a vaga. `medida` dá sem leitura, sem referência, sem cálculo, perto de zero e medida. O peso é o herdado |
| `ponderado_parametros.json` | semente, réplicas, regra do percentil, fonte do setor e hashes |

- **`W1_principal`:** `peso_cal` dividido pela soma dos casos medidos. A reserva herda o peso do titular e entra no nível dela mesma. Nada é recalibrado.
- **`W2`:** cada estrato entra com o tamanho da base. Se o nível divide o estrato, entra a população daquele estrato e nível. Uma célula sem caso medido não recebe peso e aparece com o tamanho dela. Usa o peso herdado.
- **`reserva_peso_proprio`:** igual ao W1, mas a reserva usa `peso_proprio` × fator do estrato.
- **`so_titulares_lidos`:** igual ao W1, sem as reservas.
- **`sem_pesos_NAO_representa_a_base`:** cada caso conta igual. É só para comparar.
- **Cobertura:** `cobertura_calculo_sobre_referencias_*` é a parte dos casos com a referência que também tem valor calculado, em contagem e em peso. É por nível e só inclui casos lidos. As vagas sem leitura não têm nível de caso e ficam em `ponderado_faltas.csv`. A cobertura do W2 tem colunas próprias.
- **Percentil ponderado:** o menor erro cuja soma dos pesos chega a p × total, com folga relativa de 1e-12. Não interpola, e a ordem dos empates não muda o resultado. O `erro_por_estrato.csv` antigo interpola. Por isso, ele pode diferir até do resultado sem pesos daqui.
- **Intervalos aproximados:** bootstrap das vagas dentro do estrato, com **2.000 réplicas e semente 20261130**, percentis 2,5 e 97,5. As vagas sem valor também são sorteadas. Cada vaga leva o seu peso, sem recalibrar, e o W2 volta ao tamanho das células em cada réplica. O resumo conta as réplicas sem caso e as que deixaram vazia uma célula coberta. Com menos de 2 casos medidos, não há intervalo. Com poucos casos, ele também pode ser estreito demais. Ele ignora a ligação entre os estratos.
- **`vazio_outras_causas`:** "só exemplos" aparece nas linhas do estrato e nos resultados de nível em que ele tem caso medido. O nível vazio inteiro não é só exemplo.
- **Nível vazio:** só `ebit_mais_dva`, `ebit_mais_dfc` e as versões pareadas podem ter valor. As outras medidas aparecem como `sem_caso_medido`.

**Escolhas minhas, onde a regra deixa livre:** a regra do percentil, a semente e o número de réplicas; não recalibrar os pesos em cada réplica; não ponderar com `--parcial` se houver pendência; e, no recorte sem holdings, usar o setor da companhia lida (a reserva, se ela ocupou a vaga; sem leitura, o titular).

### Quando o programa para

Antes de medir, ele confere **todos** os hashes de `pesos_do_medidor` em `../insumos_sorteio.json` (seis arquivos) e todos os de `insumos_ponderacao.json` (hoje, quatro; são cinco quando toda a base tem setor). Ele também para se:

- faltar um peso, um peso não for um número positivo, houver peso a mais ou uma chave se repetir em qualquer tabela;
- o estrato ou a data do peso forem diferentes da amostra, ou o fator mudar dentro do estrato;
- a soma do `peso_cal` de um estrato não der a população da base, ou a população por nível não bater com `inclusao_por_estrato.csv`;
- uma linha da amostra estiver num estrato e nível sem população na base;
- `setores_da_amostra.csv` não tiver as mesmas chaves da amostra, ou o setor do FCA na data estiver vazio;
- os arquivos de D2 não passarem nas conferências listadas na última seção;
- uma reserva estiver sem titular, um caso aparecer em duas vagas ou houver vaga não resolvida. Antes disso, o medidor já bloqueia a coleta com código 3.

**Limite:** `insumos_ponderacao.json` fica nesta pasta, junto dos dois CSV, e não está em `../insumos_sorteio.json`. Ele pega mudança por engano, mas não uma troca dos CSV junto com o registro. Os dois scripts conferem os hashes do sorteio antes de ler os dados (no caso do setor, só o da base).

### De onde vêm a população e o setor

- **População:** `populacao_estrato_nivel.py` confere os hashes dos três parquets, de `1_amostra.py` e de `inclusao_por_estrato.csv`. Depois, executa o próprio `1_amostra.py` até antes do sorteio. As colunas de valor ficam só na memória, para formar os níveis. São 15 linhas. Cada rodada soma 2.516, e os estratos batem com `inclusao_por_estrato.csv`. Os totais também batem com `../pesos_conferencia/NOTA.md`: `bloco8_3` com 1.660, 496 e 360; `dfc2` com 1.801, 239 e 476 (validado, estimado e vazio). A linha `fora` não entra. `amostra.csv` não é aberto.
- **Setor:** vem da base de estudo (`viva_20261125_auditoria/base_principal.parquet`), que tem `sector` (cadastro atual) e `setor_fca_na_data` (último FCA recebido até a data). `setores_da_amostra.py` lê só essas duas colunas e as chaves. As 133 chaves têm setor nas duas.

Para refazer os dois arquivos: `$PY populacao_estrato_nivel.py <raiz do repositório>` e `$PY setores_da_amostra.py <raiz do repositório>`. Eles substituem os CSV e os hashes em `insumos_ponderacao.json`.

### Testes

- **Autoteste inteiro: 580 de 580**, com código 0 e o Poppler 25.07.0. São as 489 conferências de antes e **91 novas**.
- **Contas feitas à mão:** sem faltas, com W1 igual a W2 num nível de estratos inteiros; falta sem reserva; reserva com outro nível; nível que divide estratos, com e sem falta; célula sem caso; empates e limite exato; peso próprio; só titulares; sem pesos; cobertura; tipos de falta; as três referências separadas; com e sem holdings. Também o intervalo da média no W1 e no W2, num caso em que dá para listar todas as combinações.
- **Uma regra alterada por vez, numa cópia (17 alterações):** na primeira rodada, 16 foram detectadas. Dessas, 13 por falhas nos testes. Em outras 3, o programa parou antes do fim, e o resto dos testes não rodou: "vagas sem a trava de reserva", "vaga pendente aceita" e "ponderado com pendência em `--parcial`". **Tirar a folga do percentil não foi detectado**: o meu teste da folga não testava nada. Corrigi o teste e repeti só essa alteração (e a cópia sem alteração): agora 1 conferência falha. O `ponderar.py` e o `medir_erro.py` não mudaram depois da primeira rodada. As recusas de conteúdo, uma por uma, não foram desligadas, exceto a da soma dos pesos.
- **Saídas sem pesos:** em quatro coletas sintéticas (duas aceitas e duas bloqueadas), a versão anterior do medidor e a atual gravam arquivos idênticos.
- **Pesos reais, só a conferência de entrada:** com `chaves.csv` e os níveis de `../pesos_conferencia/probabilidades_conferencia.csv`, os 8 hashes, os 100 pesos de titulares e as 33 reservas foram aceitos com as duas fontes de setor. Isso não usou `amostra.csv`, coleta nem medição. Ainda falta testar a entrada com as colunas do próprio `amostra.csv`.
- **Linha de comando:** testei só `--ponderar` sem `--setor` (recusado, código 2), amostra sintética com os pesos reais (recusada, código 1) e medição sem pesos (código 0). **A ponderação completa só foi testada chamando a função**, porque a linha de comando sempre usa a população e os setores reais.
- **Não feito:** medição real, leitura de PDF real e conferência independente. Os testes foram escritos por quem escreveu o código. Na NOTA de `pesos_conferencia`, a recomendação é que o intervalo leve em conta a calibração. Aqui, os pesos ficam fixos nas réplicas, e não testei a cobertura do intervalo.
- **Temporários:** ficam em `_temporarios/`. Os desta etapa são os `_tmp_*` sobre esquema, setores, pesos, edição, ligação do teste e conferência de entrada, as cópias em `_tmp_mutantes_pesos/` e `_tmp_antigo/`, as saídas `_saida_*` e `medir_erro_antes_dos_pesos.py`. Nada foi apagado.

## Decisões antes dos titulares (A, B e D), 29/11/2026

O Heitor aprovou A1 a A8, B1 a B10, D1 e D2 (`../DUVIDAS_ANTES_DOS_TITULARES.md`). A versão anterior das ferramentas está em `../versoes/antes_ABD/`. **Nenhum titular foi lido, nada foi medido com dados reais, e ninguém conferiu estas mudanças de forma independente.**

### O que muda o próximo passo

**O W2 sem holdings não sai com os dados atuais.** Das 2.516 linhas da base, **10 não têm setor do FCA na data** (7 em `controle_validado`, 2 em `so_estimado` e 1 em `ganhou_validacao`). São de 6 companhias, e nenhuma das 10 linhas está na amostra. As chaves estão em `linhas_sem_setor_fca.csv`. Como manda D2, as linhas foram contadas à parte, o `populacao_holdings.py` parou com código 1 e o W2 sem holdings fica `nao_calculado`. Os outros resultados com e sem holdings continuam. **Não preenchi esses setores com outra fonte.** Das outras 2.506 linhas, 598 têm o prefixo e 1.908 não têm, e os números são os mesmos nas duas rodadas.

### Contrato

O `FORMATO_COLETA.md` foi reescrito como um texto só para o leitor. Cada regra A e B tem a marca da decisão. P1 a P11, Q1 a Q3 e as decisões anteriores continuam com a marca delas. Os pontos abertos e as remissões a esta nota saíram. **O que a reescrita acrescenta ou deixa explícito, sem pretender mudar regra de escolha (a próxima conferência deve comparar os dois textos):**

- **Estrato:** o programa exige `estrato` na coleta final, mas o leitor deixa a coluna vazia. O coordenador a copia de `chaves.csv`. O leitor usa `lotes.csv` em vez de `chaves.csv`, como pede B9.
- **Conferência:** o leitor também deixa vazios `conferido_por` e `conferencia`.
- **Só o ajustado na linha:** a unidade, o escopo, o período e a coluna são os do ajustado, como no caso sintético antigo. `pagina` e os campos da conciliação ficam vazios. O programa não exige isso.
- **Q1 e Q2 que o programa não reconhece:** o leitor não usa `conciliacao`. Em `conciliacao_fecha`, escreve o resultado da conta, porque o programa recusa outro valor. Esse campo não entra na medição.
- **A5 e `declarado`:** A5 trata só de `conciliacao`. "Medida não contábil" continua impedindo `declarado`, pela decisão anterior, que A5 não revoga.
- **Orientações que vieram desta nota:** uso e limites do localizador, o Poppler certo, o que os filtros deixam passar e quais regras só a página mostra.

### Programa

| Regra | O que mudou |
|---|---|
| A3 | `ajustado_presenca` aceita `conflito` e `sem_prova`. Com eles, os outros seis campos `ajustado_*` e `ajustes_literal` têm de ficar vazios, e `observacao` é obrigatória. O programa não mistura os campos: `lido` sem nenhum valor continua recusado |
| A7 | a recusa de `conciliacao` por causa do texto saiu. A conta ainda precisa fechar, e as regras de `declarado` não mudaram. A ordem entre as duas provas é do leitor |
| D1 | a única fonte é `setor_fca_na_data`. A opção `--setor` não existe mais, e `preparar()` não recebe mais a fonte |
| D2 | `populacao_holdings.py` e o W2 sem holdings em `ponderar.py` (veja abaixo) |
| A6, A8, B1 e B2 | nenhuma mudança no código, que já aceitava o que a regra permite. Há casos para o limite de A6 e para A8, B1 e B2. A5 também tem casos |
| A1, A2, A4, B3 a B10 | o programa não confere: dependem da página ou de quem organiza as leituras. Ele só confere, para a reserva de B10, as regras de substituição |

**Problema só no `cvm`:** não existe estado próprio, porque A3 só cria estados no ajustado e P10 não permite coluna nova. Todos os `cvm_*` ficam vazios, o motivo vai em `observacao` ("A3, cvm: ...") e o ajustado continua. **O programa não separa esse caso de quem só divulga o ajustado.** Os dois são contados juntos como `cvm_vazio`, e só a `observacao` mostra qual é qual.

**Onde cada caso é contado:**

| Caso | `cvm` e `cvm_sem_prova` | `ajustado` | Contagem própria |
|---|---|---|---|
| `conflito` ou `sem_prova`, com valor no `cvm` | o valor entra na referência do fundamento, como antes | `sem_referencia` | `ajustado_conflito` ou `ajustado_sem_prova` |
| problema só no `cvm` | `sem_referencia` nas duas | o valor entra normalmente | `cvm_vazio` |
| nenhum valor | falta: a vaga segue a substituição. Sem reserva, é `sem_leitura` | o mesmo | o motivo da falta |

- **`contagens.csv`:** tem linhas novas, com `conjunto` = `campo_sem_valor`. Elas contam uma vez cada caso lido que ocupa uma vaga e não se somam às vagas.
- **`ponderado_faltas.csv`:** tem a coluna nova `campo_sem_valor`, que separa o peso do `sem_referencia`. Nos testes, a soma dos pesos de cada medida e referência continua sendo a da base.
- **Limite:** `ponderado_resumo.csv` e `erro_por_estrato.csv` continuam juntando esses casos em `sem_referencia`.

### W2 sem holdings (D2)

- **Dados:** `populacao_holdings.py` confere os hashes dos três parquets e do `1_amostra.py` e executa esse script até antes do sorteio. Da base, lê só as chaves e `setor_fca_na_data` para classificar as linhas. As colunas de valor ficam só na memória, para formar os níveis. Ele não abre `amostra.csv` e só grava chaves e contagens. A soma por célula tem de repetir `populacao_estrato_nivel.csv`, e repetiu. Uma chave com setores diferentes faria o script parar, e isso não ocorreu na população.
- **Sem setor (situação atual):** grava `populacao_sem_setor.csv` e `linhas_sem_setor_fca.csv`, registra os hashes, apaga `populacao_estrato_nivel_holding.csv` e o registro dele, se existirem, e para. **O código 1 é o resultado esperado.**
- **Com setor em toda a base:** grava `populacao_estrato_nivel_holding.csv`, que passa a ser obrigatório. Cada célula usa só as companhias sem o prefixo. Uma célula que só tem holdings aparece como `sem_populacao_no_recorte` e não conta como falta de cobertura.
- **O `ponderar.py` para se:** as contagens não fecharem; o total de holdings ou de linhas sem setor de um estrato mudar entre as rodadas; a amostra tiver mais casos que a base numa célula; faltar o arquivo obrigatório; ou houver linha sem setor com esse arquivo registrado.
- **Saídas:** `ponderado_celulas.csv` ganhou `populacao_base_do_recorte`. Sem o tamanho da base, `populacao_base_do_nivel` fica vazia no recorte sem holdings. As contagens da base sem setor e o nome do recorte no relatório ficam em `ponderado_parametros.json`. O `situacao` do W2 também mostra o número dessas linhas. Pesos, W1 e `pesos_*.csv` não mudaram.

### Pacote do leitor (`../pacote_leitor/`)

- **`gerar_pacote.py`** lê só `chaves.csv`, `documentos_candidatos.csv` e `downloads_titulares.csv`. Dos PDFs, lê apenas os bytes dos arquivos citados no registro. Ele não lista a pasta dos titulares.
- **`lotes.csv`:** 100 titulares em 10 lotes de 10, com semente 20261201. As contagens de cada estrato diferem em no máximo 1 entre os lotes. **`vazio_outras_causas` só tem 5 titulares, então aparece em 5 lotes.** A ordem dentro do lote é sorteada.
- **`documentos_por_exercicio.csv`:** tem 318 documentos. **As 100 chaves têm arquivo, e os 221 PDFs têm o tamanho e o sha256 do registro.** Os outros 97 documentos são releases do trimestre seguinte, que não foram baixados. O registro tem uma tentativa `sem_arquivo`, mas outra tentativa do mesmo link deu certo. 15 chaves não têm press-release baixado, e 55 documentos não têm protocolo na lista. Ter arquivo não garante que o documento sirva para a regra.
- O estrato não aparece nos arquivos do leitor. Ele é exigido só na coleta final.
- **O pacote não tem reservas.** Se uma reserva for chamada, será preciso outro pacote.

Hashes: `lotes.csv` = `f2064501...d147b6`; `documentos_por_exercicio.csv` = `c3b2b0ba...3e13e1d`. Para refazer os arquivos: `$PY populacao_holdings.py <raiz do repositório>` e `$PY ../pacote_leitor/gerar_pacote.py`.

### Testes

- **Autoteste: 711 de 711**, com código 0 e o Poppler 25.07.0: 489 gerais, 93 de A, B, D e do pacote, e 129 da ponderação (antes, 91). Eram 580. Além dos casos sintéticos, ele confere a forma, as chaves e os hashes de arquivos reais, sem valores.
- **Expectativas antigas que mudaram:** em d4, os dois rótulos que citam a CVM voltaram a usar `conciliacao`. Em P9, dois casos passaram de "recusada" para "aceita" (A7). Nos pesos, o setor dos casos sintéticos agora vem do FCA. O caso em que o W2 sem holdings ficava em aberto virou os casos de D2, e os casos da opção de fonte viraram casos de D1.
- **Contas de D2 feitas à mão:** estratos inteiros, com média 2,12/77, percentis, n efetivo e intervalo; nível que divide o estrato, com 0,36/17; reserva que é holding, com 1,16/77; célula sem cobertura; célula só com holdings; e base com linhas sem setor. Nos dois primeiros, a base com holdings daria 2,8% e 3,6%, então o teste separa as duas contas.
- **Uma regra desligada por vez, na cópia `_temporarios/abd_mutantes/`:** 55 alterações e uma cópia sem alteração, que passou em 711. **Todas as 55 tiveram ao menos uma falha com nome.** São 37 no código (A3 10, A7 1, D1 3, D2 15 e pacote 8) e 18 no contrato. As saídas estão em `abd_mutantes_1.txt`, `_2.txt` e `_3.txt`.
  - **As 18 do contrato só tiram a marca de cada regra.** O teste procura a marca e não prova que o texto está certo.
  - Duas param antes do fim, depois de 10 falhas (estados de A3) e 3 falhas (fonte de D1). O resto dos testes delas não rodou.
  - **Na primeira rodada, três alterações paravam o autoteste sem nenhuma falha com nome:** estados de A3, arquivo obrigatório de D2 e lotes sem espalhar. Nas duas primeiras, os testes de A, B e D passaram a rodar antes dos pesos, e um erro do Python numa recusa passou a contar como falha. Na terceira, a alteração também desliga a trava interna do sorteio. Juntei ainda uma conferência de `contagens.csv` e repeti as 37 do código. As 18 do contrato rodaram só depois dessa mudança.
- **Antes e depois (`_temporarios/abd_comparar.py`):** em 40.000 linhas sintéticas aleatórias, 3.087 eram recusadas e agora são aceitas: 2.877 por A3, 110 por A7 e 100 pelas duas. **Nenhuma mensagem antiga sumiu por outro motivo, e as mensagens novas são só de A3.** Nenhuma linha aceita como `lido` ficou sem valor. Nenhuma linha aceita passou a ser recusada. As contagens dependem do meu sorteio.
- **Saídas sem pesos:** em cinco coletas sintéticas, os códigos e os arquivos são os mesmos, exceto `contagens.csv`. Sem as linhas novas `campo_sem_valor`, ele tem as mesmas linhas.
- **Entrada real, sem medir:** `preparar()` aceitou os 100 titulares, as 33 reservas e os 10 hashes. Pelo FCA, há 25 titulares e 5 reservas holdings. O W2 sem holdings não pode ser calculado, por causa das 10 linhas. Os níveis vieram de `../pesos_conferencia/`, e não de `amostra.csv`. Ainda falta testar a entrada com as colunas reais desse arquivo.
- **Linha de comando:** a medição sintética sem pesos deu código 0. Com os pesos reais e a amostra sintética, parou com código 1. Com `--setor`, deu código 2. A ponderação completa só foi testada chamando a função.
- **Comandos do leitor:** `localizar.py` e `pdftoppm` terminaram com código 0 num PDF sintético. O `pdftoppm` avisou que faltam as fontes Symbol e ArialUnicode. Não os testei em PDF real.

### O que falta

- **Outra pessoa ou agente precisa conferir** o contrato e os programas com casos próprios. Também falta reaplicar as regras ao piloto. A reescrita do contrato precisa ser comparada regra por regra.
- Os testes foram escritos por quem mudou o código. A marca de uma regra no contrato não prova que o texto dela está certo.
- **Desvios e temporários:** fiz uma correção de espaço em `ponderar.py` com `sed`, e não com a ferramenta de edição. A ferramenta salvou sozinha uma leitura longa (notas da conferência e do piloto) na pasta da sessão, em `.claude/projects`. Não gravei mais nada fora de `ferramentas/` e `pacote_leitor/`. Alguns comandos só de leitura usaram o limite padrão da ferramenta (120 s), acima dos 110 s pedidos, mas terminaram logo. Os scripts Python tiveram limite de 110 s ou menos e rodaram um por vez. Meus temporários são os `abd_*` em `_temporarios/`. Nada foi apagado, exceto pastas sintéticas que os próprios testes refazem.

### Perguntas que podem mudar valor, falta, referência ou peso

**Respondidas em 29/11/2026:** 1 por F8, 2 por F2, 3 por F3, 4 por F4 e 5 por F5. A tabela fica como registro.

| Nº | Pergunta | Até a resposta |
|---|---|---|
| 1 | **D2:** o que fazer com as 10 linhas da base sem setor do FCA na data? | D2: contadas à parte, e o W2 sem holdings não é calculado |
| 2 | **A2 e passo 1:** se o release tem EBITDA, mas nenhum valor com prova, a regra vale também na escolha entre documentos ou entre versões do mesmo dia? Isto é, a busca passa para outra versão ou para as demonstrações financeiras que tenham prova? | Não. O release tem EBITDA, então é falta, e nada é completado com outra fonte (passos 1 e 8) |
| 3 | **A3:** se a dúvida em um só campo é outra (número ilegível ou período não identificado), o outro campo continua? A3 só define `conflito` e `sem_prova`, e este último só para unidade ou escopo | Passo 8: a linha toda é falta |
| 4 | **A3:** se os dois campos têm problemas diferentes (por exemplo, conflito no `cvm` e falta de unidade no ajustado), qual motivo a falta recebe? Só muda a contagem e o peso por motivo | Sem regra: o formato só resolve motivos diferentes entre documentos. As leituras podem divergir no motivo, mas a linha é falta de qualquer jeito |
| 5 | **A6:** "linha de ajuste" é qualquer linha que iria em `outros_*` ou só um ajuste? Numa tabela que começa na receita, as linhas de receita e custo também não são das quatro. Isso pode mudar a referência de `cvm` para `cvm_sem_prova` | Qualquer linha que iria em `outros_*`, como antes |

## Últimas decisões (F1 a F8), 29/11/2026

O Heitor aprovou F1 a F8 (`../DUVIDAS_FINAIS.md`) antes de abrir titulares. A versão anterior está em `../versoes/antes_F/`. **Nenhum titular foi aberto, nada foi medido, e ninguém conferiu estas mudanças de forma independente.** Esta etapa não reaplicou F6 e F7 à Even e à CBA.

### Contrato

São edições pontuais no `FORMATO_COLETA.md`, com a marca "DECIDIDO PELO PESQUISADOR (29/11/2026, F1 a F8)". As quatro restaurações continuam.

| Regra | O que mudou no texto |
|---|---|
| F1 | o passo 1 tem duas etapas para cada tipo. Primeiro, 31/12. Outra data só entra se não houver nenhum desse tipo em 31/12, e o próprio documento precisa provar o período. Saiu "com a mesma referência" |
| F2 | saiu a frase "Um release com EBITDA sem prova ainda tem EBITDA". A2, A3, o passo 8 e "Sem prova" agora apontam para F2 |
| F3 | saiu "Outra dúvida segue o passo 8". Mudaram também a tabela de A3, "Números" e os motivos de falta |
| F4 | nova, depois dos motivos. Entre documentos, continua valendo o motivo do último lido |
| F5 | saiu "conta a linha que iria em `outros_*`". F5 só define a linha de ajuste de A6 |
| F6 | nova, depois de A1. O fim de A1 também aceita F6 |
| F7 | nova, no passo 2, e citada em A1 |
| F8 | não é regra de leitura. `ponderar.py` e o item 6 de `REGRA_PONDERACAO.md` já seguem F8: o W2 sem holdings sai como `nao_calculado`, com o motivo e o número de linhas, e os outros resultados continuam. Os testes de D2 cobrem isso, e nada foi editado |

### Programa e pacote

- **`medir_erro.py`, `rotulos.py`, `localizar.py` e `ponderar.py` não mudaram.** Para F3, o programa já aceitava `sem_prova` com qualquer motivo em `observacao`. Os casos novos confirmam isso.
- **`gerar_pacote.py` (F1):**
  - `documentos_por_exercicio.csv` agora só tem os **221** documentos com arquivo. Os outros **97** candidatos foram para `candidatos_sem_arquivo.csv`, que não tem arquivo, sha256 nem caminho. `ordem_na_lista` não mudou e, por isso, pula números.
  - A situação passou de `nao_baixado_trimestre_seguinte` para `nao_baixado_referencia_a_partir_de_31_03`. O nome antigo dizia algo que o filtro não sabe: ele só olha a data, e há boletins e assuntos vazios entre os 97.
  - Se `lotes.csv` já existe, o script só o compara com o sorteio e para se for diferente. **O arquivo não foi regravado e é igual ao de `antes_F`, byte a byte.**
- **O leitor recebe o que F1 pede:** tipo, referência, entrega, assunto, ordem e caminho. Idioma e período só são conferidos no PDF. As 318 entregas estão entre 01/01 e 30/06 do ano seguinte.
- **Hashes:** `lotes.csv` = `f2064501...d147b6`; `documentos_por_exercicio.csv` = `7bd0bc48...6d218d`; `candidatos_sem_arquivo.csv` = `9d93cb34...e438bd`. Os bytes dos 221 PDFs foram lidos de novo, pelo caminho do registro, e batem. A pasta não foi listada.

### O filtro do download deixou algum documento anual de fora?

Usei só metadados (`_temporarios/f_metadados.py` e `f_metadados2.py`). **Não baixei nada.**

- O filtro só pula press-release. São 97 nos titulares e 34 nas reservas. Nenhuma demonstração foi pulada.
- Nenhum dos 131 tem no assunto 4T, 4Q, "quarto", "anual", "annual" ou o ano do exercício.
- Em 21 deles, a minha busca não achou 1º trimestre no assunto. **Em 15, há release do mesmo exercício em 31/12. Por isso, F1 não chega a eles** (se a pergunta 1 mudar, é preciso conferir esses 15 de novo). Os outros seis são da BR_CVM_018724/2021 (lote 5), que não tem release em 31/12. Dois se chamam "Boletim Quinzenal Bradespar" e não servem. **Os quatro sem assunto não podem ser excluídos só pelos metadados:**

| Referência | Entrega | Protocolo |
|---|---|---|
| 2022-03-31 | 2022-04-01 | 018724IPE310320220104465208-33 |
| 2022-04-18 | 2022-04-19 | 018724IPE180420220104467010-04 |
| 2022-05-31 | 2022-06-01 | 018724IPE310520220104471308-06 |
| 2022-06-14 | 2022-06-15 | 018724IPE140620220104472708-53 |

As datas continuam a série quinzenal dos boletins com nome. É um indício de que também sejam boletins, **mas não prova**. Se a decisão for baixá-los, o pacote terá de ser refeito. Os lotes não mudam.

### Testes

- **Autoteste: 727 de 727**, com código 0 e o Poppler 25.07.0: 489 gerais, 109 de A, B, D, F e do pacote, e 129 da ponderação. Eram 711. São 16 casos novos: 6 de F3, 7 do pacote (3 de separação, 3 de lotes fixos e 1 com os arquivos reais) e 3 do contrato.
- **Expectativa antiga que mudou:** só o nome da situação no caso dos documentos na ordem da lista. O teste de nomes de estrato agora também lê o CSV novo, e o teste dos arquivos reais compara as duas listas com `documentos_candidatos.csv`.
- **Uma alteração por vez, na cópia `_temporarios/f_mutantes/` (saída em `f_mutantes_1.txt`):** são 21 alterações, e todas tiveram ao menos uma falha com nome. Nenhuma parou o teste antes do fim. A cópia sem alteração passou em 727. São 7 no pacote, 2 no programa para F3, 7 marcas e 5 trechos das restaurações.
- **Limites:** as duas alterações de F3 **criam** uma recusa na cópia, porque o programa não tem uma regra de F3 para desligar. As 12 do contrato só tiram um trecho e não provam que o texto está certo. F1, F2 e F4 a F7 dependem da página, e nenhum teste confere a leitura. Escrevi os testes junto com as mudanças. Não repeti as 55 alterações da etapa anterior.

### Perguntas abertas

**Respondidas em 29/11/2026:** 1 por G1, 2 por G2 (e G5 para o motivo) e 3 por G3. A tabela fica como registro, e a coluna da direita não vale mais nas perguntas 2 e 3.

| Nº | Pergunta | Até a resposta |
|---|---|---|
| 1 | **F1:** um documento com referência em 31/12 também precisa provar o período na capa ou no título? "O documento serve se ele próprio mostrar" pode valer para todos ou só para os de outra data. Uma demonstração sem capa pode não mostrar o período nesses lugares | Não. Ele entra pela referência, como antes. Boletim e outro trimestre não servem |
| 2 | **Passo 1 e F2:** se o release só tem EBITDA do trimestre, só individual, só de negócio, subsidiária ou segmento (F7), ou só margem, a busca passa às demonstrações? F2 só trata de unidade e escopo sem prova | Não. O texto só manda passar quando não há EBITDA ou em F2. Nos outros casos, é falta. F7 não diz o motivo quando só há EBITDA de negócio: sem regra, é `outro` |
| 3 | **F3 e conciliação:** se uma das quatro linhas tem número que o programa recusa, como "- 12,3" com espaço, a conciliação fica vazia e o valor continua, ou a linha toda é falta? F3 fala em "campo", e em A3 os campos são o `cvm` e o ajustado | Falta `valor_ilegivel`, como "Números" já dizia |

### Dúvidas só de redação ou pouco prováveis nos titulares

- **Etapas de F1:** "na mesma etapa", na regra do idioma, é como escrevi a ordem de F1. Nos titulares, nenhuma chave com release em 31/12 tem outro release que os metadados indiquem como anual. Por isso, também não aparece o caso de um 31/12 que não sirva (boletim, por exemplo) e impeça a segunda etapa.
- **F2 (respondida por G2, e a frase saiu):** a frase "se algum valor do release tiver unidade e escopo provados, F2 não se aplica" era a leitura literal. O texto não trata do valor do trimestre com prova ao lado do anual sem prova.
- **F3:** se o ajustado escolhido por P3 for ilegível, o campo fica vazio, e não se passa a outro rótulo. Se o mesmo rótulo aparecer legível em outra página do documento, a dúvida tem resposta. F3 não cita P1, o passo 5 nem as descontinuadas. Escrevi que eles não mudam.
- **F4:** não diz qual motivo usar quando um só valor não tem unidade nem escopo provados. Isso só muda a contagem e o peso dos motivos, e não o valor nem a falta.
- **Coordenador:** não use `--parcial` antes do fim da coleta. Isso quebra a leitura cega.

### Desvios

- Uma saída longa foi salva automaticamente pela ferramenta. A da nota de `conferencia_abd` e do autoteste foi salva na pasta da sessão, em `.claude/projects`. Não escrevi mais nada fora de `ferramentas/` e `pacote_leitor/`.
- Alguns comandos só de leitura usaram o limite padrão da ferramenta (120 s) e terminaram logo. Os scripts Python rodaram um por vez, com `timeout 110`.
- Os metadados das reservas vêm de `documentos_candidatos.csv`, que também tem o estrato. Não mostrei essa coluna.
- Temporários: `_temporarios/f_*`. Apaguei só um arquivo vazio que eu tinha criado (`f_mutantes.txt`) e as pastas sintéticas que os testes refazem.

## Regra de desempate e decisões G1 a G7, 29/11/2026

O Heitor aprovou G1 a G7 (`../DUVIDAS_G.md`) antes de abrir titulares. A versão anterior está em `../versoes/antes_G/`. **Nesta etapa, não abri nenhum PDF, nada foi medido, e ninguém conferiu estas edições de forma independente.** Também não conferi a mudança do `2_baixar.py`, que fica para o conferente.

### Contrato e instruções do leitor

São 34 trocas no `FORMATO_COLETA.md` e 7 no `LEIA_ME_LEITOR.md`, feitas por `_temporarios/g_editar.py` a partir de `antes_G`. O script só grava se cada trecho antigo aparecer exatamente uma vez. As marcas de G1 a G7 aparecem uma vez cada.

| Regra | O que mudou no texto |
|---|---|
| G1 | a referência em 31/12 basta, a menos que o próprio documento mostre outro período. Nesse caso, ele sai como se não existisse e não impede a segunda etapa |
| G2 | saiu a frase de F2 sobre qualquer valor provado do release. Mudaram também A2, A3, F3, os passos 1, 2, 3 e 8 e "Sem prova" |
| G3 | saiu a falta `valor_ilegivel` para número da conciliação. A conciliação fica vazia, e o EBITDA continua |
| G4 e G6 | F6 agora diz que o título **sozinho** não prova e que só conta o que se refere ao EBITDA usado. G4 mantém P5 e A4 |
| G5 | saíram "no mesmo documento" (F4) e a regra geral do último documento lido. Essa regra só continua quando nenhum documento lido tem EBITDA, caso que G5 não trata (por exemplo, quando o último é um PDF ilegível) |
| G7 | nova, depois do passo 8, com uma tabela que diz quando a linha é falta. A linha que manda o leitor ao passo 8 em caso novo agora manda a G7, sem parar. A única ordem de parar que continua é a do sha256 diferente, que não é dúvida de leitura |

**O que escrevi para aplicar as regras e não está, com essas palavras, no texto aprovado.** O conferente precisa olhar estes pontos:

1. **G1:** o período é o do documento, e não o de uma coluna comparativa. Sem isso, quase todo documento anual poderia sair. O leitor também anota o documento que saiu.
2. **G2, conflito ou número ilegível:** um valor que cumpre as condições de G2 (escopo, doze meses e unidade) e tem um desses problemas impede a busca. É o que a frase antiga de F2 fazia, e as condições de G2 não falam desses problemas.
3. **G2, valor fora dos dois campos** (passo 5, descontinuadas ou dúvida de G7): se ele cumpre essas condições, a busca também não segue. O passo 5 diz falta, e G2 fala em valor `cvm` ou ajustado. Usei a opção mais exigente de G7. Se a linha virar falta, o leitor anota `G7:`, e o caso vai para a lista do comparador.
4. **G5:** vale também para o EBITDA que não serve por G2, inclusive só margem. Se os dois tipos de documento tiverem EBITDA que não serve, F4 vale para os dois juntos, e a ordem de leitura vem antes de página e linha. O motivo `outro` agora cita só EBITDA de negócio, subsidiária ou segmento. Isso só muda os motivos.
5. **G3:** `rotulo_sem_qualificador` é usado quando a declaração não serve. A6 vale também quando a conciliação fica vazia por G3.
6. **G7:** a tabela separa cinco casos:
   - **Só a norma ou a prova:** o valor fica. Se a outra prova servir sem dúvida, ela vale.
   - **Prova da unidade ou do escopo:** o valor não concorre (A2).
   - **Outro ponto de um só campo:** o valor sai, e o outro campo continua.
   - **Qual documento usar, se ele serve ou se a busca segue:** a linha toda é falta.
   - **O que não muda valor, campo, documento nem prova:** não tira o valor. Se só houver ajustado do trimestre ou de segmento e o `cvm` tiver valor, o estado é `sem_prova`, e não `nao`. Isso só muda a contagem.

### Programa e pacote

- **Nenhum programa mudou, nem os autotestes.** Os 11 `.py` e os 6 arquivos de dados desta pasta, os três CSVs do pacote e o `gerar_pacote.py` são iguais aos de `antes_G`, byte a byte. O `medir_erro.py` já aceita os preenchimentos de G3 e G7, então não havia regra nova para desligar numa cópia.
- **`_temporarios/g_programa.py`:** 36 casos sintéticos, que só chamam `validar()`. **Todos deram o resultado esperado.** Conciliação vazia é aceita com `rotulo_sem_qualificador` e com `declarado` que serve. `- 12,3` copiado em qualquer uma das cinco parcelas continua recusado. Também continuam recusados conciliação em parte vazia, `conciliacao` sem a conta, `declarado` sem declaração e `lido` sem nenhum valor. Para G7, o programa aceita `rotulo_sem_qualificador` mesmo com a conta fechada, um campo fora e o outro com valor, e os 13 motivos de falta com `G7:` em `observacao`. **Ele não confere o código `G7:` nem a dúvida.** O comparador precisa procurar o código.
- **Pacote (`_temporarios/g_pacote.py`, só metadados):** 225 documentos com arquivo (112 releases e 113 demonstrações), 93 candidatos sem arquivo e 100 exercícios em `lotes.csv`. Os quatro releases sem assunto de `DUVIDAS_G.md` estão em `documentos_por_exercicio.csv`. Ao todo, são 10 releases com arquivo e sem assunto. Outros 3 candidatos sem assunto continuam sem arquivo. O `LEIA_ME_LEITOR.md` traz os números 225 e 93 e avisa sobre os quatro, sem citar companhia nem estrato.
- **Nesta etapa, não reli os bytes dos 225 PDFs.**
- **O formato ainda diz, no passo 1, que o release do trimestre seguinte "nem foi baixado".** Não mudei essa frase. Os quatro releases novos têm referência a partir de 31/03, e só o PDF mostra o que são. F1 e o `LEIA_ME_LEITOR.md` mandam conferir o período e se é boletim.

### Testes

- **Autoteste completo: 727 de 727**, com código 0 e o Poppler 25.07.0: 489 gerais, 109 de A, B, D, F e do pacote, e 129 da ponderação. É o mesmo total de antes, porque nenhum teste entrou ou saiu. Rodei depois das edições e de novo com o texto final. A saída da última rodada está em `_temporarios/g_saida_autoteste.txt`.
- **Limites:** o autoteste confere as marcas de A, B, F, P e Q, mas não as de G. Só o `g_editar.py` confere que cada marca de G aparece uma vez. Nada disso prova que o texto está certo. G1, G2 e G4 a G6 dependem da página. Escrevi as edições e os casos sintéticos.

### O que falta

- Um conferente independente precisa comparar as edições frase por frase, sobretudo os seis pontos acima, e conferir o `2_baixar.py`.
- Não reapliquei G1 a G7 ao piloto, porque isso exige abrir PDFs.

### Desvios

- Duas saídas longas (esta nota, e o autoteste com a nota da conferência) foram salvas automaticamente pela ferramenta na pasta da sessão, em `.claude/projects`. Não escrevi mais nada fora de `ferramentas/` e `pacote_leitor/`. No pacote, só mudei o `LEIA_ME_LEITOR.md`.
- Cada script Python rodou com `timeout 110`, um por vez. A exceção foi uma consulta de uma linha, que leu só os nomes de estrato de `chaves.csv`, sem mostrá-los, para procurá-los nos textos do leitor (nenhum aparece). Ela não teve `timeout`. Na ferramenta, o limite desses comandos foi de 115 ou 118 s, e todos terminaram antes. Alguns comandos só de leitura usaram o limite padrão de 120 s e terminaram logo.
- `g_pacote.py` mostrou na tela o lote, a companhia e o exercício dos releases sem assunto. Esses dados já estão nos arquivos do leitor. Ele não lê o estrato.
- Temporários: `_temporarios/g_*`. Fora as pastas sintéticas que o autoteste refaz, não apaguei nada.

## Decisões depois do lote 1 (D01 a D14), 29/11/2026

O Heitor aprovou D01 a D14 e os ajustes de preenchimento (`../DECISOES_LOTE_1.md`) depois da leitura do lote 1 e antes de medir. A versão anterior está em `../versoes/antes_D/`. **Nesta etapa, não abri nenhum PDF real nem as leituras do lote 1, nada foi medido, e ninguém conferiu estas edições de forma independente.**

### Contrato e instruções do leitor

São 43 trocas no `FORMATO_COLETA.md` e 11 no `LEIA_ME_LEITOR.md`, feitas por `_temporarios/d_editar.py` a partir de `antes_D`. O script só grava se cada trecho antigo aparecer exatamente uma vez. Cada regra tem a marca "DECIDIDO PELO PESQUISADOR (29/11/2026, D01 a D14)" uma vez, e os ajustes de preenchimento também. As trocas que só ajustam ou citam outra regra trazem o número da decisão, sem repetir a marca.

| Regra | Onde está a regra | O que mais mudou |
|---|---|---|
| D01 | fim de "Como ler a unidade" | motivos de falta |
| D02 | passo 5 | passo 5, P3, P1 e P8 agora citam D02. P2 e B3 não mudaram de texto |
| D03 | depois de D08, na seção da unidade e do escopo | passo 5, P1, P3, P5, A1, P8 e motivos de falta. O item de A4 não mudou: D03 diz o que fazer com a tabela comparada |
| D04 | depois de A4 | motivos de falta |
| D05 | depois de A2 | linha 2 de G7 |
| D06 | `coluna_literal` | "Conciliação" e o programa |
| D07 | passo 2 | começo do passo 2, escopo de P5, fim de A1 e motivos de falta |
| D08 | depois de A1 | escopo de P5, A1 e motivos de falta |
| D09 | passo 7 | começo do passo 7 e linha 3 de G7 |
| D10 | passo 4 | P3, passo 7, linha 3 de G7 e segundo item de A4 |
| D11 | depois dos motivos de falta | `sem_ebitda`, `so_margem` (saiu "ou múltiplo") e G5 |
| D12 | linha 5 de G7 | a tabela, as notas do problema em um só campo e `ajustado_presenca` |
| D13 | depois da regra do rótulo misturado, com um item sobre o programa | A5, A7, `conciliacao` na tabela de provas, linha 1 de G7 e a regra do rótulo misturado |
| D14 | depois de D11 | nada |
| Preenchimento | "Arquivo" | a regra dos campos `_literal` e `_impresso`, "Como registrar" e a introdução de G7 |

O cabeçalho diz quando as regras foram aprovadas e que D01 a D14 são as mais novas. O item 5 de "O programa faz triagem" separa o que o programa confere.

No `LEIA_ME_LEITOR.md`, a tarefa diz quantos exercícios e qual `ordem_no_lote` cada leitor lê, e `leitura.csv` tem uma linha para cada um. Também entraram D06, a busca de D13, D12, D14, os ajustes de preenchimento e o dever de marcar `G7:` ou citar a regra. Testei a busca de D13 só no PDF sintético, e ela mostrou as páginas certas.

### O que escrevi e não está, com essas palavras, no texto aprovado

**O conferente precisa olhar estes pontos, sobretudo os que podem mudar um valor, um campo ou uma prova.**

1. **D02:** o valor vai para `ajustado_*`, também para P3. As exceções de P2 e B3 continuam só para o título da seção e o da tabela, e não para o texto de D02.
2. **D03:** a indicação conta como contexto. Se o escopo estiver impresso junto ao valor, D03 não se aplica. Se a exceção atingir o número, outra prova ainda pode servir. A dúvida sobre isso segue a linha 2 de G7.
3. **D04:** a comparação direta vale também para o escopo, porque o texto aprovado fala de P5 e A4. A dúvida só falava da unidade.
4. **D05:** "nem cria conflito" vale nos dois campos. A linha 2 também vale para o escopo, e a ocorrência não entra nas combinações da linha 3.
5. **D06:** o valor é o `cvm` ou, sem ele, o ajustado, porque `coluna_literal` já seguia essa regra. O texto exato pode vir no meio da `observacao`.
6. **D08:** a frase de A1 continua a bastar nas condições de A1, mesmo que não cubra a parte do EBITDA. Só a citação ao falar de outro assunto deixa de valer. Há dois casos que seguem a linha 2 de G7: não saber que parte a frase cobre e não saber se uma indicação de outro escopo se refere a esse EBITDA.
7. **D09 só vale no `cvm`**, porque a dúvida aprovada é sobre rótulos `cvm`. No ajustado, vale P3, e as palavras da lista contam no tamanho. **O pedido desta etapa falava da linha 3 de G7 sem separar os campos. No ajustado, ela só usa D10.** Se só as palavras da lista mudarem e os valores forem diferentes além do arredondamento, há conflito no `cvm`. Uma preposição que sobra continua a diferenciar o rótulo. D09 não vale em P5 e A4.
8. **D09 e D10:** a pontuação que só envolve ou separa o item ignorado sai junto. Sem isso, "EBITDA (R$ mil)" viraria "EBITDA ()".
9. **D10:** a unidade do rótulo continua valendo para ler o valor e ver se há outra escala. B5 não está na lista aprovada e segue a linha 5 de G7.
10. **D11:** só um múltiplo, sem número de EBITDA nem margem em número, dá `sem_ebitda`. Antes, era `so_margem`. Em G5, D14 e nos motivos, "ter EBITDA" é trazer um número de EBITDA, LAJIDA ou margem. Isso só muda o motivo e o documento registrado.
11. **D12:** o ajustado só de segmento também fica sem `G7:`, porque a mesma linha já responde.
12. **D13:**
    - vale para cada uma das quatro linhas. A busca só é exigida antes de usar `conciliacao`;
    - se a mistura estiver em outro ponto do documento, `declarado` ainda pode valer. Se estiver no rótulo da própria conta, vale a regra anterior: só "ex-X" e "mais-valia" permitem `declarado`;
    - **os campos da conta continuam preenchidos, e `conciliacao_fecha` pode ser `sim`,** porque o programa recusa outro resultado. O leitor anota "D13:";
    - o comando de busca no texto e a imagem das páginas sem texto ou com texto suspeito são orientação minha para o leitor.
13. **D07:** se os dois fatos não estiverem no documento do valor, o escopo não está provado por D07. A dúvida sobre um deles segue a linha 2 de G7. O registro "D07, escopo: p. Y" também é meu e fica fora da ordem aprovada.
14. **Preenchimento:** o "R$" sai também em `ajustes_literal`, só com o espaço depois dele, e o "R$" do rótulo continua. A versão é a do documento registrado na linha. A ordem do escopo não decide D03.

### Pontos que ficaram em aberto

Nos quatro primeiros, o contrato já manda usar G7. Nos outros, ficou o texto aprovado, e G7 vale se houver dúvida.

1. **D02:** um texto sobre base ajustada, sem vínculo expresso, mas que também não é sobre outra medida. Pela primeira frase, ele não conta. Pela última, vai para G7 se não der para saber se ele vale para o número. Também não está dito se outros termos, como "pro forma", são "base ajustada ou gerencial".
2. **D03:** outra prova do escopo, sem a indicação, também serve. Ou a indicação está no cabeçalho ou na tabela comparada, e não em uma frase. As duas situações vão para a linha 3 de G7 se D02 não decidir.
3. **D13:** o número só bate sem contar o sinal, a unidade ou o arredondamento, ou só bate com a soma das partes. Se a descrição for misturada, vai para a linha 1 de G7. **O caso do sinal pode ser comum, porque a DRE costuma imprimir a despesa com sinal negativo.**
4. **D08:** "nada indicar outro escopo" não diz se conta uma indicação sobre outra tabela ou outro número. Se não der para saber se ela se refere ao EBITDA, vai para a linha 2 de G7. Se ela for claramente de outra tabela, dois leitores ainda podem ler diferente.
5. **"Mais casas" (D09 e passo 7):** não está dito se são as casas impressas ou a precisão em R$ quando as unidades são diferentes ("R$ 1,23 bilhão" e "R$ 1.234 milhões"). O passo 7 já tinha esse ponto. **Não mandei usar G7 no texto, porque isso também mudaria o passo 7 e poderia esvaziar muitos campos. É melhor decidir antes da coleta.**
6. **D01:** o que basta para dizer que o documento contradiz a unidade. A dúvida sobre a prova da unidade segue a linha 2 de G7.
7. **D07:** uma citação de demonstrações consolidadas que não seja uma cláusula de contrato. Não está dito se ela indica consolidado "para os dados do exercício".
8. **D11:** o documento só traz número de EBITDA de meta ou de outro exercício. Pelo texto, não é `sem_ebitda`. Sem outro motivo, é `outro`.
9. **D14:** que documento registrar quando a falta vem da linha 4 de G7 ou quando o último documento não pôde ser lido. Isso só muda o registro.
10. **Preenchimento:** quando usar P5 ou A1 para a frase de escopo, e que texto copiar na unidade de "R$ 12 milhões" ("milhões" ou "R$ milhões"). O programa lê os dois como milhões.

### Programa

- **`medir_erro.py`, só D06:** a constante `TEXTO_CORRIDO` e uma condição em `validar()`. Em linha lida, `coluna_literal` vazia só é aceita com `D06: texto corrido` em `observacao`, com maiúsculas, espaços e pontuação iguais. As outras recusas não mudaram. O programa não vê se o valor está mesmo em texto corrido.
- **`rotulos.py` e `localizar.py` não mudaram.** Eles não comparam rótulos. A sigla e o validador já aceitam os rótulos de D09 e D10, e EBITDAR continua fora. O asterisco não vai para `marca_de_nota`, que só pega algarismo, e o leitor precisa vê-lo na página.
- **Recusa que continua:** com `declarado` só pelo rótulo, o programa recusa algumas palavras que D09 ignora, como "anual", "do exercício" e "12M98". D09 trata da comparação de rótulos, e não da declaração. Nenhuma regra pede para afrouxar isso.
- Os outros `.py`, menos `autoteste_abd.py`, não mudaram, nem os CSVs e o `gerar_pacote.py` do pacote.

### Testes

- **Autoteste completo: 838 de 838**, com código 0 e o Poppler 25.07.0: 489 gerais, 220 de A, B, D e do pacote (com F e D01 a D14) e 129 da ponderação. Eram 727. Os 111 casos novos estão no `autoteste_abd.py`: 84 de D06 no programa, 12 de D09 a D11, 2 de D13, 9 de preenchimento e 4 do contrato e das instruções. A saída está em `_temporarios/d_saida_autoteste.txt`.
- **Testes antigos:** os três arquivos de `antes_D` passaram em 727 de 727 com o programa e os textos novos, em uma cópia. Nenhuma expectativa antiga mudou. Depois disso, mudei só cinco trechos do contrato, e não repeti essa rodada. O autoteste novo e as alterações abaixo rodaram com o texto final.
- **Com D06 desligada, em uma cópia em `_temporarios/d_mutantes/`, 15 casos falham.** São os que dependem da coluna vazia ser aceita. Os casos que exigem a recusa continuam passando com a regra desligada. Por isso, testei também sete versões mais frouxas, mais rígidas ou erradas:

| Versão do programa | Falhas |
|---|---:|
| sem alteração | 0 |
| D06 desligada | 15 |
| aceita sempre a coluna vazia | 64 |
| aceita com qualquer `observacao` | 11 |
| não diferencia maiúsculas | 2 |
| aceita só "texto corrido" | 6 |
| só aceita se a `observacao` inteira for o texto | 2 |
| o texto libera também outras colunas | 4 |
| procura o texto em qualquer campo | 51 |

- Nenhuma alteração parou o teste antes do fim. A saída está em `_temporarios/d_mutantes_1.txt`.
- **Limites:** os casos de D09 a D11, de D13 e de preenchimento só mostram o que o programa já fazia, e não há mudança para desligar. Os do contrato só procuram marcas e trechos, e não provam que o texto está certo. O autoteste ainda não confere as marcas de G. Escrevi as edições e os testes.

### O que falta

- Um conferente independente precisa comparar as edições com o texto aprovado, frase por frase.
- As páginas do lote 1 afetadas pelas regras precisam ser relidas, em duas leituras separadas. Não fiz isso.
- Os pontos em aberto que podem mudar um valor ou uma prova precisam de resposta antes do medidor. "Mais casas" e o sinal de D13 podem aparecer em muitos exercícios.

### Desvios

- A leitura do `autoteste_abd.py` e de dois scripts temporários gerou uma saída longa. A ferramenta a salvou automaticamente na pasta da sessão, em `.claude/projects`. Não escrevi mais nada fora de `ferramentas/` e do `LEIA_ME_LEITOR.md`.
- A primeira rodada do autoteste novo parou em um caso meu que trocava `situacao`. Esse campo tem a própria recusa, e a linha nem chega à conferência da coluna. Tirei esse campo do caso. O programa não mudou por causa disso.
- Corrigi `d_editar.py` e `d_editar_testes.py` com `sed`, sem barra invertida no texto gravado. Depois corrigi `d_editar.py` de novo, com `d_ajustar.py`. Os scripts foram criados com Write. `d_awk.txt`, um texto sintético curto, foi criado com `printf`.
- Os scripts Python rodaram um por vez, com `timeout` de até 110 s. Os comandos com mais de um script tiveram limites da ferramenta entre 110 e 118 s, e todos terminaram antes de 110 s. Alguns comandos só de leitura usaram o limite padrão de 120 s e terminaram logo.
- `d_mutantes.py` copiou `inclusao_por_estrato.csv` e `documentos_candidatos.csv` para a pasta temporária, como o `f_mutantes.py`, porque o autoteste os lê. Não mostrei o conteúdo. O autoteste também lê `chaves.csv` e outros arquivos do projeto, mas não `amostra.csv`.
- Li `comparacao/RELATORIO.md` e `duvidas_G7.csv` inteiros, como o pedido permitia. Eles citam companhias e páginas, e não abri mais nada do lote. Nenhum exemplo do contrato cita companhia do lote.
- Temporários: `_temporarios/d_*`. Só apaguei as pastas sintéticas que o autoteste refaz.
