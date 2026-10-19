# Painel contábil v14.1 (19/10/2026)

O painel v14 com uma regra uniforme pedida pela [auditoria independente da v14](../auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md) e aprovada pelo pesquisador em 19/10/2026. O painel entregue fica em [data/exports/v14_1_20261019](../../exports/v14_1_20261019), com 19.211 observações e 428 companhias, as mesmas chaves da v14. A v14 fica preservada.

## Correção necessária: documento posterior da mesma referência

Chave `deferred_knowledge.same_reference_documents` (commits 872d1b7 e 129764c, com testes; desligada por padrão), nas rodadas que já usam o conhecimento adiado (PIT e ICPC 09; [preparar_v14_1.py](preparar_v14_1.py)).

- **Regra:** a observação continua fixada no seu documento (o primeiro recebido da referência). Quando falta uma conta nesse documento, ou um operando não está disponível no corte, e um documento posterior **da mesma referência** foi recebido depois, o motor refaz a célula na data de recebimento desse documento.
  - A célula só é aceita se usar um operando desse documento e passar em todas as regras do motor.
  - O valor leva `result_available_from` = a data de recebimento real. A base só o usa se essa data for anterior à formação. Nada é retroagido nem somado de sublinhas.
- **Passo próprio:** o conhecimento adiado da v14 roda antes, sem mudança, e as recuperações dele ficam idênticas. A regra nova só se aplica ao que ainda falta.
- **Efeito no painel** ([comparador](comparacao_v14_1_v14.json), nenhuma célula sem causa):
  - **Sinqia** (BR_CVM_022799), 31/12/2021: o ITR 112664, recebido em 17/03/2022, não traz o total do FCO. O DFP 112710, recebido em 18/03/2022, traz 50.115 mil. FCO TTM = 50.115 mil, disponível em 18/03/2022, antes da formação de 31/03/2022 ([conferência documental](../contabilidade_v13_20261018/sinqia/CONFERENCIA_SINQIA.md)). Com ele vêm o FCO/ativo, o FCL e o crescimento do FCO.
  - **Estrela** (BR_CVM_008427), 31/03/2011: troca do exercício social. O documento fixado é um DFP (recebido em 08/07/2011), e o ITR da mesma referência (11/07/2011) traz as janelas de 12 meses. Lucro, receita, EBIT e FCO TTM passam a ter valor. Nenhuma formação usa essa referência, então a base não muda por isso.
  - PIT: 30 células em 2 companhias, todas de NA a valor; nenhum valor perdido ou alterado. ICPC 09: 1 célula (o lucro TTM da Estrela).
- **Universo da regra na base:** antes da rodada, a varredura de todas as linhas da formação achou um único caso com outro documento da mesma referência antes da formação, a Sinqia de 03/2022.
- **Limite registrado:** a conferência de "janela substituída" do conhecimento adiado lê o histórico do motor. Um documento da mesma referência com versão maior que a do documento fixado ficaria fora dela. Nesta entrega os dois documentos usados são da versão 1.

## Primeira rodada descartada

A forma inicial da chave também deixava refilings de **referências anteriores** completarem contas ausentes do documento fixado: capex intangível, um EBITDA, um capital investido, 50 células em 12 companhias. Isso fica fora da regra aprovada.
- O comparador mostrou o problema, e o motor foi restrito (129764c).
- A rodada foi refeita, com o registro em [rodada_1_descartada](rodada_1_descartada/LEIA_ME.md).

## Piloto ([piloto/](piloto))

Rodou com 28 companhias: a Sinqia, as 14 com ITR de 31/12 como documento da observação e o piloto da v14. Versões:
- A0: código da v14, b79662a;
- A: código final com a configuração da v14;
- B: v14.1.

A é idêntico a A0, e o valor esperado da Sinqia aparece em B com a data de 18/03/2022 ([comparacao_piloto_v14_1.json](piloto/comparacao_piloto_v14_1.json)).

## Rodada e entrega

- **Rodada:** PIT e ICPC 09 em 1 h 00 ([rodar_v14_1.sh](rodar_v14_1.sh), [log](rodar_v14_1.log)), com `REGEN_WORKERS=2`.
- **Reapresentado:** é o da v14. Ele não usa o conhecimento adiado, e o código desse caminho não mudou.
- **Cópia:** conferida por sha256, 488 arquivos ([copia_para_o_projeto.json](copia_para_o_projeto.json)).
- **Painel:** sai pelo `release-panel` ([painel/release_panel_v14_1.json](painel/release_panel_v14_1.json)). As 2 companhias com mudança documentada levam a causa.

## Como rodar (da raiz)

```
python data/audits/v14_1_20261019/preparar_v14_1.py anexos
sh data/audits/v14_1_20261019/rodar_v14_1.sh > data/audits/v14_1_20261019/rodar_v14_1.log 2>&1
python -m marketdata audit-gaps data/audits/v14_1_20261019/configs/lacunas_pit_v14_1_final.json C:/motor_execucoes/v14_1_20261019/pit/lacunas_final
python data/audits/v14_1_20261019/copiar_para_o_projeto.py
python data/audits/v14_1_20261019/comparar_v14_1_v14.py pit icpc09 --b data/audits/v14_1_20261019
python data/audits/v14_1_20261019/painel/gerar_config_release_v14_1.py
python -m marketdata release-panel data/audits/v14_1_20261019/painel/release_panel_v14_1.json
```
