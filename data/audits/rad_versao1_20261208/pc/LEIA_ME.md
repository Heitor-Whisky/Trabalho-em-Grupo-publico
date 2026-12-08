# Versão 1 dos ITR/DFP reapresentados: complemento do RAD no PC (08/12/2026)

Este é o complemento pedido em `../LEIA_ME.md` (achado A2 do estresse de 08/12/2026). Os dados abertos da CVM guardam só a última versão de cada ITR/DFP. Por isso, nas 309 linhas do painel v17 com documento reapresentado, a data de conhecimento é a da reapresentação, e não a da entrega original. Baixei do RAD a versão 1 e as versões intermediárias desses documentos. Depois registrei a data de entrega de cada uma e comparei seis contas da versão 1 com a versão guardada nos dados abertos.

Nada foi aplicado ao painel, à base nem às regras. Este é um insumo para a próxima rodada decidir o que entra, e valor sem documento continua sem entrar.

## O que foi baixado

- **396 pacotes do RAD**, sem nenhuma falha (`indice_zips_sha256.csv`, com sha256 e bytes de cada zip):
  - as 309 versões 1;
  - 87 versões intermediárias (as versões entre a 1 e a guardada).
- Os pacotes estão inteiros em `C:/motor_execucoes/itr_dfp_versao1_rad_20261208` (2,8 GB). Esse lugar fica fora do OneDrive e do git. Nenhum zip foi apagado.
- O download levou 3,7 horas, com pausa de 3 s por pedido. Foi feito junto com a coleta principal do RAD, mantendo o ritmo total de no máximo 1 pedido a cada 1,5 s (`download.log`, horário de Brasília).
- A versão escrita dentro do pacote confere com a lista nos 396.

## Os dois formatos de pacote

| formato | anos | onde estão os números | coluna do período |
|---|---|---|---|
| antigo | até 2020 | zip interno `.itr`/`.dfp`, `InfoFinaDFin.xml` (`ValorConta1..12`) | descoberta pelos dados, registrada em `colunas.csv`: ITR coluna 2 no balanço e 4 na DRE acumulada; DFP coluna 1 |
| novo | 2021 em diante | um XML `<cvm>ITR<data>v<versão>.xml` com campos nomeados | ITR `TrimestreAtual` no balanço e `AcumuladoExercicioAtual` na DRE; DFP `UltimoExercicio` |

No formato novo, os números vêm no formato brasileiro (163.453).

**Escala.** Os campos de escala não são confiáveis nos dois lados:
- no pacote da Toky, `EscalaMoeda` é 1 (unidade), mas os números estão em milhares;
- nos dados abertos da 004820, `ESCALA_MOEDA` diz MIL, mas os números estão em reais.

A regra usada é igual para todas as companhias. Conta a conta, quando a versão 1 e a guardada diferem por 1.000 vezes exatas (a menos do arredondamento), é o mesmo valor em outra unidade: a conta vai para `contas_so_escala_1000` e não conta como diferente. Isso aconteceu numa única linha, a DFP 2023 da 004820, em quatro contas. O EBIT e o lucro dessa linha diferem de verdade.

Esse caso também mostra um defeito na versão guardada: os dados abertos da DFP 2023 da 004820 dizem MIL, mas os números estão em reais (91.741.000 de ativo, e não 91.741 mil).

## Resultado das 309 versões 1 (`resumo.csv`, uma linha por documento)

As contas comparadas são consolidadas, ou individuais quando a guardada é só individual: ativo total (1), caixa (1.01.01), PL (2.03), receita (3.01), EBIT (3.05) e lucro (3.11). A tolerância é de 0,5 na escala do documento.

| | documentos |
|---|---|
| versão 1 com as seis contas **iguais** à guardada (todas as 281 comparadas nas seis contas) | **281** |
| versão 1 **diferente** da guardada em pelo menos uma conta | **27** |
| ↳ demonstração consolidada vazia na versão 1 (003190, DFP 2012 e ITR 1T13): falta de demonstração, como no caso sem comparação | 2 |
| ↳ números diferentes | 25 |
| sem comparação: a versão 1 não tem demonstração consolidada (027626, ITR 30/09/2024) | 1 |

**Prazo.** O prazo legal é de 45 dias após o trimestre no ITR e o último dia do 3º mês após o exercício na DFP. Somei 15 dias de folga a ele.

| versão 1 entregue | iguais | diferentes | sem comparação | total |
|---|---|---|---|---|
| até o prazo legal + 15 dias | **195** | 18 | 1 | 214 |
| depois disso | 86 | 9 | 0 | 95 |

- Nas 214 versões 1 dentro do prazo, a data de conhecimento anteciparia em mediana 32 dias (quartis de 24 e 41 dias; 12 casos com 90 dias ou mais; máximo de 592 dias).
- As 87 versões intermediárias são iguais à guardada em 84 casos. As 3 diferentes (008087 1T11, 019925 1T17, 020010 3T12) são de documentos em que a versão 1 também difere.
- Contas diferentes nas 27 versões 1: EBIT 17, lucro 17, PL 12, receita 12, ativo total 11, caixa 5.

**Leitura.** Em 91% dos documentos (281 de 309), a reapresentação não mexeu em nenhuma das seis contas. Nesses casos, a versão 1 teria dado os mesmos números, só que antes.

Nos 25 com números diferentes, a reapresentação mudou valores. Abri cinco pacotes à mão (020540, 003204, 004820, 021342 e 003190). Nos outros, a diferença é a medida mecânica das contas listadas em `contas_diferentes`; não conferi cada um à mão. Exemplos:
- 020540 1T23: a receita consolidada da versão 1 é de 93 milhões, contra 398 milhões na individual do mesmo pacote;
- 024961 1T22: o EBIT passa de 735 para 130 milhões;
- 003336 1T12: o EBIT e o lucro caem os mesmos 5.500;
- 021342 1T16: a versão 1 é coerente (ativo consolidado de 7,6 bilhões, contra 8,3 bilhões no exercício anterior), e a reapresentação muda o perímetro (ativo de 1,8 bilhão).

Usar a versão 1 nesses 25 mudaria o número, e não só a data.

## Efeito nas 21 formações afetadas (`formacoes_afetadas.csv`)

| | formações |
|---|---|
| versão 1 entregue **depois** da data da formação: a formação continua sem esse documento | 11 |
| versão 1 conhecida na data da formação, com valores **iguais** aos guardados | **8** |
| versão 1 conhecida na data da formação, com valores **diferentes** | **2** |

"Conhecida" quer dizer entregue até a data da formação, inclusive, a mesma convenção da camada de leitura (`knowledge_date <= as_of`). A Têxtil Renaux 2020-06 tem a versão 1 entregue no próprio dia da formação (30/06/2020). Com uma regra estrita, seriam 9 formações, e não 10.

Nas 8 formações com valores iguais, a formação passaria a usar a demonstração do trimestre certo com os mesmos números que a base já tem para ele:
- Celesc 2021-12;
- Vale 2019-09;
- Têxtil Renaux 2020-06;
- Copel 2019-06;
- Serena 2020-09;
- Boa Vista 2021-06;
- Toky 2025-06 e 2026-06.

As versões 1 da Toky são iguais à guardada nos valores brutos.

As duas com valores diferentes:

| formação | documento da versão 1 | versão 1 | guardada |
|---|---|---|---|
| Karsten (004146) 2015-06 | ITR 1T15, entregue em 15/05/2015 | ativo 300.513, PL −76.079, receita 64.050, EBIT 7.613, lucro −7.486 | ativo 294.552, PL −79.601, receita 51.698, EBIT 4.091, lucro −11.008 |
| WEG (005410) 2018-06 | ITR 1T18, entregue em 18/04/2018 | ativo 14.522.184, PL 6.963.269 | ativo 14.526.053, PL 6.967.138 (diferença de 3.869, 0,03%) |

Nestas duas, a formação conheceria o 1T na data certa, mas com o número que a companhia depois corrigiu. Escolher entre "número da época" e "número corrigido" é uma decisão do pesquisador. As opções, como regra igual para todas, ficam para a próxima rodada.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `lista_v1.csv` | as 396 versões a baixar: id do RAD, companhia, referência, versão, versão guardada, data de entrega, conhecimento no painel, atraso |
| `indice_zips_sha256.csv` | um zip por linha, com sha256, bytes, status HTTP e hora |
| `versoes_comparadas.csv` | uma linha por versão (396): formato e versão do pacote, prazo, contas v1 x guardada, `contas_diferentes`, `contas_so_escala_1000` e `causa_sem_comparacao` |
| `resumo.csv` | uma linha por documento (309) |
| `formacoes_afetadas.csv` | as 21 formações, com a data de entrega da v1 e se ela já era conhecida |
| `colunas.csv` | a coluna do período escolhida pelos dados no formato antigo, com quantas vezes coincidiu |
| `comparacao.log`, `download.log` | as saídas das duas etapas |
| `scripts/*.txt` | `gerar_lista_v1.py`, `baixar_lista_rad.py` e `comparar_versao1.py` |

Para reproduzir, rode `comparar_versao1.py <lista_v1.csv> <pasta_zips> <alvo.csv> <formacoes.csv> <saida> <zips dos dados abertos ITR/DFP 2011-2026>` com `python -I`. Os pacotes são lidos como dados não confiáveis: só zipfile, regex e xml.etree; nada é extraído para o disco nem executado.

## Limites

- A comparação cobre seis contas, e não a demonstração inteira. Uma versão 1 "igual" pode diferir em contas que não olhei.
- O prazo + 15 dias é a régua desta medição, e não uma regra adotada.
- A regra de escala só reconhece 1.000×. Não apareceu nenhum outro fator.
