# E04: inconclusivos com valor de provento divergente, omissões parciais e LUPA3 30/06/2014

Revisão v11 ([plano](../../../../../docs/pesquisa/PLANO_V11.md), escopo B.3). Esta é a retomada de uma tentativa interrompida. Nesta sessão não houve download: as 41 fontes da tentativa anterior foram conferidas pelo sha256 contra [fontes.json](fontes.json).

## O que foi feito

1. **Documentos.** Os avisos aos acionistas, fatos relevantes e atas de cada evento foram localizados no índice IPE da CVM ([ipe_candidatos.csv](ipe_candidatos.csv)) e baixados do RAD/CVM para [fontes/](fontes/). O texto extraído está em [textos/](textos/).
2. **Verificação mecânica.** [verificar.py](verificar.py) faz quatro conferências:
   - confere que cada valor por ação citado está no texto do documento;
   - compara, em cada dia ex, a fração do fechamento da véspera (COTAHIST) que o documento, a série B3 e o Yahoo aplicam ([verificacao_dia_ex.csv](verificacao_dia_ex.csv));
   - lista os pregões em que o retorno diário do Yahoo difere do da série B3 ([verificacao_dias_divergentes.csv](verificacao_dias_divergentes.csv), resumo em [verificacao_janelas.csv](verificacao_janelas.csv));
   - monta [correcoes.csv](correcoes.csv) e o .parquet a partir de `janelas_comparadas.parquet`. Os valores das 4 omissões parciais foram conferidos contra o `omissoes.csv` do E03.
3. **Resultado.** [gerar_resultado.py](gerar_resultado.py) gera [resultado.json](resultado.json).

Para rodar, a partir da raiz do projeto: `python .../E04_inconclusivos_parciais_lupa/verificar.py` e, em seguida, `gerar_resultado.py`. Os dois só gravam nesta pasta.

## Decisões

| Caso | Documento (RAD/CVM) | Yahoo aplica | B3 aplica | Decisão | Retorno |
|---|---|---|---|---|---|
| BRAP3 31/03/2014 | ata RCA 28/04/2014: R$ 0,749663 (JCP + dividendo, ON) | 8,54% (1,98 vez o documento) e véspera errada (17,39 em vez de 17,95) | 4,18% | corrigir (B3) | 11,22% → 6,16% |
| BRAP3 30/09/2020 | aviso 11/11/2020: R$ 1,821271 (ON) | 8,11% (1,98 vez) | 4,09% | corrigir (B3) | 59,76% → 53,07% |
| CSNA3 30/09/2013 | aviso 13/11/2013: R$ 0,342943 | 6,11% (2,17 vezes) e véspera errada (12,17 em vez de 12,52) | 2,74% | corrigir (B3) | 59,08% → 53,57% |
| VLID3 31/12/2024 | aviso 13/03/2025: JCP R$ 1,575509 em 4 parcelas de 0,393877, todas aos acionistas de 13/03 | 6,50% (confere) | 1,63% (uma parcela) | **manter Yahoo** | 16,31% |
| TPIS3 31/03/2023 | aviso/AGOE 27/04/2023: R$ 0,0458966 por ação antes do grupamento 4:1 | 1,37% (¼) | 5,46% | corrigir (B3) | 24,51% → 29,91% |
| LEVE3 31/03/2014 | aviso 23/04/2014: R$ 0,823866 (dividendo + JCP) | 0,56% (só o JCP) | 3,69% | corrigir (B3) | −2,45% → 0,72% |
| CYRE3 31/03/2015 | aviso 28/04/2015: R$ 0,414991 | 0,33% (1/10) | 3,33% | corrigir (B3) | −28,07% → −25,84% |
| GRND3 31/03/2017 | avisos 10/04 e 27/04/2017: R$ 0,494139 e R$ 0,329478 | 0,27% (só o dividendo) e 1,28% (confere) | 2,13% e 1,28% | corrigir (B3) | 15,08% → 17,28% |
| HBOR3 31/12/2025 | fato relevante 30/12/2025: R$ 0,131883 | 0,77% (só a parcela do lucro do exercício) | 5,41% | corrigir (B3) | −4,82% → −0,16% |
| LUPA3 30/06/2014 | aviso 22/07/2014: 33,50 ações novas por ação a R$ 0,25, ex em 23/07 | série constante, volume zero (+123,45%) | quebra na série | **suspender** | NA |

Em todos os casos, o retorno se torna conhecido na saída da janela (`retorno_conhecido_em` em `correcoes.csv`), antes do corte de 01/10/2026.

**LUPA3.** A COTAHIST registra negócio nas duas pontas (BDI 58, aceito com alerta nas recuperadas): 239.800 ações em 01/07 e 285.100 em 30/09/2014. O direito LUPA1 negociou de R$ 0,01 a R$ 0,05, mas um tick vezes 33,50 equivale a 56,8% do preço da ação, e o valor teórico do direito (R$ 0,0099) é menor que um tick. Com o preço observado, o retorno vai de −19,4% a +110,0% se cada direito der uma ação nova, e de −50,8% a −46,9% se houver um direito por ação antiga ([lupa3_cenarios.csv](lupa3_cenarios.csv), barras em [lupa3_barras.csv](lupa3_barras.csv)). O ajuste teórico da B3 (ofício SAE 2464/14) daria +9,61%, mas o plano o veda. Por isso a janela fica fora, e o motivo passa a ser quebra de ajuste em vez de `endpoint_not_observed`.

## Regra proposta

1. Quando o Yahoo e a B3 divergem no valor de um provento, decide-se pelo valor do aviso, por classe e por ação, na data ex. Nos 9 casos com provento, a série B3 conferiu com o documento em 8.
2. Registros da B3 repetidos (mesmo código, valor e data com) são parcelas, e não duplicatas, quando o aviso as atribui à mesma data com. Nesse caso, somam-se.
3. Subscrições só se reconstroem pelo preço observado do direito se o valor de um tick, vezes a proporção, ficar abaixo do ruído diário do papel. Do contrário, a janela fica suspensa como quebra de ajuste.

## Limitações e pendências

- A série B3 conta uma vez só os proventos repetidos. Isso é errado na VLID3 (2025-03-14 e 2025-12-01), mas a v9 usa o Yahoo nas duas janelas, então a base não muda. Fica para quem trata `proventos_repetidos.csv`.
- O aviso da Lupatech não define a unidade do direito LUPA1. Nas duas leituras a decisão é a mesma.
- O Yahoo diverge da COTAHIST em pares de pregões que se anulam na CSNA3 (10) e na GRND3 (2). Isso não afeta o retorno da janela.
- Nada foi aplicado à base: as 8 linhas de `correcoes.csv` (tipo `b3_series`) entram pela formação v11.
