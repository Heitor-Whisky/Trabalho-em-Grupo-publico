# Coleta de mercado de 05/01/2027

O que rodar no dia, em que ordem, o que conferir e o que fazer se uma fonte atrasar ou recusar. A coleta alimenta a Base 4.0: fecha a janela da formação de 30/09/2026, que termina no pregão de 04/01/2027. O ensaio de 24/12/2026 está em [coleta_mercado_ensaio_20261224](../../versionado/audits/coleta_mercado_ensaio_20261224/LEIA_ME.md).

## A licença decide o caminho

A página de cotações históricas da B3 proíbe a coleta automatizada, inclusive por inteligência artificial e para qualquer finalidade. Os termos do Yahoo, na seção 2(d), proíbem o mesmo sem permissão. O pesquisador decidiu em 24/12/2026: **"Pedir licença; sem ela, parar em 25/11"**.

| Resposta até a manhã de 05/01 | O que fazer |
|---|---|
| B3 e Yahoo autorizam | Caminho A, a sequência abaixo |
| Só a B3 autoriza | Com as regras de hoje, igual a não ter nenhuma: caminho B. O calendário de pregões da formação sai dos preços do Yahoo, e a B3 só substitui a janela que já tem retorno do Yahoo. Deixar a B3 dar o retorno sozinha é mudança de regra e pede decisão do pesquisador |
| Só o Yahoo autoriza, ou ninguém | Caminho B. Sem os eventos da B3, as séries dela quebram em cada provento novo |

`fontes b3` e `fontes yahoo` param se não receberem `--licenca <documento>`, e o documento fica gravado na safra. Cumpra o que a licença disser sobre ritmo e uso, mesmo que o comando faça outra coisa.

## Caminho A: a sequência do dia

Horários de Brasília. Uma tarefa pesada por vez, com o ambiente do `CLAUDE.md`.

| Quando | Passo | Pronto quando |
|---|---|---|
| A partir de 31/12 | Uma pessoa baixa no navegador, na página da B3, o `COTAHIST_A2026.ZIP` | O arquivo chega a 30/12/2026, o último pregão do ano |
| 05/01, 08h30 | Uma pessoa baixa o `COTAHIST_A2027.ZIP` na mesma pasta | O arquivo tem o pregão de 04/01/2027 |
| 08h40 | `python -m marketdata fontes cotahist --zips <pasta>` | O último pregão impresso é 2027-01-04, e 2026 aparece em `anos_anteriores` |
| 08h45 | `python -m marketdata fontes b3 --licenca "<documento>"` | Sai a pasta `eventos_b3_20270105`. O comando mantém o COTAHIST do passo anterior |
| 09h15 | `python -m marketdata fontes yahoo --licenca "<documento>"` | `pedidos_que_falharam` e `sem_o_ultimo_pregao` vazios no manifesto; perto de 359 símbolos observados |
| 09h45 | `python -m marketdata fontes cdi` | O fim impresso é 2027-01-04 |
| 09h50 | `python -m marketdata fontes nefin` | Diz que nada mudou, ou grava a pasta nova |
| 10h00 | `python -m marketdata conferir --esperar --teto 4 scripts/montar_mercado_estendido.py config/mercado/rodada6.json C:/motor_execucoes/mercado_rodada6` | O fim é 2027-01-04. Ler `fila_mercado.csv` inteira e gravar `fila_lida.csv` com a coluna `leitura` |
| Em seguida | `python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas_rodada6.json C:/motor_execucoes/series_b3_rodada6` | O fim é 2027-01-04. Em `quebras.csv`, ler cada `unrecorded_cash_event` depois de 25/11/2026 |
| Depois da fila lida | `python scripts/conferir_fase_f.py --pc`, depois o `preflight` da cadeia | Nenhum item `pendente` |

Em 26/11/2026 o Yahoo levou 6 minutos, e os eventos da B3 fizeram 1.049 pedidos, com 0,6 segundo entre eles. Os intervalos da tabela têm folga. Na nuvem, a montagem e as séries levaram cerca de 10 segundos cada.

**Nunca na noite de 04/01.** O comando do Yahoo recusa o dia do próprio pregão, porque a barra ainda pode mudar.

**Nunca em dezembro.** A B3 só lista um provento depois que o mês fecha. Na coleta de 26/11/2026 estavam registrados os 21 dias ex de outubro e só 1 dos 35 de novembro; na de 02/10/2026, setembro já estava lá. São duas coletas, então é um padrão observado, não uma regra publicada pela B3.

## Plano B por fonte

| Fonte | Se atrasar | Se recusar ou falhar |
|---|---|---|
| COTAHIST | Sem o pregão de 04/01, espere e baixe de novo. A montagem não fecha a janela sem ele | ZIP cortado ou de outro ano: o comando diz qual e não grava nada. Baixe de novo |
| Eventos da B3 | Se dezembro ainda não estiver listado, o comando para e guarda a resposta em `eventos_b3_20270105.sem_o_mes_1`. Rode mais tarde, do zero | Queda no meio: rode de novo, ele retoma. Bloqueio: não contorne, vá ao caminho B |
| Yahoo | Símbolo sem a barra de 04/01: rode de novo, e ele pede só esses | Falhas que persistem: `--aceitar-faltas` publica com a lista no manifesto, e cada falta vai à leitura. Bloqueio geral: caminho B |
| CDI | A taxa de 04/01 pode não ter saído. Em 26/11/2026, às 15h05, a série só chegava a 25/11. O comando para e guarda o que veio: tente ao meio-dia e no fim da tarde | O Banco Central é fonte aberta: espere e repita. A cadeia não aceita CDI que termine antes do último pregão |
| NEFIN | Esperado: parava em 08/09/2026, e a cadeia já declara isso em `fatores_ate` | Site fora do ar: siga com o arquivo guardado |

**Se a coleta passar para outro dia,** as pastas mudam de nome. Troque a data nas três configurações (`config/mercado/rodada6.json`, `config/fase_f/series_canonicas_rodada6.json` e `config/cadeia_base/rodada6_base.json`) e em `f4_base` de `config/fase_f/rodada6.json`, sempre antes do `preflight`: a configuração da cadeia entra na identidade de cada recibo.

## Caminho B: a base para em 25/11/2026

Não há coleta. A janela da formação de 30/09/2026 (299 linhas, 224 com papel) fica sem retorno; todo o resto da base é igual.

1. `python scripts/conferir_fase_f.py --pc --variante config/fase_f/rodada6_ate_20261125.json`
2. `python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json C:/motor_execucoes/series_b3_ate_20261125`
3. A cadeia inteira com `config/cadeia_base/rodada6_base_ate_20261125.json`; `python -m marketdata cadeia-base <configuração> plano` imprime a ordem.

Essa configuração é a da rodada6 sem `mercado_estendido`, com nomes próprios para a base e os recibos. Os dois caminhos usam o mesmo staging e o mesmo rótulo, então **só um deles pode começar**: a escolha é feita antes do `preflight`. A janela fecha numa versão seguinte, quando houver licença.
