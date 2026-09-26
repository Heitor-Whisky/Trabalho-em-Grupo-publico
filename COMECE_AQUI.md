# Programa e entrega do mestrado

Este é o ponto de entrada atual do projeto. A entrega final de comparação é o **fechamento A/B de 18/09/2026**. “Final” identifica o fechamento técnico; **B continua um cenário experimental**, não uma metodologia principal aprovada.

## 1. Consultar e compartilhar

| Conteúdo | Abrir |
|---|---|
| Excel documentado, cobertura, dicionário, seleção e restrições | [COMPARACAO_AB_FECHADA.xlsx](data/audits/fechamento_ab_20260918/comparison/COMPARACAO_AB_FECHADA.xlsx) |
| Conclusão técnica e limitações | [RELATORIO_FECHAMENTO_AB.md](data/audits/fechamento_ab_20260918/RELATORIO_FECHAMENTO_AB.md) |
| Política A: painel completo | [Parquet](data/audits/fechamento_ab_20260918/comparison/painel_A.parquet) · [CSV](data/audits/fechamento_ab_20260918/comparison/painel_A.csv) |
| Política B: painel completo sob hipótese | [Parquet](data/audits/fechamento_ab_20260918/comparison/painel_B.parquet) · [CSV](data/audits/fechamento_ab_20260918/comparison/painel_B.csv) |
| Uso, exportação e retomada | [USO_E_REPRODUCAO.md](data/audits/fechamento_ab_20260918/USO_E_REPRODUCAO.md) |
| Histórico e localização dos materiais | [ENTREGA_FINAL/INDICE.md](ENTREGA_FINAL/INDICE.md) |

Os painéis mantêm 277 companhias e 14.106 observações por política. Nulos e restrições permanecem. As 109 variáveis incluem aliases e variantes; não são 109 conceitos independentes. Não preencher A com B nem combinar variantes de ROIC, dívida ou EBITDA silenciosamente.

## 2. Executar o programa

```powershell
# Na raiz do projeto, com o ambiente já validado:
.test_runs/round11_env/Scripts/python.exe -m streamlit run ui/app.py
.test_runs/round11_env/Scripts/python.exe -m marketdata --help
```

O programa genérico está em `marketdata/` e `ui/`. As configurações ficam em `config/`, `config.yaml` e nos JSONs externos de cada execução. A pesquisa não é requisito para fazer uma nova extração.

**Não apague `.test_runs/round11_env`: ele é o ambiente Python validado, apesar do nome da pasta.** Também devem permanecer a geração apontada por `data/current.json`, as fontes brutas, os snapshots Yahoo e os documentos oficiais. [README técnico](README.md).

## 3. Organização e limpeza

As pastas físicas das bases preservadas não foram renomeadas: configurações, manifestos e comandos de reprodução dependem desses caminhos. Este índice organiza o acesso sem quebrá-los ou duplicar bases volumosas.

- **Uso atual:** fechamento A/B indicado acima.
- **Evidência histórica:** relatórios, painéis anteriores, configurações e controles que explicam as decisões.
- **Suporte técnico:** código, ambiente, fontes, geração operacional, caches de dados válidos e linhagem.
- **Descartado:** somente Parquet de seis tentativas A/B interrompidas, autorizados pelo usuário, e caches regeneráveis identificados. Configurações, logs, checkpoints e relatórios das tentativas permanecem.

Consulte o [relatório da organização](data/maintenance/organizacao_20260918/RELATORIO_ORGANIZACAO.md) e o [inventário individual de exclusões](data/maintenance/organizacao_20260918/deletion_inventory.csv). Um arquivo antigo não foi tratado como descartável apenas pela idade ou pelo nome da rodada.
