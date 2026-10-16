# Portão de qualidade das entregas (16/10/2026)

O portão de qualidade confere automaticamente uma base de estimação e o painel de fundamentos, sem mudar nenhum dado. Faz parte da revisão de desempenho e qualidade de 16/10/2026 (fase B do plano).

- **Comando:** `python -m marketdata quality-gate --base <pasta> --painel <pasta> --saida <pasta>`.
- **Módulo:** `marketdata/validation/research_gate.py`.
- **Interface:** atalho na página Tarefas.
- **Na preparação:** roda sozinho com a chave `quality_gate`. Com `require`, uma falha impede a publicação da entrega; a v11.4 usa assim.

Cada checagem termina em uma de três situações:
- **ok:** a regra vale;
- **alerta:** é para leitura e não bloqueia;
- **falha:** a entrega quebra uma regra que promete.

Esta pasta guarda duas execuções completas, com todos os insumos opcionais ([rodar_portao.py](rodar_portao.py)):
- base v11.3.1, antes, em [saida_v11_3_1](saida_v11_3_1/qualidade.json);
- base v11.4, depois, em [saida_v11_4](saida_v11_4/qualidade.json).

As duas usam o painel de fundamentos v11.2.

## Resultado

| Checagem | v11.3.1 | v11.4 | O que confere |
|---|---|---|---|
| chaves | ok | ok | Uma linha por companhia e trimestre do sinal; uma por firma e período no Gretl |
| datas | ok | ok | Referência < sinal < entrada < alvo ≤ saída |
| sobreposicao_estrita | ok | ok | Nenhuma janela começa antes do fim da anterior (3.721 extremos comuns, permitidos) |
| indicadores_recalculados | ok | ok | Cada regressora recalculada dos componentes, pela mesma transformação |
| limiares | ok | ok | Presença, cobertura de liquidez e idade da demonstração nos limites |
| valores_finitos | ok | ok | Retorno e regressoras obrigatórias finitos |
| contagens | ok | ok | `summary.json` igual à base |
| dicionario_gretl | **falha** (16 colunas) | ok | Toda coluna do Gretl tem descrição |
| dicionario_base | alerta (49 colunas) | ok | Toda coluna da base tem descrição ou regra de sufixo |
| escala_na_base | ok | ok | Nenhuma linha da base entre as de escala suspeita do painel |
| fontes_retorno | alerta | alerta | Retornos com uma fonte só e divergências Yahoo × B3 |

A falha da v11.3.1 é a que a v11.4 corrige: 16 colunas do Gretl sem descrição (como `cfo_ttm`, `revenue_ttm`, `growth_known` e as `*_ok`).

## O que os alertas mostram

**Painel de fundamentos v11.2 (todas as companhias e datas):**
- **Escala suspeita:**
  - 70 linhas de 21 empresas têm ativo mais de 200 vezes acima ou abaixo da mediana da companhia. São 62 ITR e 8 DFP; 57 abaixo e 10 acima da mediana, com desvio mediano de cerca de 2.000 vezes, e 3 com ativo zero; a maior concentração é a BR_CVM_003549, com 18 ITR de 2020 a 2022 com ativo de cerca de R$ 19 mil, contra uma mediana da companhia de cerca de R$ 80 milhões.
  - 14 dessas empresas estão na base, mas nenhuma das 70 linhas está.
  - A lista está em [painel_escala_suspeita.parquet](saida_v11_4/painel_escala_suspeita.parquet). Os valores do painel não foram corrigidos: isso fica para uma versão nova do painel.
- **Transições de escala:**
  - `AccountingControls.scale_alerts`, que existia e não era chamada, acha 73 transições entre documentos consecutivos, em 17 empresas, com três ou mais contas do balanço mudando de 500 a 2000 vezes.
  - Uma transição não diz qual lado está errado (um trecho com erro começa e termina com uma), por isso é alerta, não marca.
  - As duas regras se completam: 8 empresas aparecem nas duas.
- **Identidade contábil:**
  - 6.705 contas de 219 empresas foram restritas (valor NA) por divergência de identidade nos controles.
  - Por controle: 6.423 na atribuição do lucro aos controladores, 98 em ativo = passivo + PL, 76 em IR de operações descontinuadas e o restante em outras identidades da DRE e do balanço.
  - No painel, 2.913 células ficam vazias por essa causa, quase todas do lucro dos controladores.
- **Dicionário do painel:** 189 colunas do painel sem descrição (as de lacuna fora). Fica para a próxima versão do painel.

**Base:**
- **Fontes do retorno:**
  - 1.516 retornos (16,5%) têm uma fonte só: 1.399 `somente_b3`, 112 `sem_comparacao_b3_quebra` e 5 `somente_yahoo`.
  - 119 têm divergência de 1 a 5 p.p. entre Yahoo e B3.
- **Terceira fonte:**
  - O retorno diário ajustado do projeto Fama 3 Fatores (`ff3_v2_23/dados/retorno_diario.parquet`), composto na mesma janela, cobre 8.214 janelas; 97,9% batem com a base em até 1 p.p.
  - Das 1.516 de fonte única, 1.344 são cobertas pelo FF3 e 1.341 batem em até 1 p.p.
  - A tabela por janela está em [base_fontes_retorno_ff3.parquet](saida_v11_4/base_fontes_retorno_ff3.parquet).

## Testes

`tests/test_research_gate.py`:
- uma entrega sintética limpa passa em todas as regras;
- cada regra quebrada de propósito falha;
- a regra de escala, a terceira fonte e as regras de sufixo do dicionário têm testes próprios.

`tests/test_ui_delivery.py`: o atalho da página Tarefas monta o comando.

## CI

O workflow [.github/workflows/testes.yml](../../../.github/workflows/testes.yml) roda a suíte rápida a cada envio, em Windows e Python 3.14, com o `requirements.lock`.

Num checkout limpo de 16/10/2026, fora do OneDrive, 924 testes passaram sem os dados que não estão no git. Um teste falhou uma vez e passou sozinho: `test_round8.py::test_cache_idempotence_refresh_versions_and_network_failure`, intermitente, anterior a esta revisão.

O workflow só roda depois de um envio ao GitHub.
