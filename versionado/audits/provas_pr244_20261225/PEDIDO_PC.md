# Provar no PC três ferramentas do PR 244

Só depois de a Base 4.0 estar publicada e de o código do PC avançar para um master que contenha 34a14a03. Só leitura: nada em `versionado/` nem na v17 muda. Uma por vez, sempre pelo `conferir`. Nunca durante uma rodada.

Antes: `git status` limpo; variáveis do CLAUDE.md definidas (`MKL_THREADING_LAYER`, `MKL_CBWR`, `PYTHONUTF8`, `PYTHONHASHSEED`); ao menos 10 GB livres no C:. Saídas numa pasta nova, `C:/motor_execucoes/provas_pr244`. Se a pasta existir, pare e avise.

1. **Conferências sobre a v17** (resultado conhecido, serve de controle)
   `python -m marketdata conferir --esperar --teto 4 scripts/conferir_rodada.py leitura v17 --saida C:/motor_execucoes/provas_pr244/leitura_v17.json`
   `python -m marketdata conferir --esperar --teto 4 scripts/conferir_rodada.py catalogo v17 --saida C:/motor_execucoes/provas_pr244/catalogo_v17.json`
2. **Conferências sobre a definitiva**, com o nome da release publicada (ou o caminho da pasta com `release.json`)
   `... scripts/conferir_rodada.py leitura rodada6 --release <release> --saida C:/motor_execucoes/provas_pr244/leitura_rodada6.json`
   `... scripts/conferir_rodada.py catalogo rodada6 --release <release> --saida C:/motor_execucoes/provas_pr244/catalogo_rodada6.json`
   Comparar com o que `versionado/audits/instrumento_20261031/conferir_leitura.py` e a conferência do catálogo deram na montagem: os totais têm de bater.
3. **Prova das regras curadas, com ensaio em duas companhias** (cerca de 11 minutos, mais o ensaio)
   `python -m marketdata conferir --esperar --teto 4 scripts/provar_regras.py C:/motor_execucoes/provas_pr244/provar_regras --companhias 019305 002577 --regras DVA_DEPRECIATION_ZEROED_`
4. **Busca de erros de conta com as linhas da v17**
   `python -m marketdata conferir --esperar --teto 4 scripts/gerar_regras_de_conta.py C:/motor_execucoes/provas_pr244/busca data/raw/safras/20261224`
   Esperado: perto das 136 janelas propostas de `versionado/audits/busca_erros_de_conta_20261225/alem_do_catalogo.csv`, provavelmente menos, porque a v17 inteira traz as correções de escala.

De cada uma: código de saída, tempo, pico de memória e a última parte da tela. Código diferente de 0 não é para corrigir nem contornar: mande a mensagem inteira e siga para a próxima. Copie para `G:/Meu Drive/backup_mestrado/provas_pr244_20261225` os JSON, o recibo da prova e os CSV da busca (arquivos de até 9 MB; não copie parquet). Não apague nada.
