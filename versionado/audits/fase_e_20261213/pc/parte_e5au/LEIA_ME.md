# E5au: leituras da 016705 e prova do head 3754cf8b

A E5au tem duas partes:

1. **Leituras da 016705.** Atas, avisos e o patrimônio por versão, para decidir duas coisas: o total de ações da ata de 19/04/2023 e se a tesouraria de 34.968.050 PN existiu.
2. **Prova no PC.** O head `3754cf8b` do branch `claude/project-thread-fsu1j0` roda a partir do e02 e o resultado é comparado com a _r47 e com a E5at (`0ebbd460`, pasta `parte_e5at`).

Nada aqui altera insumos. As linhas da 016705 foram aplicadas pelo coordenador no head.

## Dados pessoais

As atas (1087964, 1091281, 1154367), os avisos (1090853, 1315084) e o item 15.1 dos FRE trazem nomes e CPF de pessoas físicas. Por isso:

- os PDFs e os textos extraídos não estão aqui. Ficam no PC, em `C:/motor_execucoes/ipe_e5au_20261222` e `C:/motor_execucoes/fase_e_20261214/e5au/texto`;
- os logs foram copiados pelo `scripts/e5au_sem_pf.py`. Em cada linha de tabela com tipo de pessoa `PF`, o nome e o CPF viram `[pessoa física omitida]`. Qualquer CPF vira `[CPF omitido]`. Os nomes conhecidos, numa lista fora do repositório, viram `[nome omitido]`;
- as linhas `PF` do `logs/leituras/log_e5au_5.txt` continuam na pasta, com nome e CPF trocados por `[pessoa física omitida]`;
- a conferência final, feita pelo `scripts/e5au_conferir_pf.py` (`logs/log_e5au_conferir_pf.txt`), monta a lista de nomes por script:
  - nos textos das atas e dos avisos, o nome antes de cada CPF;
  - no item 15.1 dos FRE das companhias lidas, todo acionista e acionista relacionado do tipo PF (1.209 linhas).
  São 171 nomes, guardados fora do repositório. A busca desses nomes e de qualquer CPF em todos os arquivos da pasta (54 na última passada) deu **0 achados**. Rótulos genéricos do 15.1 que algumas companhias marcam como PF, como "Ações em Tesouraria" e "Outros", ficam fora da lista.
- A subscritora é uma pessoa jurídica. A razão social, o CNPJ e o endereço da sede dela aparecem nos trechos das propostas mandadas ao coordenador (`saidas/proposta_*_final.csv`) e em dois scripts de `scripts/leituras/`. As linhas aplicadas no head não trazem endereço nem razão social.

## 1. Leituras da 016705

Os scripts estão em `scripts/leituras/` e os logs em `logs/leituras/`. As leituras foram feitas sem trava, com `python -I`.

### Downloads

Dois cartões do Heitor autorizaram os downloads:

- "Baixar as 3 versões", em 22/12/2026 às 17:18:08 UTC: as atas 1087964, 1091281 e 1154367;
- "Baixar os 2 avisos", às 17:28:30 UTC: o 1090853 e o 1315084.

O índice com url, bytes e sha256 está em `saidas/indice_download_ipe_e5au.csv`.

### A ata de 19/04/2023 (1087964; reapresentações 1091281 e 1154367)

Pela ordem em que acontecem na ata:

- **(A) Grupamento:** 40 PN viram 1, de 553.320 para 13.833.
- **(B) Aumento de capital:** R$ 4.662.406.680,00 por cessão de ativos. São emitidas 116.560.167 PN, subscritas e integralizadas na própria assembleia.
- **Art. 5º:** capital de R$ 4.665.090.000,00, dividido em 116.574.000 ON e 116.574.000 PN.

A ata não traz prazo, homologação posterior, data de crédito nem início de negociação. Por isso vale a data do ato.

### A tesouraria de 34.968.050 PN

A ata, o contrato de cessão (cláusula 3.2) e o boletim de subscrição anexados ao 1091281 dizem que essas PN, 30% das novas, ficam "reservadas em Tesouraria". Mas também dizem que elas foram subscritas e integralizadas em nome da subscritora. O motivo da reserva é um compromisso entre um acionista e um banco.

- **Fato relevante 1090853, de 26/04/2023:** diz só que a subscritora "neste ato subscreveu" as 116.560.167 PN. O texto não menciona tesouraria nem aquisição pela companhia.
- **Comunicado 1315084, de 12/12/2024:** trata de outro aumento, de 37.500.000 PN a R$ 80,00. Para esse aumento repete a ideia de manter 30% "em tesouraria … conforme acordado com o banco credor".
- **Patrimônio por versão** (`logs/leituras/log_e5au_5.txt` a `log_e5au_7.txt`):
  - nas versões 130588, 133130 e 133131, a composição traz 34.968.050 PN em tesouraria;
  - ainda assim, a conta de ações em tesouraria (2.03.02.05 e 2.03.04.09) é R$ 0 nessas versões, o PL é praticamente o capital e a DMPL só traz o aumento de capital, sem aquisição;
  - o ITR 135601 (09/2023, versão 2, entregue em 09/04/2024) é o primeiro documento com 0. Capital e PL são os mesmos;
  - o item 15.1 dos FRE 2023, 2024 e 2025 traz 0 na linha de tesouraria.
- **Documentos contrários lidos:** o FRE 128640 v3, que traz 81.605.950 PN em circulação (116.574.000 − 34.968.050), e a própria palavra "tesouraria" na ata e no contrato.

### As outras 6 companhias dos descartes E5as

Fontes: o IPE de ±12 meses e a linha de tesouraria e a movimentação do item 15.1 do FRE (`logs/leituras/log_e5au_5.txt`, a partir da seção 5, e `log_e5au_8.txt`).

Nenhum ato ou FRE da época sustenta o valor descartado. Na 025100, o FRE 2022 traz 1.990.800 ON, que sustenta a reapresentação.

### Propostas que viraram as linhas do head

Os arquivos são `saidas/proposta_quantidades_016705_final.csv` e `saidas/proposta_descartes_016705_final.csv`. Essas são as versões mandadas ao coordenador. O coordenador encurtou o texto antes de aplicar, e a prova dos descartes mudou para o ITR 135601.

O `scripts/e5au_conferir_trechos.py` confere as linhas aplicadas no head contra os arquivos (`logs/log_e5au_trechos.txt`):

| Linhas | sha256 | Trecho |
|---|---|---|
| Quantidades (ata 1087964) | confere | Sem acentos e espaços no 1087964 (o PDF troca os acentos na extração); literal no 1154367 |
| Descartes (ITR 135601) | do 135601.zip confere | No XML, sem os espaços entre as tags |

Os sha256 citados do 1091281 e do 1090853 também conferem.

## 2. Prova do head 3754cf8b

- **Código:** worktree `C:/motor_execucoes/wt_e5au`, no `3754cf8b` (detached).
- **Configuração:** `scripts/v2_25_pacote_pc_e5au.json`. É a da E5at, só com a saída trocada para `C:/motor_execucoes/ff3_pacote_v2_25_e5au`.
- **Base:** cópia da `_r47`.
- **Execução** (`scripts/sob_trava_e5au.py` e `scripts/rodar.sh`):
  - a trava foi obtida às 14:35:32 BRT. Havia 30,99 GB livres e `Win32_Battery` BatteryStatus 2 (na tomada);
  - cadeia `--so-registrar --desde e02_documentos_acoes`: saída 0, em 7.327 s, terminando às 16:38. Entre 14:57:06 e 15:57:19 o PC ficou em espera moderna; o processo ficou congelado, mas não morreu. Antes disso, o evento 105 do Windows registra três saídas curtas da tomada: 14:53:26–14:53:28, 14:55:46–14:56:59 e 16:24:40–16:24:50. A espera começou já de volta na tomada (AcOnline=true às 14:56:59);
  - conferir: saída 1, em 47 s. Ele compara com a 2.24 e já sai com 1 na _r47 e na E5at. O resumo é o mesmo: 51 tabelas iguais, 32 diferentes e 10 só no pacote;
  - linhas: saída 0, com 912.356 linhas diferentes. Na _r47 foram 912.344 e na E5at, 912.303.
- **A trava de classe não parou a rodada.** A conversão da 021636 agora vai para a PNA.

### Contra a E5at

Script: `scripts/e5au_comparar.py`, com a opção `estreito`, que só aceita mudanças na 021636 e na 016705. Log: `logs/log_e5au_vs_e5at.txt`. Saídas: `saidas/e5au_vs_e5at_*`.

- **Tabelas diferentes:** 9. Ganham linhas as emitidas e a emitidas temporal (+2/+3), as arquivadas (+2), as entradas curadas (+2), os FRE desmentidos ou mantidos só pela principal (+1 cada) e a reconciliação (+3). Os descartes mudam no conteúdo (61 linhas).
- **capitalizacao_documental:** 8 linhas mudam. 6 mudam de valor, todas dentro das janelas esperadas, e 2 só de marca, ambas da 016705.

| Linha | E5at | E5au | Série |
|---|---:|---:|---:|
| 016705 10/2023 | 4.746.863.100 | 9.477.466.200 | 9.477.466.200 |
| 016705 11/2023 | 4.759.708.240 | 9.503.112.480 | 9.503.112.480 |
| 016705 12/2023 (mensal e formação) | 9.503.112.480 | 9.503.112.480 | igual |
| 021636 formação 12/2019 | NA | 201.504.921,36 | 201.505.767,19 |
| 021636 03/2020 | 160.238.816,80 | 149.227.046,80 | igual |
| 021636 04/2020 | 110.571.803,76 | 103.929.783,76 | igual |
| 021636 05/2020 | 101.621.343,32 | 96.202.853,32 | igual |

- **016705:**
  - Em 10 e 11/2023 a PN passa a vir do FRE 128640 v3 (entregue em 27/06/2023), com 116.574.000 PN. Antes vinha do FRE 124153, com 200.000. A linha da ata entra nas entradas curadas.
  - O grupamento de 40 para 1 não é aplicado sobre o total da ata (`scripts/e5au_ata_016705.py` e `scripts/e5au_ata_estados.py`; logs `log_e5au_ata_016705.txt` e `log_e5au_ata_estados.txt`):
    - nas emitidas, as duas linhas da ata 1087964 (ON e PN) têm `emitidas` = `q_normalizada` = 116.574.000;
    - não há evento da 016705 em `eventos_especie`;
    - a linha ON nunca é descartada. A PN é descartada (contemporânea) de 30/04 a 30/06/2023, porque até então só tinha o DFP 124876 (553.320) como vizinho, com |ln| 5,35 acima de ln 50. Ela sobrevive desde o corte de 30/06/2023, quando o FRE 128640 (116.574.000) chega como vizinho seguinte e confirma o valor;
    - no corte de 31/10/2023, o ITR 130588 (06/2023 v1) e o 130585 (03/2023 v2) aparecem descartados e o 128640 vigente. As linhas de 10 e 11/2023 usam o 128640, a entrega mais recente que sobrevive. O valor da ata (116.574.000) é o mesmo.
  - A tesouraria PN é 0.
- **021636:** em 03 a 05/2020, a PNA tem 10.367.206 ações e preço próprio (2,63; 1,92; 1,84). `estimada_PNA` deixa de ser verdadeira, `classe_sem_preco_valida` vira falsa e a PN sem letra vai a 0. Na formação de 12/2019, a PNA tem 8.739.500 ações a 3,66, e a linha conta uma conversão desfeita.
- **Marca `leitura_descartada_data_prova`:**
  - 016705 10, 11 e 12/2023 mensais: passam de 2024-07-09/2024-07-11 para **2024-04-09**, com prova posterior;
  - formação de 12/2023 (informação de 30/06/2024): **perde a marca** (prova posterior falsa);
  - nenhuma marca fica fora do intervalo entre a entrega e a prova.
- **NA:** nenhuma nova. Some uma, a formação de 12/2019 da 021636.
- **Alertas** (limite 2,0): 919 mensais e 83 de formação, iguais. Nenhum some e nenhum é novo.

### Contra a _r47

Log: `logs/log_e5au_vs_r47.txt`. Saídas: `saidas/e5au_vs_r47_*`.

- **Tabelas diferentes:** 13. São as mesmas 13 da E5at contra a _r47; comparei os nomes nos dois logs.
- **capitalizacao_documental:** 56 linhas mudam. 33 mudam de valor, todas dentro das janelas da E5ar/E5as/E5at, e nenhuma fora. 23 mudam só de marca: 21 da 021636, 1 da 005380 e 1 da 022799.
- **NA:** nenhuma nova. Somem três: 004537 06/2020 e 016705 10 e 11/2023.
- **Alertas:** 919 e 83, iguais à _r47.
- **Marcas:** 14 linhas novas, 31 no total, todas entre a entrega e a prova.
  - Nas outras companhias, cada descarte só da tesouraria marca exatamente as linhas que usavam o documento.
  - Na 016705, os três descartes têm a mesma prova (09/04/2024), então a marca cobre a união do que eles usavam:
    - o 130588 era usado em 10 e 11/2023 mensais;
    - o 133131, em 12/2023 mensal e na formação de 12/2023;
    - o 133130, em nenhuma linha.
  - A formação de 12/2023 (informação de 30/06/2024) é posterior à prova e por isso não é marcada. As marcadas são 10, 11 e 12/2023 mensais.
