"""eA5: aplica as CURADORIAS DOCUMENTAIS da v2.9 (fontes/recuperacoes_v25/{proventos,eventos,saidas}) com regras explícitas, gerando os arquivos que as etapas consomem
(fontes/recuperacoes_v25/aplicar/*.csv) e o registro de cada decisão.

Toda linha usada precisa de documento local cujo sha256 RECALCULADO confere com o informado (vários documentos separados por ' | '). Nenhum valor é estimado.
Regras (pré-registradas; nada é escolhido pelo efeito no resultado):
  PROVENTOS (pendências: início de marca D/J/R na COTAHIST sem provento a ±3 dias)
    P1 linha com valor_por_acao > 0, moeda BRL, data_com e documento -> proventos_curados_v25 (company_id, classe do instrumento, data_com, provento, tipo_provento);
    P2 duplicata exata (ticker, data_com, tipo, valor, documento) é contada uma vez; o e06 descarta a linha se a B3 já tiver provento da mesma empresa e classe a ±5 dias
       com o MESMO valor (diferença < 1%);
    P3 não localizado ou sem valor -> fica como pendência (registro);
    P4 provento declarado e depois cancelado/não pago (CANCELADOS) -> não aplicado (registro); P2 também registra a linha cujo provento a B3 JÁ tem (mesma empresa e classe,
       ±5 dias, mesmo valor): marca repetida da COTAHIST, não reaplicada.
  EVENTOS EM AÇÕES (pendências: evento comprovado na COTAHIST sem razão)
    E1 desdobramento, grupamento ou bonificação NA MESMA CLASSE com razão (novas por antiga) > 0 e != 1 -> eventos_curados_v25 com data_ex = dia da marca na COTAHIST
       (a pendência é o dia em que o preço já negocia ex); se o documento traz data ex a mais de 10 dias da marca, a linha NÃO é aplicada (registro: data_incompativel);
    E2 bonificação em OUTRA classe ou em outro ativo (ativo_distribuido preenchido) não cabe no razão por classe -> registro (pendência: distribuicao_em_outro_ativo);
    E3 não localizado -> pendência;
    E5 mesmo evento (empresa, classe, razão) já no razão da v2.4 a até 10 dias com data OBSERVADA -> não reaplicado (registro);
    E8 mesmo evento no razão a até 180 dias com data ESTIMADA por salto de preço -> realinhamento para a data documentada (eventos_realinhar_v25; o e01 move o
       evento, sem duplicá-lo); evento de mesma razão com data observada a mais de 10 dias é OUTRO evento (ex.: IFCM3, dois grupamentos 20:1 em 2025); evento COMPOSTO (grupamento + desdobramento) entra pela razão líquida;
    T1.1 (v2.11, PLANO_V2_11.md) o evento documentado vale para TODAS as classes que o documento abrange (coluna classe_afetada da coleta, texto antes do parêntese:
       ON/PN/PNA/PNB/PNC/PND; 'todas'/'totalidade' = ON + classes PN da empresa; 'PN' sem letra = todas as classes PN da empresa). Classe adicional: data ex DOCUMENTADA
       (sem data documentada: a marca da classe pesquisada), rótulo CLASSE_ADICIONAL_V211; não reaplicada se o razão da v2.4 (ou esta curadoria) já tem a mesma razão
       na classe a até 10 dias (E5); mesma razão com data ESTIMADA a até 180 dias -> pendência (não duplica). Evento composto e texto sem classe reconhecível -> pendência.
       Saída: aplicar/eventos_classes_adicionais_v211.csv (candidatos: o e01 inclui no razão se a classe ainda não tem o evento — E8 contra o razão completo, que
       inclui os curados das duas classes — e o e06 aplica no primeiro negócio da classe em/depois da data ex documentada). Unit não é classe abrangida.
    E6 marca B/G que o documento mostra NÃO ser evento em ações no dia (provento ou direito ficou ex): aceita só se o razão (v2.4 + curados) tiver evento da mesma empresa e
       classe nos 30 dias anteriores (letra residual) -> marcas_verificadas_sem_evento_v25 (o e06 calcula o retorno do dia normalmente, com o provento registrado);
    E7 bonificação em PN resgatável resgatada no ato (BRTO 2012, OIBR 2012/2013) = distribuição em DINHEIRO: valor por ação -> proventos_curados_v25 (data com = pregão anterior à marca);
    E4 documento mostra que a marca NÃO é evento em ações (ex.: provento em dinheiro no dia; o evento em ações já está no razão em outra data) -> registro; a marca do dia segue pendente.
  SAÍDAS (séries encerradas sem destino; um 'caso' agrega as linhas de evidência; vale o primeiro valor não vazio de cada campo)
    S1 troca por ação/BDR que JÁ está na base mestre (ticker recebido com instrumento) e sem dinheiro -> sucessoes_curadas_v25 (k = relação, prova documentada_oficial);
    S2 OPA em dinheiro com preço e data do leilão -> opa_curadas_v25 (forma opa_dinheiro; ramo aderente_e_resgate se houver resgate com preço e data);
    S3 incorporação/troca com dinheiro por ação (sem leilão) -> opa_curadas_v25 (forma incorporacao_dinheiro; 'leilão' = dia seguinte ao último pregão; liquidação = pagamento);
    S4 troca por ativo LISTADO fora da amostra -> opa_curadas_v25 (forma troca_por_ativo_listado_valor_de_mercado): valor de saída = relação x fechamento do ativo recebido
       na COTAHIST no primeiro pregão dele a partir do dia seguinte ao último pregão (+ dinheiro por ação, se houver); sem preço em até 10 dias -> S5;
    S5 troca por ativo NÃO listado (ou sem preço observável) -> destinos_documentados_sem_preco_v25 (status 'destino documentado sem valor observável');
    S6 ajustes declarados caso a caso em AJUSTES (com motivo; só unidade do documento, valor final não divulgado ou resgate sem valor final) prevalecem; demais -> pendência.
    S7 opções eletivas: vale a opção PADRÃO do documento; sem padrão, a opção integralmente à vista (valor certo na liquidação) — CREM3, TEMP3, TKNO4, CRFB3;
    valor com parcela retida/contingente não é observável (SEDU3, como no E08) -> destino sem valor exato.
    Valor da saída S4 com ação da AMOSTRA + dinheiro (ex.: FIBR3 -> SUZB3 + R$ 50,20) também usa o fechamento de mercado do ativo recebido (a sucessão S1 não comporta dinheiro).
Saídas: fontes/recuperacoes_v25/aplicar/{proventos_curados_v25, eventos_curados_v25, marcas_verificadas_sem_evento_v25, sucessoes_curadas_v25, opa_curadas_v25, destinos_documentados_sem_preco_v25}.csv
        dados/recuperacoes_aplicadas (uma linha por curadoria com regra, decisão e documentos)
"""
import hashlib
import io
import re
from datetime import date, timedelta

import polars as pl

from comum import COTAHIST, EVENTOS, FONTES, Etapa, br_num

R25 = FONTES / "recuperacoes_v25"
AP = R25 / "aplicar"
# S6: decisões que dependem de leitura do documento (motivo registrado)
AJUSTES = {
    # caso: (ação, motivo, campos sobrescritos). Ações: 'destino_sem_valor_exato' (S5 com motivo) | 'pendente' | 'sobrescrever' (corrige campos e segue as regras S1-S5)
    "DXTG4_2011": ("destino_sem_valor_exato", "OPA a preço-base de R$ 3,50 corrigido pelo CDI desde 23/02/2011; o preço final corrigido não foi divulgado: valor de saída não observável sem estimativa", {}),
    "ILMD4_2011": ("destino_sem_valor_exato", "OPA a preço-base de R$ 25,00 corrigido pela SELIC desde 08/07/2011; preço final do leilão não divulgado", {}),
    "VINE5_2013": ("destino_sem_valor_exato", "OPA a preço-base de R$ 16,92 corrigido pela SELIC; o FR do leilão não traz o preço final", {}),
    "FFTL4_2011": ("destino_sem_valor_exato", "leilão e resgate a preço-base de R$ 25,00 corrigido pela SELIC; valor final não divulgado", {}),
    "CPLE6_2025": ("pendente", "conversão das PNB em PNA sem proporção numérica nos documentos (NAO_LOCALIZADO); os R$ 0,7749 são da etapa seguinte (PN -> ON + PNC resgatável, dez/2025), não desta conversão", {}),
    "BEMA3_2015": ("destino_sem_valor_exato", "0,043421048 TOTS3 + R$ 9,35 corrigidos pelo CDI até o pagamento; o valor final em dinheiro não foi divulgado", {}),
    "RHDS3_2014": ("sobrescrever", "preço do leilão literal de R$ 114,23 POR LOTE DE MIL ações: convertido pela unidade do documento para R$ 0,11423 por ação", {"preco_leilao_opa": "0.11423"}),
    "MRSL4_2012": ("sobrescrever", "resgate a R$ 3,05 + SELIC (valor final e data de pagamento não localizados): resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "CCIM3_2012": ("sobrescrever", "resgate a R$ 5,52 + SELIC (valor final não localizado): resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "RDTR3_2016": ("sobrescrever", "resgate a R$ 6,47 + SELIC, pago 'até' 26/04/2016 (valor e data finais não divulgados): resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "CNFB4_2012": ("sobrescrever", "resgate a R$ 5,90 + SELIC até o depósito (valor final e data não localizados): resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "FRAS4_2014": ("sobrescrever", "conversão compulsória PN -> ON 'na proporção de uma ação ordinária para cada ação preferencial' (relação só por extenso no documento): k = 1 para FRAS3",
                   {"relacao_novas_por_antiga": "1", "ticker_ou_ativo_recebido": "FRAS3"}),
    "CMGR3_2015": ("sobrescrever", "mudança de denominação (Cemat -> Energisa Mato Grosso) e de código CMGR -> ENMT a partir de 27/02/2015: mesmas ações, k = 1 para ENMT3 (ON da mesma empresa na base)",
                   {"relacao_novas_por_antiga": "1", "ticker_ou_ativo_recebido": "ENMT3"}),
    "CRFB3_2025": ("sobrescrever", "opções eletivas: vale a opção PADRÃO do documento (Classe A, R$ 8,50 em dinheiro); as classes B e C (BDR CAFR31) ficam só no registro",
                   {"relacao_novas_por_antiga": "", "ticker_ou_ativo_recebido": "dinheiro (Classe A, opção padrão)", "valor_dinheiro_por_acao": "8.5"}),
    "TESA3_2021": ("sobrescrever", "contraprestação em DOIS ativos listados por ação: 0,08588495 SLCE3 (incorporação) + 3,32367074 LAND3 (redução de capital): valor pelos fechamentos de mercado (S4)",
                   {"componentes": "SLCE3:0.08588495;LAND3:3.32367074"}),
    "TNLP4_2012": ("sobrescrever", "incorporação pela Oi: 1,9262 OIBR4 + 0,1879 OIBR3 por ação (o campo de relação só guardava a parte em OIBR4): valor pelos fechamentos de mercado (S4)",
                   {"componentes": "OIBR4:1.9262;OIBR3:0.1879"}),
    "TMAR5_2012": ("sobrescrever", "cisão/incorporação pela Coari e Oi: 4,0034 OIBR4 + 0,3904 OIBR3 por ação (o campo de relação só guardava a parte em OIBR4): valor pelos fechamentos de mercado (S4)",
                   {"componentes": "OIBR4:4.0034;OIBR3:0.3904"}),
    "KRSA3_2025": ("sobrescrever", "resgate a R$ 8,80 + SELIC (valor final não divulgado): resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "SEDU3_2019": ("destino_sem_valor_exato", "R$ 24,55 = R$ 22,13 à vista + R$ 2,42 de parcela RETIDA (contingente); o E08 já suspendeu a decisão (R$ 22,13 é só limite inferior): valor de saída não observável sem estimativa", {}),
    # ---- v2.9 (PLANO_V2_9.md, R6): lote pré-registrado das 25 saídas dentro da janela com maior exposição (fontes/recuperacoes_v29/saidas) ----
    "CTAX4_2016": ("sobrescrever", "relação DERIVADA de dois trechos literais: conversão 1 PN : 1 ON e grupamento 100:1 vigente no primeiro pregão de CTAX3 após o último de CTAX4 (k = 0,01)", {}),
    "KROT4_2012": ("sobrescrever", "conversão 1 PN : 1 ON; o primeiro pregão de KROT3 depois do último de KROT4 (04/12/2012) é ANTERIOR ao grupamento 7:1 (ex 05/12/2012, no razão da B3): "
                   "na junção k = 1 e o grupamento entra pelo razão de KROT3 (a relação 1/7 do documento só vale depois do grupamento)", {"relacao_novas_por_antiga": "1"}),
    "TUPY4_2013": ("sobrescrever", "conversão 1:1 (por extenso) e desdobramento 1:2 das ON aprovado na mesma AGE; o desdobramento está no razão da B3 com data ex 13/02/2013, que é o primeiro pregão de "
                   "TUPY3 depois do último de TUPY4 (08/02/2013; 11 e 12/02 sem pregão): k = 2 (derivado)", {"relacao_novas_por_antiga": "2"}),
    "ELET5_2025": ("sobrescrever", "mudança de código (mesma ação PNA): k = 1 pela convenção da v2.5 para mudança de código", {"relacao_novas_por_antiga": "1"}),
    "TIBR6_2015": ("sobrescrever", "mudança de código TIBR -> CRPG (mesma ação PNB): k = 1 pela convenção da v2.5 para mudança de código", {"relacao_novas_por_antiga": "1"}),
    "RNEW11_2025": ("destino_sem_valor_exato", "cancelamento das units: 1 RNEW3 + 2 RNEW4 por unit (documento conferido). As duas classes são da própria companhia e seguem na base: "
                    "a S1 só comporta uma classe e a S4 trataria a saída como caixa remunerado pelo Rf, embora o titular continue exposto às ações; destino documentado, sem valor aplicado", {}),
    "PTNT3_2026": ("sobrescrever", "resgate dos remanescentes a cerca de R$ 9,06 é ESTIMATIVA ('estima-se'), sem valor pago localizado: resgate não aplicado", {"preco_resgate": "", "data_resgate": ""}),
    "EMAE3_2025": ("pendente", "OPA de 2026 sem adesão e incorporação pela Sabesp aprovada em 16/09/2026 mas não consumada (último pregão 'a definir'): sem saída documentada", {}),
    "SUZB6_2015": ("pendente", "a PNB parou de negociar em 2015 e só foi convertida em SUZB3 em 10/11/2017: a junção no pregão seguinte ao último negócio criaria retorno em data errada", {}),
    "GFSA11_2023": ("pendente", "ações novas do aumento de capital com ISIN provisório; destino não localizado literalmente", {}),
    "BOBR3_2020": ("documentado_sem_saida", "sem evento societário: a classe ON continua existindo, sem negociação", {}),
    "COCE6_2012": ("documentado_sem_saida", "sem evento societário: a PNB continua existindo (dividendos em 2013), sem negociação", {}),
    "HETA3_2022": ("documentado_sem_saida", "sem evento societário: a companhia ainda cita HETA3/HETA4 em 2023, sem negociação", {}),
    "MTSA3_2025": ("documentado_sem_saida", "sem evento societário: JCP por ação ON declarado em nov/2025, sem negociação", {}),
    "SHUL3_2022": ("documentado_sem_saida", "sem evento societário: JCP por ação ON declarado em dez/2022, sem negociação", {}),
    "RSID3_2026": ("pendente", "registro suspenso pela CVM em 19/05/2026: negociação vedada e nenhuma contraprestação ao acionista (sem destino com valor)", {}),
    "CTSA3_2026": ("pendente", "registro suspenso pela CVM em 19/05/2026: negociação vedada e nenhuma contraprestação ao acionista (sem destino com valor)", {}),
    "CTSA4_2026": ("pendente", "registro suspenso pela CVM em 19/05/2026: negociação vedada e nenhuma contraprestação ao acionista (sem destino com valor)", {}),
    # ---- v2.10 (P5): ajuste declarado no lote 2 ----
    "ITEC3_2019": ("sobrescrever", "R$ 2,41 é o valor de reembolso aos dissidentes (recesso), não contraprestação da incorporação de ações: troca 1 ITEC3 : 1 ITSA4 sem dinheiro",
                   {"valor_dinheiro_por_acao": ""}),
    "TAMM4_2012": ("sobrescrever", "resgate derivado (0,90 x R$ 52,50 x 10/9 + SELIC): resgate não aplicado; a saída aderente vale 0,90 LATM11 pelo fechamento de mercado", {"preco_resgate": "", "data_resgate": ""}),
}
# P4: proventos declarados e depois CANCELADOS ou não pagos (o papel negociou ex, mas o dinheiro não saiu): não entram no retorno
CANCELADOS = {"DASA3_2022-12-27": "JCP cancelado pelo Aviso de 19/12/2023 (prot. 1175619)", "EUCA3_2021-01-07": "JCP cancelado pelo Fato Relevante e RCA de 25/03/2021 (prots. 846154 e 846159)",
              "EUCA4_2021-01-07": "JCP cancelado pelo Fato Relevante e RCA de 25/03/2021 (prots. 846154 e 846159)", "FBMC4_2014-01-06": "AGO/E de 17/04/2014 (prot. 424633) aprovou o não pagamento do JCP"}
# valores com componente não certo (parcela retida/contingente pelo valor nominal do documento): aplicados e marcados 'aproximado' no registro
APROXIMADOS = {"FJTA3_2011-07-07": "razão 1,25 derivada do exemplo de 1.000 ações do Fato Relevante final (não há razão exata publicada; o comunicado anterior dava 1,252)",
               "LIPR3_2025": "junção na data da base (27/05/2025) pela relação fixa 0,80 ELET3; o documento indica negociação até 13/06/2025 e a consumação não foi localizada"}
def classes_abrangidas(txt, classes_pn):
    """T1.1: classes que o texto de classe_afetada abrange (só o texto ANTES do parêntese; o parêntese é comentário da coleta)."""
    t = (txt or "").split("(")[0].lower()
    if re.search(r"\btodas\b|totalidade", t):
        return {"ON"} | set(classes_pn or {"PN"})
    out = set()
    for k in re.findall(r"\b(on|pn[a-d]?)\b", t):
        if k == "on":
            out.add("ON")
        elif k == "pn":
            out |= set(classes_pn or {"PN"})
        else:
            out.add(k.upper())
    return out


LABEL = {"desdobramento": "DESDOBRAMENTO", "grupamento": "GRUPAMENTO", "bonificacao": "BONIFICACAO", "bonificação": "BONIFICACAO", "composto": "COMPOSTO"}


def num(x):
    try:
        return float(str(x).replace(",", ".")) if x not in (None, "") else None
    except ValueError:
        return None


def main():
    with Etapa(__file__) as E:
        bm = E.ler_dado("base_mestre_diaria", columns=["ticker", "data", "company_id", "classe", "preco_usado_no_retorno"]).filter(pl.col("preco_usado_no_retorno")).drop("preco_usado_no_retorno")
        ult_bm = bm.group_by("ticker").agg(pl.col("data").max().alias("ultimo"), pl.col("data").min().alias("primeiro"), pl.col("company_id").last(), pl.col("classe").last())
        ins = ult_bm      # tickers da base mestre (o A5 roda antes da e03, que monta os instrumentos)
        classe_de = {r["ticker"]: r["classe"] for r in ult_bm.iter_rows(named=True)}
        reg = []

        def docs_ok(pasta, row):
            """sha256 recalculado de cada documento local da linha (lido por E.ler_bytes: hash entra no manifesto)."""
            cams = [c.strip() for c in str(row.get("caminho_local") or "").split("|") if c.strip()]
            shs = [s.strip() for s in str(row.get("sha256") or "").split("|") if s.strip()]
            if not cams or len(cams) != len(shs):
                return False
            for c, s in zip(cams, shs):
                p = pasta / c
                if not p.exists():
                    return False
                if hashlib.sha256(E.ler_bytes(p)).hexdigest() != s:
                    return False
            return True

        # ---------------- PROVENTOS ----------------
        prov_out = []
        arq = R25 / "proventos" / "proventos_coletados_v25.csv"
        em = E.ler_v2("tickers_v2").filter(pl.col("incluido")).select(pl.col("codigo").alias("code"), "company_id").unique("code")
        b3 = pl.concat([E.ler(d / "eventos_dinheiro.parquet") for d in EVENTOS], how="diagonal_relaxed").join(em, on="code", how="inner").select(
            "company_id", pl.col("typeStock").alias("classe"), pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("data_com"), (br_num("valueCash") / pl.col("quotedPerShares").cast(pl.Float64)).alias("valor"))
        if arq.exists():
            pv = E.ler_csv(arq, infer_schema_length=0).fill_null("")
            vistos = set()
            for r in pv.iter_rows(named=True):
                v = num(r["valor_por_acao"])
                caso = f"{r['ticker']}_{r['data_inicio_marca_cotahist']}"
                base = {"tipo": "provento", "caso": caso, "ticker": r["ticker"], "company_id": r["company_id"], "data_referencia": r["data_inicio_marca_cotahist"], "documentos": r["caminho_local"], "sha256": r["sha256"]}
                if v is None or v <= 0 or r["moeda"] != "BRL" or not r["data_com"]:
                    reg.append({**base, "regra": "P3", "decisao": "pendente_nao_localizado_ou_sem_valor", "detalhe": r["observacao"][:300]})
                    continue
                if not docs_ok(arq.parent, r):
                    reg.append({**base, "regra": "P1", "decisao": "rejeitado_documento_sem_hash_conferido", "detalhe": ""})
                    continue
                k = (r["ticker"], r["data_com"], r["tipo_provento"], v, r["sha256"])
                if k in vistos:
                    reg.append({**base, "regra": "P2", "decisao": "duplicata_exata_ignorada", "detalhe": ""})
                    continue
                vistos.add(k)
                if caso in CANCELADOS:
                    reg.append({**base, "regra": "P4", "decisao": "nao_aplicado_provento_cancelado", "detalhe": CANCELADOS[caso]})
                    continue
                cl0 = classe_de.get(r["ticker"]) or r["classe_ou_especie"]
                dc = pl.Series([r["data_com"]]).str.to_date()[0]
                jb = b3.filter(pl.col("company_id") == r["company_id"], pl.col("classe") == cl0, (pl.col("data_com") - dc).dt.total_days().abs() <= 5, ((pl.col("valor") / v) - 1).abs() < 0.01)
                if jb.height:
                    reg.append({**base, "regra": "P2", "decisao": "ja_registrado_na_b3_nao_reaplicado", "detalhe": f"B3 já tem {r['tipo_provento']} {v} (data com {jb['data_com'][0]}); marca repetida da COTAHIST"})
                    continue
                cl = classe_de.get(r["ticker"]) or r["classe_ou_especie"]
                prov_out.append({"company_id": r["company_id"], "classe": cl, "data_com": r["data_com"], "provento": repr(v), "tipo_provento": r["tipo_provento"], "ticker": r["ticker"],
                                 "caso_evidencia": caso, "sha256": r["sha256"]})
                reg.append({**base, "regra": "P1", "decisao": "aplicado", "detalhe": f"{r['tipo_provento']} {v} por ação, data com {r['data_com']}"})
        # ---------------- EVENTOS EM AÇÕES ----------------
        ev_out = []
        arq = R25 / "eventos" / "eventos_coletados_v25.csv"
        pn_resg, marcas, cand_e6 = [], [], []
        led24 = E.ler_v24("eventos_ledger").select("company_id", "classe", "data_ex", "razao", "status_data_ex")      # razão da v2.4 (fixo): evita aplicar duas vezes
        realinhar = []
        adicionais, chaves_adic = [], set()
        pn_da = {}
        for r_ in ult_bm.iter_rows(named=True):
            if r_["classe"] and r_["classe"].startswith("PN"):          # unit não é classe de ação (eventos de unit seguem a base da v2)
                pn_da.setdefault(r_["company_id"], set()).add(r_["classe"])
        if arq.exists():
            ev = E.ler_csv(arq, infer_schema_length=0).fill_null("")
            for r in ev.iter_rows(named=True):
                caso = f"{r['ticker']}_{r['data_marca_cotahist']}"
                base = {"tipo": "evento_acoes", "caso": caso, "ticker": r["ticker"], "company_id": r["company_id"], "data_referencia": r["data_marca_cotahist"], "documentos": r["caminho_local"], "sha256": r["sha256"]}
                razao = num(r["razao_novas_por_antiga"])
                lab = LABEL.get(r["tipo_evento"].strip().lower())
                ad = r["ativo_distribuido"].strip().lower()
                if (razao is None or abs(razao - 1) < 1e-12) and "resgatad" in ad and "r$" in ad and docs_ok(arq.parent, r):
                    # E7: bonificação em PN resgatável resgatada no ato por dinheiro = distribuição em DINHEIRO na data da marca
                    vr = num(re.search(r"r\$\s*([\d.,]*\d)", ad).group(1).replace(".", "").replace(",", "."))      # valor em formato brasileiro (R$ 2,543282)
                    ant = bm.filter(pl.col("ticker") == r["ticker"], pl.col("data") < pl.Series([r["data_marca_cotahist"]]).str.to_date()[0])["data"].max()
                    pn_resg.append({"company_id": r["company_id"], "classe": classe_de.get(r["ticker"], ""), "data_com": str(ant), "provento": repr(vr), "tipo_provento": "resgate imediato de PN bonificada",
                                    "ticker": r["ticker"], "caso_evidencia": caso, "sha256": r["sha256"]})
                    marcas.append({"ticker": r["ticker"], "data": r["data_marca_cotahist"], "caso_evidencia": caso, "motivo": f"PN resgatável bonificada e resgatada no ato por R$ {vr}: distribuição em dinheiro"})
                    reg.append({**base, "regra": "E7", "decisao": "aplicado_pn_resgatavel_como_dinheiro", "detalhe": f"R$ {vr} por ação (data com {ant})"})
                    continue
                if r["tipo_evento"].strip().lower() in ("outro", "subscricao") and (razao is None or abs(razao - 1) < 1e-12) and (not ad or "direito de prefer" in ad):
                    cand_e6.append((r, base, caso))          # decidido depois do laço (precisa do razão completo)
                    continue
                if r["tipo_evento"].strip().lower() in ("outro", "subscricao"):
                    reg.append({**base, "regra": "E4", "decisao": "pendente_nao_e_evento_em_acoes", "detalhe": (r["ativo_distribuido"] + " | " + r["observacao"])[:300]})
                    continue
                if razao is None or lab is None:
                    reg.append({**base, "regra": "E3", "decisao": "pendente_nao_localizado", "detalhe": r["observacao"][:300]})
                    continue
                if r["ativo_distribuido"].strip():
                    reg.append({**base, "regra": "E2", "decisao": "pendente_distribuicao_em_outro_ativo", "detalhe": f"{r['ativo_distribuido']} {r['quantidade_ativo_por_acao']}"})
                    continue
                if abs(razao - 1) < 1e-12 or razao <= 0:
                    reg.append({**base, "regra": "E1", "decisao": "pendente_razao_igual_a_1", "detalhe": r["observacao"][:300]})
                    continue
                if r["data_ex"]:
                    dd = abs((pl.Series([r["data_ex"]]).str.to_date()[0] - pl.Series([r["data_marca_cotahist"]]).str.to_date()[0]).days)
                    if dd > 10:
                        reg.append({**base, "regra": "E1", "decisao": "pendente_data_incompativel", "detalhe": f"data ex do documento {r['data_ex']} a {dd} dias da marca"})
                        continue
                if not docs_ok(arq.parent, r):
                    reg.append({**base, "regra": "E1", "decisao": "rejeitado_documento_sem_hash_conferido", "detalhe": ""})
                    continue
                composto = lab == "COMPOSTO"
                if lab == "COMPOSTO":       # grupamento + desdobramento no mesmo dia: entra pela razão LÍQUIDA, com o rótulo do sentido
                    lab = "DESDOBRAMENTO" if razao > 1 else "GRUPAMENTO"
                cl_e = classe_de.get(r["ticker"], "")
                # T1.1 (v2.11): classes adicionais abrangidas pelo mesmo documento
                cls_doc = classes_abrangidas(r["classe_afetada"], pn_da.get(r["company_id"]))
                extra_cls = sorted(c for c in cls_doc if c != cl_e)
                if extra_cls and composto:
                    reg.append({**base, "regra": "T1.1", "decisao": "pendente_classe_adicional_evento_composto", "detalhe": f"classes {extra_cls}: {r['classe_afetada'][:200]}"})
                    extra_cls = []
                dx = r["data_ex"] or r["data_marca_cotahist"]
                dxd = pl.Series([dx]).str.to_date()[0]
                for c in extra_cls:
                    mesmo_c = led24.filter(pl.col("company_id") == r["company_id"], (pl.col("classe") == c) | ((pl.col("classe").str.slice(0, 2) == c[:2]) & (pl.lit(c[:2]) == "PN")),
                                           ((pl.col("razao") / razao) - 1).abs() < 1e-6, (pl.col("data_ex") - dxd).dt.total_days().abs() <= 180)
                    perto = mesmo_c.filter((pl.col("data_ex") - dxd).dt.total_days().abs() <= 10)
                    k_ = (r["company_id"], c, dx, round(razao, 9))
                    if perto.height:
                        reg.append({**{**base, "caso": f"{caso}_{c}"}, "regra": "T1.1", "decisao": "classe_adicional_ja_no_razao_v24", "detalhe": f"{c}: razão {razao} em {perto['data_ex'][0]}"})
                        continue
                    if mesmo_c.filter(pl.col("status_data_ex").str.contains("ex_por_salto_de_preco")).height:
                        reg.append({**{**base, "caso": f"{caso}_{c}"}, "regra": "T1.1", "decisao": "pendente_classe_adicional_mesmo_evento_com_data_estimada",
                                    "detalhe": f"{c}: razão {razao} com data estimada {mesmo_c['data_ex'].to_list()}"})
                        continue
                    if k_ in chaves_adic:
                        continue
                    chaves_adic.add(k_)
                    adicionais.append({"company_id": r["company_id"], "classe": c, "data_ex": dx, "data_ex_documentada": r["data_ex"], "label": "CLASSE_ADICIONAL_V211", "razao": repr(razao),
                                       "rotulo_evento": lab, "ticker_pesquisado": r["ticker"], "classe_pesquisada": cl_e, "data_marca_classe_pesquisada": r["data_marca_cotahist"],
                                       "classe_afetada_documento": r["classe_afetada"][:200], "documento_entregue_em": r["documento_data_entrega"][:10], "caso_evidencia": caso,
                                       "fonte_documental": f"fontes/recuperacoes_v25/eventos/eventos_coletados_v25.csv ({r['documento_tipo'][:80]})"})
                    reg.append({**{**base, "caso": f"{caso}_{c}"}, "regra": "T1.1", "decisao": "candidato_classe_adicional_decidido_no_e01", "detalhe": f"{lab} razão {razao} na classe {c}, data ex {dx}"})
                dm = pl.Series([r["data_marca_cotahist"]]).str.to_date()[0]
                # mesma espécie (ON x PN/PNA/PNB...: o FRE usa PNA onde a base usa PN, ex.: LAME4)
                mesmo = led24.filter(pl.col("company_id") == r["company_id"], pl.col("classe").str.slice(0, 2) == cl_e[:2], (pl.col("data_ex") - dm).dt.total_days().abs() <= 180,
                                     ((pl.col("razao") / razao) - 1).abs() < 1e-6)
                est = mesmo.filter(pl.col("status_data_ex").str.contains("ex_por_salto_de_preco"), pl.col("data_ex") != dm)
                if est.height:
                    # E8: o mesmo evento está no razão com data ESTIMADA por salto de preço; o documento dá a data: o evento é movido (não duplicado)
                    for e_ in est.iter_rows(named=True):
                        realinhar.append({"company_id": r["company_id"], "classe": e_["classe"], "ticker": r["ticker"], "data_ex_estimada": str(e_["data_ex"]), "data_ex_documentada": r["data_marca_cotahist"],
                                          "razao": repr(e_["razao"]), "caso_evidencia": caso})
                    reg.append({**base, "regra": "E8", "decisao": "aplicado_realinhamento_de_data", "detalhe": f"razão {razao}: data estimada {est['data_ex'].to_list()} -> data documentada {r['data_marca_cotahist']}"})
                    continue
                ja = mesmo.filter((pl.col("data_ex") - dm).dt.total_days().abs() <= 10)
                if ja.height:
                    reg.append({**base, "regra": "E5", "decisao": "ja_no_razao_v24_nao_reaplicado", "detalhe": f"razão {razao} já no razão da v2.4 em {ja['data_ex'][0]} (data observada)"})
                    continue
                ev_out.append({"company_id": r["company_id"], "classe": classe_de.get(r["ticker"], ""), "data_ex": r["data_marca_cotahist"], "label": lab, "razao": repr(razao),
                               "caso_evidencia": caso, "fonte_documental": f"fontes/recuperacoes_v25/eventos/eventos_coletados_v25.csv ({r['documento_tipo'][:80]})"})
                reg.append({**base, "regra": "E1", "decisao": "aplicado", "detalhe": f"{lab} razão {razao}"})
            ev_out = list({(e["company_id"], e["classe"], e["data_ex"], e["label"], e["razao"]): e for e in ev_out}.values())   # mesmo evento citado em duas pendências da mesma classe
            # E6: marca B/G que NÃO é evento em ações no dia: aceita só se o razão (v2.4 + curados v2.5) tiver evento da mesma empresa e classe nos 30 dias ANTERIORES (letra residual)
            todos = pl.concat([led24.select("company_id", "classe", "data_ex"),
                               pl.DataFrame([{k: e[k] for k in ("company_id", "classe", "data_ex")} for e in ev_out], schema={"company_id": pl.String, "classe": pl.String, "data_ex": pl.String})
                               .with_columns(pl.col("data_ex").str.to_date())], how="vertical_relaxed")
            for r, base, caso in cand_e6:
                dm = pl.Series([r["data_marca_cotahist"]]).str.to_date()[0]
                prev = todos.filter(pl.col("company_id") == r["company_id"], pl.col("classe") == classe_de.get(r["ticker"], ""), pl.col("data_ex") < dm, (dm - pl.col("data_ex")).dt.total_days() <= 30)
                if prev.height and docs_ok(arq.parent, r):
                    marcas.append({"ticker": r["ticker"], "data": r["data_marca_cotahist"], "caso_evidencia": caso, "motivo": f"letra residual do evento de {prev['data_ex'].max()} (no razão); no dia ficou ex provento/direito"})
                    reg.append({**base, "regra": "E6", "decisao": "aplicado_marca_verificada_sem_evento", "detalhe": f"evento anterior no razão em {prev['data_ex'].max()}; {r['observacao'][:200]}"})
                else:
                    reg.append({**base, "regra": "E6", "decisao": "pendente_marca_sem_evento_anterior_no_razao", "detalhe": r["observacao"][:300]})
        # ---------------- SAÍDAS ----------------
        suc_out, opa_out, dsp_out, sem_saida, sem_contra = [], [], [], [], []
        # v2.17 (DECLARACOES_V2_17.md, D25): componentes em ações de companhia listada das saídas aplicadas (S1 e S4), lidos pelo e04 como incorporações quando a
        # sucessora já negociava. A tabela de sucessões (junções de retorno) não muda.
        trocas = []

        def troca_(f_, tk_, ult_, dest_, k_, prim_, din_, regra_, base_):
            trocas.append({"caso": base_["caso"], "company_id": f_["company_id"], "ticker_origem": tk_, "ultimo_pregao_antigo": ult_, "ticker_destino": dest_, "k": float(k_),
                           "primeiro_pregao_novo": prim_, "dinheiro_por_acao": float(din_) if din_ else None, "regra": regra_, "documentos": base_["documentos"], "sha256": base_["sha256"]})
        # v2.9 (R6): o lote da v2.9 (mesmo esquema) passa pelas MESMAS regras S1-S6; os documentos são conferidos na pasta de cada arquivo
        # v2.10 (PLANO_V2_10.md, P5): lote 2 de saídas (partes da coleta) pelas MESMAS regras, depois dos lotes da v2.5 e da v2.9
        for arq in (R25 / "saidas" / "saidas_v25_evidencias.csv", FONTES / "recuperacoes_v29" / "saidas" / "saidas_coletadas_v29.csv",
                    *sorted((FONTES / "recuperacoes_v210" / "saidas").glob("saidas_coletadas_v210_parte*.csv")),
                    # v2.13 (PLANO_V2_13.md, R1): fila residual de saídas (subagentes; trecho conferido por script) pelas MESMAS regras S1-S6
                    *sorted((FONTES / "recuperacoes_v213" / "saidas").glob("saidas_coletadas_v213_parte*.csv"))):
            if not arq.exists():
                continue
            if True:
                sd = E.ler_csv(arq, infer_schema_length=0).fill_null("")
                cot = {}

                def preco_listado(tk, d0):
                    """primeiro fechamento do ticker na COTAHIST (mercado 010) em [d0, d0+10 dias]."""
                    for ano in sorted({d0.year, (d0 + timedelta(days=10)).year}):
                        if ano not in cot:
                            p = COTAHIST / f"COTAHIST_VISTA_{ano}.parquet"
                            cot[ano] = pl.read_parquet(io.BytesIO(E.ler_bytes(p)), columns=["date", "ticker", "close_raw", "quote_factor"]) if p.exists() else pl.DataFrame()
                    x = pl.concat([cot[a] for a in cot if cot[a].height], how="vertical_relaxed") if cot else pl.DataFrame()
                    if not x.height:
                        return None, None
                    x = x.with_columns(pl.col("date").cast(pl.Date)).filter(pl.col("ticker") == tk, pl.col("date") >= d0, pl.col("date") <= d0 + timedelta(days=10))
                    if not x.height:
                        return None, None
                    x = x.sort("date").row(0, named=True)
                    return x["close_raw"] / x["quote_factor"], x["date"]

                for caso, g in sd.group_by("caso", maintain_order=True):
                    caso = caso[0]
                    f = {c: next((v for v in g[c].to_list() if v), "") for c in sd.columns}
                    docs_validos = all(docs_ok(arq.parent, r) for r in g.iter_rows(named=True) if r["caminho_local"])
                    tk = f["ticker_antes"]
                    ub = ult_bm.filter(pl.col("ticker") == tk)
                    ultimo = ub["ultimo"][0] if ub.height else None
                    base = {"tipo": "saida", "caso": caso, "ticker": tk, "company_id": f["company_id"], "data_referencia": str(ultimo), "documentos": " | ".join(x for x in g["caminho_local"].to_list() if x),
                            "sha256": " | ".join(x for x in g["sha256"].to_list() if x)}
                    # v2.9 (R6): caso do lote da v2.9 só é aplicado com o trecho literal conferido contra os documentos (conferir_trechos_v29.py da pasta)
                    cf_arq = next(iter(sorted(arq.parent.glob("conferencia_trechos_v2*.csv"))), arq.parent / "conferencia_trechos_v29.csv")
                    if arq.parent.parent.name in ("recuperacoes_v29", "recuperacoes_v210", "recuperacoes_v213") and cf_arq.exists():
                        cf_ = E.ler_csv(cf_arq, infer_schema_length=0).filter(pl.col("caso") == caso)
                        if not cf_.height or cf_["conferencia"][0] != "conferido":
                            reg.append({**base, "regra": "S6", "decisao": "rejeitado_trecho_nao_conferido", "detalhe": (cf_["conferencia"][0] if cf_.height else "sem conferência")})
                            continue
                    if not docs_validos or ultimo is None:
                        reg.append({**base, "regra": "S6", "decisao": "rejeitado_documento_sem_hash_conferido" if not docs_validos else "pendente_ticker_fora_da_base", "detalhe": ""})
                        continue
                    ajuste = ""
                    if caso in AJUSTES:
                        dec, mot, novos = AJUSTES[caso]
                        if dec == "destino_sem_valor_exato":
                            dsp_out.append({"company_id": f["company_id"], "ticker": tk, "ultimo_pregao": str(ultimo), "destino": f["tipo_operacao"][:200], "valor_observavel": "false", "caso_evidencia": caso, "nota": mot})
                            reg.append({**base, "regra": "S6", "decisao": dec, "detalhe": mot})
                            continue
                        if dec == "documentado_sem_saida":
                            sem_saida.append({"company_id": f["company_id"], "ticker": tk, "ultimo_pregao": str(ultimo), "caso_evidencia": caso, "nota": mot})
                            reg.append({**base, "regra": "S6", "decisao": "documentado_sem_saida", "detalhe": mot})
                            continue
                        if dec == "pendente":
                            reg.append({**base, "regra": "S6", "decisao": "pendente_ajuste_declarado", "detalhe": mot})
                            continue
                        f.update(novos)
                        ajuste = f" [S6: {mot}]"
                    # v2.10 (P5): decisão pelo prefixo controlado de tipo_operacao (vocabulário pré-registrado da coleta) — sem ajuste caso a caso
                    tipos = {t.split()[0].split(":")[0].strip(",;") for t in g["tipo_operacao"].to_list() if t.strip()}
                    VALOR = {"opa_dinheiro", "incorporacao_troca_acoes", "incorporacao_dinheiro", "conversao_classe"}
                    if tipos and tipos <= {"sem_evento_classe_listada", "cancelamento_registro_sem_contraprestacao", "falencia_liquidacao", "nao_localizado"} | VALOR:
                        datas_ev = [d for c in ("data_ultimo_pregao_antes", "data_ex_ou_vigencia", "data_leilao_opa", "data_com") for d in g[c].to_list() if d]
                        d_ev = min(date.fromisoformat(d[:10]) for d in datas_ev) if datas_ev else None
                        posterior = d_ev is not None and (d_ev - ultimo).days > 30
                        # a classe continuou existindo depois do último negócio: OPA opcional ou conversão posteriores não são a saída da série
                        if "sem_evento_classe_listada" in tipos:
                            sem_saida.append({"company_id": f["company_id"], "ticker": tk, "ultimo_pregao": str(ultimo), "caso_evidencia": caso,
                                              "nota": "classe continua existindo no último negócio (tipo sem_evento_classe_listada)" + (f"; evento documentado só em {d_ev}" if posterior else "")})
                            reg.append({**base, "regra": "S6", "decisao": "documentado_sem_saida", "detalhe": f["tipo_operacao"][:200]})
                            continue
                        if not (tipos & VALOR) and tipos & {"cancelamento_registro_sem_contraprestacao", "falencia_liquidacao"}:
                            sem_contra.append({"company_id": f["company_id"], "ticker": tk, "ultimo_pregao": str(ultimo), "caso_evidencia": caso, "nota": f["tipo_operacao"][:250]})
                            reg.append({**base, "regra": "S6", "decisao": "documentado_sem_contraprestacao", "detalhe": f["tipo_operacao"][:200]})
                            continue
                        if not (tipos & VALOR):
                            reg.append({**base, "regra": "S6", "decisao": "pendente_nao_localizado", "detalhe": f["observacao"][:200]})
                            continue
                        if posterior:
                            reg.append({**base, "regra": "S6", "decisao": "pendente_evento_posterior_ao_ultimo_negocio",
                                        "detalhe": f"evento documentado em {d_ev}, mais de 30 dias depois do último negócio ({ultimo}): a junção no pregão seguinte cairia em data errada"})
                            continue
                    rel, din = num(f["relacao_novas_por_antiga"]), num(f["valor_dinheiro_por_acao"])
                    if f.get("componentes"):        # S4 com vários ativos listados (ajuste declarado)
                        comp = [(c.split(":")[0], float(c.split(":")[1])) for c in f["componentes"].split(";")]
                        px = [preco_listado(t, ultimo + timedelta(days=1)) for t, _ in comp]
                        if all(x[0] is not None for x in px):
                            v = sum(k * x[0] for (_, k), x in zip(comp, px)) + (din or 0.0)
                            dpx = max(x[1] for x in px)
                            txt = " + ".join(f"{k} x {t} {x[1]}" for (t, k), x in zip(comp, px))
                            opa_out.append({"company_id": f["company_id"], "ticker": tk, "forma_saida": "troca_por_ativo_listado_valor_de_mercado", "tipo_opa": "troca_por_varios_ativos_listados", "ramo": "aderente",
                                            "edital_data": "", "leilao": str(dpx), "liquidacao_leilao": str(dpx), "resgate_pagamento": "", "resgate_preco": "", "preco_opa": repr(v), "preco_saida": repr(v), "decisao": "incluir",
                                            "motivo": (txt + ajuste)[:300], "caso_evidencia": caso, "ultimo_pregao": str(ultimo)})
                            reg.append({**base, "regra": "S4", "decisao": "aplicado_troca_valor_de_mercado", "detalhe": f"{txt} = R$ {v:.6f}" + ajuste})
                            for (t_c, k_c), x_c in zip(comp, px):
                                troca_(f, tk, ultimo, t_c, k_c, x_c[1], din, "S4", base)
                        else:
                            reg.append({**base, "regra": "S4", "decisao": "pendente_sem_preco_de_componente", "detalhe": f["componentes"] + ajuste})
                        continue
                    p_leilao, d_leilao = num(f["preco_leilao_opa"]), f["data_leilao_opa"]
                    recebido = re.findall(r"\b([A-Z]{4}\d{1,2}B?)\b", f["ticker_ou_ativo_recebido"])
                    tk_rec = next((t for t in recebido if t != tk), None)
                    ins_rec = ins.filter(pl.col("ticker") == tk_rec) if tk_rec else ins.head(0)
                    prox = ultimo + timedelta(days=1)
                    if rel and rel > 0 and tk_rec and ins_rec.height and not din:
                        pr = bm.filter(pl.col("ticker") == tk_rec, pl.col("data") > ultimo)["data"].min()
                        existente = ins_rec["primeiro"][0] < ultimo         # o papel recebido já negociava antes do último pregão do antigo

                        suc_out.append({"ticker_antigo": tk, "vida_antiga": "", "ticker_novo": tk_rec, "vida_nova": "", "ultimo_pregao_antigo": str(ultimo), "primeiro_pregao_novo": str(pr) if pr else "",
                                        "k": repr(rel), "prova": "documentada_oficial", "tipo": re.sub(r"[^a-z0-9]+", "_", f["tipo_operacao"].lower())[:80].strip("_"), "caso_evidencia": caso,
                                        "modo": "conversao_classe_para_papel_existente" if existente else "renomeacao_ou_incorporacao", "nota": f["observacao"][:300]})
                        reg.append({**base, "regra": "S1", "decisao": "aplicado_sucessao", "detalhe": f"{tk} -> {tk_rec} k={rel}; primeiro pregão {pr}" + ajuste})
                        troca_(f, tk, ultimo, tk_rec, rel, pr, None, "S1", base)
                    elif p_leilao and d_leilao and not rel:
                        tem_res = bool(num(f["preco_resgate"]) and f["data_resgate"])
                        opa_out.append({"company_id": f["company_id"], "ticker": tk, "forma_saida": "opa_dinheiro", "tipo_opa": re.sub(r"[^a-z0-9]+", "_", f["tipo_operacao"].lower())[:80].strip("_"),
                                        "ramo": "aderente_e_resgate" if tem_res else "aderente", "edital_data": "", "leilao": d_leilao, "liquidacao_leilao": f["data_liquidacao_ou_pagamento"],
                                        "resgate_pagamento": f["data_resgate"] if tem_res else "", "resgate_preco": f["preco_resgate"] if tem_res else "", "preco_opa": repr(p_leilao), "preco_saida": repr(p_leilao),
                                        "decisao": "incluir", "motivo": (ajuste + " " + f["observacao"])[:300].strip(), "caso_evidencia": caso, "ultimo_pregao": str(ultimo)})
                        reg.append({**base, "regra": "S2", "decisao": "aplicado_opa_dinheiro", "detalhe": f"leilão {d_leilao} a R$ {p_leilao}" + ajuste})
                    elif din and not rel:
                        opa_out.append({"company_id": f["company_id"], "ticker": tk, "forma_saida": "incorporacao_dinheiro", "tipo_opa": "incorporacao_com_pagamento_em_dinheiro", "ramo": "aderente", "edital_data": "",
                                        "leilao": str(prox), "liquidacao_leilao": f["data_liquidacao_ou_pagamento"], "resgate_pagamento": "", "resgate_preco": "", "preco_opa": repr(din), "preco_saida": repr(din),
                                        "decisao": "incluir", "motivo": f["observacao"][:300], "caso_evidencia": caso, "ultimo_pregao": str(ultimo)})
                        reg.append({**base, "regra": "S3", "decisao": "aplicado_incorporacao_dinheiro", "detalhe": f"R$ {din} por ação, pagamento {f['data_liquidacao_ou_pagamento']}"})
                    elif rel and rel > 0:
                        px, dpx = preco_listado(tk_rec, prox) if tk_rec else (None, None)
                        if px is not None:
                            v = rel * px + (din or 0.0)
                            opa_out.append({"company_id": f["company_id"], "ticker": tk, "forma_saida": "troca_por_ativo_listado_valor_de_mercado", "tipo_opa": re.sub(r"[^a-z0-9]+", "_", f["tipo_operacao"].lower())[:80].strip("_"),
                                            "ramo": "aderente", "edital_data": "", "leilao": str(dpx), "liquidacao_leilao": str(dpx), "resgate_pagamento": "", "resgate_preco": "", "preco_opa": repr(v), "preco_saida": repr(v),
                                            "decisao": "incluir", "motivo": f"{rel} x fechamento de {tk_rec} em {dpx} (R$ {px:.6f})" + (f" + R$ {din} em dinheiro" if din else "") + "; " + f["observacao"][:200],
                                            "caso_evidencia": caso, "ultimo_pregao": str(ultimo)})
                            reg.append({**base, "regra": "S4", "decisao": "aplicado_troca_valor_de_mercado", "detalhe": f"{rel} x {tk_rec} {dpx}" + (f" + R$ {din}" if din else "") + f" = R$ {v:.6f}" + ajuste})
                            troca_(f, tk, ultimo, tk_rec, rel, dpx, din, "S4", base)
                            if din:
                                APROXIMADOS[caso] = (f"parcela em dinheiro (R$ {din}) somada pelo valor nominal na data do primeiro preço de {tk_rec} ({dpx}), não na data do pagamento "
                                                     f"({f['data_liquidacao_ou_pagamento'] or 'não informada'})")
                        else:
                            dsp_out.append({"company_id": f["company_id"], "ticker": tk, "ultimo_pregao": str(ultimo), "destino": f["ticker_ou_ativo_recebido"][:200], "valor_observavel": "false", "caso_evidencia": caso,
                                            "nota": f"relação {rel}; " + f["observacao"][:250]})
                            reg.append({**base, "regra": "S5", "decisao": "aplicado_destino_sem_valor_observavel", "detalhe": f["ticker_ou_ativo_recebido"][:200]})
                    else:
                        reg.append({**base, "regra": "S6", "decisao": "pendente_sem_regra_aplicavel", "detalhe": f"tipo: {f['tipo_operacao'][:150]}; obs: {f['observacao'][:150]}"})
        # ---------------- gravação ----------------
        esq = {"proventos_curados_v25": ["company_id", "classe", "data_com", "provento", "tipo_provento", "ticker", "caso_evidencia", "sha256"],
               "eventos_curados_v25": ["company_id", "classe", "data_ex", "label", "razao", "caso_evidencia", "fonte_documental"],
               "sucessoes_curadas_v25": ["ticker_antigo", "vida_antiga", "ticker_novo", "vida_nova", "ultimo_pregao_antigo", "primeiro_pregao_novo", "k", "prova", "tipo", "caso_evidencia", "modo", "nota"],
               "opa_curadas_v25": ["company_id", "ticker", "forma_saida", "tipo_opa", "ramo", "edital_data", "leilao", "liquidacao_leilao", "resgate_pagamento", "resgate_preco", "preco_opa", "preco_saida",
                                   "decisao", "motivo", "caso_evidencia", "ultimo_pregao"],
               "destinos_documentados_sem_preco_v25": ["company_id", "ticker", "ultimo_pregao", "destino", "valor_observavel", "caso_evidencia", "nota"],
               "marcas_verificadas_sem_evento_v25": ["ticker", "data", "caso_evidencia", "motivo"],
               "eventos_realinhar_v25": ["company_id", "classe", "ticker", "data_ex_estimada", "data_ex_documentada", "razao", "caso_evidencia"],
               "saidas_sem_evento_v29": ["company_id", "ticker", "ultimo_pregao", "caso_evidencia", "nota"],
               "saidas_sem_contraprestacao_v210": ["company_id", "ticker", "ultimo_pregao", "caso_evidencia", "nota"],
               "eventos_classes_adicionais_v211": ["company_id", "classe", "data_ex", "data_ex_documentada", "label", "razao", "rotulo_evento", "ticker_pesquisado", "classe_pesquisada",
                                                   "data_marca_classe_pesquisada", "classe_afetada_documento", "documento_entregue_em", "caso_evidencia", "fonte_documental"]}
        # v2.13 (PLANO_V2_13.md, R1/R2): vereditos documentais da fila de eventos (subagentes; trecho conferido por script). data_corrigida / evento_confirmado com razão:
        # o mesmo evento (produto das razões da classe na data, 1e-6 relativo) no razão da v2.4 a até 180 dias e em OUTRA data é movido para a data documentada pela regra E8
        # (uma linha por classe, ticker da própria classe); evento já na data documentada não muda. Eventos ausentes do razão entram pelo e01 (DOCUMENTADO_V213).
        lote13 = FONTES / "recuperacoes_v213" / "fila_residual" / "eventos" / "lote_eventos_v213.csv"
        conf13 = lote13.parent / "conferencia_trechos_v213.csv"
        if lote13.exists() and conf13.exists():
            ok13 = set(E.ler_csv(conf13, infer_schema_length=0).filter(pl.col("conferencia") == "conferido")["caso"].to_list())
            tk_cl = {(r_["company_id"], r_["classe"]): r_["ticker"] for r_ in ult_bm.sort("ticker").iter_rows(named=True) if r_["classe"]}
            prod24 = led24.group_by("company_id", "classe", "data_ex").agg(pl.col("razao").sort().product().alias("_p"))
            ja_re = {(x["company_id"], x["classe"], x["data_ex_estimada"]) for x in realinhar}
            for r in E.ler_csv(lote13, infer_schema_length=0).fill_null("").iter_rows(named=True):
                if r["veredito"] not in ("data_corrigida", "evento_confirmado") or not r["razao"] or not r["data_ex_documentada"]:
                    continue
                base = {"tipo": "evento", "caso": r["caso"], "ticker": r["ticker"], "company_id": r["company_id"], "data_referencia": r["data_ex_documentada"],
                        "documentos": r["caminho_local"], "sha256": r["sha256"]}
                if r["caso"] not in ok13:
                    reg.append({**base, "regra": "E8", "decisao": "rejeitado_trecho_nao_conferido", "detalhe": "lote v2.13"})
                    continue
                rz, dm = float(r["razao"]), pl.Series([r["data_ex_documentada"]]).str.to_date()[0]
                for c in [c.strip() for c in r["classes_abrangidas"].split(";") if c.strip()]:
                    m_ = prod24.filter(pl.col("company_id") == r["company_id"], pl.col("classe").str.slice(0, 2) == c[:2], ((pl.col("_p") / rz) - 1).abs() < 1e-6,
                                       (pl.col("data_ex") - dm).dt.total_days().abs() <= 180)
                    if m_.filter(pl.col("data_ex") == dm).height or not m_.height:
                        continue
                    for e_ in m_.sort("data_ex").iter_rows(named=True):
                        chave = (r["company_id"], e_["classe"], str(e_["data_ex"]))
                        tk_ = tk_cl.get((r["company_id"], e_["classe"]))
                        if tk_ is None:            # o razão usa PNA onde a base mestre usa PN (ou o inverso): ticker único da mesma espécie
                            alt_ = sorted({t for (ci, cl), t in tk_cl.items() if ci == r["company_id"] and cl[:2] == e_["classe"][:2]})
                            tk_ = alt_[0] if len(alt_) == 1 else None
                        if chave in ja_re or tk_ is None:
                            continue
                        ja_re.add(chave)
                        realinhar.append({"company_id": r["company_id"], "classe": e_["classe"], "ticker": tk_, "data_ex_estimada": str(e_["data_ex"]),
                                          "data_ex_documentada": r["data_ex_documentada"], "razao": repr(e_["_p"]), "caso_evidencia": r["caso"]})
                        reg.append({**base, "caso": f"{r['caso']}_{e_['classe']}", "regra": "E8", "decisao": "aplicado_realinhamento_de_data",
                                    "detalhe": f"lote v2.13: razão {rz} na classe {e_['classe']}: {e_['data_ex']} -> {r['data_ex_documentada']}"})
        dados = {"proventos_curados_v25": prov_out + pn_resg, "marcas_verificadas_sem_evento_v25": marcas, "eventos_realinhar_v25": realinhar, "eventos_curados_v25": ev_out, "sucessoes_curadas_v25": suc_out, "opa_curadas_v25": opa_out, "destinos_documentados_sem_preco_v25": dsp_out,
                 "saidas_sem_evento_v29": sem_saida, "saidas_sem_contraprestacao_v210": sem_contra, "eventos_classes_adicionais_v211": adicionais}
        for nome, cols in esq.items():
            df = pl.DataFrame(dados[nome], schema={c: pl.String for c in cols}) if dados[nome] else pl.DataFrame(schema={c: pl.String for c in cols})
            df = df.sort(cols[:3])
            buf = io.BytesIO()
            df.write_csv(buf)
            E.gravar_bytes(buf.getvalue(), AP / f"{nome}.csv")
        for x in reg:
            x["qualidade"] = ("aproximado: " + APROXIMADOS[x["caso"]]) if x["caso"] in APROXIMADOS and x["decisao"].startswith("aplicado") else (
                "verificado (documento com sha256)" if x["decisao"].startswith("aplicado") else "nao_aplicado")
            if x["caso"] in APROXIMADOS and x["decisao"].startswith("aplicado"):
                x["detalhe"] += f" [aproximado: {APROXIMADOS[x['caso']]}]"
        rg = pl.DataFrame(reg, schema={c: pl.String for c in ["tipo", "caso", "ticker", "company_id", "data_referencia", "regra", "decisao", "qualidade", "detalhe", "documentos", "sha256"]})
        E.gravar(rg.sort("tipo", "caso"), "recuperacoes_aplicadas")
        E.gravar(pl.DataFrame(trocas, schema={"caso": pl.String, "company_id": pl.String, "ticker_origem": pl.String, "ultimo_pregao_antigo": pl.Date, "ticker_destino": pl.String,
                                              "k": pl.Float64, "primeiro_pregao_novo": pl.Date, "dinheiro_por_acao": pl.Float64, "regra": pl.String, "documentos": pl.String,
                                              "sha256": pl.String}).sort("caso", "ticker_destino"), "trocas_por_ativos_listados")
        print("v2.17 D25: componentes em ações listadas:", len(trocas))
        with pl.Config(tbl_rows=40, tbl_width_chars=200):
            print(rg.group_by("tipo", "regra", "decisao").len().sort("tipo", "regra", "decisao"))


if __name__ == "__main__":
    main()
