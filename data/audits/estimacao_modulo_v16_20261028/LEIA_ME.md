# Estimação como módulo do pacote (Fase 3 da v16, 28/10/2026)

A estimação passa a ser o módulo [marketdata/estimation](../../../marketdata/estimation), executado por um só comando:

```
MKL_THREADING_LAYER=sequential python -m marketdata estimate <configuração.json> [--output <pasta>]
```

O comando substitui a cadeia de 14 scripts que se carregavam uns aos outros por `spec_from_file_location`, cada versão trocando constantes
da anterior: de `estimar.py` da v11 até `estimar_v15_5.py`, mais `comparar_mesma_amostra*.py` e `analises_v15_5.py`. Os scripts ficam
como registro, sem edição; a cadeia da v15.5 (`cadeia_v15_5.json`) continua rodando por eles.

## O que há no módulo

| Arquivo | Conteúdo |
|---|---|
| `core.py` | MQO, erro-padrão agrupado (Liang-Zeger), duplo (Cameron, Gelbach e Miller), dupla projeção, p pela t de Student, Newey-West, Driscoll-Kraay |
| `models.py` | dentro da amostra (MQO com efeito de data, efeitos fixos de companhia e data, Fama-MacBeth), fora da amostra (janela expansiva) e comparação de conjuntos aninhados nas mesmas linhas |
| `grid.py` | a grade (amostras, winsorização 2,5/97,5, variantes) |
| `same_sample.py` | básico × ampliado × mercado nas mesmas observações |
| `analyses.py` | tabela principal, magnitudes, wild bootstrap, Driscoll-Kraay, testes fora da amostra, quintis e VIF |
| `compare.py` | comparação por chaves com tolerância e lista de diferenças admitidas (esta trava e, na Fase 5, v16 × v15.5) |
| `run.py` | lê a configuração e grava `grade/`, `mesma_amostra/`, `analises/` e `manifest.json` (sha256 da base, da configuração com LF, do código e de cada saída) |

**Configuração.** Tudo o que antes eram constantes espalhadas está em
[examples/estimate_v15_5.json](../../../examples/estimate_v15_5.json): as 18 amostras, os dependentes, os conjuntos, os mínimos, o
início do teste, as variantes com os seus insumos, os pares, a semente e as réplicas. O arquivo foi gerado por introspecção da cadeia
carregada, não reescrito à mão, e por isso a ordem e os caminhos são os que os scripts usavam.

Uma dependência que estava escondida fica explícita: a variante `convencao_ff3` ainda lê a base v12.2
(`data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet`).

**Transliteração.** As funções têm as mesmas operações, na mesma ordem. As duas trocas em tempo de execução da cadeia viraram
parâmetros:

- `E.in_sample = ...`: o `in_sample` do módulo já tem todas as colunas;
- `E.SETS = ...` no comparador da v12: o par entra como argumento.

## Novo: wild cluster bootstrap por data nos efeitos fixos

Na v15.5, o bootstrap cobria só o MQO com efeito de data. Os efeitos fixos de companhia exigiam refazer a dupla projeção em cada
réplica, e por isso tinham ficado só com Driscoll-Kraay. O módulo faz esse bootstrap:

- **Ajuste restrito:** feito no desenho já projetado.
- **Réplica:** ỹ* = X̃₋ₖ b̃ᵣ + M(ẽᵣ ∘ w), com M a mesma dupla projeção. As médias por data de ẽᵣ ∘ w são zero, mas as médias por
  companhia não, e é por isso que a projeção precisa ser refeita.
- **Vetorização:** as 999 réplicas de cada coeficiente são projetadas de uma vez, como matriz. O t de cada réplica sai de uma soma por
  data, sem inverter matriz por réplica.
- **Mesmo sorteio do MQO:** os dois modelos usam o mesmo sorteio de pesos de Webb, um por conjunto. Por isso as linhas do MQO
  reproduzem as da v15.5 exatamente.
- **Testes:** em `tests/test_estimation_module.py`, a versão vetorizada dá o mesmo p da definição feita réplica a réplica, e o t
  observado é o `t_data` dos efeitos fixos da grade.

Resultado na especificação principal (desde 2012, retorno, 999 réplicas), em
[bootstrap_selvagem_v15_5_modulo.csv](bootstrap_selvagem_v15_5_modulo.csv):

- **Tamanho:** os coeficientes com p do bootstrap abaixo de 5% são os de tamanho, ln ativo (básico e ampliado, 0,000) e ln do valor
  de mercado (mercado, 0,001). Isso confirma o t duplo.
- **ROA no conjunto mercado:** o p do bootstrap é 0,046, igual ao do t por data. O t duplo (agrupado também por companhia) é 1,49, com
  p de 0,14.
- **Momento:** o p do bootstrap é 0,056.

## Trava

O script é [trava_modulo_v16.py](trava_modulo_v16.py), e o resultado está em `trava_modulo_v16.json`. O módulo rodou com
`examples/estimate_v15_5.json` numa pasta temporária (1.545 s) e cada saída foi comparada pelas chaves com a de
`data/audits/estimacao_v15_5_20261028`. A tolerância é relativa de 1e-9 (a da v15.3) ou absoluta de 1e-12, com NaN igual a NaN.

| Saída | Linhas comparadas | Resultado | Maior diferença relativa |
|---|---|---|---|
| `dentro_da_amostra.csv` | 5.040 | iguais | 1,4e-10 |
| `fora_da_amostra.csv` / `_por_ano.csv` | 2.304 / 16.128 | iguais | 8e-13 / 1,3e-11 |
| `previsoes.parquet` | 3.191.572 | iguais | 1,2e-9 (ver abaixo) |
| `comparacao_mesma_amostra.csv` / `_por_ano.csv` | 360 / 2.520 | iguais | 8e-13 / 7e-13 |
| `previsoes_mesma_amostra.parquet` | 428.924 | iguais | 2,1e-10 |
| análises (tabela principal, magnitudes, Driscoll-Kraay, testes fora da amostra, quintis, VIF) | 57, 57, 38, 54, 54, 76 | iguais | até 1,2e-12 |
| `bootstrap_selvagem.csv` | 19 do MQO | iguais (diferença 0) | as 19 linhas dos efeitos fixos são as únicas novas admitidas |
| `resumo.json` (grade e mesma amostra) e o resumo das análises | — | iguais fora do campo de caminho | — |

**O piso absoluto de 1e-12.** Uma das 3,19 milhões de previsões do Fama-MacBeth diferiu em 1,4e-14. Essa previsão vale 0,0000115 pp,
contra um valor típico de 1,36 pp. Por estar tão perto de zero, a diferença relativa deu 1,2e-9, acima de 1e-9. A maior diferença
absoluta de todas as previsões do Fama-MacBeth é 3,6e-13. O piso de 1e-12 pp foi acrescentado por isso: perto de zero, a tolerância
relativa não tem sentido.

**O que a trava não faz:** as diferenças nos últimos algarismos vêm da MKL e não são eliminadas. A comparação da v15.3 já registrava o
mesmo; por isso a trava usa tolerância e não bytes.

## O que fica para depois

Diferença de definição encontrada na transliteração e não corrigida (corrigir mudaria resultados entregues):

- No MQO, o t por data do bootstrap usa o desenho projetado por data (FWL), com k igual ao número de regressoras.
- O `t_data` da grade usa o desenho com as dummies de data, cujo k é maior.
- Os dois diferem só pelo fator de amostra pequena (n − 1)/(n − k).
- Nos efeitos fixos os dois coincidem.
