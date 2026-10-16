# -*- coding: utf-8 -*-
"""E10 - decisão por janela (corrigir / manter / suspender), reconstrucoes.csv, nao_reconstruiveis.csv e resultado.json.

Executar da raiz do projeto, depois de reconstruir.py (e de documentos.py + revisão de tabelas/proporcoes_avisos.csv):
    python data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/decidir.py

Regra (contraponto 4 do PLANO_V11 + regra iii do E04):
  Uma janela é reconstruível quando, em todos os eventos de subscrição da janela,
    (1) o direito do papel negociou na COTAHIST até a saída (preço observado; nunca teórico);
    (2) a proporção (direitos por ação antiga) está documentada no aviso/fato relevante/ata do RAD-CVM;
    (3) um tick do direito x proporção / fechamento da véspera <= p95 do |retorno anormal| diário do papel (regra iii do E04);
  e a janela não tem outra quebra sem valor conhecido (cisão, evento em ações ou provento sem registro).
  Fonte v9 = série B3 (janela fora por quebra): reconstruível -> corrigir (entra); senão -> suspender (continua fora).
  Fonte v9 = Yahoo: reconstruível -> manter se |reconstruído - v9| <= 1 pp, senão corrigir;
                    não reconstruível -> suspender se o Yahoo embute fator teórico no dia ex; manter (com alerta) se o
                    Yahoo não ajusta (retorno só de preço e proventos: trata o direito como sem valor, sem preço teórico).
"""
import datetime as dt
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
TAB = PASTA / "tabelas"
REL = str(PASTA.relative_to(ROOT)).replace("\\", "/")
TOL = 0.01


def pct(x, k=2):
    return "NA" if x is None else f"{100 * x:.{k}f}%".replace(".", ",")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def confirmacoes():
    f = TAB / "proporcoes_avisos.csv"
    if not f.exists():
        return {}
    t = pl.read_csv(f, infer_schema_length=0).with_columns(pl.col("data_ex").str.to_date())
    return {(r["company_id"], r["data_ex"]): r for r in t.iter_rows(named=True)}


def main():
    J = pl.read_parquet(TAB / "janelas_reconstrucao.parquet")
    E = pl.read_parquet(TAB / "eventos_reconstrucao.parquet")
    C = confirmacoes()
    fontes = {r["arquivo"]: r for r in json.loads((PASTA / "fontes.json").read_text("utf8"))}

    ev_rows = []
    for e in E.iter_rows(named=True):
        c = C.get((e["company_id"], e["data_ex"]))
        doc_ok = c is not None and c["status"] == "confirmado"
        ev_rows.append({**{k: e[k] for k in ["company_id", "formation_date", "data_ex"]}, "doc_ok": doc_ok,
                        "doc": (c or {}).get("documento"), "doc_status": (c or {}).get("status"), "doc_data": (c or {}).get("data_entrega"),
                        "doc_trecho": (c or {}).get("trecho"), "doc_sha256": (c or {}).get("sha256")})
    D = pl.DataFrame(ev_rows, infer_schema_length=None)
    E = E.join(D, on=["company_id", "formation_date", "data_ex"], how="left")

    out, itens, nao = [], [], []
    for j in J.iter_rows(named=True):
        ev = E.filter((pl.col("company_id") == j["company_id"]) & (pl.col("formation_date") == j["formation_date"]))
        fonte = "b3" if j["entry_price_source_v9"] == "b3_cotahist_total_return" else "yahoo"
        # fator do Yahoo só conta como "teórico da subscrição" quando o dia ex não tem outro evento sem registro
        # (grupamento/bonificação/provento sem valor no mesmo pregão confundem a comparação)
        teorico = any(t == "yahoo_fator_teorico" and q for t, q in zip(ev["yahoo_tratamento"].to_list(), ev["quebra_so_subscricao"].to_list()))
        confundido = any(t == "yahoo_fator_teorico" and not q for t, q in zip(ev["yahoo_tratamento"].to_list(), ev["quebra_so_subscricao"].to_list()))
        importa = bool(j["included_main_v9"]) or bool(j["excluida_so_por_retorno"])
        # direito no piso: o preço usado é o mínimo de negociação (um tique) e um tique x proporção pesa mais de 1 pp na janela;
        # aí o preço é cotação censurada, não preço de mercado: trata-se como sem preço observado utilizável
        bandas = {e["data_ex"]: ((e["tick_unit"] or 0) * ((e["percentual_usado"] or 0) / 100) / j["entry_close_bruto"] * 100) for e in ev.iter_rows(named=True)}
        piso_ev = [e["data_ex"] for e in ev.iter_rows(named=True) if e["direito_em_preco_minimo"] and bandas[e["data_ex"]] > 1.0]
        piso = bool(piso_ev)
        cond = {"direito_observado": all(ev["direito_observado"]), "proporcao_conhecida": all(ev["proporcao_conhecida"]),
                "portao_tick": all(ev["portao_tick"]), "preco_fora_do_piso": not piso, "documento": all(ev["doc_ok"].fill_null(False)),
                "sem_outra_quebra": bool(j["todas_quebras_so_subscricao"])}
        recon = all(cond.values()) and j["retorno_reconstruido"] is not None
        falhas = [k for k, v in cond.items() if not v]
        r9, rr = j["return_v9"], j["retorno_reconstruido"]
        if fonte == "b3" and j["return_status_v9"] != "observed":
            decisao = "corrigir" if recon else "suspender"
            ramo = "b3_quebra_reconstruida" if recon else "b3_quebra_sem_reconstrucao"
        elif recon:
            decisao = "manter" if (r9 is not None and abs(rr - r9) <= TOL) else "corrigir"
            ramo = f"{fonte}_reconstruida_{decisao}"
        elif falhas == ["documento"] and rr is not None and r9 is not None and abs(rr - r9) <= TOL:
            # proporção só do registro B3 (aviso não localizado), mas a reconstrução confirma o valor da v9: nada muda
            decisao, ramo = "manter", f"{fonte}_reconstruida_so_b3_confirma_v9"
        elif fonte == "yahoo" and teorico:
            decisao, ramo = "suspender", "yahoo_fator_teorico_sem_reconstrucao"
        elif fonte == "yahoo" and confundido:
            decisao, ramo = "manter", "yahoo_fator_confundido_outra_quebra_alerta"
        else:
            decisao, ramo = "manter", f"{fonte}_sem_ajuste_sem_reconstrucao_alerta"
        # motivos legíveis
        mot = []
        for e in ev.iter_rows(named=True):
            m = []
            if not e["direito_observado"]:
                m.append(e["motivo"] or "direito não negociou até a saída")
            if e["direito_observado"] and not e["proporcao_conhecida"]:
                m.append("proporção não documentada")
            if e["direito_observado"] and e["proporcao_conhecida"] and not e["portao_tick"]:
                m.append(f"um tick do direito x proporção = {pct(e['tick_x_prop_sobre_vespera'])} da véspera, acima do ruído p95 de {pct(e['ruido_p95'])}")
            if e["data_ex"] in piso_ev:
                m.append(f"{e['direito_ticker']} no preço mínimo (um tique) na data usada, com banda de {bandas[e['data_ex']]:.2f} pp: cotação censurada")
            if e["proporcao_conhecida"] and not e["doc_ok"]:
                m.append("aviso não confirmado" + (f" ({e['doc_status']})" if e["doc_status"] else " (sem documento)"))
            mot.append(f"{e['data_ex']} {e['direito_ticker'] or '-'}: " + ("; ".join(m) if m else "ok"))
        if not cond["sem_outra_quebra"]:
            mot.append("outra quebra na janela: " + j["outras_quebras"])
        evid = []
        for e in ev.iter_rows(named=True):
            if e["direito_fonte"]:
                evid.append(f"COTAHIST {e['direito_ticker']} {e['direito_isin']} fechamento {e['direito_preco_unit']:.8g} em {e['direito_data_preco']} "
                            f"({e['direito_pregoes_ate_saida']} pregões e {e['direito_negocios_ate_saida']} negócios até a saída; {e['direito_fonte']})")
            if e["proporcao_fonte"] == "registro_b3":
                evid.append(f"B3 suplemento {e['b3_arquivo']} (sha256 {str(e['b3_arquivo_sha256'])[:16]}): {e['percentual_usado']:.10g}% a R$ {e['b3_preco_subscricao']}, data com {e['b3_data_com']}")
            if e["doc"]:
                evid.append(f"{e['doc']} (entregue {e['doc_data']}, sha256 {str(e['doc_sha256'])[:16]}): {str(e['doc_trecho'])[:220]}")
        evid.append(f"{j['fonte_precos']}: entrada {j['entry_close_bruto']:.6g} em {j['entry_close_data']}, saída {j['exit_close_bruto']:.6g} em {j['exit_close_data']}"
                    + (f", proventos {j['proventos_por_acao']:.6g} ({j['proventos_detalhe']})" if j["proventos_por_acao"] else "")
                    + (f", razões {j['razoes_detalhe']}" if j["razoes_detalhe"] else ""))
        disp = max([d for d in [*(str(x) for x in ev["doc_data"].drop_nulls().to_list()), *(str(x) for x in ev["direito_data_preco"].drop_nulls().to_list())]],
                   default=None)
        valor_prop = rr if decisao == "corrigir" else (r9 if decisao == "manter" else None)
        row = {"company_id": j["company_id"], "formation_date": j["formation_date"], "provider_symbol": j["provider_symbol"],
               "entry": j["entry"], "exit": j["exit"],
               "entry_adjusted": j["entry_adjusted"] if rr is not None else None, "exit_adjusted": j["exit_adjusted"] if rr is not None else None,
               "entry_volume": j["entry_volume"], "exit_volume": j["exit_volume"], "evidencia": " | ".join(evid), "decisao": decisao,
               "ramo": ramo, "fonte_v9": fonte, "return_status_v9": j["return_status_v9"], "return_v9": r9, "retorno_reconstruido": rr,
               "retorno_sem_direito": j["retorno_sem_direito"], "retorno_proposto": valor_prop, "dif_pp": (100 * (rr - r9)) if (rr is not None and r9 is not None) else None,
               "banda_um_tick_pp": j["banda_um_tick_pp"], "direito_no_piso": piso, "yahoo_tratamento": j["yahoo_tratamento"], "included_main_v9": j["included_main_v9"],
               "excluida_so_por_retorno": j["excluida_so_por_retorno"], "efeito_na_base": importa, "datas_ex": j["datas_ex"],
               "direitos": "; ".join(x for x in ev["direito_ticker"].drop_nulls().to_list()), "condicoes_falhas": "; ".join(falhas),
               "motivo": " || ".join(mot), "ticker": j["ticker"], "name": j["name"], "data_disponibilidade_evidencia": disp,
               "retorno_conhecido_em": j["exit"], "outras_quebras": j["outras_quebras"], "proventos_por_acao": j["proventos_por_acao"],
               "acoes_por_acao_inicial": j["acoes_por_acao_inicial"], "valor_direitos": j["valor_direitos"], "fonte_precos": j["fonte_precos"]}
        out.append(row)
        if not recon:
            nao.append({k: row[k] for k in ["company_id", "formation_date", "ticker", "provider_symbol", "datas_ex", "direitos", "fonte_v9",
                                             "return_status_v9", "return_v9", "decisao", "ramo", "condicoes_falhas", "motivo", "efeito_na_base"]})
    R = pl.DataFrame(out, infer_schema_length=None).sort("company_id", "formation_date")
    R.write_csv(TAB.parent / "reconstrucoes.csv")
    pl.DataFrame(nao, infer_schema_length=None).sort("company_id", "formation_date").write_csv(TAB.parent / "nao_reconstruiveis.csv")
    print(R.group_by("ramo", "decisao", "efeito_na_base").len().sort("len", descending=True))
    return R


if __name__ == "__main__":
    main()
