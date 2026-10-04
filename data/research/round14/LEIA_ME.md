# Round14: reavaliação das 60 companhias excluídas por limites de intervalo de cotação (etapa 7a da base v9)

Data: 03/10/2026. Script: `reavaliar_60.py`. Para rodar, a partir da raiz: `python data/research/round14/reavaliar_60.py`. Usa só dados locais, sem rede. As funções puras ficam em `marketdata/services/universe_review.py`, com testes em `tests/test_universe_review.py`.

## Pergunta

A round5 selecionou 337 companhias não financeiras com pelo menos 5 anos de ITR e DFP. Dessas, excluiu 60 por `unverified_price_interval_boundaries` (`research_preparation.py:130`): a COTAHIST tinha cotações dos tickers e ISINs dessas companhias fora dos "intervalos" da aba Tickers da `Base_Referencia_B3_CVM_2011_2025_revisada.xlsx`. Esta rodada separa os dois casos possíveis:
- **limitação das janelas cadastradas;**
- **problema efetivo de identificação, de instrumento ou de continuidade econômica.**

Ela também estima o impacto sobre a base.

## O que os intervalos são

Os intervalos da aba são **janelas contínuas de negociação BDI 02** (lote padrão): um hiato de mais de 365 dias abre uma nova linha. Não são a vigência da listagem.
- **Reprodução:** a regra recalculada sobre a COTAHIST de 2011 a 2025 reproduz 713 das 715 linhas da aba para as 337.
- **As 2 exceções** são uma única chave, JSLG3, de uma companhia que está entre as 277. A aba divide a janela em 2020, num hiato de 54 dias.
- **Por que as cotações ficam de fora:** os pregões do mesmo ticker e ISIN em situação especial não entram nessas janelas, embora sejam o mesmo papel. As situações são:
  - BDI 05: sancionadas;
  - BDI 06: concordatárias;
  - BDI 07: recuperação extrajudicial;
  - BDI 08: recuperação judicial;
  - BDI 58: "Outros".

## Resultado da classificação

As 64.019 cotações fora das janelas conferem, companhia por companhia, com o diagnóstico da round4 (`round4_audit/cotacoes_classificadas.parquet`). As 277 não têm nenhuma.
- **Origem:** todas têm ticker e ISIN de um papel da própria companhia. Nenhuma tem BDI 10 ou 22.
- **Por código BDI:**

| BDI | Cotações |
|---|---:|
| 08 | 57.504 |
| 07 | 3.433 |
| 58 | 2.120 |
| 06 | 491 |
| 05 | 471 |

| Classe | Companhias | Decisão |
|---|---:|---|
| a. Limite da janela: o mesmo papel em situação especial | 51 | recuperar |
| b. Cotação isolada (Tecblu: 1 negócio a 10 vezes o último preço, descartado) | 1 | recuperar |
| d. Só BDI 58 (Energisa MT, Gol, CCX, CPFL Renováveis, Azul) | 5 | recuperar, com alerta (decisão do pesquisador) |
| e. Continuidade econômica e acionária | 3 | PRIO Forte: só de 31/03/2015 a 06/01/2023. Advanced Digital Health e Fictor: continuam excluídas |

O total é de **58 recuperadas**, e **2 continuam excluídas**. A tabela completa, com motivo e evidência, está em `reavaliacao_60.csv`.

**Pregões isolados descartados das janelas revisadas.** A regra (`isolated_prints`) descarta até 2 pregões a mais de 180 dias de qualquer outro, com preço que difere mais de 3 vezes do vizinho. Foram 4:
- Tecblu (TENE7), 08/02/2017;
- Wetzel (MWET3), 26 e 27/09/2016: série errática e sem efeito, porque a Wetzel não gera linhas;
- Suzano (SUZB6), 19/04/2010: ano fora da aba, que só entra na estimativa.

**Janelas revisadas** (`intervalos_revisados.parquet`, de 2011 a 2025). São as mesmas regras com os BDI 02, 05, 06, 07, 08 e 58 do mesmo ticker e ISIN. Afirmação conferida: elas não mudam nenhuma janela das 277.

## Estimativa de impacto

Regra da formação, aplicada aos pregões da COTAHIST:
- **Demonstração:** conhecida na data, com até 200 dias.
- **Liquidez:** algum papel com presença de pelo menos 95% no ano anterior (`year_before` até a véspera, sobre o calendário da formação v8) e janela que cobre o ano inteiro.
- **Maturação:** 4 datas anteriores elegíveis.
- **Período:** começa em 31/03/2013, como a v8.

A estimativa usa o mesmo procedimento nas 277 e o compara com a base v8 real:
- 7.253 das 7.380 linhas coincidem;
- 618 linhas só aparecem na estimativa;
- 231 companhias estimadas, contra 230 reais.

A calibração é feita ano a ano pela razão entre a v8 e a estimativa (`estimativa_impacto_por_ano.csv`).

| | Recuperadas |
|---|---:|
| Linhas estimadas (bruto) | 1.509 |
| Linhas estimadas (calibrado por ano) | cerca de 1.413 |
| Companhias com linhas | 49 de 58 |
| Linhas com pregões em situação especial no ano de liquidez | 579 de 1.509 (nas 277: 32) |

**PRIO Forte.** O período restrito cobre a data de formação e a janela de 3 meses do retorno. Por isso as linhas vão de 31/03/2019 a 30/09/2022: são 15.

**Verificação independente** (03/10/2026, com scripts próprios sobre o mesmo cache; os scripts, copiados do rascunho da sessão em 04/10/2026, estão em [verificacao_independente/](verificacao_independente/) e leem `cotahist/anos/`, que precisa ser refeito antes):
- **Contagens:** iguais por companhia e por BDI, e iguais cotação a cotação ao diagnóstico da round4.
- **Identificadores:** nenhum ticker ou ISIN pertence a duas companhias na aba completa (982 linhas, 486 companhias).
- **Estimativa:** reproduzida exatamente.
- **Sensibilidade às linhagens.** Se cada ticker for ligado ao sucessor (por exemplo OGSA3→DMMO3, como a v8 faz), a estimativa sobe 2,1% nos dois grupos. As 277 passam a coincidir em 7.377 das 7.380 linhas da v8, e o número calibrado das recuperadas não muda (cerca de 1.417).
- **Retorno não medido:** 43 das linhas estimadas das recuperadas (2,85%) não têm negócio na entrada ou na saída do papel líquido, contra 1,40% nas 277. São cerca de 22 linhas além do que a calibração absorve.

As 9 recuperadas sem linhas não têm papel com 95% de presença, ou não chegam à maturação:
- Schlosser, Cobrasma, Lix da Cunha, Mendes Júnior e Fibam;
- Wetzel, Sultepa, Tecblu e Energisa MT.

## Limitações

- **Por que a estimativa pode superestimar:** ela não aplica os indicadores, o retorno observado, a ordem ON > PN > Unit nem as séries do Yahoo. A calibração pelas 277 absorve isso em média. Mas as recuperadas estão mais vezes em recuperação judicial e não têm mapeamentos curados, por isso o número real pode ficar abaixo.
- **Massas falidas.** MMX, Brasil Pharma e Tecnosolo constam como massa falida no cadastro da CVM. As datas de decretação da falência não estão no repositório e não foram verificadas.

  | Companhia | Último pregão BDI 02 | Pregões BDI 08 até | Linhas estimadas até |
  |---|---|---|---|
  | MMX | 28/11/2016 | 19/05/2021 | 31/03/2021 |
  | Brasil Pharma | 10/01/2018 | 10/06/2019 | 31/03/2019 |
  | Tecnosolo | 06/09/2012 | 26/10/2022 | 30/09/2022 |

- **BDI 58 na extração de preços.** A política de preços da round5 ainda põe o BDI 58 em quarentena. A extração da etapa 7c precisa aceitá-lo, conforme a decisão do pesquisador (ver o plano da v9), mas só para os tickers recuperados.
  - **Por quê:** as 277 têm, de 2011 a 2025 e dentro das próprias janelas, 53 pregões BDI 58 (FJTA3, FJTA4, HRTP3), 763 BDI 05 e 141 BDI 07. Elas mantêm as séries da v8.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `reavaliacao_60.csv` | as 60, com classe, decisão, motivo, contagens por BDI, pregões descartados e estimativa |
| `intervalos_revisados.parquet` | janelas revisadas (2011 a 2025) para as 337 |
| `selecao_335.parquet` | as 277 (idênticas a `empresas_277.parquet`) mais as 58 recuperadas, no mesmo esquema. As recuperadas levam `instrument_identity = revised_intervals_round14`, `price_coverage = within_revised_intervals_round14` e o motivo `recovered_round14_boundary_review`; a PRIO leva também `period_restricted_2015-03-31_2023-01-06`. Os motivos e situações originais da round5 ficam em `universo_v9.parquet` |
| `universo_v9.parquet` | as 337, com `included` atualizado e as colunas `recovered`, `review_class`, `review_decision`, `review_reason`, `reliable_start` e `reliable_end` |
| `estimativa_impacto.csv`, `estimativa_impacto_por_ano.csv`, `calibracao_277.csv` | estimativa e calibração |
| `resumo.json`, `manifest.json` | conferências e sha256 dos insumos, das ZIPs da COTAHIST e do script |
| `cotahist/anos/` | cache da extração da COTAHIST (tickers das 337). Removido na [limpeza de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md). `reavaliar_60.py` o recria a partir das ZIPs, mas regrava as saídas versionadas desta tabela, inclusive `universo_v9.parquet`, lido pela configuração da base v9: confira com `git diff` |

Nada do que já existia foi alterado: round5, round4, v8, v10f e a aba de referência continuam intactos.
