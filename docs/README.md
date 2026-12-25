# Documentação por finalidade

## Conhecimento

| Documento | Assunto |
|---|---|
| [Base de conhecimento](conhecimento/LEIA_ME.md) | Peculiaridades da CVM, decisões metodológicas e achados de pesquisa |
| [CONSULTA.md](operacao/CONSULTA.md) | Ler fundamentos sem look-ahead |
| [COLETA_MERCADO_JANEIRO.md](operacao/COLETA_MERCADO_JANEIRO.md) | Coletar o mercado em 05/01/2027, ou fechar a base sem ele |
| [ESTUDOS.md](operacao/ESTUDOS.md) | Testar uma hipótese nova sobre a base congelada |
| [ATUALIZACAO.md](operacao/ATUALIZACAO.md) | Levar documentos novos da CVM ao painel, e quando o incremental compensa |

## Extrator

| Documento | Assunto |
|---|---|
| [Leitura sugerida](extrator/LEIA_ME.md) | Ordem de leitura e execução do extrator genérico |
| [EXTRACTOR_GUIDE.md](EXTRACTOR_GUIDE.md) | Instalação isolada, seleção, interface e CLI |
| [DATA_CONTRACTS.md](DATA_CONTRACTS.md) | Produtos distintos, versões, contexto e diagnósticos |
| [EXTERNAL_REFERENCE.md](EXTERNAL_REFERENCE.md) | Referência externa e exportação de pesquisa |
| [REPORTED_FUNDAMENTALS.md](REPORTED_FUNDAMENTALS.md) | Contas reportadas e resultados derivados |
| [MARKET_PRODUCTS.md](MARKET_PRODUCTS.md) | Liquidez, eventos e produtos de mercado |
| [PRICE_ADJUSTMENTS.md](PRICE_ADJUSTMENTS.md) | Preços ajustados por eventos e proventos |
| [DOCUMENTED_DELIVERY.md](DOCUMENTED_DELIVERY.md) | Regeneração e exportação documentada |

## Contratos do motor de derivados

| Documento | Assunto |
|---|---|
| [COMPARABILITY_POLICIES.md](COMPARABILITY_POLICIES.md) | Políticas A e B e valores divulgados |
| [ACCOUNTING_BASIS.md](ACCOUNTING_BASIS.md) | Compatibilidade de bases contábeis nas derivações |
| [QUARTERLY_RESEARCH.md](QUARTERLY_RESEARCH.md) | Fundamentos em corte de conhecimento |
| [TTM_AND_DDA_ROUTES.md](TTM_AND_DDA_ROUTES.md) | Rotas TTM e abrangência da D&A |
| [RECOVERY_ROUTES.md](RECOVERY_ROUTES.md) | Recuperação de janelas e componentes |
| [INTEGRATED_ANALYTICAL_CONTRACT.md](INTEGRATED_ANALYTICAL_CONTRACT.md) | Contrato de dependências da integração |
| [ADVANCED_RESEARCH.md](ADVANCED_RESEARCH.md) | Indicadores de pesquisa configuráveis |
| [RESEARCH_CONVENTIONS.md](RESEARCH_CONVENTIONS.md) | Convenções analíticas e equivalência temporal |
| [FLEXIBLE_FUNDAMENTALS.md](FLEXIBLE_FUNDAMENTALS.md) | Cenário flexível de fundamentos |
| [FUNDAMENTAL_CONTINUITY.md](FUNDAMENTAL_CONTINUITY.md) | Continuidade de fundamentos sem preenchimento |
| [ACCOUNTING_CONTROLS.md](ACCOUNTING_CONTROLS.md) | Consistência de contas e correções documentadas |
| [INCOME_ATTRIBUTION_CONTROLS.md](INCOME_ATTRIBUTION_CONTROLS.md) | Lucro total e atribuição do resultado |
| [DOCUMENTARY_EVIDENCE.md](DOCUMENTARY_EVIDENCE.md) | Evidência externa de compatibilidade contábil |
| [DOCUMENTARY_METADATA.md](DOCUMENTARY_METADATA.md) | Correções documentadas de datas |
| [DOCUMENTARY_ACCOUNTS_AND_CONTINUITY.md](DOCUMENTARY_ACCOUNTS_AND_CONTINUITY.md) | Contas documentais e documentos concorrentes |

## Método da pesquisa

[pesquisa/LEIA_ME.md](pesquisa/LEIA_ME.md) é a entrada dos documentos do método da pesquisa (conceitos, variantes, lacunas, universo e pendências).

## Operação

| Documento | Assunto |
|---|---|
| [ORGANIZACAO.md](operacao/ORGANIZACAO.md) | Mapa do projeto e regras das execuções pesadas |
| [VERSIONADO.md](operacao/VERSIONADO.md) | `versionado/` (no git) e `data/` (só local): regra por arquivo e `localizar` |
| [CLI.md](operacao/CLI.md) | Referência de todos os comandos, gerada do código |
| [COMO_FAZER_UMA_VERSAO.md](operacao/COMO_FAZER_UMA_VERSAO.md) | Roteiro de uma versão, das rodadas ao selo |
| [RETENCAO.md](operacao/RETENCAO.md) | O que preservar e como encerrar um trabalho |
| [DEPENDENCIAS_P314.md](operacao/DEPENDENCIAS_P314.md) | Ambiente Python de referência, reparos e riscos |
| [GIT_VERSIONAMENTO.md](GIT_VERSIONAMENTO.md) | O que o Git registra, o que fica só em disco e a regra de retenção |

## Entrega

[Entrega atual](../ENTREGA_FINAL/ATUAL/LEIA_ME.md) e [catálogo](../ENTREGA_FINAL/catalogo.json).

Os contratos técnicos mantêm os caminhos para não quebrar referências no código e nos testes.
