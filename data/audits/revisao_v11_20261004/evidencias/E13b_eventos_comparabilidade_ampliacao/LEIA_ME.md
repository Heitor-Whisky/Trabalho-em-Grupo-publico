# E13b: ampliação da curadoria de eventos societários (lacunas da verificação do E13)

Curadoria dos eventos societários reais que a verificação do E13 (`../E13_eventos_comparabilidade/verificacao.json`, lacunas 2 a 4) achou fora da tabela do E13, com alertas de comparabilidade por linha (company_id × formation_date). Os insumos foram só lidos; nada fora desta pasta foi alterado e nenhuma linha foi excluída.

## O que foi feito

1. **Fontes primárias.** 141 arquivos (128 MB) estão em `fontes/`, registrados em `fontes.json` com url, sha256, bytes, data da consulta (UTC) e data de disponibilidade.
   - São 129 documentos IPE do RAD/CVM (fatos relevantes, comunicados e avisos) e 12 pacotes ITR/DFP com notas explicativas.
   - Os índices IPE foram lidos das cópias do E13 e do E08, sem novo download. As cópias usadas estão em `fontes_locais.json`.
   - Quando o `frmDownloadDocumento` devolveu a página de erro de 4 KB, o PDF veio da página pública de exibição do RAD. A única falha (PHD, Viveo) foi resolvida na execução seguinte e está em `fontes_falhas.json`.
   - O texto está em `textos/` (`extrair_textos.py`, que agora também lê o pacote da DFP). `baixar.py` e `baixar_fontes.py` são cópias dos do E13 com as pastas do E13b.
2. **Eventos.** `montar_eventos_e13b.py` monta `eventos_comparabilidade.csv`, com as mesmas colunas do E13: 69 pares evento × companhia, que correspondem a 67 eventos, 66 deles com quebra material.
   - **Grupo 1, aquisições e combinações no trimestre do salto:** 25 eventos. São os 20 citados pela verificação (Hapvida com São Francisco e América; Energisa com Ceron e Eletroacre; Iochpe com Galaz e Hayes Lemmerz), a Locaweb/Vindi e a GPA/Éxito, esta achada na leitura e fora da triagem.
   - **Grupo 2, reorganizações e desinvestimentos:** 12 eventos (Cosan, Telefônica, AES Tietê, Oi ×2, GPA ×2, MMX, Renova, IGB, Azevedo & Travassos ×2), mais o par da predecessora Cosan Logística.
   - **Grupo 3, companhias novas da v11:** 30 eventos, mais o par da predecessora Biosev. A TC/RIWeb não é material.
3. **Alertas.** As linhas vêm da formação v11a (`resultado_v11a/painel_formacao.parquet`, 335 companhias) com `included_main` e `revenue_growth_months` da base v9 (`ler_painel` do E13). Para as 33 novas, a fonte é a projeção sobre `documents_v11` e a COTAHIST.
   - `alertas_comparabilidade.csv` (mesmas colunas do E13) tem **305 linhas novas**:
     - 188 da formação v11a, em 27 companhias, das quais **133 incluídas na base v9** (92 do grupo 1 e 41 do grupo 2);
     - 117 projetadas para 17 companhias novas.
   - Nenhuma repete par do E13 nem das 7 linhas do verificador.
   - Quanto às marcas, 290 linhas têm crescimento e 206 têm nível. Todas têm `evento_conhecido_na_formacao = True`.
   - Uma linha da GPA (2020-06-30) recebe dois eventos, um do grupo 1 e outro do grupo 2; por isso a soma por grupo dá 306.
4. **Sobreposição.** Só uma linha já tinha alerta: AES Brasil, 2023-03-31, com o EVT021 do E13. Ela está em `alertas_por_evento.csv` (coluna `sobrepoe_alerta_existente`) e em `sobreposicoes.csv`, com a data mais recente, 30/11/2022, para o montador final.
5. **Apoio.**
   - `nao_alertar.csv`: 55 eventos examinados sem alerta, sendo 48 `nao_alertar` e 7 `limitacao`.
   - `triagem_saltos_e13b.csv`: a triagem refeita.
     - **Saltos v10g:** os do E13, com |Δln| ≥ 0,40.
     - **Companhias novas:** saltos com |Δln| ≥ 0,40, ou de 0,10 a 0,40 com entrada no IPE.
     - **Colunas:** entradas do IPE, linhas no alcance, linhas incluídas da v9, reversão no trimestre seguinte e situação.
   - `resultado.json`: 124 itens (66 alertar, 51 nao_alertar, 7 limitacao) e o resumo das contagens.

## Regras e funções

- **Funções:** as regras são as do E13. `caracterizar`, `meses_crescimento`, `bandeiras`, `ler_painel`, `ler_contabil`, `pregoes_cotahist`, `fim_de_bloco` e `inicio_de_bloco` são importadas de `../E13_eventos_comparabilidade/montar_eventos.py` via importlib, sem cópia.
  - `ler_contabil` lê os ids de `m13.EV` e `m13.NOVAS_V11`, que são trocados pelos do E13b antes da chamada. Para as novas, a conta 1 e a 3.01 consolidadas vêm de `basic_candidate_accounts_v11`.
- **Projeção:** `projetar_v11_tickers` é cópia linha a linha de `m13.projetar_v11`, com o mapa de tickers como parâmetro. O script confere que ela reproduz `m13.projetar_v11` nas 3 companhias do E13 (`assert_frame_equal`).
  - Os tickers vêm de `candidatos_novas_base.csv`, incluindo o `predecessor_ticker` (TRAD3, LVTC3 e MEGA3).
  - A Atom/Fictor usa ATOM3, só de 2020-06-30 a 2024-12-10.
  - `revenue_growth_months` das linhas projetadas é a duração do acumulado da 3.01 no próprio documento. A Raízen e a Jalles têm exercício de abril a março.
- **Quebra material:** ativo da contraparte ≥ 10% do ativo antes do evento, ou, sem contraparte no painel, |Δln ativo| ≥ 0,10 no trimestre. Sem mudança de perímetro, não há alerta.
  - Contrapartes no painel: Cosan Logística (razão 1,30) e Biosev (0,16).
  - **Δln dominado por IPO, follow-on ou aumento de capital:** a regra não foi alterada, e o evento só gera alerta quando a fonte mostra a contraparte acima de 10% do ativo. É o caso da Vindi, a R$ 180 mi (12% do ativo da Locaweb).
  - **Fonte que mostra porte abaixo de 10%:** vai para `nao_alertar.csv`. São os casos de TKNET, Starnet, Cebrom, Vox, Hiper/Millennium e Mercer. Sem tamanho na fonte, o evento vira limitação.
- **Exceção de crescimento** (a mesma do E13, "comparativo já no novo perímetro"):
  - AES Tietê 2015 e Azevedo & Travassos 2025 (cisão) passam pela verificação documento a documento do E13 (`cisao_com_reapresentacao`).
  - Oi 2022, GPA 2019 e GPA 2023 vendem negócios já apresentados como operação descontinuada (IFRS 5/CPC 31), com a receita em operações continuadas nos dois períodos.
    - Eles passam às funções como `reorganizacao_com_predecessora`: crescimento comparável e nível pela regra cronológica.
    - A nota diz o motivo real.
    - O caminho da cisão marcaria crescimento por engano, porque o documento de 12 meses antes já estava em operações continuadas.
- **Nível:** marcado nos 4 documentos a partir do evento, em todos os eventos materiais, inclusive os desinvestimentos, porque o ativo médio mistura perímetros.

## Datas confirmadas (fonte primária)

| Evento | data_evento_economico | Base |
|---|---|---|
| Padtec Holding: incorporação de ações da Padtec S.A. | 01/06/2020 | FR 01/06/2020 ("implementada na data de hoje") |
| Oi: aporte da PT Portugal | 05/05/2014 | FR 05/05/2014 (R$ 5,71 bi em ativos na oferta) |
| Unipar: Carbocloro; Solvay Indupa | 03/05/2013; 27/12/2016 | FR "nesta data" |
| Ânima/Laureate; Energisa/Ceron e Eletroacre | 28/05/2021; 30/10 e 06/12/2018 | FR |
| Technos/Dumont Saab; Natura/The Body Shop | 25/03/2013; 07/09/2017 | FR |
| Iochpe/Galaz e Hayes Lemmerz; Arezzo/Reserva | 23/01 e 01/02/2012; 04/12/2020 | FR |
| Locamerica/Ricci e Unidas | 11/05/2017; 12/03/2018 | FR |
| Hapvida/São Francisco e América | 01/11/2019; 02/12/2019 | CM. O salto do 3T19 coincide com o follow-on (FR de 12/07/2019), e não com a aquisição |
| Méliuz/Acessopar; Rede D'Or/SulAmérica; Toky/Tok&Stok | 30/05/2022; 20/12/2022; 08/11/2024 | CM e FR |
| BR Properties/One; Abril/Wise Up; Restoque/Dudalina; 3R/Duna | 29/03/2012; 30/04/2013; 21/11/2014; 01/11/2021 | FR e CM |
| Locaweb/Vindi; GPA/Éxito (OPA) | 12/01/2021; 27/11/2019 | FR |
| Cosan: Cosan Logística e Cosan Limited | 01/03/2021 | ITR 1T21, nota 4 ("Logística consolidada a partir de 1º de março de 2021") |
| Telesp/Vivo Participações; Brasiliana/AES Tietê | 27/04/2011 (AGEs); 31/12/2015 | AV, CM e FR |
| Oi: UPI Ativos Móveis e UPI InfraCo | 20/04/2022; 09/06/2022 | FR; ITR 2T22 |
| GPA: Via Varejo; perda de controle do Éxito | 14/06/2019; 08/08/2023 | FR; ITR 3T23, nota 1.2 |
| MMX/Porto Sudeste; Renova/Alto Sertão II; IGB/RJS | 27/02/2014; 03/08/2017; 09/02/2021 | FR e ITR |
| Azevedo & Travassos: cisão; MKS e Congem | 13/02/2025; 20/02/2025 | FR e CM |
| Raízen: Raízen Energia; Biosev | 01/06/2021; 10/08/2021 | FR; ITR 2T21 |
| Vigor/Itambé; Évora/Fiberweb | 28/06/2013; 30/12/2011 | CM e ITR 2T13, nota 5; DFP 2011, versão 3 |
| Mater Dei/Porto Dias; Oncoclínicas/UMC, Cancer Center e Unity | 31/10/2021; 01/10/2021, 28/12/2021 e 26/07/2022 | CM e FR |
| Infracommerce/Tatix e Synapcom; Desktop/Net Barretos, LP Net, Infolog e Fasternet | 10/08 e 26/11/2021; 05/11/2021, 02/12/2021, 03/01/2022 e 03/03/2023 | FR |
| Viveo (4 grupos trimestrais), GPS (2), Kora/IDE, Unifique/Sygo, Dotz/Noverde, Jalles/Santa Vitória, AES Brasil/eólicos, Armac/Bauko, Serena/permuta, Fictor/Cebrac, Mater Dei/CSN | data do primeiro fechamento do trimestre | FR e CM (ver `eventos_comparabilidade.csv`) |

## Limitações e pendências

- **Limitações (7, sem alerta).** Em `nao_alertar.csv`:
  - Ideiasnet 2016 (contratos sem data de perda de controle);
  - Kora/Gastroclínica (IPO no trimestre, sem o porte da adquirida);
  - vendas da Oncoclínicas em 2025 e Armac/Engelog (só assinatura);
  - Tempo 4T14 (queda do ativo sem fonte que a explique);
  - Serena 1T22 (FR em imagem);
  - Terra Santa 3T21 (perímetro não apurado).
- **Escopo (decisão do pesquisador, igual ao E13):** ficam fora, como compras ou vendas de ativos, 3R/Polo Potiguar, PRIO/Frade, PetroRecôncavo/Miranga e Remanso, CCX/Yildirim (Asset Purchase Agreement) e Raízen/Continental. A Jereissati no 1T13 é mudança de norma (CPC 19 R2, com reapresentação), não evento.
- **Pendências da triagem v10g (≥ 0,40).** Restam 245 saltos sem curadoria. Deles, 56 não se revertem e alcançam linhas incluídas, 181 linhas incluídas distintas no total.
  - Em sua maioria são baixas e reavaliações de companhias em recuperação judicial ou falência, sem evento no índice IPE: MMX 2014–2016, OGPar, OSX, Brasil Pharma, PRIO 2013–2014, PRIO Forte, Agrogalaxy, Aeris, Saraiva, Embpar e PDG.
  - Outra parte são saltos sem nenhuma entrada no IPE: Veste 1T20, Camil 1T20, ISA CTEEP 3T16, Biomm 1T24, Magalu 4T19, Log-In 4T19, General Shopping 4T14 e IMC 4T14.
  - Com entrada de aquisição no IPE ainda não curada: Ambipar 2T21 (3 linhas incluídas), Méliuz 3T21/Alter (2), Azevedo & Travassos 4T21/UPI Heftos (4), LPS 4T15 (5), Oi 4T22 (torres; 4), Yduqs 1T13 (Facitec depois do trimestre), Linx 1T13, Nexpe 4T24, Inepar 2T25 e Americanas 4T22/Parati.
  - A lista completa, com protocolo, está em `triagem_saltos_e13b.csv`.
- **Faixa de 0,10 a 0,40 do v10g:** não foi triada; só as companhias novas tiveram essa faixa. O caso GPA/Éxito no 4T19 (Δln 0,325) mostra que há eventos reais nela.
- **Projeção das novas:** as linhas usam a versão sobrevivente de `documents_v11`. A Évora só tem uma formação alertada, porque os ITR de 2012 sobreviventes são de 2013. Quando existir a formação v11, rodar de novo `montar_eventos_e13b.py` sobre ela.
- **Fontes imperfeitas:**
  - Évora: a data de conhecimento é o recebimento da DFP 2011 versão 3 (14/11/2012).
  - Telefônica: o 1S10 original não está no v10g. A falta de reapresentação foi inferida pelo comparativo na base só da Telesp.
  - Infracommerce/Tatix: material só pelo Δln (0,103); o preço é de 9% do ativo.
  - Serena/permuta: Δln de 0,1001.
  - Viveo e GPS: vários fechamentos no mesmo trimestre foram tratados como um evento, com a data do primeiro.
