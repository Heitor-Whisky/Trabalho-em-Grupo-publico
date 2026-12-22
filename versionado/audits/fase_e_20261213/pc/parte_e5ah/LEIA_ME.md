# E5ah: provas para corrigir (só leitura)

**Escopo.** O do pedido de 22/12, reduzido às 03:46. Os FRE de 2011 da 021636 (4787, 5763, 6620) e os casos 007870 e 008672 passaram para a FF3 (regra geral do 17.1 que traz só a emissão nova). O que já tinha sido lido deles está à parte em `saidas/lidos_a_parte_ff3.csv`.

**Fontes no PC.**
- Trechos dos FRE baixados do RAD: `C:/motor_execucoes/fre_versoes_rad_20261207/trechos`. O zip do RAD não foi guardado; o sha256 de cada XML lido é conferido contra `trechos.csv`.
- Zips dos dados abertos: o sha256 está em `saidas/sha256_zips.csv`.
- Pacote `ff3_pacote_v2_25_e5af`.

**Execução.** Tudo rodou por `scripts/rodar.sh`, ou seja, por `python -m marketdata conferir`, uma rodada por vez. O pico foi de 0,21 GB.

## 1. `saidas/descartes_proposta.csv` (formato de `descartes_curados_2_25.csv` do PR 135)

São 8 linhas. Nenhuma delas tem descarte no PR 135 (head 01a08ddf).

**021636, FRE 100847 e 102792, ON e PN.**
- A linha "Subscrito" de 01/03/2021 (207.000.636 ON e 68.448.034 PN) é o aumento aprovado e ainda não emitido. O aumento só se emite em 06/05/2021, com 19.502.468 ON e 38.920.274 PN.
- A prova é o ITR 104329 (posição de 31/03/2021, entregue em 14/05/2021), com 31.352.518 ON e 10.367.206 PN.
- Sinais anteriores, que não cobrem a data da linha, ficam na nota: o Emitido de 23/12/2016 do próprio FRE e a DFP 102453 (30/03/2021, posição de 31/12/2020, descartada no pacote).
- No pacote, o 102792 já está descartado por inconsistência (evidência "posterior"); o 100847 não está.

**020028, FRE 1812, 3836 e 4519, ON.**
- O 17.1 tem duas linhas "Emitido": 50.000.000 (04/04/2006) e 1.500.000 (11/04/2008, R$ 28.200). O 17.2 está vazio.
- No pacote, os 7 meses com 1,5 mi vêm desses três FRE: 1812 (2010-11), 3836 (2010-12 a 2011-01) e 4519 (2011-02 a 2011-04).
- **Não é dígito faltando:** 1,5 mi é a emissão de 2008 numa linha própria do 17.1, e o total é 51,5 mi.
- A prova é o FRE 8410: 56.650.000 depois da bonificação de 1 para 10 (5.150.000 ações).
- 51.500.000 não está escrito em nenhum documento no PC. É a soma das duas linhas e também 56,65 mi / 1,1.
- O PR 135 trata o 5,15 mi como evento de bonificação 1,1; o pacote também o tem como fluxo.

**016101, FRE 148981, ON.**
- O FRE traz 115.936.297 ON (quadro de 19/09/2024), entregue depois do ITR 147900 (15/05/2025), que já tem 134.576 mil ON.
- O FRE 149426 confirma: 6.728.781 × 20 = 134.575.620.
- Os FRE 146498 e 147220 têm o mesmo quadro, mas foram entregues antes do ITR 147900; ficam fora.

## 2. Grupamento de 22/11/2018 da 021636 PN aplicado duas vezes

**Os dois eventos.**
- PN 0,100003, fonte FRE: nasce em e01 a partir do 17.3 do FRE, com a data ex estimada pelo salto de preço.
- UNT 0,1, fonte CURADO: `recuperacoes_v25/aplicar/eventos_curados_v25.csv`, linha 96.
- Em e01, o evento automático de UNT é filtrado, mas o curado não; ele vira espécie PN (`e01_eventos.py:143`).

**Onde a razão é aplicada duas vezes.** Em `motor_quantidades.projetar`, o evento UNT não está no estado PN, então o ramo `else` aplica a razão a todas as classes. A capitalização fica com 8.739.500 × 0,1 = 873.950.

**Pares no ledger.** `saidas/pares_ledger_especie.csv` lista 23 pares na mesma companhia e espécie, com data ex a até 10 dias e razão igual a 1%. A maioria é PNA×PNB legítima.

**Linhas que aplicam os pares.** `saidas/pares_linhas_que_aplicam.csv` tem 81 linhas, contando só `emitidas_PN`, sem tesouraria. Em 23 delas a razão entra ao quadrado, sempre com `evento_classe_sem_divisao`:

| Companhia | Par | Linhas |
|---|---|---|
| 021636 | PN×UNT | 20 (2018-11 a 2020-05) |
| 021490 | PN×UNT | 1 (2016-04) |
| 012696 | PNA×PNB | 1 (2020-07) |
| 014320 | PNA×PNB | 1 (2010-09) |

**Conferência caso a caso** (`logs/log_e5ah_ajustes_x.txt`):

| Companhia | Documento | Quantidade no documento | Na linha | Documento seguinte | Veredito |
|---|---|---|---|---|---|
| 021636 | FRE 77949 | 87.392.001 | 873.950 | ITR 94407: 10.367.206 | erro confirmado; certo seria cerca de 8,74 mi antes da conversão |
| 012696 | 94279 | 126.462 | 126.462 × 40² | 95881: 5.058.480 = × 40 | erro confirmado |
| 014320 | 3064 | 254.262.753 | 254.262.753 × 2² | 3154: 508.525.506 = × 2 | erro confirmado |
| 021490 | 54117 | 163.658.204 | × 1,065² | 57102: 196.652.815, com outro movimento | não conclusivo |

- Na 021636, as linhas vão de 2018-11 a 2020-05, todas com `me_PN` = 0 (a PN sozinha não tem preço; a negociação é em unit).
  - O E5ag listou só 2020-03 a 2020-05; as demais são linhas novas com o mesmo erro.
  - Se o erro passa ao valor de mercado pela unit, não foi medido.
- Na 012696 e na 014320, o erro chega ao valor de mercado da PN: `me_PN` de 1,33 bi e de 22 bi.
- Os pares sem linha que projete através da data (012653, 021490 em 2023 e 2024 e os PNA×PNB que deram "uma vez") não foram provados seguros; só não foram exercitados.
## 3. Conversão de 1,63 mi ON→PN da 021636 (entre o FRE 77949 e o ITR 94407)

- Nenhum FRE no PC tem ato com data e quantidade, e `conversoes_classe` não tem linhas da 021636.
- No índice do IPE, só um documento trata do assunto: o Comunicado ao Mercado de 24/03/2020 (entregue em 25/03), "Liquidação do CGI Desvinculação e Conversão de Ações", protocolo 021636IPE240320200204391411-43.
- O documento não foi localizado no PC (busca pelo protocolo nos nomes de arquivo).
- A quantidade sai das contas, não de um ato: o 17.3 dá 32.980.224 ON e 8.739.500 PN depois do grupamento, e o ITR 94407 dá 31.352.518 ON e 10.367.206 PN. A diferença é 1.627.706 nas duas espécies, entre 22/11/2018 e 31/03/2020.

Lista do índice: `saidas/ipe_itens_3a5.csv`.

## 4. 013765: não há desdobramento de 240:1

**Cadeia.** O 17.3 do FRE 2243 traz bonificações até 289.800.000 ON (05/04/2010; IPE: Fato Relevante e RCA "Desdobro de Ações" de 05/04/2010). O 17.2 tem:
- aumento de 01/09/2010, emitido em 05/11/2010: 115.920.000, que é 40% de 289,8 mi;
- aumento de 28/06/2011: 101.430.000, que é 25% de 405,72 mi.

A soma, 289,8 + 115,92 + 101,43 = 507,15 mi, é o que o 17.1 do FRE 16977 traz.

**Consequência.** 483.000 (FRE 2243, emissão de 2007) e 115.920.000 (FRE 3485 e 11511) são linhas de uma emissão só, e o total implícito em 11/2010 é 405,72 mi. Esse número é uma soma, não um literal, por isso fica fora da proposta e passa para a regra da FF3.

## 5. 022365: aumento de 69.340.017

**Documentos da época (índice do IPE).**
- RCA de 07/02/2011, entregue em 08/02: "Aprovação do aumento de capital".
- RCA de 08/02/2011: "Homologação do aumento de capital, verificação da subscrição".
- Anúncio de Início e Prospecto Definitivo de 08/02/2011.

**FRE.**
- O 17.2 do FRE 5396 (entregue em 21/03/2011) dá 69.340.017 em 08/02.
- O FRE 43219 (2014) dá 07/02.
- O 17.1 do FRE 9340 (31/05/2011) traz Emitido de 07/02/2011 com 69.340.017, em linhas separadas que somam 265.806.905.

**ITR 2011 e 2012.** Não há no PC: os dados abertos só têm composição desde 2020, e o RAD arquivado da 022365 começa em 2014. Fica NA.

## Arquivos

- `scripts/`: `e5ah_pacote.py`, `e5ah_brutos.py`, `e5ah_provas.py`, `e5ah_pares.py`, `e5ah_descartes.py`, `e5ah_ajustes.py`, `rodar.sh`.
- `logs/`: as saídas de cada script.
- Superados: a varredura de pares de `e5ah_pacote.py` (por classe, 0 pares) e a extração de trechos de `e5ah_provas.py` (marcava `DistribuicaoCapitalSocial` como 17.1). Valem `e5ah_pares.py`, `e5ah_descartes.py` e `e5ah_ajustes.py`.
- `saidas/descartes_evidencias.txt`: o que o script de descartes leu e conferiu.
