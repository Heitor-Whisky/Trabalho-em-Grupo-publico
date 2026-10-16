# E01 – JFEN3: grupamento de 18/09/2026

**Observação:** João Fortes Engenharia (BR_CVM_007811, recuperada, em recuperação judicial), papel JFEN3 (ISIN BRJFENACNOR0).

**Formação e janela:** formação em 30/06/2026; janela de 01/07 a 30/09/2026. O retorno fica conhecido em 30/09/2026, no fechamento da saída.

**Decisão:** **corrigir** o retorno de **+211,594218 %** (Yahoo, sem o fator) para **−37,681159 %**.

## Fonte primária (RAD/CVM)

Os documentos foram localizados no índice IPE 2026 da CVM (`fontes/ipe_cia_aberta_2026.zip`, código CVM 7811) e baixados do RAD/ENET. Cada um está registrado em `fontes.json`, com sha256, URL e data de entrega.

| Data | Documento | O que diz |
|---|---|---|
| 14/04/2026 | Fato Relevante | A B3 notificou a cotação abaixo de R$ 1,00. O conselho propõe o grupamento. |
| 10/07/2026 | Edital e proposta da AGE de 04/08 | Propõem o grupamento 5:1. |
| 04/08/2026 | Termo de não instalação | Quórum de 5,46%, insuficiente em 1ª convocação. |
| 05/08/2026 | Edital e proposta da AGE em 2ª convocação (17/08) | Propõem o grupamento 5:1. |
| **17/08/2026** | **Ata da AGE** (sha256 `796943c9…`) | Aprova o grupamento **5:1** por maioria: 12.802.745 → 2.560.549 ações. O prazo de ajuste vai até 17/09/2026. |
| **18/08/2026** | **Fato Relevante** (sha256 `c797945b…`) | Repete a razão 5:1. O prazo de ajuste vai de 18/08 a 17/09/2026; depois dele, as ações passam a ser negociadas grupadas. |

O fator está travado na aritmética: 12.802.745 / 5 = 2.560.549, sem resto. O fator 0,2 do `eventos_acoes` da B3 é o mesmo número.

As datas se encadeiam assim:

1. O prazo de ajuste termina em 17/09.
2. A B3 registra a data com em 17/09/2026.
3. O primeiro pregão grupado é 18/09/2026. A COTAHIST confirma: marca `EG`, `dist_number` 61 → 62 e `quote_factor` = 1.

## Recálculo (`recalcular_retorno.py`, sem rede)

| Medida | Valor |
|---|---|
| COTAHIST bruta com o fator: 2,15 × 0,2 / 0,69 − 1 | **−37,681159 %** |
| Série B3 (3,45 → 2,15) | **−37,681159 %** (idêntica em todos os pregões da janela) |
| COTAHIST sem o fator / Yahoo | +211,594218 % |

Derivados, com o Ibovespa (8,533453 %) e o CDI (3,375909 %) da v9 inalterados, por diferença simples como na v9:

- `excess_return_pct`: −46,214612 %
- `excess_rf_pct`: −41,057069 %
- `return_volume_first_pct`: −37,681159 % (o instrumento por volume é o mesmo JFEN3)

Verificações automáticas da janela, todas aprovadas:

- `quote_factor` = 1 em todos os pregões;
- `dist_number` muda só em 18/09;
- marcas ex `EG` só a partir de 18/09;
- um único evento em ações (o grupamento de 0,2, com data com em 17/09);
- nenhum provento em dinheiro (o último é de 30/04/2014).

**Resíduo do dia ex:** 0,47 × 5 = 2,35 → 1,60, ou −31,9 %. É movimento de preço numa barra fina: 5 negócios, 2.300 ações, oferta de 1,51 a 2,23. Não contradiz o fator documentado. As pontas da janela são negociadas:

- entrada: 40 negócios e 18.300 ações;
- saída: 341 negócios e 79.900 ações.

O teste de ruído que deixou a janela "inconclusiva" na v9 só desempata quando a fonte do evento é incerta. Aqui a fonte é a ata e o fato relevante.

## Tempo

- O evento é posterior à formação e só afeta a perna de retorno; nenhum insumo da formação muda.
- A evidência ficou disponível em 17/08 (ata) e 18/08/2026 (fato relevante), antes da saída.
- O retorno fica conhecido em 30/09/2026.

## Limitações e pendências

- As colunas winsorizadas (`*_winsor`, `*_w25`) não são propostas. Devem ser recalculadas na preparação da v11.
- O leilão das frações (posições que não são múltiplas de 5) não entra no retorno por ação. A data do leilão não consta dos documentos.
- A alta de +53 % em 23/09 e a queda seguinte são movimentos de mercado, fora do escopo deste achado.
- `situacao_especial_na_janela` (BDI 08) continua true.
- O Yahoo não foi coletado de novo (fica para a fase 4). O fator 1,0 do Yahoo vem dos arquivos existentes.
- Documentos baixados mas não usados no cálculo: o comunicado de mudança de auditor (23/02/2026) e a resposta à B3 sobre a venda de UPIs (24/08/2026).

## Arquivos

- **Scripts** (rodar da raiz, nesta ordem):
  0. `baixar.py`, para baixar o índice IPE de 2026:
     ```
     python data/audits/revisao_v11_20261004/evidencias/E01_jfen3_grupamento/baixar.py "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_2026.zip" ipe_cia_aberta_2026.zip "CVM dados abertos: índice IPE 2026"
     ```
  1. `baixar_documentos_rad.py` (baixa de novo do RAD e recria os nomes `.bin`, por isso o passo 2 vem sempre em seguida)
  2. `organizar_fontes.py`
  3. `extrair_texto.py`
  4. `recalcular_retorno.py`
  5. `gerar_resultado.py`
- **Saídas:** `resultado.json`, `recalculo.json`, `serie_diaria_janela.csv`, `indice_ipe_2026_joao_fortes.csv`, `fontes.json`, `fontes/` e `texto/`.
