# Parte O4b: o IPE desde 2006 e a 003549

Data: 10/12/2026. Só leitura. Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Os arquivos desta pasta são **propostas**: nenhum foi aplicado.

## O que mudou desde a O4

A O4 deixou a 003549 presa: a ata da AGE de 26/03/2010 cumpre a regra 2, mas a janela começa no estatuto de 26/04/2006, e os arquivos do IPE baixados só iam de 2010 em diante. Na mensagem de 10/12/2026 às 12:59 UTC, o pesquisador autorizou baixar o IPE de 2006 a 2009 ("pode baixar o IPE de 2006 a 2009").

1. **Download.** Baixei de `dados.cvm.gov.br` os arquivos `ipe_cia_aberta_2006.zip` a `ipe_cia_aberta_2009.zip`, um por vez, para `trava_provas_20261210/baixados/ipe`. O sha256 de cada um foi acrescentado em `baixados/ipe_sha256.json`; a cópia está em `ipe_sha256_2006_2009.json`. Script: `o4b_1_baixar_ipe.py.txt`.
2. **Janelas desde 2006.** Refiz com a mesma regra da O3 as janelas da 003549 e da 013854, as duas companhias cujo estatuto é anterior a 2010. Script: `o4b_2_janelas.py.txt`.
   - Os arquivos de 2006 a 2009 trazem 70 entregas da 003549 e 39 da 013854.
   - **Nenhuma** delas conta como possível reforma dentro das janelas.
   - As assembleias de 26/04/2006 (003549) e de 30/04/2009 (013854) são as que aprovaram os estatutos usados, e ficam fora da janela como na O3.
   - As janelas continuam com as mesmas 3 entregas: as da AGE de 2010 na 003549 e as do grupamento de 2015 na 013854. Saídas: `janelas_desde_2006.csv` e `ipe_2006_2009_das_duas.csv`.
3. **Reclassificação.** Script: `o4b_3_classificar.py.txt`, a O4 com o IPE visto desde 2006.

## Resultado

- **003549, 2011-02 e 2011-03: vão ao grupo 2 pela regra 2.**
  - O estatuto de 26/04/2006 dá à PN uma prioridade de 6% sobre o capital e participação igual à da ON, sem múltiplo.
  - A única assembleia que conta na janela, agora vista inteira desde 2006, é a AGE de 26/03/2010. A pauta era só o aumento de capital (art. 5º), e a assembleia não foi instalada por falta de quórum.
  - O estatuto dá 480.000 ON e 480.000 PN, como a linha.
  - As duas linhas estão em `proposta_liquidez_conferida_o4b.json`, que só traz as linhas novas além das 7 da O4, já no master.
- **013854: nenhuma linha já liberada muda.**
  - As 5 linhas liberadas no PR 33 pela regra 1 continuam liberadas.
  - Com a janela vista desde 2006, elas passam também pela regra 2: o grupamento de 2015 só mudou o art. 5º, e a ata diz "direitos idênticos". Agora há duas provas independentes.
  - As 4 linhas b2 continuam presas.
- **Nenhuma outra linha liberada depende do IPE de antes de 2010.** Das 148 linhas do `liquidez_conferida.json` do master, as únicas com janela anterior a 2010 são essas 5 da 013854.

**Validação.** Feita com o código do master público atual (eac7b28f, 148 linhas conferidas), pelo `o4b_4_validar.py.txt`, rodado por `python -m marketdata conferir --esperar` (pico de 1,2 GB). As 2 linhas saem da trava, e nenhuma outra muda nem entra:

- v15.3: a trava passa de 67 para 65 linhas;
- FF3 2.24 bruta: passa de 69 para 67 linhas.

Os números estão em `validacao_o4b.json`. Não há erro provado novo nesta parte.

## 011223 em 2024-02: os dois cenários da regra 2

O pesquisador vai decidir se a regra 2 vale só para assembleias de capital ou grupamento, como foi aprovada, ou para qualquer assembleia cuja ata mostre o artigo das vantagens intacto. Os dois cenários estão em `cenarios_011223_2024_02.csv`, sem nada aplicado.

- **Cenário A, regra 2 como aprovada:** a linha fica no grupo 3. As quatro assembleias da janela não tratam só de capital, e não há estatuto seguinte no IPE.
- **Cenário B, regra 2 estendida:** o direito fica provado, porque as quatro atas mostram o estatuto intacto. Mesmo assim, a linha **continua no grupo 3** pela quantidade:
  - a linha tem 168.000 ON e 335.000 PN, que são o ITR de 30/09/2023 em milhares vezes mil;
  - o estatuto de 10/12/2015 dá 167.915 ON e 335.240 PN, e o ITR em milhares é coerente com ele;
  - pela regra em vigor, um número em milhares não prova a unidade, e não há documento em unidades depois do mês;
  - a linha só iria ao grupo 1, com correção de +0,0588% (material), se o pesquisador aceitar como prova da unidade o estatuto vigente, mais as atas da janela sem mudança de capital, mais o ITR coerente.

**Nos dois cenários, a linha não sai da trava agora.**

## Arquivos

- `classificacao_o4b.csv`: as 42 linhas que a O3 deixou no grupo 3, com o IPE visto desde 2006. O grupo 2 traz as 7 da O4, já no master, e as 2 novas da 003549.
- `proposta_liquidez_conferida_o4b.json`: as 2 linhas novas.
- `validacao_o4b.json`, `janelas_desde_2006.csv`, `ipe_2006_2009_das_duas.csv`, `cenarios_011223_2024_02.csv` e `ipe_sha256_2006_2009.json`.
- Os scripts estão em `../scripts/o4b_*.py.txt`.
