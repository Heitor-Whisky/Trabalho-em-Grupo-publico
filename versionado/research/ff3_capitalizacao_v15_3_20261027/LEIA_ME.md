# Capitalização documental do FF3 da v15.3 (27/10/2026)

É a capitalização da [v15](../ff3_capitalizacao_v15_20261024/LEIA_ME.md) com a quantidade de ações corrigida por potência de 10 em 11 companhias. Responde à auditoria da base v15.2 de 27/10/2026, que achou 8 linhas da base com o valor de mercado cerca de 1000 vezes (ou 100 vezes) fora. A [formação v15.3](../../audits/formacao_v15_3_20261027/LEIA_ME.md) lê este arquivo.

Para executar, a partir da raiz:

```
python data/research/ff3_capitalizacao_v15_3_20261027/corrigir.py
```

O script confere o sha256 da origem (o `saida_sha256` do manifesto da v15, `5475e416…1837`). É idempotente: se as saídas já existem com o mesmo conteúdo, não grava nada; se existem com outro conteúdo, recusa.

## A causa

O FF3 só sabe a escala de um ITR ou DFP (unidades ou milhares) comparando-o com o FRE da companhia. Antes do primeiro FRE, a marca é `sem_fre_para_comparar`, e o FF3 assume unidades. Nas companhias listadas por volta de 2020 e 2021, os primeiros ITR estavam em milhares. Assim, a quantidade de ações ficou 1000 vezes abaixo até o primeiro FRE, e o valor de mercado também. Na Automob, a quantidade de um documento veio 100 vezes acima por seis meses e voltou.

## A regra

Uma quebra é uma mudança da quantidade de ações de uma classe por 10^k, com |k| ≥ 2, entre dois meses vizinhos. O FF3 não registra evento de capital entre eles (nenhuma emissão, fluxo ou conversão), e o preço fica contínuo (razão entre 1/3 e 3).

1. **Salto e volta** (`salto_e_volta`): a quantidade sobe ou cai por 10^k e depois volta exatamente por 10^−k ao nível de antes. Os meses entre as duas quebras são divididos por 10^k.
2. **Nível até a quebra** (`nivel_ate_a_quebra`): uma quebra para cima (k ≥ 2) sem volta. O script anda para trás enquanto a quantidade de meses vizinhos muda menos de 3 vezes e multiplica esses meses por 10^k. É a regra 1 da v12.3 (`git show 2b2b7c3:data/research/ff3_capitalizacao_v12_3_20261018/corrigir.py`).
3. **Quebra para baixo sem volta**: fica registrada em `quebras_sem_correcao` e não é corrigida. É a classe especial da Copel, PNC 2026-05, com efeito de R$ 15.885 num valor de R$ 47 bilhões.

Em cada linha corrigida, `q_` e `me_` da classe e `me_documental` mudam pelo mesmo fator. O valor corrigido confere com o `mktcap_serie_v2` da B3 nas linhas da base (razão próxima de 1). O `mktcap_serie_v2` serve só de diagnóstico: ele concorda com o erro na Nordon de 2010 a 2014.

## O que muda

Mudam 127 linhas mensais de 11 companhias. As outras linhas ficam idênticas célula a célula, e o esquema e a ordem não mudam. O script falha se as quebras achadas não forem exatamente as esperadas (`EXPECTED`).

| Companhia | Quebra | Meses corrigidos | Regra |
|---|---|---|---|
| Nordon (009083) | 2015-05 | 2010-08 a 2015-04 | nível até a quebra |
| Allpark (024953) | 2021-05 | 2020-07 a 2021-04 | nível até a quebra |
| Lojas Quero Quero (025038) | 2021-05 | 2020-08 a 2021-04 | nível até a quebra |
| D1000 (025046) | 2021-05 | 2020-11 a 2021-04 | nível até a quebra |
| Petz (025089) | 2021-03 | 2020-09 a 2021-02 | nível até a quebra |
| Enjoei (025259) | 2021-05 | 2020-11 a 2021-04 | nível até a quebra |
| Allied (025330) | 2022-05 | 2021-05 a 2022-04 | nível até a quebra |
| Sendas (025372) | 2021-05 | 2021-03 a 2021-04 | nível até a quebra |
| Livetech (025895) | 2022-02 | 2021-07 a 2022-01 | nível até a quebra |
| Terra Santa (026000) | 2022-05 | 2021-11 a 2022-04 | nível até a quebra |
| Automob (027707) | 2025-11 (k = 2), volta em 2026-05 | 2025-11 a 2026-04 | salto e volta |

Na base v15.2 isso alcança 8 linhas, de 6 companhias: Allpark, Quero Quero e D1000 em 2021T1, Allied em 2021T4 e 2022T1, Terra Santa em 2022T1 e Automob em 2025T4 e 2026T1. As outras 5 companhias só têm meses corrigidos fora da base, mas a formação os usa nos limites de winsorização por data.

## O que fica como está

- **Allied 2021-04 e D1000 de 2020-08 a 2020-10:** os documentos também são de escala indeterminada, mas a quantidade muda 9,7 e 13,4 vezes até o nível corrigido, com evento registrado pelo FF3. Não é potência de 10 exata, e nenhum desses meses é de formação da base.
- **Candidatos sem quebra exata** (`candidatos_sem_quebra_exata` no manifesto): meses de escala indeterminada cujo valor difere do `mktcap_serie_v2` por 100 ou 1000 vezes, mas sem quebra exata no primeiro FRE, porque a listagem trouxe ações novas. Nenhum é linha da base v15.2.
- **Outras divergências contra o `mktcap_serie_v2`** (Blue Tech, Viver, Contax, Springer e outras): pedem verificação documental. Não são erro de escala com evidência e ficam fora desta versão.

## Saídas

- `capitalizacao_documental_contemporanea.parquet`: a capitalização corrigida, com o mesmo esquema da v15.
- `correcoes_capitalizacao_v15_3.csv`: uma linha por mês e classe corrigidos (companhia, mês, classe, fator, quantidade e valor antes e depois, e a evidência).
- `manifest.json`: as origens, as quebras (corrigidas e sem correção), as linhas da base v15.2 alcançadas, os candidatos sem quebra exata, as notas e os sha256 do código e das saídas.
