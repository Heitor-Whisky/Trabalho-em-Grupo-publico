"""E5ac: roda o e04 (f0bd8150) sem gravar as tabelas da etapa, com a função da regra TESOURARIA_DA_SERIE_DAS_EMITIDAS envolvida para registrar, em cada
chamada, o motivo de marcar ou não marcar (a última chamada por linha×espécie decide, como no código). Roda sobre uma cópia da saída (diagnóstico)."""
import sys, os, json, csv
ETAPAS = "C:/motor_execucoes/repo_e5ac/marketdata/ff3/etapas"
sys.path.insert(0, ETAPAS)
import e04_capitalizacao as m
import motor_quantidades as MQ
from comum import Etapa
SAIDA = os.environ["E5AC_DIAG_SAIDA"]
REG = {}
orig = m.tesouraria_da_serie_das_emitidas


def motivo(em, esp, q_linha, anc, ta, emit_docs, tes_docs, a, d, tdocs_todos, leit, semd, ent):
    if anc["doc_id"] == ta["doc_id"]:
        return "mesmo_documento", {}
    if anc.get("capa_liquida"):
        return "capa_liquida", {}
    if not q_linha:
        return "sem_emitidas_na_linha", {}
    if ta["q"] is None:
        return "tesouraria_nula", {}
    info = {}

    def levar(q_, ref_, prova=None):
        st_, inf_ = MQ.projetar(em, esp, q_, ref_, d, a, "tes", None, prova=prova)
        if inf_["indeterminado"]:
            info.setdefault("falha", "evento_indeterminado")
            return None
        if inf_["n_conversoes"]:
            info.setdefault("falha", "conversao_no_intervalo")
            return None
        return sum(st_.values())
    proprio = m.escolher([x for x in emit_docs if x["doc_id"] == ta["doc_id"] and x["q"] and not x.get("capa_liquida")], a, d)
    if proprio is None:
        return "sem_emitidas_proprias_no_estado_do_corte", {}
    a_, p_, t_ = levar(anc["q"], anc["ref"]), levar(proprio["q"], proprio["ref"]), levar(ta["q"], ta["ref"])
    if None in (a_, p_, t_):
        return info.get("falha", "nao_levavel"), {}
    if a_ != levar(anc["q"], anc["ref"], a) or t_ != levar(ta["q"], ta["ref"], a):
        return "evento_nao_comprovado_em_a", {"p": p_, "t": t_}
    dif_ = q_linha - p_
    det = {"q_linha": q_linha, "emitidas_proprias": p_, "tes_levada": t_, "delta": dif_, "delta_pct": dif_ / p_ if p_ else None}
    if abs(dif_) <= m.DELTA_MIN_SERIE * p_:
        return "delta_ate_1pct", det
    r0_ = ta.get("ref_sel", ta["ref"])
    # candidatas sem os filtros, para dizer qual filtro tirou a seguinte
    todas = [x for x in tdocs_todos if x["q"] is not None and x["doc_id"] != ta["doc_id"] and (x.get("ref_sel", x["ref"]) - r0_).days > 0]
    k = lambda x: (x.get("ref_sel", x["ref"]), x["pub"], 0 if x.get("tipo") in ("ITR", "DFP") else 1, str(x["doc_id"]))
    validas = [x for x in tes_docs if x["q"] is not None and x.get("estado_ate") is None and x["doc_id"] != ta["doc_id"]
               and 0 < (x.get("ref_sel", x["ref"]) - r0_).days <= m.DIAS_SEGUINTE_SERIE]
    if not validas:
        if not todas:
            return "sem_posicao_seguinte", det
        x0 = min(todas, key=k); dias = (x0.get("ref_sel", x0["ref"]) - r0_).days
        det.update(seg_doc=str(x0["doc_id"]), seg_ref=str(x0.get("ref_sel", x0["ref"])), dias=dias)
        if (x0.get("estado") or "").startswith("indeterminada_"):
            return "seguinte_indeterminada", det
        if (ent, esp, str(x0["doc_id"]), x0.get("ref_doc")) in leit:
            return "seguinte_para_leitura", det
        if (ent, esp, str(x0["doc_id"]), x0.get("ref_doc")) in semd:
            return "seguinte_sem_data", det
        if x0.get("estado_ate") is not None:
            return "seguinte_fechada_por_estado_ate", det
        if dias > m.DIAS_SEGUINTE_SERIE:
            return "seguinte_a_mais_de_400_dias", det
        return "seguinte_fora_dos_filtros", det
    seg_ = min(validas, key=k)
    det.update(seg_doc=str(seg_["doc_id"]), seg_ref=str(seg_.get("ref_sel", seg_["ref"])), dias=(seg_.get("ref_sel", seg_["ref"]) - r0_).days)
    s_ = levar(seg_["q"], seg_["ref"])
    if s_ is None:
        return "seguinte_nao_levavel", det
    det.update(tes_seg_levada=s_, razao=(s_ - t_) / dif_)
    return ("marcada" if abs((s_ - t_) / dif_ - 1) <= m.FOLGA_SERIE else "seguinte_nao_confirma"), det


def envolvida(em, esp, q_linha, anc, ta, emit_docs, tes_docs, a, d):
    r = orig(em, esp, q_linha, anc, ta, emit_docs, tes_docs, a, d)
    f = sys._getframe(1).f_locals
    row, ent = f["row"], f["ent"]
    try:
        mo, det = motivo(em, esp, q_linha, anc, ta, emit_docs, tes_docs, a, d, f.get("tdocs", []), f.get("LEIT_T", {}), f.get("SEM_DATA_T", set()), ent)
    except Exception as e:                      # o diagnóstico não pode mudar a rodada
        mo, det = f"erro_no_diagnostico:{type(e).__name__}", {}
    if (mo == "marcada") != (r is not None):
        mo = f"divergente({mo})"
    REG[(row["company_id"], row["ano_mes"], row["finalidade"], esp)] = {"motivo": mo, "doc_anc": str(anc["doc_id"]), "ref_anc": str(anc["ref"]), "tipo_anc": anc.get("tipo"),
        "doc_tes": str(ta["doc_id"]), "ref_tes": str(ta.get("ref_sel", ta["ref"])), "a": str(a), "d": str(d), **{k: (str(v) if not isinstance(v, (int, float)) else v) for k, v in det.items()}}
    return r


m.tesouraria_da_serie_das_emitidas = envolvida
with Etapa(m.__file__) as E:
    cd = m.calcular(E, gravar=False)
cols = sorted({k for v in REG.values() for k in v})
with open(SAIDA, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["company_id", "ano_mes", "finalidade", "especie"] + cols)
    for k, v in REG.items():
        w.writerow(list(k) + [v.get(c) for c in cols])
print("chamadas registradas:", len(REG), "| marcadas:", sum(1 for v in REG.values() if v["motivo"] == "marcada"),
      "| divergentes:", sum(1 for v in REG.values() if v["motivo"].startswith("divergente")), "| linhas:", cd.height if hasattr(cd, "height") else None)
