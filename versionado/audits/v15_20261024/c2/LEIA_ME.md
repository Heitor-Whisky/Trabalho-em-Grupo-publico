# Curadoria documental da v15 (C2)

Correções provadas pelo próprio documento da CVM (o PDF do mesmo protocolo e versão, baixado do RAD e guardado em `evidencias/` com sha256). Cada correção vale a partir da data de recebimento do documento. O passo `anexos` de [preparar_v15.py](../preparar_v15.py) lê os arquivos desta pasta, confere os hashes e recalcula os controles dos documentos afetados com o catálogo v6.

| Arquivo | O que traz | Casos |
|---|---|---|
| [regras_valor.json](regras_valor.json) | Correções de valor no formato das regras de controle (`action: correct`, valor esperado e corrigido em reais) | Vittia ITR 3T22 (PL); Viver ITR 3T21 (PL e passivo circulante consolidados); CBA ITR 3T22 (PL nos dois escopos e passivo não circulante consolidado, com os comparativos de 31/12/2021); CESP ITR 2T22 (PL e total do passivo consolidados) |
| [regras_escala.json](regras_escala.json) | Documentos cuja escala declarada o próprio documento contradiz. As regras, uma por linha, são geradas na preparação e conferidas pelo número de linhas e pelo sha256 revisados | Sergen, três ITR de 2012 (declarados em milhares, valores em reais) |
| [escala_evidencia_no_documento.json](escala_evidencia_no_documento.json) | Regras de escala da v12 cuja prova está no próprio documento: a evidência passa à data de recebimento | Wilson Sons ITR 1T21 |
| [escopo_v15.json](escopo_v15.json) | Janelas consolidadas zeradas em que o individual do mesmo documento é o equivalente (formato `operand_level_individual_equivalent`); a preparação escreve `scope_policy_v15.json` = v12 + estas entradas | Sabesp ITR 3T23 e DFP 2023; CSU DFP 2023 |
| [casos_pendentes.json](casos_pendentes.json) | Casos documentados que não entram como regra, com o diagnóstico e o que falta | TIM 1T24 (aguarda a regra B3); Locamerica 2015 e CELGPAR 2022 (ausências justificadas); Americanas 3T21 (total ausente do formulário; opção de código registrada) |

Regras da curadoria:
- Um valor só entra se o documento o prova sem ambiguidade (balanço, DMPL, notas, relatório do auditor). Se o documento não fecha, o caso fica como ausência justificada.
- A regra casa uma única linha divulgada, com o valor esperado.
- As versões anteriores do mesmo documento recebem a regra pela cópia automática (`clone_rules`) quando a linha tem o mesmo valor bruto.

Os PDFs de `evidencias/` ficam fora do git, exceto os dois primeiros (Wilson Sons e Vittia). O RAD completa cada PDF com bytes nulos até 8 MiB, e os 24 somam 143 MB. O sha256 de cada um está na regra que o cita, a preparação confere o hash antes de usar a regra, e o link do RAD (`source_url`) permite baixar o documento de novo. Um download novo pode trazer outro preenchimento, e então o hash não confere.
