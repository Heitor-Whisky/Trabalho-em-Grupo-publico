# Complemento dos FREs de 2010 a 03/2012 (capitalização única, parte B) — 03/12/2026

O que foi feito, no computador do pesquisador, sobre o commit ff625e5:

1. `listar.py.txt` montou a lista a partir do índice aberto da CVM (`capital_2011_2019_20261129/fontes/fre_cia_aberta_{2010,2011,2012}.zip`). Entram todas as versões entregues de 01/01/2010 a 31/03/2012 pelas 25 companhias da parte B, menos as que já estavam baixadas com status ok no registro do 7d.
   - Há 382 FREs dessas companhias no índice de 2010 a 2012. Desses, 209 foram entregues no período, 2 já estavam baixados e **207 entraram na fila** (`lista_a_baixar.csv`; o índice inteiro está em `indice_25.csv`).
   - O FRE 7951 da 017639 está no índice (versão 13, entregue em 13/05/2011, referência 2010) e foi baixado.
   - **BR_CVM_004758 e BR_CVM_012696 não têm nenhum FRE no índice de 2010 a 2012**, por isso não houve o que baixar. Os valores dessas duas seguem sem FRE e ficam NA, com causa.
   - Nenhuma referência tem buraco na numeração das versões, o que indica que o índice aberto guarda todas as versões dessas companhias.
2. `baixar.py.txt` é cópia da lógica do `baixar_fre.py` do 7d. Ele baixou do RAD para `C:/motor_execucoes/fre_2010_2012_complemento_20261203`: **207 de 207 ok, nenhuma falha**, 723 MB, sem bloqueio nem indisponibilidade. O registro está em `fre_baixados.csv`, com sha256 de cada pacote. Os pacotes não estão no repositório.
3. `ler_fre.py.txt` é o leitor do 7d. Só mudou uma coisa: as pastas do registro e dos pacotes passam a vir por argumento. Ele rodou com `python -I`.
   - **207 documentos lidos, 0 com erro**, 674 posições de capital (`fre_capital_lido.csv`, mesmas colunas do 7d; `fre_capital_documentos.csv`, uma linha por documento).
   - 165 documentos têm quantidade maior que zero fora do capital autorizado. Os outros 42 têm só capital autorizado, ou quantidade zero.
   - Seis companhias não têm nenhum documento com quantidade nesse período: 004723 (6 FREs), 006017 (3), 012840 (3), 013412 (2), 013854 (2) e 014524 (16).
   - Duas posições da 017973 (documentos 2013 e 2171) têm data de aprovação depois da entrega. Elas foram lidas como estão, e quem usar os dados decide o que fazer com elas.

Nada foi aplicado à base. Os arquivos são só os insumos para refazer a parte B.
