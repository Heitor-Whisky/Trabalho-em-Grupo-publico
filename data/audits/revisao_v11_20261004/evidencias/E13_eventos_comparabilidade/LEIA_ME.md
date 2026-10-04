# E13: eventos societários e comparabilidade

Tabela de eventos societários com `data_evento_economico` por fonte primária e alertas de comparabilidade por linha (company_id × formation_date). Os insumos foram só lidos; nada fora desta pasta foi alterado e nenhuma linha foi excluída.

## O que foi feito

1. **Fontes primárias.** 61 arquivos (88,6 MB) estão em `fontes/`: 54 documentos do RAD/CVM e 7 índices IPE, registrados em `fontes.json` com sha256, data da consulta e data de disponibilidade. São fatos relevantes, comunicados, avisos, uma ata e quatro ITR com notas explicativas.
   - Os índices IPE de 2011, 2013, 2015, 2016 e 2020 foram lidos da cópia da E08, registrada em `fontes_locais.json`.
   - Quando o `frmDownloadDocumento` devolveu a página de erro de 4 KB, o PDF veio da página pública de exibição do RAD (`baixar.baixar_visualizador_ipe`).
   - O texto está em `textos/` (`extrair_textos.py`). Nos ITR, ele sai dos anexos em base64 do XML.
2. **Eventos.** `montar_eventos.py` monta `eventos_comparabilidade.csv` com 50 pares evento × companhia: os 15 eventos da triagem, os outros 10 da planilha com quebra contábil e seis eventos fora da planilha (31 eventos no total). São 24 pares com quebra material.
   - Para cada par: papel, tratamento contábil, `data_evento_economico` e a base dessa data.
   - `data_referencia_b3`, copiada da planilha sem alteração, e os pregões de início e fim conferidos na COTAHIST.
   - Ativo antes e depois, Δln do ativo no trimestre, razão do ativo da contraparte e comparativo de receita contra o valor original.
   - Primeira formação afetada e as fontes.
3. **Alertas.** `alertas_comparabilidade.csv` tem uma linha por company_id × formation_date afetada: 134 linhas, sendo 108 da formação v9 (85 delas na base v9) e 26 projetadas para companhias novas da v11. Quando dois eventos atingem a mesma linha (6 linhas: Eneva/Focus e Eneva/CELSE; Natura &Co), `data_evento_economico` traz o mais recente e `datas_eventos_economicos` traz todos. O detalhe por evento está em `alertas_por_evento.csv`.
4. **Apoio.**
   - `relacao_formacao_evento.csv`: 42 janelas de retorno que contêm o evento e 59 formações posteriores ao evento com sinal contábil anterior a ele (7 delas na projeção v11). Nenhuma das duas gera alerta.
   - `triagem_recomputada.csv`: as 32 linhas da triagem, com a data B3 e com a data econômica.
   - `triagem_saltos_ativo.csv`: saltos de ativo com |Δln| ≥ 0,40 sem evento curado.
   - `resultado.json`: 84 itens.

## Datas confirmadas (fonte primária)

| Evento | data_evento_economico | data_referencia_b3 | Fonte |
|---|---|---|---|
| Allos + brMalls | 06/01/2023 (consumação) | 25/10/2023 (só a troca ALSO3→ALOS3) | FR 06/01/2023; CM 17 e 25/10/2023; ITR 1T23 |
| Aliansce + Sonae Sierra | 05/08/2019 | 06/08/2019 | CM 05/08/2019 |
| Americanas (acervo de Lojas Americanas na B2W) | 10/06/2021 (AGEs; resultado a partir de 11/06) | 19/07/2021 (data-ex e AMER3) | ITR 2T21, nota 1 |
| Marfrig: controle da BRF | 01/04/2022 | — (a planilha só tem a incorporação de 22/09/2025) | ITR 2T22, notas 3.2, 5 e 13.2.4 |
| Localiza/Unidas, Fleury/Pardini, Hapvida/GNDI, Suzano/Fibria | 01/07/2022; 28/04/2023; 11/02/2022; 14/01/2019 | 04/07/2022; 02/05/2023; 14/02/2022; 04/01/2019 | FR de consumação |
| Eneva/Focus e Eneva/CELSE | 11/03/2022; 03/10/2022 | 14/03/2022; — | FR |
| Kroton/Anhanguera, Raia/Drogasil | 03/07/2014; 10/11/2011 | 04/07/2014; 19/12/2011 | FR e aviso de recesso |
| Azzas/Soma, Brava/Enauta | 31/07/2024; 31/07/2024 | 01/08/2024; 09/09/2024 | FR |
| Natura &Co (holding; Avon), Natura Cosméticos (incorpora a holding) | 17/12/2019; 03/01/2020; 01/07/2025 | 18/12/2019; —; 02/07/2025 | FR |
| JSL/Simpar (cisão) | 05/08/2020 | 18/09/2020 | FR 05/08/2020 |
| Rumo S.A. incorpora a Rumo Logística | 31/12/2016 | — (a EVT042 só tem a troca para RAIL3) | aviso 30/12/2016 |

## Regras

- **Quebra material:** ativo da contraparte ≥ 10% do ativo da adquirente antes do evento; sem a contraparte no painel, |Δln ativo| ≥ 0,10 no trimestre; entidade criada no evento também conta.
  - **Sem alerta**, porque não mudam o perímetro consolidado: TIM 2020, Iguatemi 2021, Lojas Americanas 2021, Americanas/EVT044, Marfrig 2025 (BRF já consolidada), CESP/Auren 2022, AES Tietê 2021, Simpar 2020, ALL 2015.
  - **Não material:** PRIO/Dommo (ativo da Dommo ≈ 2% do da PRIO).
  - **Sem quebra própria:** as predecessoras.
- **`quebra_comparabilidade_crescimento`:** marcada quando início do comparativo do acumulado do ano < data econômica ≤ referência do documento.
  - Exceções verificadas: comparativo da predecessora (Ambev 2013, Natura &Co 2019) e comparativo reapresentado na cisão da JSL.
- **`quebra_comparabilidade_nivel`:** marcada quando referência − 12 meses < data econômica ≤ referência. São os 4 documentos a partir do evento, porque ROA, giro e FCO/ativo usam fluxo TTM e ativo médio.
- **Evento na janela de retorno futura:** não gera alerta nem exclusão.
- **Disponibilidade:** todo alerta tem `evento_conhecido_na_formacao = True`.

## Limitações e pendências

- Fora dos eventos curados não houve varredura documental. A triagem mecânica achou 301 saltos de ativo sem evento curado: 217 em companhias com linhas na base e 127 companhias no total. Sem fonte primária, eles não viram alerta.
- A projeção da v11 (Grupo Soma/Hering, AES Brasil, Auren/VGE e Auren/AES Brasil) usa `documents_v11` e a COTAHIST. Quando existir a formação v11, rode `montar_eventos.py --painel ... --observacoes ... --sem-projecao`.
- **Rumo (CVM 17450):** de 01/04/2015 a 10/03/2017, RUMO3 era da Rumo Logística (CVM 23450). Conferir os instrumentos dessas linhas, nenhuma delas incluída na v9.
- **Fontes imperfeitas:**
  - Ambev 2013: o dia exato da contribuição de ações não aparece no texto; foi usada a data do comunicado, 18/06/2013.
  - PRIO 01/09/2022: o corpo do fato relevante está em imagem.
  - Marfrig: a data do controle consta do ITR entregue em 11/08/2022. Isso deixa uma formação com sinal anterior ao evento, a de 30/06/2022, sem o evento conhecido na formação.
