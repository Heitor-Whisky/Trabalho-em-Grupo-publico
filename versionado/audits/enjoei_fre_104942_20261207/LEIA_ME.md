# FRE 104942 da Enjoei no pacote FRE 2020

Pendência 0o, etapa 6. Criada em 07/12/2026 depois da auditoria do registro do erro provado.

## Por que existe

- O FRE 105300 da Enjoei (BR_CVM_025259) é o documento de quebra de seis linhas da correção de escala da v15.3 (2020-11 a 2021-04).
- O levantamento de 07/12/2026 ([escala_v15_3_documentos_20261207](../escala_v15_3_documentos_20261207/LEIA_ME.md)) achou o 105300 sem quantidade nos dados abertos: é versão substituída.
- O LEIA_ME de lá cita o FRE 2020 versão 16 (ID 104942), com 197.855.783 ações ON, como corroboração. O `documentos.csv` de lá não tem linha do 104942.
- O registro do erro provado usa o 104942 como a prova da quantidade, com o zip `fre_cia_aberta_2020.zip` e o sha256 desse zip. A troca de papel, de corroboração para prova, foi decisão da etapa 6, não do levantamento.
- Faltava um arquivo que dissesse, numa linha só, que o 104942 está nesse zip, com esse sha256 e essa quantidade.

## O que fazer no PC

```
python -I -X utf8 data/audits/enjoei_fre_104942_20261207/levantar_104942.py --saida data/audits/enjoei_fre_104942_20261207 C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2020.zip
```

- O script grava `documento.csv` nesta pasta, uma linha no formato do `documentos.csv` do levantamento.
- Depois, em `data/live/capitalizacao/erro_provado_fontes.json`, na substituição da Enjoei: `atestado_em` passa a ser `data/audits/enjoei_fre_104942_20261207/documento.csv`, e o campo `pendente` sai.
- `capitalizacao.montar_erro_provado` só aceita esse atestado se a linha tiver o ID 104942, o zip, o sha256 igual ao do zip em `documentos.csv`, situação `encontrado` e 197.855.783 ações ON (a quantidade que o FF3 leu do 105300).
- Se a linha não conferir, o 104942 não prova a quebra, e as seis linhas da Enjoei voltam à curadoria.

## Resultado (07/12/2026, PC)

`documento.csv` gravado: ID 104942, FRE NOVO versão 16, DT_RECEB 2021-05-28, 197.855.783 ações ON e total, zip `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_2020.zip` com sha256 `17d2d911201f64dc8ff501104ce8fe343cd4ab3bdb41ea03eb6bfc2c4f6b80ab`, situação encontrado. O mesmo zip, com o mesmo sha256, está também em `data/audits/capital_2011_2019_20261129/fontes/fre_cia_aberta_2020.zip` (a coluna `outros_zips_com_o_documento` diz 0 porque o script só olha o zip que recebe). A substituição da Enjoei em `erro_provado_fontes.json` aponta para este arquivo desde então.
