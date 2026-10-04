"""E05: monta resultado.json a partir das tabelas gravadas por propor_regras.py (rodar depois dele, da raiz do projeto)."""
import csv
import json
from decimal import Decimal
from pathlib import Path

OUT = Path(__file__).resolve().parent
REL = "data/audits/revisao_v11_20261004/evidencias/E05_cvc_padtec/"
CVC, PDT = "BR_CVM_023310", "BR_CVM_018414"


def read(name):
    with open(OUT / name, encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter=";"))


deps = read("dependencias_formacao.csv")
summary = json.loads((OUT / "simulacao_resumo.json").read_text(encoding="utf8"))
proposal = json.loads((OUT / "regras_propostas.json").read_text(encoding="utf8"))
rule_docs = {r["match"]["document_id"]: r["evidence_available_date"] for r in proposal["rules"]}
by_formation = {}
for d in deps:
    by_formation.setdefault((d["company_id"], d["data_formacao"], d["documento_observacao"]), []).append(d)

items = []
for (company, formation, obs), rows in by_formation.items():
    dre = [r for r in rows if r["demonstracao"] == "DRE"]
    vals = [Decimal(r["proposta_valor"]) / 1000 for r in dre]
    ttm = vals[0] if len(vals) == 1 else vals[0] + vals[1] - vals[2]
    fixed = [r for r in rows if r["v2_status"] != "available"]
    avail = max(rule_docs[r["document_id"]] for r in fixed)
    prior = [r for r in rows if r["demonstracao"] == "BPA" and r["ordem"] == "PENÚLTIMO"]
    closes = all(r["disponivel_ate_formacao"] == "True" for r in rows) and summary["conflitos_na_proposta"] == 0 and summary["v2_reproduz_congelado"]
    blocked = "; ".join(f"{r['document_id']} {r['conta']} {r['ordem']} {r['inicio'] or ''}–{r['fim']} ({r['v2_status']})" for r in fixed)
    if company == CVC:
        achado = ("Lucro TTM nulo: 3.11 consolidado restrito por divergência do controle total_income (3.11 = 3.09 + 3.10), porque o formulário "
                  "estruturado traz 3.09 = 0 e 3.10 = 0 enquanto 3.07 + 3.08 = 3.11 na mesma coluna; o anexo não tem operações descontinuadas. "
                  f"Linhas bloqueadas: {blocked}.")
        proposto = (f"Regras DOC- (source_value_inconsistency) corrigem 3.09 para o valor de 3.11 da mesma coluna; 3.11 volta a 'available' com os "
                    f"três controles da DRE aprovados. Lucro TTM esperado (calculado com os valores documentados; o motor recalcula): {ttm:,.0f} mil.")
        ticker, empresa = "CVCB3", "CVC Brasil Operadora e Agência de Viagens S.A."
    else:
        achado = ("Formulário estruturado declara escala UNIDADE com números em milhares (anexo: 'Valores expressos em milhares de reais'); "
                  "o v2 corrigiu 11 contas do balanço atual e restringiu as demais, inclusive 3.11 e o ativo comparativo. "
                  f"Linhas bloqueadas: {blocked}.")
        extra = f"; ativo total comparativo {Decimal(prior[0]['proposta_valor']) / 1000:,.0f} mil" if prior else ""
        proposto = (f"Regras SCALE-V11 (fator 1E+3) em 3.11 e no ativo comparativo, substituindo as restrições SCALE-V4 nos mesmos seletores, e "
                    f"regras DOC- para 3.11.01 zerado (necessárias para o controle income_attribution). Lucro TTM esperado (motor recalcula): "
                    f"{ttm:,.0f} mil{extra}.")
        ticker, empresa = "PDTC3", "Padtec Holding S.A."
    items.append({
        "id": f"E05-{ticker}-{formation}", "empresa": empresa, "company_id": company, "ticker": ticker, "data_formacao": formation,
        "achado": achado, "decisao": "corrigir",
        "evidencias": [REL + "regras_propostas.json", REL + "conferencia_cvc.csv" if company == CVC else REL + "conferencia_padtec.csv",
                       REL + "dependencias_formacao.csv", REL + "simulacao_controles.csv", REL + "simulacao_checks.csv"]
                      + sorted({REL + f"fontes/{r['document_id']}_anexo1.pdf" for r in fixed}),
        "criterio_fechamento_atendido": closes,
        "data_disponibilidade_evidencia": avail,
        "valor_original": "net_income_total_ttm = NA (v9)" + ("; assets_prior_year_at_current_cutoff = NA" if prior else ""),
        "valor_proposto": proposto,
        "observacao": (f"Documento da observação {obs}. Evidência disponível em {avail} (data de recebimento na CVM do documento corrigido), antes da "
                       f"formação {formation}. A entrada efetiva na base ainda depende dos demais filtros da rodada v11 (por isso 'até')."),
    })

items.append({
    "id": "E05-CVCB3-documentos-2023", "empresa": "CVC Brasil Operadora e Agência de Viagens S.A.", "company_id": CVC, "ticker": "CVCB3",
    "achado": ("A tarefa cita 'DFP 2022 e 2023'. A DFP 2023 (135166) e os ITRs de 2023 (126039, 129812, 131771) têm 3.09 = 3.11 e não divergem; "
               "as formações de 2023-06-30 a 2023-12-31 dependem apenas do 3.11 anual de 2022 (124434, ÚLTIMO)."),
    "decisao": "manter", "evidencias": [REL + "dependencias_formacao.csv", REL + "simulacao_controles.csv"], "criterio_fechamento_atendido": True,
    "observacao": "Nenhuma regra para os documentos de 2023; a formação 2024-03-31 já entra na v9 com a DFP 2023."})

result = {
    "tema": "E05 — CVC (3.09/3.10 zerados no formulário estruturado) e Padtec (erro de unidade ×1000): regras documentais propostas no formato do catálogo v2",
    "resumo": (f"{summary['regras_propostas']} regras propostas (CVC {summary['cvc']}, Padtec {summary['padtec']}), {summary['regras_v2_substituidas']} regras "
               "do v2 a substituir (restrições SCALE-V4 da Padtec nos mesmos seletores). CVC: nos 5 documentos (DFP 2021 112557, ITRs 2022 114651/119365/121454, "
               "DFP 2022 v2 124434) o XML original do pacote ENET traz 3.09 = 0 e 3.10 = 3.10.01 = 3.10.02 = 0, com 3.07 + 3.08 = 3.11 em todas as 28 colunas "
               "conferidas; as notas (segmentos e prejuízo por ação) repetem 3.07, 3.08 e 3.11 e não têm operações descontinuadas; 23 linhas de 3.09 "
               "(12 consolidadas, 11 individuais) recebem corrected_value = 3.11 da mesma coluna. Padtec: anexo 'em milhares de reais' confirma 3.11 2024 "
               "= -27.838 mil, 2025 = 6.961 mil, ativo comparativo 31/12/2023 = 516.506 mil e 31/12/2024 = 719.682 mil (release confirma R$ 27,8 mi e "
               "R$ 6,9 mi); 3.11.01 consolidado está zerado em 3 colunas e precisou de regra para o controle income_attribution não derrubar o 3.11. "
               "Simulação do AccountingControls: o v2 reproduz os controles congelados (1.043 linhas iguais), a proposta não gera conflito nem divergência "
               "e as 14 formações (CVC 8: 2022-03-31 a 2023-12-31; Padtec 6: 2025-03-31 a 2026-06-30) passam a ter as linhas de que dependem disponíveis "
               "até a data de formação. Nada foi aplicado."),
    "itens": items,
    "regra_proposta": ("Arquivo regras_propostas.json: chaves schema_version/version/rules/duplicate_rules como no documentary_control_rules_v2.json, mais "
                       "v11_changed_companies (lida por preparar_v11.py) e supersedes_rule_ids. Catálogo v3 = regras do v2 sem as 11 listadas em "
                       "supersedes_rule_ids + as 37 regras. CVC: 23 regras 'DOC-<seq>-<canonical_id[:14]>', category source_value_inconsistency, "
                       "expected_normalized_value '0E-10', corrected_value = 3.11 da coluna (R$). Padtec: 11 regras 'SCALE-V11-<canonical_id>', "
                       "category source_metadata_scale_error, action correct, factor '1E+3', documentary_value, corrected_scale MIL (3.11 consolidado e "
                       "individual ÚLTIMO/PENÚLTIMO, ativo total consolidado PENÚLTIMO, 3.11.01 consolidado PENÚLTIMO de 145753) e 3 regras DOC- com "
                       "corrected_value e corrected_scale MIL para 3.11.01 consolidado zerado. evidence_available_date = data de recebimento do documento."),
    "arquivos_gravados": [REL + f for f in ["regras_propostas.json", "conferencia_cvc.csv", "conferencia_padtec.csv", "dependencias_formacao.csv",
                                            "simulacao_controles.csv", "simulacao_checks.csv", "simulacao_resumo.json", "propor_regras.py",
                                            "propor_regras.log", "gerar_resultado.py", "resultado.json", "LEIA_ME.md", "paginas/"]],
    "pendencias": [
        "Aplicar na rodada contábil v11: copiar a proposta para data/audits/v11_20261004/regras_v11/, montar documentary_control_rules_v3.json "
        "(v2 − 11 substituídas + 37) e rodar preparar_v11.py anexos (recalcula os controles das duas companhias); confirmar no painel v11 o lucro TTM "
        "e a entrada das 14 formações (outros filtros podem ainda excluir alguma).",
        "Padtec: as demais linhas restritas pelas regras SCALE-V4 (receita 3.01, EBIT 3.05, 3.07–3.09, FCO 6.01, passivos e PL comparativos, "
        "balanço individual) continuam restritas; crescimento de receita (2025-03-31 e 2026-03-31), giro do ativo e FCO/ativo seguem NA "
        "(regressoras não obrigatórias). Podem ser corrigidas pelas mesmas páginas numa extensão desta proposta.",
        "Bloqueio na aplicação: o portão de preparar_v11.anexos() compara por igualdade estrita controls_for(..., v2) com account_controls_reviewed_v5 "
        "das companhias alteradas e vai acusar erro para CVC e Padtec independentemente destas regras: o congelado guarda só linhas tocadas (9.577 linhas "
        "intactas da simulação não estão nele), inclui 1.494 linhas restritas por SCALE-V4 em contas fora das equações (não carregadas por controls_for) "
        "e linhas antigas sem a chave control_warnings. A comparação de propor_regras.py (junção por canonical_id, sem control_warnings, linhas só da "
        "simulação sem regra/restrição, linhas só do congelado fora das contas simuladas) dá 1.043 linhas iguais e 0 diferenças. O código não foi alterado.",
        "DFP 2022 da CVC está na versão 2 (124434, recebida em 2023-03-21); a versão 1 não está nos dados abertos (a CVM guarda só a versão vigente).",
    ],
    "usou_rede": True,  # pacotes ENET baixados na tentativa anterior desta tarefa (04/10, 11:17–11:20 UTC); nesta retomada só reaproveitados (sha256 conferido)
}
(OUT / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
print(len(items), "itens;", sum(i["criterio_fechamento_atendido"] for i in items), "com critério atendido")
