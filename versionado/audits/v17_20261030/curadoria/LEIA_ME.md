# Curadoria da v17 (Fase 2, 30/10/2026)

Evidência e decisão por caso, sem mudar dados. As Fases 3, 4 e 5 aplicam estas listas. Regra de saída: caso sem prova fica como está ou NA, com o motivo. Cada tema tem o próprio `LEIA_ME.md` e `decisoes.csv`. As pastas `fontes/` (1 GB) ficam fora do git; url, sha256 e data estão nos índices de cada tema.

Os efeitos em linhas são **previsões**: os de escopo vêm de simulação em memória, e só a rodada confirma.

| Tema | Decisão | Alcance previsto |
|---|---|---|
| Valor de mercado (`capitalizacao/`) | 77 linhas corrigidas por documento entregue até a formação: Schulz 48, Altona 6, TCNO 11, POSI3 6, e GMAT3, PRIO3, RDNI3, DOTZ3, JFEN3 e NEXP3 com 1 cada | 77 na base, 69 no mercado; 194 linhas da triagem não examinadas |
| Sucessões (`sucessoes/`) | 5 pares com relação de troca provada; LAND3 ← TESA3 não é sucessão | 27 betas, 2 momentos, 36 betas mudam, até 15 linhas no mercado |
| Escopo e zerados (`escopo/`) | 28 entradas de política, 3 de escala, 966 regras de zero, 818 de fator | +4 básico, +26 ampliado, +14 mercado |
| Retornos (`retornos/`) | 2 corrigir (CTSA3, OIBR3), 5 suspender (GSHP3, TASA4 e 3 do E10), 305 manter | 1 corrigido e até 4 suspensos na base; 25 formações com momento afetado |
| FCO (`fco/`) | 35 reclassificação real, 20 falso positivo, 2 TTM errado, 9 sem prova, 1 fora da regra; tolerância de 5 pp do ativo médio | 42 linhas marcadas |
| Comparabilidade (`comparabilidade/`) | 30 alertas novos: Raia e 4Bio 5, FCO 25 | 28 na base, 22 no mercado |
| Pendências (`pendencias/`) | 18 itens classificados; 2 abertos: direitos no preço mínimo e TIET 2017 | |

**Conta 2.03.09** (`medicao_2_03_09.json`): o passo que o plano tratava como pesado leva 2,2 s e 1,6 GB sobre os 205 arquivos `accounting_released`. São 40.095 linhas, um único rótulo, e 338 das 352 companhias da base têm a conta, 12.037 linhas não zero no exercício corrente.

**Hipóteses da revisão geral corrigidas pela curadoria:**
- GMAT3 e PRIO3 não leram ações em circulação: o emissor preencheu o campo errado.
- GSHP3 não é bonificação, e sim parcela in natura de uma cota de FII.
- Dos 14 momentos nulos das sucessões voltam 2, não 14.
- Locamerica: bastam 65995 e 73882; 64636 fica dispensada.
- Mater Dei: a formação 2021-12 fica NA (sem balanço em 30/09/2020); voltam 2022-03, 2022-06 e 2022-09.
- TIM 2T22 e 3T22 e Unipar 2T13 continuam NA.

`conferir_amostra.py` recalcula as contagens e amostra os casos centrais.
