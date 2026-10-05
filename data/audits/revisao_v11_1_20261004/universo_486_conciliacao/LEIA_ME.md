# Universo de 486: alcance e conciliação com a COTAHIST (revisão v11.1)

Trabalho de documentação. Nenhum arquivo da base foi alterado e nada aqui é proposta de mudança.

## Texto para a documentação da base

A base parte de 486 emissores da planilha `Base_Referencia_B3_CVM_2011_2025.xlsx`. A planilha define o próprio universo como "ações ON, PN e units do mercado à vista da B3, observadas de 2011 a 2025". Para conferir o alcance, ela foi comparada com todos os códigos de ações negociados no lote padrão da COTAHIST (BDI 02, mercado 010) entre 2011 e 2025: são **608 códigos** de emissor (raízes de 4 letras com sufixo 3, 4, 5, 6, 7, 8 ou 11), em 859 tickers. Cada código foi ligado ao emissor pelo CNPJ: FCA, cadastro da CVM e nome curto da COTAHIST. As renomeações de ticker do mesmo CNPJ contam como um único emissor.

- **Emissores negociados entre 2011 e 2025: 531.** São 491 companhias brasileiras, 12 estrangeiras com BDR e 28 fundos ou ETFs. Há ainda 3 códigos de índice (IBOV11, IBXL11 e SMLL11), que não são emissores.
- **Companhias brasileiras não financeiras: 437, das quais 430 estão nas 486.** Considerando só as que negociaram em 5 anos ou mais, são 369, das quais 366 estão nas 486. Das 491 brasileiras, 54 são financeiras, e 53 delas estão nas 486.
- **Dentro das 486: 484 emissores têm pregão nesses códigos.** São 483 companhias brasileiras e a PPLA, que é estrangeira. As 2 restantes não negociaram com papel próprio. A Telemar Participações (018678) e a Tupi Energias Renováveis (027944) só aparecem na planilha ligadas a papéis de outro emissor.
- **Fora das 486 ficam 47 emissores:**
  - 28 fundos ou ETFs (cotas com ISIN CTF), todos com pregões no BDI 02 só entre 19/08/2019 e 30/12/2019;
  - 11 estrangeiras com BDR;
  - 1 financeira, a Brazilian Finance & Real Estate, com um pregão em 2012;
  - 4 companhias com menos de 5 anos de negociação: Companhia de Bebidas das Américas (2011-2013), Telemar Norte Leste (2011-2012), Inepar Energia (2011-2012) e Brisanet Serviços (2024-2025);
  - **3 candidatas "fora do alcance"**: não financeiras, registradas na CVM e com 5 anos ou mais de negociação.

As 3 candidatas são antecessoras, com outro CNPJ, de companhias que estão nas 486. A planilha atribuiu o papel à sucessora, e por isso a história contábil própria da antecessora não entra na base:

| Antecessora (código CVM, papel) | Negociação | Anos ITR / DFP | Sucessora nas 486 |
|---|---|---|---|
| Smiles S.A. (023140, SMLE3) | 2013-2017 | 5 / 5 | Smiles Fidelidade (024252) |
| AES Tietê S.A. (018350, GETI3/GETI4) | 2011-2015 | 5 / 4 | AES Tietê Energia (018970) |
| International Meal Company Holdings (022438, IMCH3) | 2011-2015 | 4 / 3 | International Meal Company Alimentação (023574) |

A coluna "anos ITR / DFP" conta os anos de 2011 a 2025 com ao menos um documento nos índices anuais da CVM. O inventário interno da base pode contar de outro jeito. Por esse critério, a regra documental da base (5 anos com ITR e 5 com DFP) **só seria cumprida pela Smiles S.A.**: ela tem DFP regulares de 2012 a 2016 e ITR de 2013 a 2017.

Nenhuma companhia brasileira não financeira negociada no lote padrão ficou de fora porque a planilha a ignorou. Todos os códigos de companhias brasileiras estão na aba Tickers, exceto o BFRE11, que é da financeira citada acima.

O ISIN não ajuda a juntar códigos. Os caracteres 3 a 6 do ISIN coincidem com a raiz do ticker em todos os 1.177.770 pares papel × pregão, então ele não junta nem separa nada. As renomeações só se juntam pelo CNPJ.

Portanto, o universo de 486 é, na prática, o censo dos códigos de ações de companhias brasileiras no lote padrão de 2011 a 2025. Ele deixa de fora quatro grupos:

- BDRs de estrangeiras;
- fundos e ETFs;
- índices;
- papéis que só negociaram fora do lote padrão (ver abaixo).

A afirmação de "amostra maximizada" vale com uma ressalva: três antecessoras ficam fora porque a identidade do emissor é o CNPJ, e as três estão listadas acima.

## Vínculos da planilha (aba Tickers)

São 859 pares papel × companhia:

- 588 confirmados pelo FCA, ou seja, o mesmo CNPJ declara o ticker (o campo só existe a partir de 2018);
- 222 confirmados pelo nome curto;
- 4 confirmados por revisão manual, com evidência registrada: OGSA3, LVTC3, WDCN3 e RUMO3;
- 43 sem vínculo na planilha, que são os códigos de fundos, BDRs, índices e BFRE.

**12 papéis, de 7 emissores, estavam atribuídos a uma companhia diferente da emissora no período:** AMBV3/4, GETI3/4, IMCH3, SMLE3, TMAR3/5/6, IENG3/5 e BRST3. Todos foram apontados por testes automáticos: FCA divergente, pregões anteriores ao registro do CNPJ vinculado ou detector de antecessora. Os detalhes estão em `vinculos_divergentes.csv`.

Desses papéis, só o GETI3 é usado na base v11. São 10 linhas da AES Tietê Energia (BR_CVM_018970), com demonstrações de 31/12/2012 a 31/03/2015. Nelas, o preço do GETI3 é da AES Tietê S.A. (CNPJ 02.998.609), mas as demonstrações são da 018970, que até 31/12/2015 era a Companhia Brasiliana de Energia, controladora da AES Tietê S.A. O ponto fica registrado para decisão; nada foi alterado.

## Fora dos 608 por definição

- **B3SA3:** a raiz tem um dígito. A B3 já está nas 486 (BVMF3).
- **Papéis que só negociaram fora do lote padrão** (BDI 07/08, recuperação judicial ou extrajudicial):
  - ATMP3, da Contax/Liq (019100), que já está nas 486;
  - Cerâmica Chiarelli (CCHI3/4, 2012-2015, 4 anos), Fiação e Tecelagem São José (SJOS4, 2017), Botucatu Têxtil (STRP4, 2011) e Rio Alto Energias Renováveis (RIOS3, 2025). Essas quatro estão fora das 486 e todas negociaram menos de 5 anos.
- **Outros sufixos** (12, 13, BDR 33/34/35 etc.) e o mercado fracionário também ficam fora da definição.

## Como reproduzir

Rode da raiz do projeto, com `PYTHONUTF8=1`:

```
python data/audits/revisao_v11_1_20261004/universo_486_conciliacao/baixar.py     # rede: FCA 2010-2015 da CVM (feito em 04/10/2026)
python data/audits/revisao_v11_1_20261004/universo_486_conciliacao/conciliar.py  # sem rede; confere sha256 das fontes
```

**Fontes:**
- COTAHIST à vista local, conferida contra o manifest;
- planilha de referência e `referencia_486_selecao_atual.csv`;
- cadastros de companhias abertas e estrangeiras da CVM de 04/10/2026 (E11);
- FCA de 2010 a 2026 (2010-2015 nesta pasta, 2016-2026 do E12);
- índices de ITR e DFP de 2011 a 2025 já baixados no projeto.

O `resumo.json` traz os sha256 e todas as contagens.

**Definições:**
- **Emissor:** o CNPJ. Sucessões entre CNPJs diferentes contam como emissores diferentes, como na regra da base.
- **Anos de negociação:** anos-calendário de 2011 a 2025 com ao menos um pregão no lote padrão, somando todos os códigos do emissor.
- **Financeiro:** para as 486, o motivo da planilha (51 do setor financeiro, mais a B3 e a Redecard). Para as demais, o setor na CVM. Nenhuma das 486 que a planilha não classifica como financeira tem setor financeiro na CVM.

A classificação usa esta precedência:

1. renomeação (mesmo CNPJ; nenhum caso fora das 486);
2. fundo ou ETF;
3. índice;
4. estrangeira/BDR;
5. sem registro na CVM (nenhum caso);
6. financeiro;
7. histórico curto;
8. candidato.

## Limites

- **FCA:** o ticker só aparece no FCA a partir de 2018. Antes disso, a conferência usa o nome curto, a janela de registro na CVM e o detector de antecessora.
- **Detector de antecessora:** pega antecessoras cujo cancelamento coincide com o fim do papel. Ele não pegaria um caso específico: um papel mantido por uma sucessora com outro CNPJ, já registrada antes, cujo nome curto não bata com o da antecessora.
- **Nome curto:** a comparação é heurística. Os alertas que eram só coincidência de palavras estão justificados em `ACEITOS`, no script.
- **Anos de negociação:** contam só os pregões no lote padrão. Anos negociados apenas no BDI 08 (recuperação judicial) não entram.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `codigos_608.csv` | um código por linha: tickers, ISIN, nome curto, emissor, classificação, `no_universo_486` |
| `emissores_fora_486.csv` | os 50 emissores e índices fora das 486, com os critérios em colunas booleanas e a classificação principal |
| `candidatos_fora_do_alcance.csv` | as 3 antecessoras, com anos de ITR/DFP e o motivo provável |
| `vinculos_papel.csv` | os 859 pares papel × companhia da planilha, com a conferência, os alertas e a decisão |
| `vinculos_divergentes.csv` | os 12 papéis atribuídos a outro emissor e o uso de cada um na base v11 |
| `referencia_sem_codigo_608.csv` | as 2 das 486 sem pregão próprio nos 608 |
| `fora_do_lote_padrao.csv` | os papéis de ações fora dos 608 por definição e seus emissores |
| `resumo.json` | os números, as definições e as fontes com sha256 |
| `conciliar.py`, `baixar.py`, `fontes.json`, `fontes/` | o código e o FCA de 2010 a 2015 baixado |
