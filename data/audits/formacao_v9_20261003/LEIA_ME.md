# Formação v9: 335 companhias (277 + 58 recuperadas), com correções de retorno (03/10/2026)

A configuração é a da [formação v8](../formacao_v8_20261002/LEIA_ME.md), com quatro insumos trocados:
- painel [v10g](../../exports/v10g_20261003/LEIA_ME_V10G.md);
- preços do [Yahoo com as recuperadas](../../research/precos_yahoo_20261003/LEIA_ME.md), com a v6 intacta;
- [candidatos v9](candidatos/LEIA_ME.md): os 500 da v8, mais 110 das recuperadas;
- séries suplementares da B3: as da v8, mais 42 das recuperadas.

O CDI, o Ibovespa e todas as demais chaves são os mesmos.

## Duas passadas

1. **Sem correções:** [formacao_sem_correcoes.json](formacao_sem_correcoes.json) gera `resultado_sem_correcoes/`.
   - 16.985 linhas de 335 companhias em 61 datas, 10.534 com retorno observado.
   - Essas janelas alimentam os [diagnósticos dos pontos 1 e 4](../revisao_v9_20261003/LEIA_ME.md).
2. **Com correções:** [formacao.json](formacao.json) gera `resultado/`.
   - Aplica as 23 correções de retorno confirmadas (`inputs.return_corrections`).
   - 10.536 retornos observados: DEXP3 e LUPA3 passam a ter retorno, porque a correção traz os negócios da B3 nos dois extremos.

## Conferências contra a v8 ([comparar_v8.py](comparar_v8.py))

- **Calendário:** as mesmas 4.146 datas.
- **Painel de formação das 277:** as 13.950 linhas são idênticas, exceto nas 20 janelas corrigidas. Nelas mudam o retorno, os preços ajustados, a fonte, os excessos sobre o Ibovespa e o CDI e o retorno alternativo do mesmo símbolo; os originais ficam em `return_original_3m` e nas colunas `*_original_3m`.
- **Retornos das 277:** os mesmos valores. Muda só a proveniência:
  - o sha256 do arquivo suplementar, que agora reúne as séries das 335, nas 1.437 linhas da B3;
  - nas 20 linhas corrigidas, o arquivo de correções.
- **Recuperadas:** 3.035 linhas.

Resultado completo: [comparacao_v8_resultado.json](comparacao_v8_resultado.json). Primeira passada: [comparacao_v8_resultado_sem_correcoes.json](comparacao_v8_resultado_sem_correcoes.json).

## Reproduzir (da raiz)

```powershell
& $py -m marketdata.services.formation_panel data/audits/formacao_v9_20261003/formacao_sem_correcoes.json
& $py data/audits/revisao_v9_20261003/retornos/diagnosticar.py
& $py data/audits/revisao_v9_20261003/proventos/classificar.py
& $py -m marketdata.services.formation_panel data/audits/formacao_v9_20261003/formacao.json
& $py data/audits/formacao_v9_20261003/comparar_v8.py data/audits/formacao_v9_20261003/resultado
```
