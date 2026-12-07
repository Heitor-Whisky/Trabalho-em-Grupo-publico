# FF3 2.25: resposta à revisão independente do diff 1ba7e10b (07/12/2026)

Todas as mudanças estão em `ff3_v2_25/scripts/comum.py`, `e02_documentos_acoes.py`, `camada_dados/scripts/comum.py` e `v2_06_acoes.py`.

- Os diffs contra a 2.24 estão em `diff_*_revisado.txt`.
- O sha256 dos 259 arquivos .py está em `arvore_py_sha256_v2_25_revisado.csv`.

Os testes foram leves e fora da versão, com os insumos gravados pela 2.24 e o RAD de teste (359 documentos já extraídos). A coleta do RAD continua, e a rodada completa ainda não foi feita.

## A. Correções

### 1. Chaves com nome, registradas no manifesto

Cada regra que ainda não tem decisão do pesquisador fica atrás de uma chave com nome. O valor de cada chave vai ao manifesto: `chaves_v2_25` no e02 e no `registrar` da v2_06. A variável de ambiente `FF3_<CHAVE>` só serve para medir; o valor usado fica no manifesto.

| chave | onde | padrão | medida | ligada × desligada |
|---|---|---|---|---|
| `PORTAO_FRE_CONFIRMADO` | camada | ligada | `camada/cmp_base.txt` | Desligada, 51 séries mudam e a B3 ON a 1% cai de 401 para 395 (PN: 139 → 137) |
| `REGRA_A_DUAS_PASSADAS` | e02 | ligada | `e02/log_uma_passada.txt`, `e02/evidencia_base_x_uma_passada.csv` | Em uma passada, os descartes (a) sobem de 41 para 90 e 66 documentos mudam de evidência, em 4 companhias (TecBlu 52, 011258 10, 021008 2, 025879 2) |
| `RAD_NA_PRINCIPAL` | e02 | **desligada** | `e02/log_principal*.txt`, `e02/evidencia_base_x_principal*.csv` | Desligada, o RAD só entra na contemporânea. Ligada, a principal ganha 714 linhas do RAD |
| `ZERO_REGRA`, `REINICIO_COM_TESTES` | camada | `atual`, ligada | item 7 | |
| `B2_VIZINHO_CONCORDANTE` | e02 | desligada | item 8 | |

Na principal com `RAD_NA_PRINCIPAL` desligada, a JBS de 2011 volta ao normal: os ITRs 11164 e 12967 são usados.

### 2. Regra (a)

- O fator k ficou limitado a 1..3: só ×10, ×100 e ×1000, nos dois sentidos. A classe copiada também ficou limitada a |k| ≤ 3. Nenhum dos 41 descartes tinha |k| > 3, então o conjunto não mudou.
- Fluxo sem data de entrega não conta como conhecido. A tabela de fluxos (D42) já excluía fluxos sem entrega. Agora a condição ficou explícita nos dois pontos da regra (a): sem a data de entrega do ITR, nenhum fluxo conta.
- O registro ganhou as colunas `fator_eventos` e `potencia_so_por_evento`. São 6 descartes em que a potência de 10 vem só do evento, ou seja, sem os eventos entre as duas referências a razão ITR/FRE não seria 10^k:

| companhia | documento | espécie | observação |
|---|---|---|---|
| 011258 | 59131 | ON e PN | explicado abaixo |
| 006815 | 115629 | ON | o e02 tem fator 0,1, mas a camada não tem evento depois de 2015 (fontes de eventos diferentes; a conferir) |
| 025879 | 147939 | ON | grupamento 10:1 de 11/10/2024; o ITR de 31/03/2025 repete o número de antes do grupamento |
| 027707 | 150897 e 152990 | ON | grupamento 50:1 de 29/05/2025; o ITR é o dobro do FRE de antes do grupamento. É coincidência de 0,02 × 2 = 10^-2 e precisa de decisão |

**O caso 011258 (ITR 59131).** A companhia fez um grupamento de 10 ações em 1, com data ex 04/04/2016. O ITR de 31/03/2016 traz 97.437.783 ações, o número certo antes do grupamento. O ITR de 30/06/2016 (59131) repete 97.437.783, mas o grupamento já tinha acontecido. O ITR de 30/09/2016 já traz 9.743.971.

O FRE de comparação (47975, de 2015) é anterior ao grupamento. Por isso a razão bruta ITR/FRE dá 1, e o 10^1 vem só do evento. O descarte está certo: o documento seguinte e o evento confirmam que o 2T16 não foi atualizado. O caso fica listado à parte por causa do mecanismo, não por erro.

### 3. Mecanismo A (RAD)

- **Conferência na partida.** O e02 lê `fontes/recuperacoes_v225/rad_versoes/conferencia_coleta.json`, com o sha256 e o nº de linhas de `lista.csv` e o sha256 de `trechos.csv`. Se o arquivo não existe ou se algum valor difere, a rodada para.
  - Esse arquivo só é gravado no fim da coleta, que é uma tarefa pendente.
  - No teste foi usada `e02/conferencia_coleta_teste.json`.
- **Caminho de teste.** Com `FF3_RAD_VERSOES` definida, os dois arquivos de conferência vêm da pasta de teste, e o caminho e `RAD_VERSOES_TESTE=True` vão ao manifesto.
- **Referência divergente.** Se a referência do XML difere da lista, o documento é tratado como faltante e a rodada para.
- **Documento sem quadro de capital.** FRE sem quadro de capital emitido, ou ITR sem composição, também faz a rodada parar, com a lista em `logs/rad_versoes_sem_quadro_ou_referencia.csv`. A exceção é o documento conferido à mão em `fontes/.../sem_quadro_conferidos.csv` (id_rad, causa).
  - No teste, a parada aconteceu nos dois FREs da Manguinhos (10168 e 10521). Abri os dois trechos: só têm `CodigoTipoCapital 4` (capital autorizado, 05/10/2010). Registrei os dois em `e02/sem_quadro_conferidos_teste.csv`.
  - Para a coleta completa, a lista conferida será montada depois do download.

### 4. Quadro 17.1 e JBS

**Formato antigo.** A ordem de escolha agora é a validada em `ler_amostra_rad.py`: primeiro a autorização mais recente, depois o tipo. Isso muda o valor de 33 linhas em 6 companhias do RAD de teste (`e02/ordem_formato_antigo.csv`).

Conferi cada uma contra o ITR mais próximo. A ordem por data fica mais perto em 13 linhas, a ordem por tipo em 15, e 5 não têm ITR para comparar. **Nenhuma das duas ordens é confiável.** A causa é a mesma da JBS: no formato antigo, a companhia às vezes lança um aumento como linha própria do mesmo tipo de capital. A linha mais recente traz então só o acréscimo, e não o novo total.

**Formato novo.** Cada campo agora vem do mesmo registro: o trecho entre um `<TipoCapital>` e o seguinte. Antes, a expressão regular podia juntar campos de registros vizinhos.

**JBS (trechos 10174, 11563 e 12857).** Abri os três. O `CapitalSocial.xml` tem:
- três linhas de 02/01/2007 (tipos 1, 2 e 3), com 2.567.471.476 ON e R$ 18,08 bi;
- uma quarta linha de tipo 3 (integralizado), autorizada em 14/07/2011, com 493.972.715 ON e R$ 3.477.567.913,60.

Somadas, 2.567.471.476 + 493.972.715 = 3.061.444.191, exatamente o total dos ITRs seguintes. Não é leitura do quadro errado: a companhia lançou o aumento de 2011 como uma linha própria de capital integralizado. Pela regra da autorização mais recente, essa linha de acréscimo é a escolhida. É erro de preenchimento da companhia, e as duas ordens de leitura caem nele.

Possível regra, a decidir: no formato antigo, uma linha mais recente do mesmo tipo com total menor que a anterior, sem redução de capital registrada, é um acréscimo, e o total é a soma. Ainda não está medida.

### 5. Determinismo

- `acoes_docs_quantidade_impossivel` é ordenado antes de gravar.
- `pre` usa `unique(..., maintain_order=True)` e é ordenado.
- `_VALOR_CAPITAL_D225` passou para a função `valor_capital_por_doc`: ordena por doc_id, versão e valor e fica com a primeira linha.
- Na camada, âncoras na mesma data são desempatadas como no e04: ITR/DFP antes de FRE, depois a B3.

O desempate não mudou nenhuma série. Contra o commit 1ba7e10b, só muda a 004448 ON, por causa do item 7.

### 6. Testes

- **A 2.24 isolada reproduz a oficial** (`e02/teste_reproducao_224.txt`). Isso vale para `acoes_docs_emitidas` (36.114 linhas) e `acoes_docs_descartados` (347), tanto na contemporânea quanto na principal. Na contemporânea, aplica-se o mesmo passo do main: `utilizavel_desde = data_pub`.
- **Cortes da contemporânea** (`e02/estados_pares_medidos.csv`, `log_cortes.txt`). Foram 39 cortes, cobrindo os pares medidos e a JBS.
  - Nos estados por corte, a regra (a) atinge também 025526 135364 e 007510 109229 antes da reapresentação. Na cadeia final, eles saem por reapresentação.
  - 014311 PN 154946 não é atingido pela regra (a): sai como contemporâneo num estado e depois é usado.
  - Na contemporânea, a JBS de 2011 continua usando o FRE 10174 (493.972.715) e marca os ITRs 11164 e 12967 como posteriores, por causa do item 4.
- **Principal da 2.25**, com a chave do RAD desligada: 44 documentos mudam de evidência contra a principal da 2.24. Todos vêm da regra (a), de B2 ou da triagem afetada por elas.
- **Camada** (`camada/cmp_base.txt`):
  - nenhuma emitida, circulação ou tesouraria negativa;
  - `classes_pn` igual à da 2.24 (991 linhas);
  - conferência B3 atual a 1%: ON 387 (2.24) → 401 (2.25), de 431; PN 135 → 139, de 194.
- **Correção da frase de 004081/021180.** O evento explica só parte da diferença, e o resíduo fica como `mudanca_de_capital_nao_datada` na data ex:
  - 004081 PN: depois da bonificação de 02/07/2020 (razão 2,83), sobra ln 3,02 (×20,6);
  - 021180 ON: depois do grupamento 50:1 de 27/01/2023, sobra ln 0,525 (×1,69).

  O LEIA_ME principal foi corrigido.

## B. Para o pesquisador

### 7. Regra do zero (`camada/cmp_zero.txt`, `camada/series_zero_*_x_base.csv`, `camada/on_com_dia_zero_*.csv`)

Séries ON com algum dia zerado na 2.25: 004448 (desde 02/01/2026) e 080152 (desde 04/01/2010).

**004448 (Cobrasma).**
- A B3 informa 40.304.114 ON e 62.280.750 PN.
- Os ITRs de 2024 e 2025 em milhares trazem 10 vezes esse número e são ignorados como escala.
- O ITR de 30/09/2025 traz 165.260.409, que é o capital em reais.
- O DFP de 31/12/2025 traz ON = 0 e PN = 0. Esse é o quadro não preenchido, que o e02 já descarta como `interna_composicao_total_zero`.
- Os ITRs de 2026 repetem 165.260.409.

Antes desta revisão, o ITR de 31/03/2026 era aceito como `reinicio_apos_zero` com o capital em reais. Agora o reinício passa pelos mesmos testes dos outros ramos (`REINICIO_COM_TESTES`): capital em reais, escala 10^k contra o nível anterior ao zero sem confirmação adiante, e FRE não confirmado. Com isso, ele vira `capital_em_reais_ignorado`.

**080152 (PPLA).**
- Os FREs trazem ON = 0 de 2013 a 2026.
- Os ITRs trazem ON 2.814.666 (938.223 de 09/2020 a 12/2021) e 18.762 em 09/2026.
- A B3 informa ON 0 e PN 18.762.

É uma estrutura de capital que não se encaixa em ON/PN. Nenhuma das opções a resolve; proposta: NA com causa.

| opção | regra (igual para todas) | séries mudam | B3 ON a 1% | efeito |
|---|---|---|---|---|
| atual | o zero documentado é passo para zero | — | 401 | 004448 ON fica zero |
| (i) | zero só vale quando o MESMO documento traz a outra espécie positiva | 2 | 402 | 004448 ON volta a 40.304.114 (= B3). Contax, Manguinhos, Azul e as PN fantasmas ficam como estão |
| (ii) | zero só vale se a âncora seguinte de OUTRA fonte também for zero | 9 | 402 | Também corrige 004448, mas desfaz casos medidos: a PN da Manguinhos volta, e 002577, 018139 e 022551 PN também voltam, porque o FRE seguinte é anual ou não existe |
| (iii) | zero do FRE não derruba série que o ITR seguinte sustenta | 1 | 401 | Só 080152 ON em 2022. Não corrige 004448 |

**Minha recomendação é a (i).** É a mesma regra que o e02 já aplica: documento com as duas espécies zero é quadro não preenchido.

Na (i), ITR/DFP e ITR/DFP_milhares contam como a mesma fonte. Na primeira medição isso faltava, e a (i) desfazia a Manguinhos.

### 8. B2 em 017493 (Capitalpart)

Os documentos, em ordem:
- ITR de 30/09/2024: ON 815.000, PN 1.470.000;
- FRE 144580, entregue em 05/02/2025: ON 913, PN 1.646, autorizado em 29/01/2025, capital de R$ 18.102.700,36;
- DFP de 31/12/2024, entregue em 28/03/2025: ON 815, PN 1.470;
- ITR de 31/03/2025: ON 913, PN 1.646.

Houve um grupamento de 1000 para 1 entre 09/2024 e 12/2024 (815.000 → 815), que não está na lista de eventos do e02.

Como o DFP tem referência anterior à aprovação do FRE, o B2 tira o DFP da comparação. O FRE fica julgado só contra o ITR de 09/2024, que é 890 vezes maior, e cai como contemporâneo. O FRE está certo.

**Variante** (`B2_VIZINHO_CONCORDANTE`, `e02/evidencia_base_x_b2_concordante.csv`): o vizinho seguinte não serve para condenar o FRE, mas, se concorda com ele (até 2×), o FRE não cai. Em todo o teste, a variante muda exatamente 2 documentos: o FRE 144580 ON e PN, que voltam a ser usados. **Minha recomendação é adotar a variante.**

## Vestígios na pasta da versão

Os testes de parada gravaram `ff3_v2_25/variantes/contemporanea/logs/rad_versoes_faltantes.csv` e `rad_versoes_sem_quadro_ou_referencia.csv`. Também ficou `scripts/__pycache__`. Não apaguei nada.

## Pendências antes da rodada completa

1. Terminar a coleta e gravar `conferencia_coleta.json`, com sha256 e linhas da lista e sha256 de `trechos.csv`.
2. Conferir à mão os documentos sem quadro de capital e montar `sem_quadro_conferidos.csv`.
3. Medir a alternância de versões no RAD completo.
4. Decisões do pesquisador: itens 4 (linha de acréscimo), 7 e 8, `PORTAO_FRE_CONFIRMADO`, `REGRA_A_DUAS_PASSADAS` e `RAD_NA_PRINCIPAL`.
