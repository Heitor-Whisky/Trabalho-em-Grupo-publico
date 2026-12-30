# Coleta de mercado de 05/01/2027

O que rodar no dia, em que ordem, o que conferir e o que fazer se uma fonte atrasar ou recusar. A coleta alimenta a Base 4.0: fecha a janela da formação de 30/09/2026, que termina no pregão de 04/01/2027. O ensaio de 24/12/2026 está em [coleta_mercado_ensaio_20261224](../../versionado/audits/coleta_mercado_ensaio_20261224/LEIA_ME.md).

## As duas fontes entram

O pesquisador decidiu em 29/12/2026 que a informação pública do Yahoo e da B3 pode ser baixada e usada sem pedir licença. Ele sabia que a página da B3 veda a coleta automatizada. Isso substitui a escolha de 24/12 ("Pedir licença; sem ela, parar em 25/11").

- **Ritmo moderado:** um comando por vez, com os intervalos que o coletor já tem.
- **Se um site bloquear ou recusar, pare e avise.** Não troque de rede nem de identificação, e não insista.
- **Cotação bruta não vai para este repositório,** que é público. As safras ficam em `data/`, fora do git.

## A sequência do dia

Horários de Brasília. Uma tarefa pesada por vez, com o ambiente do `CLAUDE.md`.

| Quando | Passo | Pronto quando |
|---|---|---|
| 05/01, 08h30 | `python -m marketdata fontes b3` | Em `cotahist`, o último pregão é 2027-01-04 e 2026 aparece em `anos_anteriores`; em `eventos`, sai a pasta `eventos_b3_20270105` |
| 09h20 | `python -m marketdata fontes yahoo --mais RAIZ55.SA` | `pedidos_que_falharam` e `sem_o_ultimo_pregao` vazios no manifesto; perto de 359 símbolos observados |
| 09h40 | `python -m marketdata fontes cdi` | O fim impresso é 2027-01-04 |
| 09h50 | `python -m marketdata fontes nefin` | Diz que nada mudou, ou grava a pasta nova |
| 10h00 | `python -m marketdata conferir --esperar --teto 4 scripts/montar_mercado_estendido.py config/mercado/rodada6.json C:/motor_execucoes/mercado_rodada6` | O fim é 2027-01-04. A `fila_mercado.csv` é lida depois das séries, no passo seguinte |
| Em seguida | `python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas_rodada6.json C:/motor_execucoes/series_b3_rodada6` | O fim é 2027-01-04. Em `quebras.csv`, ler cada `unrecorded_cash_event` depois de 25/11/2026 |
| Depois das duas montagens | [`ler_fila.py`](../../versionado/audits/fila_mercado_20261229/LEIA_ME.md), que grava `C:/motor_execucoes/mercado_rodada6/fila_lida.csv` | Nenhuma linha em branco. O que ele não prova pela série é lido por pessoa e escrito em `lidas.csv` |
| Depois da fila lida | [`montar_direitos.py`](../../versionado/audits/fila_mercado_20261229/LEIA_ME.md): decide as linhas de SMFT3, JFEN3, ASAI3 e PGMN3 com o preço de 04/01 | `linhas.csv` copiada para `direitos_subscricao.csv` e mesclada antes do `preflight`. Se ele parar por provento, a coleta da B3 não traz dezembro inteiro |
| Depois dos direitos | `python scripts/conferir_fase_f.py --pc`, depois o `preflight` da cadeia | Nenhum item `pendente` |

Em 29/12/2026, no PC, `fontes b3` levou 39 minutos (1.149 pedidos, pico de 0,8 GB de memória) e o Yahoo, 6 minutos (0,5 GB). Reserve 10 GB livres no disco C:, porque o cache do Google Drive cresce durante a cópia. Na nuvem, a montagem e as séries levaram cerca de 10 segundos cada.

**Nunca na noite de 04/01.** O comando do Yahoo recusa o dia do próprio pregão, porque a barra ainda pode mudar.

**Nunca em dezembro.** A B3 só lista um provento depois que o mês fecha. Na coleta de 26/11/2026 estavam registrados os 21 dias ex de outubro e só 1 dos 35 de novembro; na de 02/10/2026, setembro já estava lá. São duas coletas, então é um padrão observado, não uma regra publicada pela B3.

## O que a coleta de 29/12/2026 ensinou

Os coletores rodaram de verdade no PC, até o pregão de 28/12. Nenhum site recusou.

- **O Yahoo manda a última cotação como se fosse um pregão.** Antes da abertura, 25 papéis sem negócio vieram com 28/12 duas vezes, e o coletor recusava a resposta inteira. A barra a mais tem abertura, máxima e mínima zeradas, volume zero e o carimbo da cotação; o leitor agora a descarta. Pedidos de novo às 10h20, com o pregão aberto, os 25 vieram sem ela. Data repetida com preço ou negócio continua recusada.
- **O Yahoo apaga o histórico de quem sai da bolsa.** EMAE4 e SHOW3 já não existem lá, e a EMAE3 veio sem nenhum pregão. O passado delas está na safra de 26/11/2026.
- **A B3 deixa de listar evento de quem saiu, e às vezes de quem ficou.** Sumiram 8 que estavam na coleta de 07/12: seis da EMAE, uma bonificação da SBSP3 e um resgate da AXIA. Todos estão na coleta de 26/11/2026, que as configurações da rodada6 leem junto com a de janeiro. **Nunca troque as coletas antigas pela nova: some.**
- **A Raízen trocou de código em 03/11/2026:** RAIZ4 virou RAIZ55. `--mais RAIZ55.SA` guarda a série nova do Yahoo. As séries canônicas da B3 já seguem com o código novo; o arquivo do Yahoo para em 30/10/2026.
- **O OneDrive pode segurar a pasta no último passo.** O Yahoo terminou com "Acesso negado" ao trocar o nome da pasta `.parcial`, com tudo já gravado. O comando agora insiste por 5 minutos; se ainda falhar, rode de novo, que ele aproveita o que está salvo.
- **Proventos de dezembro:** nenhum listado em 29/12, e 76 de novembro. Confirma que a B3 só lista depois que o mês fecha.

**O que esperar nas filas de 05/01,** pela montagem de ensaio até 28/12: EMAE4 sem barra e sem captura (saiu da bolsa em 23/10/2026); grupamento refeito pelo Yahoo em ENJU3, TCSA3, RCSL3, RCSL4 e SEQL3; e quebra das séries da B3 nos direitos de subscrição de dezembro de SMFT3, JFEN3, ASAI3 e PGMN3. As 51 quebras por provento de dezembro ainda não listado devem sumir com os eventos de janeiro.

## Plano B por fonte

| Fonte | Se atrasar | Se recusar ou falhar |
|---|---|---|
| COTAHIST | Sem o pregão de 04/01, espere e baixe de novo. A montagem não fecha a janela sem ele | ZIP cortado ou de outro ano: o comando diz qual e não grava nada. Rode de novo. Download recusado: uma pessoa baixa no navegador `COTAHIST_A2026.ZIP` e `COTAHIST_A2027.ZIP`, e eles entram por `fontes cotahist --zips <pasta>`; o `fontes b3` seguinte aproveita essa safra |
| Eventos da B3 | Se dezembro ainda não estiver listado, o comando para e guarda a resposta em `eventos_b3_20270105.sem_o_mes_1`. Rode mais tarde, do zero | Queda no meio: rode de novo, ele retoma. Bloqueio: pare e avise o pesquisador |
| Yahoo | Símbolo sem a barra de 04/01: rode de novo, e ele pede só esses | Falhas que persistem: `--aceitar-faltas` publica com a lista no manifesto, e cada falta vai à leitura. Bloqueio geral: pare e avise o pesquisador |
| CDI | A taxa de 04/01 pode não ter saído. Em 26/11/2026, às 15h05, a série só chegava a 25/11; em 29/12/2026, de manhã, só a 24/12, sem a de 28/12. O comando para e guarda o que veio: tente ao meio-dia e no fim da tarde | O Banco Central é fonte aberta: espere e repita. A cadeia não aceita CDI que termine antes do último pregão |
| NEFIN | Esperado: parava em 08/09/2026, e a cadeia já declara isso em `fatores_ate` | Site fora do ar: siga com o arquivo guardado |

**Se a coleta passar para outro dia,** as pastas mudam de nome. Troque a data nas três configurações (`config/mercado/rodada6.json`, `config/fase_f/series_canonicas_rodada6.json` e `config/cadeia_base/rodada6_base.json`) e em `f4_base` de `config/fase_f/rodada6.json`, sempre antes do `preflight`: a configuração da cadeia entra na identidade de cada recibo.

## Se a coleta de janeiro falhar

O pesquisador escolhe, antes do `preflight`:

1. **Esperar.** Rodar noutro dia é a primeira opção, com a data trocada como acima.
2. **Fechar em 25/11/2026,** com a sequência abaixo.
3. **Só a B3, se o Yahoo bloquear.** É mudança de regra, porque o calendário de pregões da formação sai dos preços do Yahoo. O código está programado e revisado, fora do master, no [PR 223](https://github.com/Heitor-Whisky/Trabalho-em-Grupo-publico/pull/223).

A coleta de reserva de 29/12/2026 (pastas `_20261229`, até o pregão de 28/12) testa os coletores e guarda dados mais novos que 25/11. Ela não fecha a janela da formação de 30/09/2026, e nenhuma configuração a cita.

### Sem o PC

A rede da nuvem recusa as quatro fontes. O pesquisador teria de liberar, na configuração do ambiente, `bvmf.bmfbovespa.com.br` e `sistemaswebb3-listados.b3.com.br` (B3), `query1.finance.yahoo.com`, `query2.finance.yahoo.com` e `fc.yahoo.com` (Yahoo), `api.bcb.gov.br` (CDI) e `nefin.com.br` (fatores). O Yahoo ainda pode recusar um servidor de nuvem; nesse caso, pare. Os coletores leem insumos que o git não guarda (capturas do Yahoo da v17, séries de referência, FCA e cadastro da CVM).

### A base para em 25/11/2026

Não há coleta. A janela da formação de 30/09/2026 (299 linhas, 224 com papel) fica sem retorno; todo o resto da base é igual.

1. `python scripts/conferir_fase_f.py --pc --variante config/fase_f/rodada6_ate_20261125.json`
2. `python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json C:/motor_execucoes/series_b3_ate_20261125`
3. A cadeia inteira com `config/cadeia_base/rodada6_base_ate_20261125.json`; `python -m marketdata cadeia-base <configuração> plano` imprime a ordem.

Essa configuração é a da rodada6 sem `mercado_estendido`, com nomes próprios para a base e os recibos. As duas cadeias usam o mesmo staging e o mesmo rótulo, então **só um deles pode começar**: a escolha é feita antes do `preflight`. A janela fecha numa versão seguinte.
