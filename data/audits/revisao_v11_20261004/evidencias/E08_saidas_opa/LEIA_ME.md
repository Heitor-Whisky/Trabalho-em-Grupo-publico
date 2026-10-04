# E08: retorno de saída por OPA

## O que foi feito

**Janelas levantadas (`janelas_saida.csv`):** são 67 janelas.
- 62 vêm das `observacoes_auditadas` da v9 com `return_status_3m = adjusted_close_missing_at_endpoint`. Esse número é exatamente o `losses_delisting`. A tarefa estimava cerca de 50.
- 5 são as janelas GOLL54 com formação de 2025-06-30 a 2026-06-30. O GOLL54 negociou até 27/03/2026.

**Forma de saída (`classificacao_saidas.csv`):** a COTAHIST dá o último pregão e os códigos sucessores. O documento-chave vem do IPE/RAD da CVM (`fontes/`, texto em `fontes/txt/`).

| Forma | Janelas | Decisão |
|---|---:|---|
| OPA em dinheiro | 18 | 14 incluir, 4 suspender |
| OPA mista com alternativa em dinheiro (MAGG3) | 1 | suspender |
| Incorporação/fusão com troca de ações | 17 | manter (fora) |
| Incorporação/fusão mista ou com opção em dinheiro | 9 | manter (fora) |
| Sucessão de código (conversão de classe, migração, novo código; não é saída) | 13 | manter (vai para continuidade de instrumento) |
| Falência, liquidação ou suspensão | 5 | manter (fora) |
| GOLL54 sem saída ou sem entrada na janela | 4 | manter (fora do escopo) |

**OPAs (`opa.csv`, `opa_detalhe.csv`):** foram conferidos o edital, o fato relevante do resultado do leilão (preço pago, já com SELIC e ajustes) e o resgate compulsório, quando há. Também foram conferidos os proventos com data ex na janela (`proventos_janela.csv`, eventos B3) e as marcas ex da COTAHIST (`dist_number`).

## Regra aplicada

- **Entrada:** fechamento bruto da COTAHIST no primeiro pregão após a formação.
- **Saída:** dinheiro recebido por ação, mais proventos com data ex em (entrada, data limite]. O dinheiro fica sem remuneração até a saída da janela.
- **Retorno conhecido em:** data de saída da janela.

Os dois ramos:
- **R1, entrada antes do leilão:** a saída é o preço pago no leilão e a data limite é o leilão. A liquidação tem de cair até a saída da janela. Isso vale para todas as R1.
- **R2, entrada no dia do leilão ou depois:** a saída só existe se houve resgate compulsório pago na janela. Sem isso, a janela fica suspensa.

Earn-out ou escrow não pago na janela também suspende. Nesse caso, o valor só em dinheiro fica em `opa_detalhe.csv` como limite inferior.

## Resultados (retorno proposto, conhecido na saída da janela)

| Ação | Formação | Ramo | Retorno |
|---|---|---|---:|
| PTNT4 | 2026-03-31 | R1 | +1,73% |
| ELPL3 | 2019-09-30 | R1 | +1,67% |
| NEOE3 | 2026-03-31 | R1 | +1,23% |
| ENBR3 | 2023-06-30 | R1 | +0,47% |
| ARTR3 | 2016-03-31 | R1 | +4,17% (com dividendo de 0,0966) |
| BRPR3 | 2023-09-30 | R1 | -71,91% |
| RDNI3 | 2025-09-30 | R1 | -5,33% |
| TERI3 | 2016-06-30 | R1 | +3,64% |
| SHOW3 | 2026-06-30 | R1 | +2,03% |
| ELMD3 | 2025-03-31 | R1 | +1,35% |
| GOLL54 | 2025-12-31 | R1 | +88,01% |
| STBP3 | 2025-09-30 | R2 | +3,26% (resgate 14,89) |
| PRML3 | 2018-03-31 | R2 | +2,02% (resgate 11,63) |
| MPLU3 | 2019-03-31 | R2 | -0,11% (resgate 26,96) |

Janelas suspensas:
- **IGBR3:** earn-out da marca iPhone. Limite inferior +21,95%.
- **SEDU3:** parcela retida em escrow. Limite inferior -1,38%.
- **MAGG3, ZAMP3 e NGRD3:** ramo R2 sem resgate na janela.

## Fontes

- **Dados abertos da CVM:** IPE de 2010 a 2026 (`fontes/ipe_cia_aberta_<ano>.zip`).
- **Documentos do RAD/ENET:** 266, todos registrados em `fontes.json` com URL, sha256, data de consulta e data de entrega. Com os 17 arquivos do IPE, são 283 registros e 123 MiB, abaixo do limite de 300 MB. Os hashes foram conferidos.
- **Dados locais, só leitura:** COTAHIST v11 e eventos em dinheiro da B3 (`data/research/eventos_b3_*`).
- **Fora:** o Yahoo não foi usado.

## Limitações e pendências

- **Universo:** nas 19 OPAs, o primeiro documento público localizado sobre a oferta é anterior ou igual à data de formação (colunas `primeiro_doc_opa*`). Em 12 delas o edital saiu até a formação. A decisão é de universo, não de retorno.
- **GETI3 (2015):** classificada como incorporação, mas os sucessores (TIET11/TIET3/TIET4) estão sob o mesmo `company_id` da v9. Por isso entra na lista de continuidade de instrumento, junto com as 13 sucessões.
- **MAGG3:** em `opa.csv`, `preco_opa` fica vazio. A oferta principal foi R$ 19,85 + 0,1998 ação RHI Magnesita, e a alternativa em dinheiro, R$ 35,56.
- **GOLL54:** o retorno depende de o E09 adotar o instrumento GOLL54.
- **BRPR3:** float de cerca de 17 mil ações, com preço de mercado muito acima da OPA já conhecida. Pede decisão de liquidez.
- **Datas da Magnesita:** o edital marca o leilão para 10/12/2018, mas o fato relevante de 11/12/2018 diz que ele foi feito "nesta data". A janela está suspensa de qualquer forma.
- **Eventos B3 incompletos:** a cobertura dos eventos de companhias deslistadas é incompleta. Por isso a conferência de proventos usa também as marcas ex da COTAHIST. Só ARTR3 e ELMD3 têm marca na janela, e a de ELMD3 cai depois do leilão.
- **Execução:** os scripts rodam da raiz do projeto, nesta ordem: `levantar_janelas.py`, `baixar_ipe.py`, `baixar_documentos.py`, `rebaixar_falhas.py`, `baixar_complementos.py`, `calcular_opa.py` e `gravar_resultado.py`.
