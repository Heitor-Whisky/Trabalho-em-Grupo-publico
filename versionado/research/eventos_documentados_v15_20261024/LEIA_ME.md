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

## O que foi documentado (34 eventos)

| Papel | Eventos | Origem |
|---|---|---|
| JBSS3 | 11 dividendos (2020–2025) | avisos aos acionistas e ata da AGO/E de 2020 |
| FRAS4 | 2 dividendos e 5 JCP (2011–2013) | atas da AGO/E e do Conselho |
| BRST3 | JCP (jan/2025) | relatório de proventos, fatos relevantes e atas do Conselho, entregues sob o código CVM 27693 |
| LCAM3 | desdobramento 1:3 (2019) e JCP (2020) | avisos aos acionistas |
| ZAMP3 (BK Brasil) | JCP (2018) | aviso aos acionistas |
| BISA3 | dividendo (2012) | proposta da administração (valor arredondado a centavos) |
| LAME3 e LAME4 | bonificações de 27,839259578% (2012), 25% (2014) e 20% (2016) | avisos aos acionistas |
| BRPR3 | grupamentos de 40:1 (fev/2023) e 25:1 (ago/2023, no mesmo dia da restituição de capital já registrada pela B3) | fatos relevantes |
| BLUT3 | grupamentos de 100:1 (2014) e 30:1 (2018) e desdobramento de 1 em 4 (2021) | atas das AGEs |

No desdobramento da BLUT3, "3 ações novas por 1 atual" quer dizer razão 4. A própria ata mostra isso: as ações ordinárias passam de 1.673.066 para 6.692.264.

Nos dividendos da JBS, os avisos dão o valor por ação como "estimado", porque ele depende das ações em tesouraria. Quando a companhia publicou o valor final, esse é o usado (agosto de 2021: R$ 1,00134118).

FRAS4, 2011 e 2013 (aprovados pelo pesquisador em 24/10/2026):
- **JCP de 2011.** A ata do Conselho nº 17/11, de 05/12/2011 (p318052), é PDF digitalizado e foi lida como imagem. Ela dá R$ 0,08706 por PN (R$ 0,07914 por ON), ex a partir de 06/12/2011. Confere com o total de R$ 8.180.245,01.
  - A ata só foi entregue ao IPE em 23/01/2012, depois da data ex, como no precedente p345007.
  - O valor entra no retorno da janela de 2011-09-30 e no momentum das formações a partir de 2012-06-30, todas posteriores à entrega.
- **Dividendo de 2013.** A ata da AGO de 04/04/2013 (p376861) dá R$ 0,0161410 por PN (R$ 0,0146598 por ON), ex a partir de 05/04/2013. Confere com o total de R$ 1.515.775,87.
  - O Sumário das Decisões da mesma AGO (p373801) traz os mesmos valores e foi entregue no próprio dia 04/04/2013. Está no índice como corroboração.

BRST3, JCP de janeiro de 2025 (aprovado pelo pesquisador em 24/10/2026):
- **Código CVM.** Os documentos estão no IPE sob o código 27693 (Brisanet Serviços de Telecomunicações), incorporadora da Brisanet Participações (26085, a companhia do projeto). A busca por aviso aos acionistas no código 26085 não os achava.
- **Valor e datas.** A RCA de 30/12/2024 (845391) aprovou R$ 18.000.000,00, ou R$ 0,041095183 bruto por ação ON.
  - A RCA de 02/01/2025 (846000), a pedido da B3, retificou a data com de 30/12/2024 para 06/01/2025, com ex a partir de 07/01/2025.
  - O fato relevante de atualização (845752, versão 2) e o relatório de proventos (846014, a fonte da linha) confirmam a correção. O fato relevante original é o 845390.
  - 846007 é a versão 3 da ata de 30/12/2024: o RAD devolveu os mesmos bytes da 845391. Fica só como registro.
- **Abril de 2025.** Não houve outro provento em abril de 2025. O aviso aos acionistas de 24/04/2025 (889710) e o relatório de proventos 890873 (versão 2, entregue em 28/04/2025) só antecipam o pagamento deste mesmo JCP de 30/06/2025 para 13/05/2025. Valor, aprovação e data com não mudam.

## Ficam como quebra

Sem documento com o valor, as quebras abaixo continuam interrompendo a série:
- **BRST3:** JCP com ex em 22/12/2025.
  - Os documentos existem no IPE sob o código 27693 (aviso 982749, ata 982750 e relatório de proventos 982815, de 16/12/2025), mas não foram baixados.
  - Na v14.1, as formações da companhia depois de 2025-03-31 não têm demonstração.
- **FRAS4:** cinco quebras de 08/04/2010 a 16/06/2011.
  - São anteriores à primeira janela trimestral da formação (início em 2011-06-30).
  - Só alcançam o momentum 12-1 das primeiras formações.
- **Subscrições e cisões:** marca ex S ou C, por exemplo a restituição em cotas de FII da BRPR3 em abril de 2023.

A aplicação dos eventos está em [../serie_b3_v15_20261024](../serie_b3_v15_20261024/LEIA_ME.md).
