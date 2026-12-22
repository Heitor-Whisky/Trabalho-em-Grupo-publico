# E5aq: prova do PR 143, head 4965ebc2 (`PRECO_COM_EVENTO_DA_CLASSE_PN`, só no e04), contra a _e5ap

## Resumo

- Só uma linha muda: 011070, 09/2015, mensal.
  - `me_documental` vai de 1.158.692.254 para **357.016.874**, como esperado.
  - O resto da `capitalizacao_documental` é igual.
- A varredura não acha nenhum preço que ainda fique sem o evento depois da regra.
  - Há 1.023 pares (preço mensal, evento da mesma espécie entre o último negócio e d), em 841 linhas de preço. Todos têm o evento no próprio preço.
  - Não há preço de UNT em `precos_classe`.
- Não há conflitos de razões entre letras: o e04 imprime 0, e a conta repetida aqui também dá 0.
- Alertas contra a _e5ap: o `serie_diverge` vai de 924 para 923. Some o da 011070 de 09/2015 e não entra nenhum.

## Como rodou

- **Código:**
  - A worktree `C:/motor_execucoes/wt_e5ao` ficou em 87c91904 enquanto a rodada esperava a trava.
  - Quando o head mudou para 4965ebc2, a rodada ainda não tinha começado. Fiz `git checkout` para 4965ebc2 antes de ela pegar a trava, e a cadeia rodou neste head (`git log` da worktree depois da rodada: 4965ebc2).
  - A 87c91904 não rodou; a única comparação possível é a da lógica, abaixo. A descrição da trava no log ainda diz 87c91904, porque o processo que esperava já tinha lido o script.
- **Config:** `scripts/v2_25_pacote_pc_e5aq.json`, a da _e5ap com `PRECO_COM_EVENTO_DA_CLASSE_PN` verdadeira e a saída `_e5aq`.
- **Execução:** `scripts/sob_trava_e5aq.py`.
  - Esperou a _r45 da FF3 (trava dela desde 11:05 UTC) e pegou a trava às 11:37:23 UTC, com 34,43 GB livres.
  - Copiou a _e5ap, depois `cadeia --so-registrar --desde e04_capitalizacao`: saída 0 em 75 s (e04 em 73 s).
  - `conferir` saiu com 1, igual à _e5ap (51 iguais, 32 diferentes, 10 só no pacote). `linhas` saiu com 0.
  - Ficaram 34,05 GB livres.
- **Log do e04:** "preços levados à base de d por evento depois do último negócio: 841" (eram 840 na _e5ap). "eventos de PN com letras de razões diferentes, fora do preço da PN sem letra: 0 []".
- **Comparação:** `scripts/e5aq_comparar.py`, pelo `conferir` (`scripts/rodar.sh`, `logs/log_e5aq_comparar_2.txt`). Ele repete a regra `eventos_do_preco` de 4965ebc2, sem importar o e04.

## 1. O que muda

`precos_classe` é igual nas duas rodadas. A regra nova muda o fator de um preço só:

| Companhia | Mês | Classe do preço | Ticker | Último negócio | d | Evento usado | Classe do registro | Preço antes → depois | Primeiro negócio depois da ex |
|---|---|---|---|---|---|---|---|---|---|
| 011070 | 2015-09 | PN | SGAS4 | 17/09/2015 | 30/09/2015 | 29/09/2015, ×5 | ON e PNA (não há PN sem letra) | 50,50 → **10,10** | 15/10/2015, a R$ 8,00 |

- **O primeiro negócio depois da data ex** (R$ 8,00 em 15/10/2015) não bate exato com o ajustado (R$ 10,10), mas está na mesma base. Na base de antes seria R$ 40,00, e o preço de 17/09 era R$ 50,50.
- **Na `capitalizacao_documental`**, a única linha que muda é 011070, 2015-09, mensal; só 4 colunas mudam:

| Coluna | _e5ap | _e5aq |
|---|---|---|
| `p_PN` | 50,5 | 10,1 |
| `me_PN` | 1.002.094.225 | 200.418.845 |
| `me_documental` | 1.158.692.254 | 357.016.874 |
| `me_reconstruida` | 1.158.692.254 | 357.016.874 |

- **Contra os vizinhos:**
  - O `me_documental` de 08/2015 é 291.827.165,38, e o de 10/2015 é 320.979.843,80.
  - A distância |ln| até a média geométrica dos dois vai de 1,3313 para 0,1540. **Melhora.**
  - A série/me vai de 0,3081 para 1: a série da _e5ap (357.016.874) já estava certa.

## 2. Varredura de completude

- **O que conta:** todo par em que o preço de uma classe em `precos_classe` tem último negócio antes de um evento da mesma espécie, e d no dia do evento ou depois (data_negocio < data ex ≤ d). A espécie é ON, ou PN para PN, PNA, PNB, PNC e PND; entram também os eventos da UNT. Os eventos são os de `eventos_composicao` sem os de `eventos_sem_quantidade`, como o e04 os lê.
- **Resultado:** 1.023 pares em 841 linhas de preço (o mesmo número que o e04 ajusta).

| Classe do preço | Classe do evento | Pares |
|---|---|---|
| ON | ON | 695 |
| PN | PN | 34 |
| PN | PNA | 1 (a 011070) |
| PNA | PNA | 16 |
| PNA | PNB | 16 |
| PNA | PNC | 11 |
| PNB | PNA | 113 |
| PNB | PNB | 113 |
| PNC | PNA | 8 |
| PNC | PNB | 8 |
| PNC | PNC | 8 |

- **Pares sem o evento no próprio preço depois da regra:** 0.
  - Em todos, a classe do preço tem o mesmo ato registrado (data ex a até 10 dias, razão a 1%), ou ganhou o ato pela regra nova.
  - Nenhum caso de letra que negocia, de razões diferentes ou de evento só da unit deixa o preço sem ajuste.
- **(b) Quantidade muda e preço não:** os casos em que o motor aplica o evento de uma letra à espécie inteira, com o preço de outra letra, são 0. Toda letra com preço parado tem o evento registrado nela mesma ou o recebe.
- **UNT:**
  - `precos_classe` não tem nenhuma linha de UNT; as classes com preço são ON, PN, PNA, PNB e PNC. O preço da unit não entra no `me_documental`.
  - Os 6 eventos registrados na UNT não caem no intervalo de nenhum preço parado.
- **Entram no `me_documental`:** nenhum preço fica sem ajuste, então não há nada a marcar.

## 3. Alertas (limite 2,0, como na E5ao)

| Alerta | _e5am | _e5ap | _e5aq |
|---|---|---|---|
| serie_diverge (mensal) | 1.445 | 924 | 923 |
| capitalizacao_referencia (formação) | 131 | 85 | 85 |

- **Contra a _e5ap:** some 011070 2015-09 e não entra nenhum.
- **Contra a _e5am:**
  - mensais: somem 532 e entram 10 (os 11 da E5ap menos a 011070);
  - formação: somem 47 e entra 1 (011312 12/2024).

## (c) Conflitos

- O e04 imprime 0 conflitos de letras com razões diferentes a até 10 dias (`logs/e04_capitalizacao.log`).
- A conta repetida no script também dá 0.

## 87c91904 contra 4965ebc2

- Só a 4965ebc2 rodou. As duas versões diferem em dois pontos:
  - **Letra negociada:** na 87c91904, uma letra conta como negociada se tem qualquer preço mensal; na 4965ebc2, se tem negócio a até 90 dias da data ex.
  - **Conflitos:** a 87c91904 descarta só as razões diferentes no mesmo dia; a 4965ebc2 descarta as que estão a até 10 dias e as imprime.
- Na 011070, a PNA não tem preço nenhum e não há conflito; as duas versões dão o mesmo ajuste.
- A varredura não acha nenhum par descoberto na 4965ebc2. Não medi quantos a 87c91904 deixaria.

## Arquivos

- `scripts/`: `sob_trava_e5aq.py`, `v2_25_pacote_pc_e5aq.json`, `e5aq_comparar.py`, `rodar.sh`.
- `saidas/`: `e5aq_precos_que_mudam.csv` e `e5aq_linhas_que_mudam.csv`. A varredura não gerou arquivo, porque não achou nenhuma linha.
- `logs/`:
  - os da rodada: `sob_trava.log`, `tempos.json`, `e5aq_cadeia.log`, `e5aq_linhas.log`, `e5aq_conferir_fim.txt` e `e04_capitalizacao.log`;
  - os da comparação: `log_e5aq_comparar_1.txt`, `log_e5aq_comparar_2.txt` (a 2 tem a contagem da varredura) e `log_rodadas.txt`.
