"""Setor por predominância de segmento (> 50% da receita líquida) dos emissores "Emp. Adm. Part. - Sem Setor Principal" da base (v12.3).

Executar da raiz, depois de listar.py e baixar_lote.py: python data/audits/didatico_v12_3_20261018/setor_predominancia/periodos.py
Decisão do pesquisador de 18/10/2026: aplicar a regra de predominância acima de 50% (precedente da Fictor, E12) aos emissores sem setor
principal no cadastro da CVM. Evidência: as demonstrações financeiras anuais completas do IPE (fontes/, fontes.json; texto em textos/), no
primeiro, no meio e no último exercício de cada companhia na base, com a nota de segmentos ou, sem ela, a composição da receita.
Regra: se um segmento (ou uma atividade, quando há segmento único) passa de 50% da receita líquida consolidada nos exercícios examinados,
vale o setor da CVM correspondente na forma das holdings ("Emp. Adm. Part. - <setor>", já usada pelo cadastro, com o macrossetor do
setor); se nenhum passa, ou se o segmento não corresponde a um setor da CVM, o setor continua "Sem Setor Principal".
Resultado (PERIODS, com as linhas dos textos):
- reclassificadas: São Carlos e BR Properties (locação e venda de imóveis comerciais, segmento único ou escritórios + conveniência:
  construção civil e imobiliário, como Multiplan e LOG); CSU (processamento de cartões, CardSystem/Pays, 52% a 63%, mais contact center:
  comunicação e informática); Dexxos/GPC (químico, 64% a 72%: petroquímicos e borracha, como a Unipar); Atom/Fictor (material didático,
  100% da receita no regime da Atom: educação); Embpar/Battistella até 30/09/2023 (concessionária Scania, 71% a 81%: comércio);
- continuam sem setor principal: OSX (2012: afretamento 47%, nenhum segmento acima de 50%; depois, aluguel de áreas do Porto do Açu, que
  não corresponde a um setor da CVM sem arbítrio); GPS (serviços terceirizados: facilities 23% a 42%, segmentos regionais); Embpar depois
  da redução de capital que entregou a Cotrasa aos acionistas (09/2023: receita residual de madeira e locação); RJ Capital (3 linhas de
  2013-2014, fora do conjunto mercado, não examinada).
Saída: periodos_setor.json (a chave sector_periods da configuração v12.3, com a evidência por período).
"""
import json
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
T = "data/audits/didatico_v12_3_20261018/setor_predominancia/textos/"
PERIODS = [
    {"company_id": "BR_CVM_013781", "sector": "Emp. Adm. Part. - Const. Civil, Mat. Const. e Decoração",
     "sector_evidence": f"São Carlos: locação e venda de imóveis comerciais em todos os exercícios examinados; 2012 segmento único 'property management' (locação 48%, venda 52% da receita bruta; {T}BR_CVM_013781_2012_DF.txt L958, L1947-1950); 2019 Office 58,6% e conveniência (L2040, L2071-2072); 2025 Office 53,4% e Best Center (L3429-3444). Setor CVM: construção civil e imobiliário (como Multiplan)."},
    {"company_id": "BR_CVM_019925", "sector": "Emp. Adm. Part. - Const. Civil, Mat. Const. e Decoração",
     "sector_evidence": f"BR Properties: unidade de negócio única de imóveis comerciais (aquisição, gestão, locação e venda); locação 98,5% da receita bruta em 2012 ({T}BR_CVM_019925_2012_DF.txt L706, L4216, L3589-3598), 96,4% em 2018 (BR_CVM_019925_2018_DF.txt L3217, L2730-2739) e 78,2% no 1S23 (ITR 2T23, BR_CVM_019925_2023_DF.txt L2911, L2459-2469)."},
    {"company_id": "BR_CVM_020044", "sector": "Emp. Adm. Part. - Comunicação e Informática",
     "sector_evidence": f"CSU: processamento de cartões e meios de pagamento (CSU CardSystem / CSU.Pays) 53,6% da receita líquida em 2012 ({T}BR_CVM_020044_2012_DF.txt L2412-2421), 52,3% em 2019 (BR_CVM_020044_2019_DF.txt L2520-2531) e 62,6% em 2025 (BR_CVM_020044_2025_DF.txt L4412, L4439); o resto é contact center e serviços digitais. Setor CVM: comunicação e informática."},
    {"company_id": "BR_CVM_016632", "sector": "Emp. Adm. Part. - Petroquímicos e Borracha",
     "sector_evidence": f"Dexxos (ex-GPC Participações): segmento químico (resinas, formol, metanol) 64,5% da receita líquida em 2013 ({T}BR_CVM_016632_2013_DF.txt L1277-1303), 64,7% em 2019 (BR_CVM_016632_2019_DF.txt L3041, L3062) e 71,9% em 2025 (BR_CVM_016632_2025_DF.txt L4588, L1751-1759); o resto é tubos de aço. Setor CVM: petroquímicos e borracha (como a Unipar)."},
    {"company_id": "BR_CVM_015423", "start": "2020-06-30", "end": "2024-12-10", "sector": "Emp. Adm. Part. - Educação",
     "sector_evidence": f"Atom (depois Fictor Alimentos), no período da companhia na base (company_periods, E12): material didático e conteúdo educacional sobre o mercado financeiro, 100% da receita líquida em 2020 ({T}BR_CVM_015423_2020_DF.txt L1432-1437, L1603) e segmento único 'Material didático' em 2022 (BR_CVM_015423_2022_DF.txt L2345-2350, L2105-2112); em 2024 o segmento educacional foi cindido (operação descontinuada; BR_CVM_015423_2024_DF.txt L622-696), depois da última linha da base (06/2024)."},
    {"company_id": "BR_CVM_015458", "end": "2023-09-30", "sector": "Emp. Adm. Part. - Comércio (Atacado e Varejo)",
     "sector_evidence": f"Embpar (Battistella): concessionária Scania (veículos pesados) 71,2% da receita líquida em 2020 ({T}BR_CVM_015458_2020_DF.txt L2334-2349, L2185) e cerca de 80% em 2022-2023 até a redução de capital de setembro de 2023, que entregou a Cotrasa aos acionistas (BR_CVM_015458_2023_DF.txt L1156, L2617, L2773-2782); depois, receita residual de madeira e locação (BR_CVM_015458_2025_DF.txt L2165-2179), sem setor principal."},
]
KEPT = {
    "BR_CVM_021342": "OSX: 2012 afretamento 47%, construção naval e O&M (nenhum segmento acima de 50%; BR_CVM_021342_2012_DF.txt L4324-4380); 2019 e 2025 só aluguel de áreas do Porto do Açu (L3109, L1177), sem setor da CVM correspondente sem arbítrio",
    "BR_CVM_025712": "GPS: serviços terceirizados em segmentos regionais; por tipo de serviço, facilities 42,2% (2022), 31,2% (2024) e 23,5% (2025), nenhum acima de 50%",
    "BR_CVM_015458 depois de 09/2023": "Embpar depois da entrega da Cotrasa: receita residual de madeira e locação (2025: R$ 2,4 milhões)",
    "BR_CVM_022330": "RJ Capital: 3 linhas de 2013-2014, fora do conjunto mercado, não examinada",
}


def main():
    sources = O / "fontes.json"
    out = {"sector_periods": PERIODS, "mantidas_sem_setor_principal": KEPT,
           "fontes_sha256": compute_file_sha256(sources), "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "periodos_setor.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"periodos": len(PERIODS), "mantidas": len(KEPT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
