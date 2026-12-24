# Pendências e decisões abertas

O que está aberto no instrumento: a base viva (refeita a cada rodada inteira do motor; rodada5 em 12/12/2026) e as regras que ainda faltam. A **v17 é a âncora** da pesquisa e só muda com erro novo comprovado; a evolução do programa segue [PLANO_INSTRUMENTO.md](PLANO_INSTRUMENTO.md). Cada item sai daqui quando é resolvido; o registro do que foi feito fica nos commits e nos LEIA_ME. O que foi feito até a v17 (seções "Feito na v15" a "Feito na v16.2") está em [PENDENCIAS_FEITAS_ATE_V17.md](PENDENCIAS_FEITAS_ATE_V17.md).

Desde 13/12/2026 as pendências ficam em arquivos por tema em [pendencias/](pendencias/), e este arquivo é a porta de entrada: o que falta para a Base 4.0 (0s), o índice dos temas e onde está cada seção antiga. Os rótulos das seções (0i a 0s, 2 a 4) continuam os mesmos dentro dos arquivos, porque o código e os LEIA_ME os citam (por exemplo, "PENDENCIAS 0q"). Nenhum arquivo de pendências passa de 40 KB; um tema que crescer além disso se divide.

## 0s. O que falta para a Base 4.0 (24/12/2026)

As melhorias pausadas em 12/12/2026 foram retomadas pelo [plano de implementação](PLANO_IMPLEMENTACAO_20261212.md) e quase todas entraram. A Base 4.0 sai da rodada inteira nova, cujo roteiro está em [FASE_F_RODADA_INTEIRA.md](FASE_F_RODADA_INTEIRA.md). Os itens abaixo são os que restam, na ordem em que travam.

| Item | Trava a Base 4.0? | Quem e onde |
| --- | --- | --- |
| **FF3 2.25 definitiva.** Faltam a leitura das 16 linhas com quantidade antiga e a tesouraria contraditória | Sim | Computador; [quantidade](pendencias/ff3_2_25_quantidade.md) e [alertas](pendencias/ff3_2_25_alertas.md) |
| **O `antes` do registro do erro provado** sobre a saída definitiva da 2.25 (as 17 linhas da GOL, as 40 com documento, 021148, 014320 e 023485) | Sim, logo depois da 2.25 | Computador e nuvem; [capitalização](pendencias/capitalizacao_no_pacote.md) |
| **Séries da B3 refeitas** com os 357 eventos documentados e as parcelas iguais | Sim | Computador; [retornos](pendencias/estresse_retornos_cadastro.md) |
| **Janelas com direito de subscrição** na cadeia da base (nove janelas) | Sim; regra em revisão | Nuvem; [retornos](pendencias/estresse_retornos_cadastro.md) |
| **Contagens que só a rodada dá:** obra de concessão, marcas novas de zero, janelas sem segunda fonte, memória da etapa `camadas` | São controles da fase F | Computador; [contas e versões](pendencias/contas_e_versoes.md) e [rodada](pendencias/rodada_e_publicacao.md) |
| **Documentos que só o RAD tem** fora do pedido já autorizado | Não: ficam NA ou como estão | Computador; [lista única](pendencias/documentos_so_no_rad.md) |
| **CTAX11, 23 linhas de mais de uma classe e 324 aumentos sem ata** | Não: limite registrado | [Quantidade](pendencias/quantidade_de_acoes.md) |
| **EBITDA divulgado, coleta 6b** | Não | [EBITDA divulgado](pendencias/ebitda_divulgado.md) |

## Temas

| Arquivo | O que tem | Seções |
| --- | --- | --- |
| [dre_rota_unica.md](pendencias/dre_rota_unica.md) | Uma rota para a DRE inteira, ordem das rotas, conferências na trilha, lucro dos controladores, arredondamento | 0p (auditoria) |
| [dre_acumulado_e_trimestres.md](pendencias/dre_acumulado_e_trimestres.md) | 014346 em 2024-09 e o primeiro trimestre contraditado pelo ITR seguinte | 0p (auditoria) |
| [auditoria_e_lucro_20261208.md](pendencias/auditoria_e_lucro_20261208.md) | Como ficou cada achado da auditoria de 08/12, TTM de lucro (A3), data da prova do erro provado, menores do estresse | 0p |
| [liquidez_da_classe.md](pendencias/liquidez_da_classe.md) | Classe sem negócio: limite de 9 dos 11 meses; 008605 e o grupamento de 2016 | 0p (auditoria) |
| [quantidade_de_acoes.md](pendencias/quantidade_de_acoes.md) | O que falta de quantidade, decisões sobre aumento, giro e units, saltos de 20% a 50% (A4) | 0p |
| [contas_e_versoes.md](pendencias/contas_e_versoes.md) | Obra de concessão no capex, ativo médio com a companhia-veículo (A1), versão 1 ausente (A2), comparativo zerado ou copiado | 0p |
| [capitalizacao_no_pacote.md](pendencias/capitalizacao_no_pacote.md) | Capitalização única no pacote, etapas 1 a 7 e curadoria do mês novo | 0o |
| [ff3_2_25_quantidade.md](pendencias/ff3_2_25_quantidade.md) | FF3 2.25: quantidade de ações, abertos dos PRs 128, 130, 131 e 133 | 0o |
| [ff3_2_25_alertas.md](pendencias/ff3_2_25_alertas.md) | FF3 2.25: leitura dos alertas da série de referência, PR 145 | 0p |
| [ebitda_divulgado.md](pendencias/ebitda_divulgado.md) | EBITDA divulgado no pacote e o juiz no motor; plano de melhorias de 28/11 | 0o, 0m |
| [documentos_so_no_rad.md](pendencias/documentos_so_no_rad.md) | A lista única do que só se baixa no computador: o já pedido e o do pedido seguinte | 0s |
| [estresse_retornos_cadastro.md](pendencias/estresse_retornos_cadastro.md) | Deslistagem, arrendamento, Yahoo contra B3, dia-ex (B1 a B4) e menores da segunda bateria | 0q |
| [rodada_e_publicacao.md](pendencias/rodada_e_publicacao.md) | Rodada5 e a publicação por regra; curadoria e ordem do preparo; cadeia e curadoria que continuam | 0r, 0n, 2, 3 |
| [v17_errata_e_antigos.md](pendencias/v17_errata_e_antigos.md) | Revisão do Bloco 6, Bloco 8, errata da v17, limitações da v17 e itens antigos | 0j, 0k, 0l, 0i, 4 |

O que foi feito até a v17 está em [PENDENCIAS_FEITAS_ATE_V17.md](PENDENCIAS_FEITAS_ATE_V17.md). O registro do que foi feito depois fica nos commits e nos LEIA_ME; um item resolvido sai do arquivo do tema.
