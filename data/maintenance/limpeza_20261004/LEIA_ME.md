# Limpeza de 04/10/2026: a área temporária `C:\motor_execucoes`

A pedido do pesquisador, `C:\motor_execucoes` é só de passagem:
1. as rodadas pesadas gravam lá, fora do OneDrive;
2. ao fim, as saídas finais e os registros vêm para o projeto, conferidos pelo sha256;
3. o resto é apagado.

A regra está em [docs/operacao/ORGANIZACAO.md](../../../docs/operacao/ORGANIZACAO.md).

## Antes de apagar

As saídas finais das rodadas v10g foram copiadas para [data/audits/v10g_20261003](../../audits/v10g_20261003/LEIA_ME.md) (`pit/`, `restated/`, `icpc09/`, `memoria.log`), com o mesmo recorte da v10f:
- **Conferência:** 1.731 arquivos e 12,7 GB, todos com o sha256 da origem ([copia_para_o_projeto.json](../../audits/v10g_20261003/copia_para_o_projeto.json)). O [limpar.py](limpar.py) refez essa conferência antes de apagar.
- **Referências:** `locais.json`, a configuração das lacunas finais, o catálogo e os LEIA_MEs passaram a apontar para o projeto.
- **Prova de uso:** a entrega v10g, refeita a partir da cópia, saiu com o painel e o painel reapresentado idênticos (sha256).

## Apagado (36,2 GB, 5.440 arquivos; lista em [inventario.csv](inventario.csv))

| Pasta | Arquivos | Tamanho | Conteúdo |
|---|---:|---:|---|
| `C:\motor_execucoes\v10g_20261003` | 3.847 | 25,9 GB | O que não entrou no recorte: saídas por etapa (`basic`, `legacy`, `current`), o painel longo intermediário da regeneração e os caches de projeção da preparação dos insumos. |
| `C:\motor_execucoes\v10g_piloto` | 181 | 0,8 GB | Piloto de 11 companhias. As comparações estão em `data/audits/v10g_20261003/piloto_*.json`. |
| `C:\motor_execucoes\desempenho_20261003\pit_completa` | 1.412 | 9,5 GB | Validação PIT das 277 com o código novo. Os registros estão em `data/audits/desempenho_20261003/pit_completa_registros/` e as comparações em JSON. A rodada v10g reproduziu as 277 idênticas a ela. |

As entradas `pit_completa`, `v10g_piloto` e `novo2b` saíram de `data/audits/desempenho_20261003/locais.json`. A última já não existia desde a limpeza de 03/10/2026 (b). Nenhuma junção foi encontrada; o script recusa apagar se houver uma.

Resumo: [resumo.json](resumo.json).
