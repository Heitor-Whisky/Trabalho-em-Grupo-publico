# E19: verificação independente

Revisão v11.1, 04/10/2026. Verificador adversarial independente. O resultado item a item está em [verificacao.json](verificacao.json). Nada fora desta pasta foi alterado. Os scripts e as cópias de trabalho (texto extraído, recortes da COTAHIST, FCA da CVM) ficaram no scratchpad da sessão.

## Resultado

| Item | Veredito | Decisão final |
|---|---|---|
| E19-BR_CVM_002461 Celesc CLSC6 → CLSC4 | confirmado (com limitação documental) | ligar |
| E19-BR_CVM_013986 Suzano SUZB5 → SUZB3 | confirmado | ligar |
| E19-BR_CVM_017892 Santos Brasil STBP11 → STBP3 (5 ON por unit) | confirmado | ligar |
| E19-BR_CVM_018970 AES Tietê GETI3 → TIET11 | confirmado | não ligar |
| E19-BR_CVM_002100 Cambuci CAMB4 → CAMB3 | confirmado | ligar |
| E19-BR_CVM_008575 Metal Leve LEVE4 → LEVE3 | confirmado | ligar |
| E19-BR_CVM_014826 GPA PCAR5 → PCAR4 | confirmado | ligar |
| BR_CVM_002461\|2011-12-31 | confirmado | succession_documental, +22,8571% |
| BR_CVM_013986\|2017-09-30 | confirmado | succession_documental, +1,5685% |
| BR_CVM_017892\|2016-06-30 | confirmado | succession_documental, +12,2694% |
| E19-GETI (achado extra) | confirmado | retirar_candidatos_geti (11 linhas da base v11) |

Nenhum valor de correção mudou. Por isso **não** há `correcoes_verificadas.csv`: vale o `correcoes.csv` do coletor.

## O que foi conferido

1. **Fontes.** Recalculei o sha256 e o tamanho dos 45 arquivos de `fontes.json`. Os 45 conferem, e não há arquivo em `fontes/` fora do manifesto. Cada protocolo ENET foi conferido no índice IPE: o `Codigo_CVM` é o da companhia, e a `Data_Entrega` é igual à `data_disponibilidade`. Extraí os textos de novo, com meu próprio `pdftotext -layout` e `antiword`, e reli os trechos citados. Todos conferem.
2. **COTAHIST.**
   - Na base v11 (mercado 010), conferi o último pregão do código antigo, o primeiro do novo, os pregões entre os dois e o salto na junção. Bate com `juncoes.csv` nos 9 pares, inclusive nas linhas do arquivo.
   - Também varri os ZIPs brutos de 2010 a 2020 inteiros, em todos os mercados. A varredura do coletor cobria ±40 pregões.
3. **Candidatos.** Em `candidatos_formacao_v11.csv`, cada candidato novo começa exatamente na data da sucessão: CLSC4 em 2012-01-20, SUZB3 em 2017-11-10, STBP3 em 2016-08-22, CAMB3 em 2019-12-23, LEVE3 em 2011-01-12 e PCAR4 em 2011-04-01. O `valid_to` de cada código antigo é o seu último pregão.
4. **Liquidez.** Recalculei por amostra a presença ligada: Celesc 0,980; Suzano 1,0; Santos Brasil 1,0; Cambuci 0,802, 0,992 e 1,0; Metal Leve 0,847; GPA 1,0. Bate com `liquidez_formacoes.csv`. As diferenças, de um ou dois pregões no calendário, vêm do calendário usado e não mudam nenhum resultado.
5. **Correções.**
   - Conferi na COTAHIST as pontas brutas, as quantidades e as linhas.
   - Os proventos vêm de `eventos_b3_20261002` e foram cruzados com as marcas EJ e o `dist_number` da COTAHIST.
   - Recalculei os retornos com `Decimal`. A diferença para o coletor é de no máximo 1,4e-16.
   - Rodei `apply_return_corrections(..., strict=True)` sobre `resultado_sem_correcoes/retornos_formacao.parquet`, só para leitura. As 3 linhas são aplicadas e passam a `observed`, e as outras 17.686 ficam idênticas. Nenhuma chave repete `correcoes_v11` nem `correcoes_v11a`.

## Ressalvas (não mudam os vereditos)

- **Celesc.**
  - Nenhum documento da CVM traz, em texto, a proporção, o código novo ou a data da troca.
  - O 1:1 vem da soma exata 46.796 PNA + 22.997.658 PNB = 23.044.454 PN (art. 5º da ata da AGE de 18/01/2012) e de "sem distinção de classe" (Anexo 17 da proposta).
  - A data vem só da COTAHIST: o ISIN passa de PNB7 a PR3 no pregão seguinte ao comunicado de 19/01/2012.
- **Metal Leve.** Entre o LEVE4 e o LEVE3 há 2 pregões sem negócio (10 e 11/01/2011). Nesses dias não há negócio do LEVE3 nem do LEVE4 em mercado nenhum. É ausência de negócio, não negociação simultânea.
- **"Não negociou em nenhum mercado" antes da troca não vale para o histórico inteiro.** A varredura completa achou um negócio fracionário de cada:
  - LEVE3F em 21/10/2010: 2 ações, R$ 279,38;
  - CAMB3F em 15/07/2016: 3 ações, R$ 9,96.

  Os dois são irrelevantes e não configuram negociação simultânea.
- **Implementação das correções junto com a ligação.**
  - As 3 correções passam no modo estrito porque o `provider_symbol` da janela ainda é o do código antigo (CLSC6.B3, SUZB5.B3, STBP11.B3).
  - Se a ligação for implementada com série emendada `<novo>.B3`, como no E09, o símbolo da janela muda. Então ou a correção é rechaveada, ou é retirada, se a série emendada já der o retorno.
  - Atenção à convenção. A série B3 total return reinveste os proventos; o E03b os soma em caixa. Na Suzano, o retorno seria de cerca de 1,61% com reinvestimento, contra 1,5685% em caixa. A diferença é imaterial, mas é uma escolha a fazer.
- **Celesc 2011-12-31.** O retorno corrigido fica sem retorno em excesso sobre o Ibovespa, porque o `^BVSP` de 2012-01-02 falta no arquivo da v11. Isso é anterior ao E19.

## Achado extra: GETI3/GETI4 na BR_CVM_018970 (confirmado)

**Emissor.** GETI3 e GETI4 são ações da AES Tietê S.A. (CVM 18350, CNPJ 02.998.609/0001-27), não da Brasiliana/AES Tietê Energia (CVM 18970, CNPJ 04.128.563/0001-10).

- **Cadastro CVM:** a 18350 foi cancelada em 31/12/2015 por "elisão por incorporação". A 18970 é classificada como "Emp. Adm. Part.".
- **FCA da CVM** (valor mobiliário, anos 2010 a 2016; URLs e sha256 no json):
  - de 2010 a 2015, o CNPJ 02.998.609 tem "Ações Ordinárias, Bolsa, Nível 2, desde 1999-07-26";
  - o CNPJ 04.128.563 só tem debêntures até 2015;
  - as ações e os certificados de depósito (units) do CNPJ 04.128.563 aparecem só em 2016, com início em 04/01/2016.
- **COTAHIST:** o GETI3 e o GETI4 negociam até 30/12/2015, que é o "último dia de negociação das ações ordinárias e preferenciais da AES Tietê" segundo o comunicado de 28/12/2015.

**Demonstrações da 18970 em 2011–2015.** São o consolidado da holding Brasiliana, que tinha a Eletropaulo (via AES Elpa), a AES Tietê S.A., a Uruguaiana e a AES Serviços (FR de 22/09/2015, item 7.1(iii)).

| DFP (R$ bi) | 2011 | 2012 | 2013 | 2014 |
|---|---:|---:|---:|---:|
| 18970: ativo consolidado | 17,20 | 16,44 | 16,57 | 17,67 |
| 18970: receita consolidada | 9,92 | 10,10 | 9,43 | 11,77 |
| 18970: receita individual | 0 | 0 | 0 | 0 |
| 18350: ativo consolidado | 4,13 | 3,94 | 4,07 | 4,25 |
| 18350: receita | 1,89 | 2,11 | 2,34 | 3,21 |

- Na 18970, os minoritários ficam com 50% a 60% do lucro.
- O painel v11 da 18970 bate com o consolidado da 18970. Em 2014-12-31, por exemplo, o ativo do painel é 1,767381e10, e o da DFP é 17.673.814 mil.

Preço do GETI com essas demonstrações é descasamento de emissor, o caso recusado no SMLE3. A 18350 não está no painel nem na base.

**Linhagem GETI4 → TIET4.** Foi aceita em bloco na v6 ("mesma classe, 5 dias"), mas contradiz o documento. Pelo comunicado de 05/01/2016, cada ON ou PN virou 1 unit, e a unit tem 1 ON e 4 PN. Logo cada GETI4 virou 1 TIET3 + 4 TIET4, de outro emissor. O salto na junção é de ln −1,530.

**Linhas afetadas da base v11** (11):

- `BR_CVM_018970|2013Q1` a `|2015Q2`: 10 linhas com GETI3.
- `BR_CVM_018970|2015Q4`:
  - usa o TIET4 com presença 1,0, que vem só dos pregões do GETI4 em 2015; sem a linhagem não há instrumento;
  - ainda casa o ITR de 2015-09-30 da Brasiliana pré-reorganização (ativo de R$ 19,5 bi) com o preço do TIET4 pós-incorporação (ativo de R$ 4,6 bi na DFP 2015).

Fora da base, ou afetadas só no rótulo:

- 2017Q2 usa o TIET4 com o rótulo GETI4, mas a janela de liquidez é toda posterior a 2016. Só o rótulo e o `instrument_id` mudam.
- As formações v11 de 2011-06-30 a 2012-12-31 e a de 2015-09-30 selecionaram o GETI3, mas não estão na base.
- No painel de fundamentos, a seleção é o GETI4 em 16 datas, de 2011-12-31 a 2015-09-30.

**Recomendação.**

- Retirar o GETI3 (e o GETI4) dos candidatos da BR_CVM_018970.
- Tirar o antecessor GETI4 do TIET4 (`valid_from` 2016-01-04, `left_censored` false).
- Efeito esperado: a base v11 perde as 11 linhas.
- Alternativa fora do escopo: criar a BR_CVM_018350 com o GETI3 e as demonstrações próprias.
