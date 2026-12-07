# Inventário de limpeza, 07/12/2026

Só leitura: **nada foi apagado.** Cada exclusão precisa da autorização escrita do Heitor no tópico.

## O que foi medido

Medi cada pasta de primeiro nível de três lugares:

- `C:/motor_execucoes`;
- as pastas `data/maintenance/staging_*` do repositório;
- as versões da FF3 no OneDrive (`Trabalho Fama 3 Fatores`).

Para cada pasta, `inventario.csv` traz:

- o tamanho;
- o número de arquivos;
- a última modificação;
- os textos vigentes que citam o nome da pasta.

A medição percorre as pastas com `os.scandir`, sem seguir junctions nem links. **Nenhuma junction foi encontrada.**

Os textos vigentes consultados foram:

- `data/live/catalogo_live.json` e todo `data/live/**/*.json` (releases e bases);
- `data/live/capitalizacao/erro_provado.csv`;
- os `*.md` das cadeias `rodada4_20261205`, `base_capunica_20261204`, `ff3_v2_24_20261207`, `curadoria_mes_novo_20261207` e `ff3_v2_25_preparo_20261207`;
- a memória do projeto.

O catálogo registra 9 releases. A `latest` é a `rodada4_base`.

**Espaço livre em C:** 27 GB de 929 GB (98% usado). O download do RAD em curso vai consumir esse espaço.

## Resumo

| Classe | Pastas | GB |
|---|---|---|
| 1 manter | 64 (18 em motor_execucoes, 8 staging do repo, 38 FF3) | 52,3 |
| 2 candidata a apagar | 13 | 36,9 |
| 3 dúvida | 5 | 2,6 |

## Candidatas (classe 2)

| Pasta | GB | Por que nada vigente depende dela |
|---|---|---|
| vivo_rodada3 | 29,49 | Base viva da rodada 3. A rodada 4 tem a sua própria (`vivo_rodada4`), que é uma cópia separada: conferi que não há hard links entre as duas, então apagar libera os 29,5 GB. Só a citam, como proveniência, as releases `capunica_base`, `rodada3` e `rodada3_base`, todas superadas pela `rodada4_base`. |
| auditoria_20261128_docs | 1,73 | É uma worktree git do branch `claude/project-thread-29wt2h`, limpa e já no origin. Se for aprovada, sai por `git worktree remove`, não apagando a pasta. |
| ff3_v2_24_rodada_antes_fasa_20261207 | 1,68 | Tentativa da 2.24 anterior à correção da FASA. O LEIA_ME da 2.24 só a cita como histórico. |
| wt_frente5 | 1,17 | Worktree git, limpa. O commit c4d12c3f já está em origin/master. Sai por `git worktree remove`. |
| ff3_v2_24_rodada_antes_fre_20261207 | 1,03 | Tentativa da 2.24 anterior ao FRE. |
| vivo_rodada2_base | 0,67 | Servia para preparar a rodada 3, que já rodou em 03/12. |
| vivo_rodada3_base, rodada3_base, rodada3_formacao | 0,81 | Proveniência das releases da rodada 3, superadas. O painel de cada release continua em `data/live/<release>`. |
| auditoria_20261128_base, auditoria_20261128_formacao | 0,26 | Citadas só por `data/live/bases/viva_20261125_auditoria`, que está fora do catálogo de releases. |
| ff3_v2_24_tentativa_eB2_20261207, catalogo_v17_refresh_20261205 | 0,01 | Tentativa descartada; a outra pasta está vazia e ninguém a cita. |

## Dúvida (classe 3)

- **ebitda_divulgado_20261129** (0,91 GB). A frente 6a terminou, mas o LEIA_ME da rodada 4 lista a pasta entre as que a rodada lê. Além disso, os PDFs dos titulares aguardam uma decisão de regra.
- **fre_2010_2012_complemento_20261203** (0,72 GB). É o complemento de `fre_2010_2012`, que fica. Apagar só ele deixaria a coleta pela metade.
- **rad_versoes_20261024** (0,79 GB). São versões do RAD de outubro e nenhuma cadeia vigente as cita. Podem ter pacotes reaproveitáveis no download em curso.
- **safra_20261031** (0,06 GB). Os ZIPs são hard links para arquivos do OneDrive, então apagar não libera espaço.
- **docs_011207_022012_20261205** (0,08 GB). Documentos da regra de quebras da receita.

## FF3 no OneDrive

As versões ficam todas na classe 1:

- ff3_v2 a ff3_v2_22 e ff3_v3_0 a ff3_v3_11 têm menos de 0,11 GB cada.
- ff3_v2_23 tem 5,94 GB e a 2.24 tem 6,61 GB.

A regra é não alterar as versões antigas, então elas só aparecem listadas.

## Repositório

As pastas `data/maintenance/staging_*` somam 0 GB. Guardam só os registros de limpezas anteriores (LEIA_ME, `removidos.csv`), então não há o que ganhar apagando.

## Arquivos

- `inventario.csv`: uma linha por pasta, com classe, motivo, tamanho, data e referências.
- `scripts/`: os scripts de medição e de classificação, em `.py.txt` para não serem executados por engano.
