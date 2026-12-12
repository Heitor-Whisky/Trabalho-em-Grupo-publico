# Prova de equivalência da cadeia da base no pacote (12/12/2026)

Decisão do Heitor (12/12/2026, 12:46 UTC): a cadeia da base sai dos scripts em `data/audits` e `data/research` e vira o comando
`python -m marketdata cadeia-base`, com os insumos de cada etapa declarados. Antes de valer, a cadeia do pacote tem de refazer a base da
rodada5 já montada pelos scripts (`C:/motor_execucoes/vivo_rodada5_base`, recibos em `data/audits/rodada5_base_20261212`) com todo arquivo
de dados igual por sha256. A referência é o retrato que o PC gravou às 12:50 UTC, antes de qualquer mudança
(`data/audits/conferencia_20261209/pc/parte_r5f/retrato_referencia.json` no branch `claude/rodada5-base-scripts-20261212`).

## Roteiro no PC

Fora de rodada pesada, uma etapa por vez, ambiente do `CLAUDE.md`.

1. Pôr de lado a montagem dos scripts, sem apagar (renomear):
   - `C:/motor_execucoes/vivo_rodada5_base` → `C:/motor_execucoes/vivo_rodada5_base_scripts`
   - `data/audits/rodada5_base_20261212` → `data/audits/rodada5_base_20261212_scripts`
2. No branch do PR da cadeia, conferir a ordem: `python -m marketdata cadeia-base config/cadeia_base/rodada5_base.json plano`.
3. Rodar os comandos na ordem impressa. O preflight sem `--retomar`. Se a vigia parar uma etapa por abertura fora da declaração,
   não contornar: anotar o arquivo e o motivo e parar a prova (a lista é parte da prova).
4. A trava vai reprovar como na referência (main 11.771 → 11.704, look-ahead do TTM). É esperado: a prova é de equivalência; a regra
   nova da trava entra depois, no módulo.
5. Comparar: `python data/audits/cadeia_base_20261212/comparar_retrato.py <retrato_referencia.json>`. Grava `prova_equivalencia.json`
   nesta pasta e sai com código 1 se algo reprova.
6. Publicar no privado (`pc/parte_cadeia`): `prova_equivalencia.json`, `aberturas/*.csv` e o log de cada comando.
7. Depois da prova: apagar a montagem nova e devolver os nomes do passo 1, para que a base dos scripts continue sendo a referência até o
   merge (pede OK, por ser staging).

## O que pode diferir

Só os recibos JSON da cadeia, nos campos que registram o código: `identidade` (os scripts viraram módulos do pacote, e a configuração da
rodada entra na identidade) e, no `preflight.json`, `checagens.congelados` (saem `montar.py` e a trava do Bloco 8, entram a configuração da
linhagem e as tabelas curadas que eles liam). Arquivos novos (`aberturas/<etapa>.csv`) ficam listados. Os scripts e logs da pasta antiga não
têm par. Qualquer outra diferença reprova e vai ao tópico com o arquivo e o campo.
