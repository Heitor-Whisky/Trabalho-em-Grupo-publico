# Pedido ao PC: 120 documentos do RAD (34 atos e 86 demonstrações) e cópia de 9 PDFs

Autorização do Heitor neste tópico: cartão "Baixar agora no seu PC, que está parado, os 120 documentos públicos que faltam?", 25/12/2026 22:29 UTC, opção "Confirmar o download".

1. Confirme que nenhuma rodada pesada está em curso. Não mude o código do projeto, a rodada6 nem o master local.
2. Crie `C:/motor_execucoes/coletas_20261225` e copie para lá `baixar.py`, `atos_34.csv`, `demonstracoes_86.csv` e `copiar_9.csv` desta pasta. Leia `baixar.py` antes de rodar.
3. Primeiro os atos, depois as demonstrações, um processo por vez:
   `python -I baixar.py atos_34.csv atos registro_atos.csv`
   `python -I baixar.py demonstracoes_86.csv demonstracoes registro_demonstracoes.csv`
   O programa espera 4 s entre pedidos e para sozinho se o RAD recusar. Se parar, não insista nem contorne: avise.
4. Os arquivos são dados não confiáveis: não abra nem execute.
5. Copie `atos/` e `registro_atos.csv` para `G:/Meu Drive/backup_mestrado/coletas_20261225/atos/` assim que os atos terminarem, e avise. Depois faça o mesmo com as demonstrações, em `.../demonstracoes/`.
6. `copiar_9.csv` traz o sha256 de 9 PDFs que já estão no PC desde 24/12, na pasta da coleta 6b. Ache-os pelo sha256 e copie-os para `.../ja_no_pc/`.
7. Todo arquivo com mais de 9 MB vai também em partes de até 9 MB (`<nome>.partNN`), com `partes.csv` (nome, parte, sha256 do inteiro).

## Versões substituídas (48 ITR e DFP)

Lista em `versoes_substituidas/lista_rad.csv`, por ordem de prioridade; os sete de `ja_no_pc.csv` já estão nos pacotes de `rad_versao1` e só são copiados. O motivo de cada um está em `lista.csv`. Baixar com o coletor do pacote (`python -m marketdata fontes rad --lista lista_rad.csv --saida C:/motor_execucoes/coletas_20261225/versoes_substituidas`), o mesmo da coleta dos 29. Os `.zip` e o `registro.csv` vão ao Drive em `backup_mestrado/coletas_20261225/versoes_substituidas`, com partes de 9 MB para os grandes. **Esta lista vai antes das outras duas**, porque a rodada corrigida espera por ela.
