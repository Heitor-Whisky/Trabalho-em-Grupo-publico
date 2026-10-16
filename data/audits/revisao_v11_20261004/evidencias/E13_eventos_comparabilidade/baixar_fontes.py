"""Baixa do RAD/ENET da CVM as fontes primárias dos eventos societários (E13).

- Fatos relevantes, comunicados e avisos: localizados no índice IPE da CVM (fontes/ipe_cia_aberta_<ano>.zip)
  pelo protocolo; data_disponibilidade = Data_Entrega do IPE.
- Índices IPE ausentes de fontes/ são lidos (somente leitura) da cópia da evidência E08
  (../E08_saidas_opa/fontes/ipe_cia_aberta_<ano>.zip); cada cópia usada fica registrada em fontes_locais.json
  com caminho e sha256, sem novo download.
- Quando o frmDownloadDocumento devolve a página de erro de ~4 KB, o PDF é obtido pela página pública de
  exibição do RAD (baixar.baixar_visualizador_ipe).
- ITR com notas explicativas: baixados pelo NumeroSequencialDocumento (document_id do painel v10g);
  data_disponibilidade = data de recebimento do documento na CVM.

Rodar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/baixar_fontes.py
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from baixar import REGISTRO, baixar, baixar_visualizador_ipe, eh_pagina_de_erro  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402

# (rótulo, ano do IPE, protocolo ou numProtocolo antigo, descrição curta)
IPE = [
    ("ALOS_2019_FR_data_fechamento", "2019", "022357IPE190720190104366505-01", "Sonae Sierra Brasil: aprovações para associação com Aliansce e data de fechamento"),
    ("ALOS_2019_FR_consumacao_incorporacao", "2019", "022357IPE300720190104367611-63", "Sonae Sierra Brasil: eleição do conselho e consumação da incorporação da Aliansce"),
    ("ALOS_2019_CM_consumacao", "2019", "022357IPE050820190104368210-90", "Aliansce Sonae: consumação da combinação de negócios"),
    ("ALOS_2023_FR_consumacao_brmalls", "2023", "022357IPE060120230104493211-62", "Aliansce Sonae: consumação da combinação de negócios com brMalls"),
    ("ALOS_2023_CM_denominacao_ticker", "2023", "022357IPE171020230104521612-38", "Allos: alteração da denominação social, ticker e nome de pregão"),
    ("ALOS_2023_CM_novo_ticker", "2023", "022357IPE251020230104522410-29", "Allos: novo código de negociação ALOS3"),
    ("AZZA_2024_FR_fechamento", "2024", "022349IPE310720240104550411-55", "Arezzo&Co: fechamento do acordo de associação com Grupo Soma"),
    ("BRAV_2024_FR_data_fechamento", "2024", "025291IPE300720240104550312-83", "3R: cumprimento das condições precedentes e data de fechamento"),
    ("BRAV_2024_FR_consumacao", "2024", "025291IPE010820240104550506-32", "3R: consumação da incorporação da Maha Holding e de ações da Enauta"),
    ("MBRF_2025_FR_consumacao", "2025", "020788IPE220920250156370771-77", "Marfrig: reorganização societária (incorporação de ações da BRF), 22/09/2025"),
    ("MBRF_2025_FR_reorg_0809", "2025", "020788IPE080920250192243618-56", "Marfrig: reorganização societária, 08/09/2025"),
    ("RENT_2022_FR_consumacao", "2022", "019739IPE010720220104474311-41", "Localiza: consumação da combinação de negócios com Unidas"),
    ("FLRY_2023_FR_consumacao", "2023", "021881IPE280420230104504411-67", "Fleury: consumação da combinação de negócios com Hermes Pardini"),
    ("HAPV_2022_FR_consumacao", "2022", "024392IPE110220220104460312-24", "Hapvida: consumação da combinação de negócios com GNDI"),
    ("SUZB_2019_FR_conclusao", "2019", "013986IPE140120190104347908-93", "Suzano: conclusão da transação com a Fibria"),
    ("ENEV_2022_FR_fechamento_focus", "2022", "021237IPE110320220104463200-56", "Eneva: fechamento e cronograma da combinação com Focus"),
    ("ENEV_2022_FR_celse", "2022", "021237IPE031020220104483712-56", "Eneva: conclusão da aquisição de 100% das ações da CELSEPAR"),
    ("COGN_2014_FR_incorporacao", "2014", "431280", "Kroton: aprovação da incorporação de ações da Anhanguera"),
    ("LAME_2021_AV_datas_cisao", "2021", "008087IPE090620210104435605-98", "Lojas Americanas: datas estimadas dos eventos após a cisão parcial"),
    ("AMER_2021_AV_retirada_data_ex", "2021", "020990IPE090620210104435605-57", "B2W/Americanas: direito de retirada e data-ex"),
    ("AMER_2022_AV_encerramento_resgate", "2022", "020990IPE180120220104457911-88", "Americanas: encerramento do direito de resgate (etapa final com Lojas Americanas)"),
    ("AMER_2021_AGE_reorg_1012", "2021", "020990IPE101220210104454009-44", "Americanas: ata da AGE de 10/12/2021 (incorporação da Lojas Americanas)"),
    ("IGTI_2021_FR_homologacao", "2021", "008672IPE181120210104451905-30", "Iguatemi: homologação da operação (reorganização com Iguatemi Empresa de Shopping Centers)"),
    ("PRIO_2022_FR_aquisicao_dommo", "2022", "022187IPE010920220104480511-73", "PRIO: aquisição Dommo"),
    ("PRIO_2023_FR_procedimentos_pagamento", "2023", "022187IPE060120230104493211-56", "PRIO: procedimentos de pagamento (incorporação de ações da Dommo)"),
    # --- acrescentados na retomada (eventos "demais" e datas econômicas) ---
    ("RADL_2011_FR_incorporacao_raia", "2011", "308352", "Drogasil: incorporação de ações da Raia S.A. (fato relevante)"),
    ("RADL_2011_AV_recesso", "2011", "310705", "Drogasil: aviso de direito de recesso após as AGEs da incorporação de ações da Raia"),
    ("RADL_2011_FR_acordo_acionistas", "2011", "310722", "Drogasil: fato relevante de 10/11/2011 (acordo de acionistas, AGEs)"),
    ("ABEV_2013_CM_aquisicao", "2013", "385210", "Companhia de Bebidas das Américas: comunicado de aquisição/alienação de 18/06/2013 (contribuição de ações à Ambev S.A.)"),
    ("ABEV_2013_CM_incorporacao_acoes", "2013", "385868", "Companhia de Bebidas das Américas: incorporação de ações pela Ambev S.A."),
    ("ABEV_2013_AV_stock_swap", "2013", "388640", "Companhia de Bebidas das Américas: aviso aos acionistas do stock swap merger"),
    ("RAIL_2015_FR_conclusao_fusao", "2015", "461525", "ALL/Rumo: conclusão da incorporação de ações (Rumo e ALL)"),
    ("RAIL_2015_AV_conclusao", "2015", "461524", "ALL/Rumo: aviso aos acionistas da conclusão da operação"),
    ("JSLG_2020_FR_reorganizacao", "2020", "781780", "JSL: reorganização societária (incorporação de ações e cisão parcial), 05/08/2020"),
    ("JSLG_2020_CM_implementacao", "2020", "792557", "JSL: direito de recesso e implementação da incorporação de ações e cisão"),
    ("TIMS_2020_FR_aprovacao_reorg", "2020", "789701", "TIM S.A.: aprovação da reorganização societária (incorporação da TIM Participações)"),
    ("TIMS_2020_FR_conclusao_reorg", "2020", "796138", "TIM S.A.: listagem no Novo Mercado e conclusão da reestruturação societária"),
    ("NTCO_2019_FR_consumacao_inc_acoes", "2019", "726644", "Natura &Co Holding: consumação da incorporação de ações da Natura Cosméticos"),
    ("NTCO_2020_FR_consumacao_avon", "2020", "728648", "Natura &Co Holding: consumação da incorporação (aquisição da Avon)"),
    ("NATU_2025_FR_fechamento_incorporacao", "2025", "1392505", "Natura Cosméticos: fechamento da incorporação da Natura &Co Holding"),
    ("AESB_2021_FR_efetivacao_reestruturacao", "2021", "845228", "AES Brasil Energia: efetivação da operação de reestruturação (AES Tietê)"),
    ("CESP_2022_FR_conclusao_operacao_vtrm", "2022", "938825", "CESP: reorganização societária, conclusão da operação VTRM (contribuição de ativos da Votorantim e da CPP à VTRM)"),
    ("AURE_2022_FR_closing_reorg", "2022", "957548", "Auren Energia (VTRM): closing da reorganização societária com a CESP"),
    ("AURE_2024_FR_closing_aes", "2024", "1296766", "Auren Energia: closing da combinação de negócios com a AES Brasil"),
    ("AESB_2024_FR_conclusao_combinacao", "2024", "1296765", "AES Brasil: conclusão da combinação de negócios com a Auren"),
    ("MRFG_2022_CM_conselho_brf", "2022", "959032", "Marfrig: Marfrig & Previ, indicação ao conselho de administração da BRF (27/03/2022)"),
    ("SOMA_2021_FR_fechamento_hering", "2021", "901943", "Grupo Soma: fechamento do negócio Hering"),
    ("RAIL_2016_FR_reorganizacao", "2016", "539752", "Rumo Logística Operadora Multimodal: reorganização societária (incorporação pela Rumo S.A., ex-ALL)"),
    ("RAIL_2016_AV_aprovacao_reorg", "2016", "543319", "Rumo Logística Operadora Multimodal: aviso de aprovação da reorganização societária"),
    ("IGTI_2021_CM_calculo_conversao", "2021", "919271", "Iguatemi: cálculo da conversão das ações (reorganização com a Iguatemi Empresa de Shopping Centers)"),
]

# (rótulo, código CVM, referência, document_id, versão, data de recebimento)
ITR = [
    ("ALOS_022357_ITR_2023-03-31_v2", "022357", "2023-03-31", "127224", "2", "2023-05-25"),
    ("AMER_020990_ITR_2021-06-30_v1", "020990", "2021-06-30", "107709", "1", "2021-08-12"),
    ("MRFG_020788_ITR_2022-06-30_v1", "020788", "2022-06-30", "119650", "1", "2022-08-11"),
    ("PRIO_022187_ITR_2022-09-30_v1", "022187", "2022-09-30", "121259", "1", "2022-10-31"),
]


E08 = PASTA.parent / "E08_saidas_opa" / "fontes"
LOCAIS = PASTA / "fontes_locais.json"


def _caminho_ipe(ano: str) -> Path:
    proprio = PASTA / "fontes" / f"ipe_cia_aberta_{ano}.zip"
    if proprio.exists():
        return proprio
    local = E08 / f"ipe_cia_aberta_{ano}.zip"
    if not local.exists():
        raise SystemExit(f"índice IPE {ano} ausente em fontes/ e em E08")
    registro = json.loads(LOCAIS.read_text(encoding="utf-8")) if LOCAIS.exists() else []
    if not any(r["arquivo"] == local.name for r in registro):
        registro.append({
            "arquivo": local.name,
            "caminho_relativo_a_raiz": local.relative_to(PASTA.parents[4]).as_posix(),
            "sha256": hashlib.sha256(local.read_bytes()).hexdigest(),
            "bytes": local.stat().st_size,
            "url_original": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip",
            "uso": "somente leitura; localizar protocolo, data de entrega e link dos documentos IPE",
            "fonte_do_registro": "evidência E08_saidas_opa (fontes.json da E08)",
        })
        LOCAIS.write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")
    return local


def _ipe(ano: str) -> pd.DataFrame:
    z = zipfile.ZipFile(_caminho_ipe(ano))
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    return pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, on_bad_lines="warn")


def main() -> None:
    cache: dict[str, pd.DataFrame] = {}
    for rotulo, ano, prot, desc in IPE:
        d = cache.setdefault(ano, _ipe(ano))
        if prot.isdigit():
            r = d[d["Link_Download"].fillna("").str.contains(f"numProtocolo={prot}&")]
        else:
            r = d[d["Protocolo_Entrega"] == prot]
        if r.empty:
            print("não encontrado no IPE:", rotulo, prot)
            continue
        r = r.iloc[0]
        descricao = (f"RAD/CVM {r['Nome_Companhia']} (CVM {r['Codigo_CVM']}): {r['Categoria']} | {r['Tipo']} | "
                     f"assunto: {r['Assunto']} | data de referência {r['Data_Referencia']} | entregue em {r['Data_Entrega']} | "
                     f"protocolo {prot} v{r['Versao']}. {desc}")
        destino = PASTA / "fontes" / f"{rotulo}.bin"
        if not destino.exists():
            baixar(r["Link_Download"], f"{rotulo}.bin", descricao, data_disp=r["Data_Entrega"])
        if eh_pagina_de_erro(destino):
            num = r["Link_Download"].split("numProtocolo=")[1].split("&")[0]
            baixar_visualizador_ipe(num, f"{rotulo}.bin", descricao, data_disp=r["Data_Entrega"])
    for rotulo, cvm, ref, doc, ver, receb in ITR:
        url = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?"
               f"CodigoInstituicao=1&NumeroSequencialDocumento={doc}")
        descricao = (f"RAD/CVM ITR {ref} versão {ver} da companhia CVM {cvm} (documento {doc}), recebido em {receb}; "
                     "pacote ENET com XML e PDF das informações trimestrais (notas explicativas). O PDF gerado pelo RAD "
                     "vem truncado em 8 MiB (preenchido com zeros); o texto foi extraído com reconstrução da tabela xref.")
        baixar(url, f"{rotulo}_{doc}.bin", descricao, data_disp=receb)
    # descrição dos pacotes ITR: o texto vem dos PDFs anexados em base64 no XML (ver extrair_textos.py)
    dados = json.loads(REGISTRO.read_text(encoding="utf-8"))
    for d in dados:
        if "_ITR_" in d["arquivo"]:
            d["descricao"] = d["descricao"].replace(
                "O PDF gerado pelo RAD vem truncado em 8 MiB (preenchido com zeros); o texto foi extraído com reconstrução da tabela xref.",
                "O PDF gerado pelo RAD vem truncado em 8 MiB; o texto foi extraído dos anexos (release e notas) gravados em base64 no XML do pacote.")
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
