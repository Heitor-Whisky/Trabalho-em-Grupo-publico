# Pedido ao PC: rodada de 26/12/2026 (Base 4.0, fase F, F3)

Refaz a rodada corrigida com o PR 252 (receita da 026077, valor provado da 024392) e o PR 251 (colunas da DRE sem prova e base antiga). Valem as regras, o ambiente e os comandos de [PEDIDO_RODADA_CORRIGIDA.md](PEDIDO_RODADA_CORRIGIDA.md); muda só o que está abaixo. O commit e o sha256 das regras vão na mensagem que larga o pedido.

## 1. Apagar a rodada da madrugada de 26/12

Só com a resposta do pesquisador ao cartão "Corrigir os erros achados e rodar o motor de novo antes de publicar?". Alvo único: `C:/motor_execucoes/vivo_rodada6`. Antes:

1. nenhum processo do projeto rodando; pasta sem junction nem symlink; inventário novo (arquivos e bytes) guardado;
2. `backup_mestrado/fase_f_corrigida_20261226` (`montagem`, `recibos`, `atribuicao_rodada5`) sem envio pendente ao Google Drive, com os sha256 dos painéis iguais aos do disco.

Apagar só essa pasta e medir o disco: são precisos 52 GB (decimais) livres. Se faltar, parar e avisar.

## 2. Abrir os nomes, por renomear

Sufixo `_26dez_a` (não apagar) em `C:/motor_execucoes/vivo_rodada6_0`, `vivo_rodada6_1` e nas pastas `data/live/rodada6*` da madrugada.

## 3. Código

Descartar a cópia de ensaio de `versionado/live/regras_release/rota_dre_acordo_20261225.json` que ficou preparada na árvore (a versão certa está no commit) e avançar até o commit da mensagem. Depois, a conferência inicial do pedido anterior.

## 4. Três preparos

Os mesmos comandos. Esperado em `trava_regras_curadas`: `rodada6_0` com 2.572 documentos e 24.997 regras; `rodada6_1` e `rodada6` com 2.611 documentos e 25.206 regras, fora só o 124210 v1 e o 125703 v1; nenhuma regra sem aplicar.

## 5. Rodada

Igual: inteira, `--destacado`, sem `--a-partir`, uma coisa por vez, cerca de 3h15.

## 6. Depois

Os mesmos `comparar`, `atribuir` e `publicar ... --so-montar`, com as mesmas 33 regras. `release.json` deve trazer `regras_curadas` preenchido na versão (no ensaio saiu nulo). `pit_no_rewrite` com recusadas: mandar a lista inteira, com as células de todas as companhias.

## 7. Entregar

Copiar para `backup_mestrado/fase_f_20261226b/montagem` o que o pedido anterior lista.
