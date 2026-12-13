"""Bloco 8, etapa 8.5: a fila de curadoria do mercado nas datas novas, lida com o pesquisador.

Executar da raiz, depois de comparar.py: python data/audits/bloco8_20261126/formacao/fila.py
Fontes: data/research/mercado_vivo_bloco8_20261126/relatorio.json (os relatórios da emenda), comparacao.json e sem_instrumento_20260930.csv
desta pasta, e as decisões abertas desta etapa. Cada linha diz o que pesa: os sinais de 30/09/2026 (agora) ou o retorno de 30/09, que
só se completa em 30/12/2026 e entra em janeiro (8.7).
Saída: fila_mercado.csv (tipo, item, data, achado, pesa_em, encaminhamento).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
REPORT = ROOT / "data/research/mercado_vivo_bloco8_20261126/relatorio.json"
JANUARY, NOW = "retorno de 30/09 (janeiro, 8.7)", "sinais de 30/09 (agora)"


def main():
    report = json.loads(REPORT.read_text("utf8"))
    rows = []
    add = lambda kind, item, day, finding, weighs, action: rows.append(
        {"tipo": kind, "item": item, "data": day, "achado": finding, "pesa_em": weighs, "encaminhamento": action})
    for origin, r in report["series_b3"].items():
        for b in r.get("breaks", []):
            add("quebra_de_segmento", b["provider_symbol"], b["date"], f"{b['break_reason']} na série {origin}", JANUARY,
                "rever com a safra de eventos de janeiro; quebra sem evento registrado deixa o retorno NA, com causa")
        for d in r["frozen_disagrees"]:
            add("codigo_trocado_antes_do_corte", d["provider_symbol"], d["desde"], f"a série B3 da v17 parou no código antigo; {', '.join(d['codigos'])} negocia desde {d['desde']}",
                "correções de evento de momentum e beta depois da troca", "a série de referência não é estendida; o instrumento da formação é o do Yahoo, que segue")
        for s in r["without_new_bars"]:
            add("sem_barra_nova", s, report["corte"], f"vivo em 01/10, sem pregão depois na safra ({origin})", JANUARY, "conferir em janeiro se o papel saiu de negociação")
    y = report["yahoo"]
    for s in y["without_capture"]:
        add("yahoo_sem_captura", s, report["corte"], "o Yahoo não devolveu o símbolo na safra de 26/11", JANUARY, "a companhia já sai em 30/09 pela liquidez")
    for d in y["without_overlap"]:
        add("yahoo_sem_barra_comum", d["provider_symbol"], d["last_frozen"], "a captura nova volta com barra vazia em 01/10; sem barra comum, o nível não emenda", JANUARY,
            "não estendido; refazer a captura em janeiro")
    for d in y["close_differs"]:
        add("yahoo_close_em_outra_escala", d["provider_symbol"], report["corte"], f"close congelado {d['frozen']:.4g}, capturado {d['capture']:.4g}: grupamento depois do corte",
            JANUARY, "o adjusted_close emenda pela razão; o close da extensão está na escala nova (volume em reais e liquidez de janeiro)")
    for r in pl.read_csv(O / "sem_instrumento_20260930.csv", infer_schema_length=0).iter_rows(named=True):
        cause = {"BR_CVM_012190": "sem linha em 30/09: o último demonstrativo conhecido tinha mais de 200 dias (ITR de 2026 entregues em 11/11)",
                 "BR_CVM_022454": "presença 92% < 95%: o SHOW3 parou de negociar em 03/09/2026",
                 "BR_CVM_025275": "presença 87% < 95%",
                 "BR_CVM_025399": "presença 78% < 95%: o NGRD3 parou de negociar em 13/07/2026"}.get(r["company_id"], "ver candidatos_liquidez")
        add("sem_instrumento_em_30_09", r["company_id"], "2026-09-30", f"tinha {r['simbolo_30_06']} em 30/06; {cause}", NOW, "regra da v17; nenhuma ação")
    add("brisanet_decisao", "BR_CVM_026085 / BR_CVM_027693", "2024-12-05",
        "a série BRST3.B3 emendava o BRIT3 da 026085 ao BRST3 da 027693; nas outras cinco sucessões D1 a série da antecessora para no último pregão dela "
        "e a sucessora herda a liquidez", "linhas de 30/09/2024 a 30/09/2026 da Brisanet",
        "resolvido em 26/11/2026: regra D1 (decisão do pesquisador), em data/research/formacao_viva_bloco8_20261126")
    add("brisanet_capitalizacao", "BR_CVM_027693", "2024-12-31",
        "valor de mercado de 3,53 bi com 1,37 bi de ações do ITR 3T24, anterior à reorganização; 438 mi de ações depois (DFP 2024, entregue em 24/03/2025)",
        "linha de 31/12/2024 da 027693", "resolvido: NA com causa (decisoes_brisanet.csv), sem documento até a data")
    add("provento_sem_registro", "BRST3.B3", "2025-12-22", "unrecorded_cash_event na série congelada; a 027693 ficava sem o retorno de 30/09/2025",
        "linha de 30/09/2025 da 027693", "resolvido: correção documental (JCP de R$ 0,041095183, aviso e relatório de proventos de 16/12/2025 baixados do RAD), +21,98%")
    add("capitalizacao_corrigida", "BR_CVM_021148 (Tenda)", "2026-09-30",
        "ITR 2T26 e FRE de 10/09 com 57,4 mi de ações: o campo de tesouraria traz 65.148 mil, e a nota 17.3(d) diz 65.148 ações", NOW,
        "resolvido: campo_do_formulario_errado, 122.513.004 ações, R$ 3,31 bi (decisoes_setembro.csv)")
    out = pl.DataFrame(rows)
    out.write_csv(O / "fila_mercado.csv")
    print(out.group_by("tipo", "pesa_em").len().sort("tipo"))


if __name__ == "__main__":
    main()
