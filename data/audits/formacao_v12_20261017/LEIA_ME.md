# Formação v12: candidatos, insumos e trava (fase 3, 17/10/2026)

Fase 3 do [plano v12](../v12_20261016/PLANO_FASES_2_A_6.md). A formação v12 é a [v11.2](../formacao_v11_2_20261005) com:
- as 59 companhias novas: as 56 sem o requisito de 5 anos e as 3 antecessoras do D1;
- os cortes do D1 nas sucessoras;
- depois, os sinais de mercado e as pendências de retorno.

A configuração final, com o painel contábil v12, é gravada na fase 4.

## Candidatos ([candidatos/preparar_candidatos_v12.py](candidatos/preparar_candidatos_v12.py))

O script é uma cópia adaptada do da v11. A ordem de execução está no docstring.

1. **`base`:** os candidatos das 56 pelas janelas da aba Tickers.
   - São 91 brutos, sem descarte, e 90 depois da linhagem BRIT3 > BRST3.
   - A linhagem foi aceita pela regra da aba: mesma companhia e classe, até 10 dias ([sucessores_propostos_v12.csv](candidatos/sucessores_propostos_v12.csv)).
   - Por classe: 53 ON, 25 PN, 6 PNA e 6 PNB. São 35 censurados à esquerda e 7 com fim aberto.
   - **Mudança da v12:** a conferência das janelas para de falhar com pregões fora da janela em regime especial (BDI 05 e 08, 778 pregões, todos depois do fim do lote padrão), que ficam registrados em [fora_das_janelas_v12.csv](candidatos/fora_das_janelas_v12.csv). Um pregão no lote padrão (BDI 02) fora das janelas continua sendo erro.
2. **`renomeacoes`:** nenhum candidato negociado em 2025 está sem série no Yahoo, então não há busca nem renomeação. A segunda passagem do `base` deu arquivos idênticos.
3. **`final`** ([resumo.json](candidatos/resumo.json)): [candidatos_v12.csv](candidatos/candidatos_v12.csv) tem 739 candidatos de 428 companhias.

   **D1 nas sucessoras** ([cortes_d1_v12.csv](candidatos/cortes_d1_v12.csv)): cada período de ticker fica com um só emissor, pelo ISIN. As outras 642 linhas da v11.2 ficam iguais.

   | Companhia | Ticker | v11.2 | v12 |
   |---|---|---|---|
   | Ambev S.A. (023264) | ABEV3 | desde 03/01/2011, linhagem AMBV3 | desde 11/11/2013, sem antecessor |
   | Ambev S.A. (023264) | AMBV4 | 2011 a 08/11/2013 | retirado (é da Ambev antiga, 018112) |
   | IMC Alimentação (023574) | MEAL3 | desde 09/03/2011, linhagem IMCH3 | desde 31/03/2015, sem antecessor |

   **Linhas novas:** são 95. Ficam 90 das 56 e 5 das antecessoras do D1: AMBV3 e AMBV4 da 018112, GETI3 e GETI4 da 018350, e IMCH3 da 022438.
   - **Fonte de preço, pela regra da v8:** Yahoo em 6 linhas e série B3 em 89, em 82 símbolos.
     - Dos 82 símbolos, 80 são novos e AMBV4.B3 e GETI3.B3 são reaproveitados da formação v11.2.
     - Nenhuma companhia fica sem série.
   - **Exceção nova:** quando a linhagem tem antecessor e a primeira barra do Yahoo vem mais de 30 dias depois do início dela, a fonte é a série B3 da linhagem inteira. A linhagem supõe que o Yahoo serve o histórico emendado, o que aqui não vale. O caso é o BRST3 da Brisanet: o Yahoo só tem barras desde 16/01/2025, e a linhagem BRIT3 começa em 29/07/2021.
   - **AZTE3:** listada em 14/02/2025, com o Yahoo só desde 10/04/2025. Fica no Yahoo, sem linhagem, como o ONCO3 na v11.
   - **Séries B3 da formação:** [series_b3_formacao_v12.parquet](candidatos/series_b3_formacao_v12.parquet) são as da v11.2 intactas (prefixo conferido), seguidas das 80 novas.

## Insumos ([preparar_formacao_v12.py](preparar_formacao_v12.py), [preparar_formacao_v12.json](preparar_formacao_v12.json))

- **Preços do Yahoo:** [precos_yahoo_v12_20261017](../../research/precos_yahoo_v12_20261017/LEIA_ME.md), que são os da v11 intactos mais as novas.
- **Volumes de liquidez:** `volumes_liquidez_v12.parquet`, com os da v11.2 intactos seguidos de 37.718 pregões de 86 símbolos novos.
  - A regra é a da v11: COTAHIST à vista, mercado 010, BDI v2, até 01/10/2026.
  - A junção BRIT3 > BRST3 tem ln 0.
- **Sucessões de liquidez:** as da v11.2, sem acréscimo. Nenhuma companhia nova troca de código entre candidatos.
- **Correções de retorno:** `correcoes_retorno_v12.parquet` tem 329 linhas, as da v11.2 menos a da Ambev S.A. de 31/03/2014. Essa janela deixa de existir pelo D1 ([correcoes_retiradas_d1.csv](correcoes_retiradas_d1.csv)). As correções das pendências de retorno entram depois, por anexação.

## Trava contra a formação v11.2 ([comparar_trava.py](comparar_trava.py), [trava.json](trava.json))

A trava roda a formação com [formacao_v12_trava.json](formacao_v12_trava.json): os insumos da v12, o painel contábil da v11.2 e as chaves novas desligadas. A comparação é célula a célula nas 17.708 linhas e 425 colunas do painel de formação.
- **Linhas iguais:** 17.611.
- **Linhas diferentes:** 97, todas do D1 (Ambev S.A. e IMC).
  - Em 8 linhas a companhia perde o instrumento (`no_instrument`), porque o ticker da sucessora ainda não tem um ano de liquidez: Ambev S.A. de 31/12/2013 a 30/09/2014, e IMC de 31/03/2015 a 31/12/2015.
  - Nas 97 mudam `occurrence_start` e `predecessor_ticker`: o início passa a ser o do próprio ISIN, sem antecessor.
- **Base v11.4:** nenhuma linha perde o instrumento, porque as linhas dessas companhias começam em 06/2015 e 03/2016. Nas 82 linhas da base dessas duas companhias só mudam as duas colunas descritivas da linhagem.
- **Companhias novas:** não têm linha, porque não estão no painel v11.2.

O script falha em qualquer diferença fora disso.
