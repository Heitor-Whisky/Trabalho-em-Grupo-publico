# ff3_v2_24 — LEIA_ME

Base Fama–French de 3 fatores para o Brasil, versão 2.24 — **versão congelada para o trabalho** (principal retrospectiva e sensibilidades; ver
`BASE_CONGELADA_V2_23.md`). **Não é declarada integralmente validada:** leia `RELATORIO_V2_24.md`, `DECLARACOES_V2_23.md` e `../PLANO_V2_24.md`.
O pacote acadêmico está em `../ff3_v3_11` (`ff3_v3_0` a `ff3_v3_9` ficam congelados).

| O quê | Onde |
|---|---|
| Qualidade por posição, ano/carteira e carteira-mês | `dados/qualidade_posicoes_2x3`, `dados/qualidade_por_ano_carteira`, `dados/qualidade_por_carteira_mes` (também no pacote) |
| Três dimensões | `disponibilidade_temporal`, `completude_documental`, `certificacao_final` (e motivos) |
| Variantes de quantidade | `variantes/contemporanea`, `variantes/retrospectiva_sem_coleta_enet`, `variantes/retrospectiva_so_documentadas` |
| Dicionário | `saida/dicionario_de_dados.csv` |
| Testes | `dados/v224_validacoes_independentes`, `scripts/tests`, `fontes/aceite_unificacao.json` |

## Como reproduzir

```powershell
$env:PYTHONIOENCODING = "utf-8"
cd ff3_v2_24\scripts
python run_all.py
python -m pytest -q tests
```
