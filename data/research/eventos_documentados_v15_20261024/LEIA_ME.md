# Proventos e eventos em ações documentados (v15, itens B8 e C3)

A série de retorno total da B3 é interrompida quando a COTAHIST marca um provento (ex D, J ou R) ou um evento em ações (ex B ou G) que a B3 não registra: o valor é desconhecido, então a janela que atravessa a marca fica sem retorno. Na formação v14.1, 54 janelas trimestrais caíam nessas quebras. Aqui estão os valores, transcritos dos documentos da própria companhia no IPE da CVM.

## Arquivos

- [eventos_documentados.csv](eventos_documentados.csv): um evento por linha, com:
  - companhia, espécie, data com (último dia com direito), valor por ação (dinheiro) ou fator (ações) e data de aprovação;
  - o documento (`source_id`, a sequência do IPE, ou `p` mais o protocolo nos documentos anteriores a 2016);
  - o trecho que sustenta o valor;
  - uma nota quando o valor é estimado ou arredondado no documento.
- [avisos.json](avisos.json): índice dos documentos baixados (entrega, categoria, assunto, link do RAD, arquivo e sha256).
- `documentos/` e `ipe/` (não versionados; os hashes estão em avisos.json e nos ponteiros do IPE): os documentos e os índices anuais do IPE de 2011 a 2025.
- `texto/`: o texto extraído de cada documento.
- Scripts:
  - [baixar_avisos.py](baixar_avisos.py): busca no índice e baixa os documentos;
  - [extrair_texto.py](extrair_texto.py): extrai o texto dos PDFs com o PyMuPDF do ambiente base, porque o P314 não tem leitor de PDF.

## O que foi documentado (31 eventos)

| Papel | Eventos | Origem |
|---|---|---|
| JBSS3 | 11 dividendos (2020–2025) | avisos aos acionistas e ata da AGO/E de 2020 |
| FRAS4 | 1 dividendo e 4 JCP (2012–2013) | atas da AGO/E e do Conselho |
| LCAM3 | desdobramento 1:3 (2019) e JCP (2020) | avisos aos acionistas |
| ZAMP3 (BK Brasil) | JCP (2018) | aviso aos acionistas |
| BISA3 | dividendo (2012) | proposta da administração (valor arredondado a centavos) |
| LAME3 e LAME4 | bonificações de 27,839259578% (2012), 25% (2014) e 20% (2016) | avisos aos acionistas |
| BRPR3 | grupamentos de 40:1 (fev/2023) e 25:1 (ago/2023, no mesmo dia da restituição de capital já registrada pela B3) | fatos relevantes |
| BLUT3 | grupamentos de 100:1 (2014) e 30:1 (2018) e desdobramento de 1 em 4 (2021) | atas das AGEs |

No desdobramento da BLUT3, "3 ações novas por 1 atual" quer dizer razão 4. A própria ata mostra isso: as ações ordinárias passam de 1.673.066 para 6.692.264.

Nos dividendos da JBS, os avisos dão o valor por ação como "estimado", porque ele depende das ações em tesouraria. Quando a companhia publicou o valor final, esse é o usado (agosto de 2021: R$ 1,00134118).

## Ficam como quebra

Sem documento com o valor, as quebras abaixo continuam interrompendo a série:
- **FRAS4:** 06/12/2011 e 05/04/2013. Os documentos são PDF digitalizado ou o RAD devolveu página de erro.
- **BRST3:** JCP de 07/01/2025, sem aviso no IPE.
- **Subscrições e cisões:** marca ex S ou C, por exemplo a restituição em cotas de FII da BRPR3 em abril de 2023.

A aplicação dos eventos está em [../serie_b3_v15_20261024](../serie_b3_v15_20261024/LEIA_ME.md).
