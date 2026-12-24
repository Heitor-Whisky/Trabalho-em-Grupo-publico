"""e02: livro de quantidades de ações por documento, sem série retrospectiva, com ESTADO de cada quantidade e proveniência temporal.

Mudanças em relação à v22_02 (cada uma responde a um achado confirmado nos arquivos; ver RELATORIO_V2_3.md):
  1. Zeros legítimos PRESERVADOS. A v2.2 descartava toda quantidade emitida igual a zero (filtro emitidas > 0) e, com isso, a PN extinta de VIVT (conversão em nov/2020) ou de VALE
     voltava a ser a última quantidade positiva antiga. Agora: estado_emitidas = zero_documentado (documento informa 0), positivo; ausente = não há documento (a linha simplesmente não
     existe); inconsistente = valor descartado pela triagem (sempre com motivo e evidência).
  2. Versão > 1 NÃO é tratada automaticamente como informação futura: guarda-se pub_primeira (primeira entrega da mesma data de referência, pelo índice de versões da CVM) e pub_versao
     (entrega da versão cujo valor está armazenado). O valor armazenado só vale desde pub_primeira se outro documento publicado até pub_primeira (outro doc_id, referência até 130
     dias, sem evento de ações entre as referências) traz a MESMA quantidade (tolerância 0,2%): corroborado_por_documento_contemporaneo. Caso contrário vale desde pub_versao.
     Quando um valor é usado antes de pub_versao (corroborado), a linha traz uso_de_versao_posterior = True.
  3. Ajuste de escala (x1000): decidido primeiro com o FRE mais próximo PUBLICADO até a data de publicação do documento (evidência contemporânea); se não houver, com o FRE mais
     próximo no tempo (retrospectivo), e a linha é marcada escala_evidencia = posterior. A decisão é só de unidade, nunca de quantidade.
  4. Triagem de coerência: continua descartando valores isolados incompatíveis com os vizinhos, mas registra evidencia_exclusao: interna (incompatível com a distribuição de capital do
     próprio FRE), contemporanea (apenas o documento anterior publicado até então, desvio >= x50) ou posterior (precisa do documento seguinte).
  5. Aumentos de capital: deduplicados contra bonificações do ledger de eventos (aumento cuja razão implícita 1 + delta/quantidade anterior coincide, em 3%, com uma bonificação do
     ledger em até 200 dias é a MESMA operação: marcado duplicata_de_bonificacao e NÃO entra nos fluxos); reduções com cancelamento de ações passam a fluxos negativos.
  6. (v2.11, PLANO_V2_11.md, T2.1/T2.2) A composição do capital dos dados abertos da CVM só existe a partir de 2020. ITR/DFP ARQUIVADOS no acervo (zips do ENET baixados nas
     buscas documentais: fontes/recuperacoes_*/**/docs/*_ITR_*.zip, *_DFP_*.zip) entram como documentos de composição: valores do XML ComposicaoCapitalSocial como estão
     (escala decidida pela mesma regra x1/x1000 contra o FRE; a escala declarada fica registrada), referência do XML, publicação = DT_RECEB do índice de versões da CVM
     (senão a data de entrega do nome do arquivo). Documento já presente nos dados abertos (empresa, tipo, referência) não é duplicado. Documentos de quantidade NÃO
     estruturados (aviso de homologação, ata) entram pelo lote curado fontes/recuperacoes_v211/quantidades (trecho conferido por script), em unidades, sem tesouraria
     quando o documento não a informa (tesouraria desconhecida nunca é zero). Registro: acoes_docs_arquivados.
  7. (v2.25, decisões do pesquisador de 07/12/2026) (a) quantidade impossível contra o FRE: descarte antes da triagem (evidência interna_quantidade_impossivel_contra_fre);
     (b) B2: na triagem, o vizinho seguinte de um FRE não conta quando a referência dele é anterior à aprovação do capital que o FRE informa; (d) mecanismo A: as versões
     vigentes do FRE/ITR/DFP que os dados abertos não guardam entram pelos trechos conferidos do RAD (a rodada para se faltar algum documento da lista).
Saídas (dados/): acoes_docs_emitidas, acoes_docs_tesouraria, acoes_docs_classes, acoes_docs_fluxos (aumentos e reduções), acoes_docs_descartados, acoes_docs_tesouraria_fre_classe,
acoes_docs_quantidade_impossivel (v2.25), acoes_docs_versoes_rad (v2.25)
"""
import math

import polars as pl

_TOL_P10 = math.log(1.02)            # v2.25 (a): critérios (i) e (ii), 2%
_TOL_CAPITAL_REAIS = 0.005           # v2.25 (a): critério (iii), 0,5%
_CONV_D225 = {}                      # v2.25 (a): datas de conversão entre espécies por companhia (e01, conversoes_classe)
_VALOR_CAPITAL_D225 = {}             # v2.25 (a): valor do capital (R$) do quadro 17.1 usado de cada FRE, por doc_id
_IMPOSSIVEIS_D225 = []               # v2.25 (a): registro da última cadeia (a principal é gravada em acoes_docs_quantidade_impossivel)

from comum import Etapa

PRIOR = {"Capital Integralizado": 0, "Capital Emitido": 1, "Capital Subscrito": 2}
TOL_CORROB = 0.002
# v2.11: desempate DETERMINÍSTICO dos documentos de mesma publicação (a triagem compara vizinhos nessa ordem; com empate, a ordem dependia da ordem de entrada —
# NGRD 2025: dois FRE entregues no mesmo dia; ITR de 2020 da mesma data). Achado ao comparar v2.10 x v2.11 (declarado no relatório).
ORDEM_DOCS = ("company_id", "especie", "data_pub", "data_ref", "tipo_doc", "doc_id", "versao")
DIAS_CORROB = 130
# v2.25 (a): janela entre as referências do ITR/DFP e do FRE de comparação e tolerâncias dos três critérios (cartão do pesquisador de 07/12/2026, 17:51 UTC)
JANELA_IMPOSSIVEL = 400


def num(c):
    return pl.col(c).cast(pl.Float64, strict=False)


def fre_emitidas(E):
    import comum as _cm
    f = E.ler_v2("fre_capital").filter(pl.col("Tipo_Capital").is_in(list(PRIOR)))
    f = (f.with_columns(pl.col("Tipo_Capital").replace_strict(PRIOR).alias("_p"), pl.col("Data_Autorizacao_Aprovacao").str.to_date(strict=False).alias("aprov"),
                        pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
         .filter(pl.col("entrega").is_not_null())
         .sort("company_id", "ano_fre", "_p", "aprov", descending=[False, False, False, True]).unique(["company_id", "ano_fre"], keep="first", maintain_order=True))
    d = E.ler_v2("fre_distribuicao").select("company_id", "ano_fre", (num("Quantidade_Total_Acoes_Circulacao") / (num("Percentual_Total_Acoes_Circulacao") / 100)).alias("total_implicito")) \
        .unique(["company_id", "ano_fre"])
    f = f.join(d, on=["company_id", "ano_fre"], how="left").with_columns((num("Quantidade_Total_Acoes") / pl.col("total_implicito")).log().alias("dif_log_distribuicao"))
    ruins = f.filter(pl.col("dif_log_distribuicao").abs() > 2).select("company_id", "ano_fre", "ID_Documento", "Versao", "entrega", "Quantidade_Total_Acoes", "total_implicito", "dif_log_distribuicao")
    ruins = ruins.with_columns(pl.lit("interna: total do capital incompatível com a distribuição de capital do próprio FRE (|ln| > 2)").alias("motivo"), pl.lit("interna").alias("evidencia_exclusao"))
    f = f.filter(~(pl.col("dif_log_distribuicao").abs() > 2).fill_null(False))
    if _cm.FRE_SO_O_AUMENTO_PELO_17_1:
        _SO_A_EMISSAO.update(_so_da_emissao_nos_dados_abertos(E, f))
    out = pl.concat([
        f.select("company_id", pl.lit("ON").alias("especie"), pl.lit("FRE").alias("tipo_doc"), pl.col("ID_Documento").alias("doc_id"), pl.col("Versao").cast(pl.Int64).alias("versao"),
                 pl.col("entrega").alias("data_ref"), pl.col("entrega").alias("data_pub"), num("Quantidade_Acoes_Ordinarias").alias("emitidas"), pl.col("Tipo_Capital").alias("tipo_capital"), "ano_fre", "aprov",
                 num("Valor_Capital").alias("valor_capital")),
        f.select("company_id", pl.lit("PN").alias("especie"), pl.lit("FRE").alias("tipo_doc"), pl.col("ID_Documento").alias("doc_id"), pl.col("Versao").cast(pl.Int64).alias("versao"),
                 pl.col("entrega").alias("data_ref"), pl.col("entrega").alias("data_pub"), num("Quantidade_Acoes_Preferenciais").alias("emitidas"), pl.col("Tipo_Capital").alias("tipo_capital"), "ano_fre", "aprov",
                 num("Valor_Capital").alias("valor_capital"))])
    # v2.18 (DECLARACOES_V2_18.md, D39): VERSÃO 1 dos FRE âncora selecionados (os dados abertos só guardam a última versão), baixada do ENET e conferida por script: entra
    # como documento FRE próprio, com a sua entrega e o quadro 17.1 na autorização mais recente do mesmo tipo de capital que reproduz a base na última versão
    from comum import FONTES as _F39
    # v2.19 (DECLARACOES_V2_19.md, D48): também as versões intermediárias lidas na busca binária (lote v219), no mesmo esquema
    base39 = []                  # marketdata (VERSOES_ENET_COM_17_3_DA_ULTIMA): (company_id, doc_id da versão do ENET, doc_id da última versão, entrega)
    for (a39, c39) in ((_F39 / "recuperacoes_v218" / "fre_versoes" / "fre_versoes_v218.csv", _F39 / "recuperacoes_v218" / "fre_versoes" / "conferencia_trechos_v218.csv"),
                       (_F39 / "recuperacoes_v219" / "fre_versoes" / "fre_versoes_intermediarias_v219.csv", _F39 / "recuperacoes_v219" / "fre_versoes" / "conferencia_trechos_v219.csv")):
        if not (a39.exists() and c39.exists()):
            continue
        # v2.20 (DECLARACOES_V2_20.md, D53): versões do FRE baixadas no ENET são coleta: fora da variante sem coleta ENET
        if __import__("comum").CRITERIO == "retrospectiva_sem_coleta_enet":
            continue
        ok39 = E.ler_csv(c39, infer_schema_length=0).filter(pl.col("conferencia") == "conferido").select("caso")
        v39 = E.ler_csv(a39, infer_schema_length=0).join(ok39, on="caso", how="inner")
        if v39.height:
            v39 = v39.with_columns(pl.col("data_pub").str.to_date().alias("entrega"), pl.col("data_autorizacao").str.to_date().alias("aprov"),
                                   pl.col("dt_refer").str.slice(0, 4).cast(pl.Int32, strict=False).alias("ano_fre"))
            base39 += [(r_["company_id"], str(r_["doc_id"]), str(r_["doc_id_base"]), r_["entrega"]) for r_ in v39.iter_rows(named=True)
                       if r_.get("doc_id_base") and str(r_["doc_id_base"]) != str(r_["doc_id"])]
            out = pl.concat([out, *[v39.select("company_id", pl.lit(e_).alias("especie"), pl.lit("FRE").alias("tipo_doc"), "doc_id", pl.col("versao").cast(pl.Int64),
                                               pl.col("entrega").alias("data_ref"), pl.col("entrega").alias("data_pub"), pl.col(f"emitidas_{e_}").cast(pl.Float64).alias("emitidas"),
                                               pl.col("tipo_capital").alias("tipo_capital"), "ano_fre", "aprov", pl.lit(None, pl.Float64).alias("valor_capital")) for e_ in ("ON", "PN")]], how="vertical_relaxed")
    # v2.25 (d, mecanismo A): versões vigentes do FRE que os dados abertos não guardam, lidas dos trechos conferidos do RAD (mesmo esquema das versões da D39/D48)
    fre_rad = _versoes_rad(E)[0]
    if _cm.DISTRIBUICAO_NO_RAD and _RAD_CACHE.get("ruins"):
        _distribuicao_confirmada(_itr_completo(E)[0])
        fre_rad = _RAD_CACHE["r"][0]
    if fre_rad.height:
        out = pl.concat([out, fre_rad.select(out.columns)], how="vertical_relaxed")
    # marketdata (cartões do pesquisador de 14/12 08:22 e 15/12/2026 15:19 UTC): FRE do RAD só com o capital autorizado, contra os documentos que a cadeia usa
    if _RAD_CACHE.get("autorizados"):
        conf_ = _confirmar_autorizados(out.filter(pl.col("emitidas").is_not_null()), _itr_completo(E)[0])
        if conf_.height:
            out = pl.concat([out, conf_.select(out.columns)], how="vertical_relaxed")
    out = out.filter(pl.col("emitidas").is_not_null())
    # v2.14 (PLANO_V2_14.md, C5): QUADRO DE CAPITAL DESATUALIZADO. O FRE é datado pela entrega, mas o quadro 17.1 pode trazer a quantidade de ANTES de um desdobramento,
    # grupamento ou bonificação que o próprio FRE registra no quadro 17.3 (AEDU3 FRE 27038/38087; SGPS3 FRE 55939/65519/75009/83369: quadro 17.1 com data de autorização
    # anterior ao evento e quantidade igual à quantidade "antes" do evento no 17.3). Prova documental no mesmo arquivo: evento do 17.3 aprovado DEPOIS da data de autorização
    # do 17.1 e quantidade da espécie igual (max(1.000; 0,2%)) à quantidade "antes" desse evento -> a quantidade é da base anterior ao evento e vale na véspera da aprovação
    # (ref_base_fre); o motor aplica o evento. Coincidência de razão sozinha não basta: exige-se o registro do evento no próprio documento.
    dsd0 = E.ler_v2("fre_desdobramento").select("company_id", pl.col("ID_Documento").alias("doc_id"), pl.col("Data_Aprovacao").str.to_date(strict=False).alias("aprov_ev"),
                                                num("Quantidade_Acoes_Ordinarias_Antes_Aprovacao").alias("ON_a"), num("Quantidade_Acoes_Preferenciais_Antes_Aprovacao").alias("PN_a"),
                                                num("Quantidade_Acoes_Ordinarias_Depois_Aprovacao").alias("ON_d"), num("Quantidade_Acoes_Preferenciais_Depois_Aprovacao").alias("PN_d"))
    dsd = pl.concat([dsd0.select("company_id", "doc_id", "aprov_ev", pl.lit(e_).alias("especie"), pl.col(f"{e_}_a").alias("q_antes"), pl.col(f"{e_}_d").alias("q_depois")) for e_ in ("ON", "PN")])
    dsd = dsd.filter(pl.col("q_antes").is_not_null())
    if _cm.VERSOES_ENET_COM_17_3_DA_ULTIMA and base39:
        dsd = pl.concat([dsd, _17_3_da_ultima(dsd, base39)], how="vertical_relaxed")
    # marketdata (leitura da 011258 12/2010, chave C6_17_3_DO_RAD): a versão do FRE vinda do RAD é julgada pelo 17.3 dela mesma (formato antigo; o novo não tem o
    # quadro), e não pelo 17.3 da última versão nos dados abertos; versão do RAD sem o arquivo do 17.3 segue com o dos dados abertos. Com a chave, as junções e os
    # agrupamentos levam a versão (versões do RAD e a última versão dos dados abertos podem ter o mesmo doc_id)
    k3 = ["company_id", "doc_id", "especie"] + (["versao"] if _cm.C6_17_3_DO_RAD else [])
    _j173 = _j173_rad = None
    if _cm.C6_17_3_DO_RAD or _cm.VIZINHO_COM_QUADRO_DESATUALIZADO:
        rad_ = pl.DataFrame(_RAD_CACHE.get("dsd") or [], schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64, "aprov_ev": pl.Date, "ON_a": pl.Float64,
                                                                  "PN_a": pl.Float64, "ON_d": pl.Float64, "PN_d": pl.Float64})
        rad_ = pl.concat([rad_.select("company_id", "doc_id", "versao", "aprov_ev", pl.lit(e_).alias("especie"), pl.col(f"{e_}_a").alias("q_antes"), pl.col(f"{e_}_d").alias("q_depois"))
                          for e_ in ("ON", "PN")]).filter(pl.col("q_antes").is_not_null())
        c173 = pl.DataFrame(sorted(_RAD_CACHE.get("com_173") or set()), schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64}, orient="row")

        def _j173_rad(o_, d_, f_):
            o_ = o_.with_columns(pl.col("doc_id").cast(pl.String))
            pr_ = o_.join(c173, on=["company_id", "doc_id", "versao"], how="semi").join(rad_.filter(f_), on=["company_id", "doc_id", "versao", "especie"], how="inner")
            ab_ = o_.join(c173, on=["company_id", "doc_id", "versao"], how="anti").join(d_.filter(f_).with_columns(pl.col("doc_id").cast(pl.String)),
                                                                                         on=["company_id", "doc_id", "especie"], how="inner")
            return pl.concat([ab_, pr_.select(ab_.columns)], how="vertical_relaxed")
    if _cm.C6_17_3_DO_RAD:
        _j173 = _j173_rad
    else:
        def _j173(o_, d_, f_):
            return o_.join(d_.filter(f_), on=["company_id", "doc_id", "especie"], how="inner")
    m = _j173(out, dsd, pl.lit(True)).filter(
        pl.col("aprov").is_not_null(), pl.col("aprov_ev") > pl.col("aprov"), pl.col("emitidas") > 0,
        (pl.col("emitidas") - pl.col("q_antes")).abs() <= pl.max_horizontal(pl.lit(1000.0), 0.002 * pl.col("emitidas")))
    m = m.group_by(*k3).agg((pl.col("aprov_ev").min() - pl.duration(days=1)).alias("ref_base_fre"), pl.col("aprov_ev").min().alias("evento_fre_aprovado_em"))
    # v2.14 (C6, GRND3 2018; mesma prova documental, direção oposta): FRE entregue entre a APROVAÇÃO e a data ex de um evento que o próprio 17.3 registra, com o quadro 17.1
    # JÁ na base posterior (quantidade igual à "depois" do evento) -> a quantidade só vale a partir da data ex (o motor não aplica o evento de novo; antes dela, desfaz).
    # A data ex vem do razão de eventos (alinhar_base), com a razão depois/antes do 17.3 a 1%.
    m2 = _j173(out, dsd, pl.col("q_depois").is_not_null() & (pl.col("q_antes") > 0)).filter(
        pl.col("emitidas") > 0, pl.col("aprov_ev") <= pl.col("data_ref"), (pl.col("q_depois") - pl.col("q_antes")).abs() > pl.max_horizontal(pl.lit(1000.0), 0.002 * pl.col("q_antes")),
        (pl.col("emitidas") - pl.col("q_depois")).abs() <= pl.max_horizontal(pl.lit(1000.0), 0.002 * pl.col("emitidas")))
    m2 = m2.group_by(*k3).agg(pl.col("aprov_ev").max().alias("evento_pos_aprovado_em"),
                                                           (pl.col("q_depois") / pl.col("q_antes")).sort_by("aprov_ev").last().alias("evento_pos_razao"))
    global _QUADRO_DESATUALIZADO
    _QUADRO_DESATUALIZADO = set()
    if _cm.VIZINHO_COM_QUADRO_DESATUALIZADO:
        # marketdata (leitura da 013765 2010-11 a 2011-07, chave VIZINHO_COM_QUADRO_DESATUALIZADO): FRE cujo próprio 17.3 registra evento aprovado DEPOIS da
        # autorização do quadro 17.1, sem que a C5 o reconcilie (quantidade = "antes" do evento) e sem estar na base "depois" do último desses eventos, traz um
        # quadro desatualizado: na triagem ele não julga os vizinhos (013765: FRE 2243 do RAD, quadro de 2007 com 483 mil ON e três eventos aprovados depois,
        # derrubava o FRE 3485 certo); ele mesmo continua julgado por eles
        rec_ = m.select(*[c_ for c_ in ("company_id", "doc_id", "especie", "versao") if c_ in m.columns], pl.lit(True).alias("_c5"))
        dz_ = _j173_rad(out, dsd, pl.lit(True)).filter(pl.col("aprov").is_not_null(), pl.col("aprov_ev") > pl.col("aprov"), pl.col("emitidas") > 0)
        dz_ = dz_.sort("aprov_ev").group_by("company_id", "doc_id", "versao", "especie").agg(pl.col("emitidas").first(), pl.col("q_depois").last())
        dz_ = dz_.join(rec_.with_columns(pl.col("doc_id").cast(pl.String)), on=[c_ for c_ in rec_.columns if c_ != "_c5"], how="left").filter(
            pl.col("_c5").is_null(), ~((pl.col("emitidas") - pl.col("q_depois")).abs() <= pl.max_horizontal(pl.lit(1000.0), 0.002 * pl.col("emitidas"))).fill_null(False))
        _QUADRO_DESATUALIZADO = {(r_["company_id"], str(r_["doc_id"]), r_["versao"], r_["especie"]) for r_ in dz_.iter_rows(named=True)}
    if _cm.C6_17_3_DO_RAD:
        m, m2 = m.with_columns(pl.col("doc_id").cast(out.schema["doc_id"])), m2.with_columns(pl.col("doc_id").cast(out.schema["doc_id"]))
    out = out.join(m, on=k3, how="left").join(m2, on=k3, how="left").rename({"aprov": "data_autorizacao_17_1"})
    if _RAD_CACHE.get("ruins"):
        # marketdata (chave DISTRIBUICAO_NO_RAD): as versões do RAD reprovadas pela distribuição de capital entram na mesma tabela das dos dados abertos
        rr_ = pl.DataFrame(_RAD_CACHE["ruins"]).with_columns(pl.lit("interna: total do capital incompatível com a distribuição de capital do próprio FRE (|ln| > 2)").alias("motivo"),
                                                             pl.lit("interna").alias("evidencia_exclusao"))
        ruins = pl.concat([ruins, rr_.select([pl.col(c_).cast(t_) for c_, t_ in ruins.schema.items()])], how="vertical_relaxed")
    return out, ruins


def _17_3_da_ultima(dsd, base39):
    """marketdata (leitura da 012653 03/2014, chave VERSOES_ENET_COM_17_3_DA_ULTIMA): os dados abertos só guardam o 17.3 da última versão do FRE, com o doc_id
    dela; as versões baixadas no ENET (v1 da D39, intermediárias da D48) têm doc_id próprio e ficavam sem 17.3, sem a C5/C6 (FRE 34988 da 012653, entregue em
    05/03/2014 com o quadro já depois da bonificação de 8,92%: o motor a aplicava de novo e 03/2014 ficava 8,9% alto). Cada uma recebe as linhas do 17.3 da
    última versão do mesmo FRE com o evento aprovado até a própria entrega (o que a versão podia registrar), sob o doc_id dela."""
    m_ = pl.DataFrame(base39, schema={"company_id": pl.String, "doc_id_v": pl.String, "doc_id": pl.String, "entrega_v": pl.Date}, orient="row").unique()
    d_ = dsd.with_columns(pl.col("doc_id").cast(pl.String))
    ja_ = set(d_["doc_id"].unique().to_list())
    m_ = m_.filter(~pl.col("doc_id_v").is_in(list(ja_)))
    return (d_.join(m_, on=["company_id", "doc_id"], how="inner").filter(pl.col("aprov_ev") <= pl.col("entrega_v"))
            .drop("doc_id", "entrega_v").rename({"doc_id_v": "doc_id"}).select(dsd.columns).cast(dsd.schema))


_RAD_CACHE = {}
_QUADRO_DESATUALIZADO = set()      # marketdata (VIZINHO_COM_QUADRO_DESATUALIZADO): {(company_id, doc_id, versao, especie)}


def _num_br(t):
    """número do XML do RAD: '1.300.347.300' ou '12.831.618.938,25' (formato novo) ou '69887303.73' (formato antigo, ponto decimal)."""
    t = (t or "").strip()
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") > 1 or (t.count(".") == 1 and len(t.split(".")[1]) == 3):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def _classes_do_bloco(bloco):
    """marketdata (chave CLASSES_DAS_VERSOES_DO_RAD): {classe de PN: quantidade} de um bloco do 17.1 do RAD. O código da classe é a posição da letra no alfabeto (1 = A,
    2 = B, 19 = S, a ação especial da 002437); de 101 em diante são classes de ON, fora daqui."""
    import re as _re
    pares = _re.findall(rb"<CodigoClasseAprf>(\d+)</CodigoClasseAprf>\s*<QuantidadeAcoes>([\d.,]+)</QuantidadeAcoes>", bloco) \
        + _re.findall(rb"<ClasseAcaoPreferencial>(\d+)</ClasseAcaoPreferencial>\s*<QtdAcao>([\d.,]+)</QtdAcao>", bloco)
    out = {}
    for c, q in pares:
        q = _num_br(q.decode())
        if 1 <= int(c) <= 26 and q:
            out["PN" + chr(64 + int(c))] = out.get("PN" + chr(64 + int(c)), 0.0) + q
    return out


def classes_do_capital_emitido(classes, capital, certos=None, autorizados=()):
    """marketdata (chave CLASSES_DO_CAPITAL_EMITIDO; 004782): o FRE repete as classes de PN em cada quadro do 17.1, e o e02 juntava todos e ficava com a maior quantidade de
    cada classe, muitas vezes a do capital autorizado (PNA 2.579.644 e PNB 20.871.668, contra 1.534.888 e 1.797.735 emitidas). Fica um quadro só por documento, o primeiro que
    traz classe de PN com quantidade: o da autorização mais recente e, na mesma data, integralizado, emitido, subscrito (009415: o subscrito de 2020, e não o integralizado de
    2014, que os FRE seguintes repetem). O documento que só as traz no autorizado sai. certos: {(companhia, doc_id): total de PN da leitura curada}; nesses, vem antes o quadro
    cuja soma das classes é o total certo. autorizados: {(companhia, doc_id)} dos FRE só com o capital autorizado que outro documento confirmou como ações emitidas
    (_confirmar_autorizados, cartão de 14/12/2026; 005991 FRE 4007): neles, e só neles, vale o quadro do autorizado, depois dos outros.
    Junta a coluna pn_total: o total certo, ou o do próprio quadro."""
    ch = ["company_id", "ID_Documento", "ID_Capital_Social"]
    certos = pl.DataFrame([(c_, d_, float(q_)) for (c_, d_), q_ in sorted((certos or {}).items())], orient="row",
                          schema={"company_id": pl.String, "ID_Documento": pl.String, "_certo": pl.Float64})
    aut = pl.DataFrame(sorted((c_, str(d_)) for c_, d_ in autorizados), orient="row", schema={"company_id": pl.String, "ID_Documento": pl.String})
    prior = {**PRIOR, "Capital Autorizado": 3}
    capital = pl.concat([capital.filter(pl.col("Tipo_Capital").is_in(list(PRIOR))),
                         capital.filter(pl.col("Tipo_Capital") == "Capital Autorizado").join(aut, on=["company_id", "ID_Documento"], how="semi")])
    com_q = (classes.filter(pl.col("Tipo_Classe_Acao_Preferencial").str.starts_with("Preferencial"))
             .with_columns(pl.col("Quantidade_Acoes").cast(pl.Float64, strict=False).alias("_q")).filter(pl.col("_q") > 0)
             .group_by(*ch, "Tipo_Classe_Acao_Preferencial").agg(pl.col("_q").max()).group_by(ch).agg(pl.col("_q").sort().sum().alias("_soma")))
    qd = (capital.join(com_q, on=ch, how="inner").join(certos, on=["company_id", "ID_Documento"], how="left")
          .with_columns(pl.col("Tipo_Capital").replace_strict(prior).alias("_p"), pl.col("Data_Autorizacao_Aprovacao").str.to_date(strict=False).alias("_a"),
                        (pl.col("Tipo_Capital") == "Capital Autorizado").alias("_aut"), ((pl.col("_soma") / pl.col("_certo") - 1).abs() <= 0.005).fill_null(False).alias("_fecha"),
                        pl.coalesce("_certo", pl.col("Quantidade_Acoes_Preferenciais").cast(pl.Float64, strict=False)).alias("pn_total"))
          .sort("company_id", "ID_Documento", "_fecha", "_aut", "_a", "_p", "ID_Capital_Social", descending=[False, False, True, False, True, False, False], nulls_last=True)
          .unique(["company_id", "ID_Documento"], keep="first", maintain_order=True))
    return classes.join(qd.select(*ch, "pn_total"), on=ch, how="inner", maintain_order="left")


def documentos_de_letra_trocada(linhas):
    """marketdata (chave CLASSES_DAS_VERSOES_DO_RAD; 018139 e 016608): versões do FRE que escrevem as quantidades das classes de PN com as letras trocadas entre si (a da B na A e
    vice-versa), nos dados abertos ou no RAD. Para cada quantidade da companhia vista com duas letras, vale a letra da maioria dos documentos entregues até a entrega do
    documento julgado, ele incluído (nenhum documento posterior decide); sai o documento que a traz com outra e também tem a classe da maioria, com outra quantidade. A mudança
    de letra de verdade não sai: a classe antiga não está mais no documento (004081, PND para PNA). Empate não decide, nem a quantidade igual em duas classes do mesmo
    documento (010880). linhas: [(companhia, doc_id, entrega, classe, quantidade)]. Devolve {(companhia, doc_id)}."""
    docs = {}
    for (cid, doc, pub, cl, q) in linhas:
        if q and q > 1:
            docs.setdefault((cid, str(doc)), (pub, {}))[1][cl] = q
    votos = {}
    for (cid, _doc), (pub, cls) in docs.items():
        for cl, q in cls.items():
            if list(cls.values()).count(q) == 1:
                votos.setdefault((cid, q), []).append((pub, cl))

    def certa(cid, q, ate):
        n = {}
        for pub, cl in votos.get((cid, q), []):
            if pub <= ate:
                n[cl] = n.get(cl, 0) + 1
        ordem = sorted(n.values(), reverse=True)
        return max(n, key=n.get) if len(ordem) > 1 and ordem[0] > ordem[1] else None

    out = set()
    for (cid, doc), (pub, cls) in docs.items():
        for cl, q in cls.items():
            c = certa(cid, q, pub)
            if c is not None and c != cl and cls.get(c, q) != q:
                out.add((cid, doc))
    return out


def quadro_das_classes(quadros, certo=None):
    """marketdata (chave CLASSES_DAS_VERSOES_DO_RAD): (total de PN, {classe: quantidade}) de uma versão do RAD. É o primeiro de quadros, na ordem de
    classes_do_capital_emitido; com leitura curada (certo), o primeiro cuja soma das classes é o total certo. Sem nenhum, o primeiro, contra o total certo: não fecha e sai."""
    if certo is None:
        return quadros[0]
    return certo, next((cls for (_tot, cls) in quadros if cls and abs(sum(cls.values()) / certo - 1) <= 0.005), quadros[0][1])


def classes_das_versoes_do_rad(abertos, rad, fora=(), certos=()):
    """marketdata (chave CLASSES_DAS_VERSOES_DO_RAD; 002437 06 a 10/2026): os dados abertos da CVM guardam só a última versão do FRE de cada ano, e a divisão da PN em classes
    das versões anteriores ficava de fora: a linha usava a de um documento mais velho. Só para a companhia com mais de uma classe de PN nas duas fontes juntas; nas outras não
    há o que dividir. Nas duas fontes, a divisão vale quando a soma das classes é o total de PN do quadro (0,5%; o da leitura curada, se houver).
    Fica fora, com a causa: a soma que não fecha; o quadro provadamente errado (fora: {(companhia, doc_id)}, ou leitura curada, certos, que nenhum quadro fecha); as letras
    trocadas (documentos_de_letra_trocada); e a versão do RAD que já está nos dados abertos ou foi entregue no mesmo dia que outra (vale a dos dados abertos, depois a maior versão).
    abertos e rad: [(companhia, doc_id, versao, entrega, total de PN, {classe: quantidade})].
    Devolve (linhas aceitas do RAD, registro [(companhia, doc_id, versao, entrega, fonte, decisao)], {(companhia, doc_id)} dos dados abertos que saem)."""
    k = lambda x: (x[0], str(x[1]))
    fecha = lambda x: bool(x[4] and x[5]) and abs(sum(x[5].values()) / x[4] - 1) <= 0.005
    letras = {}
    for x in [*abertos, *(y for y in rad if fecha(y))]:
        letras.setdefault(x[0], set()).update(x[5])
    multi = {cid for cid, cl in letras.items() if len(cl) > 1}
    abertos, rad = ([x for x in fonte if x[0] in multi] for fonte in (abertos, rad))
    vale = lambda x: fecha(x) and k(x) not in fora
    docs = {k(x) for x in abertos if vale(x)}
    trocados = documentos_de_letra_trocada([(x[0], x[1], x[3], cl, q) for x in [*(y for y in abertos if vale(y)), *(y for y in rad if vale(y) and k(y) not in docs)]
                                            for cl, q in x[5].items()])

    def causa(x):
        if not x[5]:
            return "quadro_sem_classes"
        if k(x) in fora or (k(x) in certos and not fecha(x)):
            return "quadro_provado_errado"
        if not fecha(x):
            return "soma_das_classes_difere_do_total"
        return "letras_trocadas_entre_as_classes" if k(x) in trocados else None

    ordem = lambda x: (x[0], x[3], -x[2], str(x[1]))
    aceitas, reg, saem, dias = [], [], set(), set()
    for x in sorted(abertos, key=ordem):
        dec = causa(x)
        if dec is None:
            dias.add((x[0], x[3]))
        else:
            saem.add(k(x))
        reg.append((x[0], str(x[1]), x[2], x[3], "dados_abertos", dec or "incluido"))
    for x in sorted(rad, key=ordem):
        dec = "ja_nos_dados_abertos" if k(x) in docs else causa(x) or ("outra_versao_do_mesmo_dia" if (x[0], x[3]) in dias else None)
        if dec is None:
            dias.add((x[0], x[3]))
            aceitas += [(x[0], str(x[1]), x[2], x[3], cl, q) for cl, q in sorted(x[5].items())]
        reg.append((x[0], str(x[1]), x[2], x[3], "rad", dec or "incluido"))
    return aceitas, reg, saem


def _capital_fre_trecho(blobs, autorizado=False):
    """quadro 17.1 de um FRE do RAD (trechos): mesma escolha de fre_emitidas — prioridade integralizado > emitido > subscrito, depois a autorização mais recente.
    Formato antigo (até 2022, CapitalSocial.xml): CodigoTipoCapital 3 = integralizado, 1 = emitido, 2 = subscrito (4 = autorizado, fora). Formato novo:
    InformacoesCapitalSocial com TipoCapital por extenso. Devolve dict (tipo_capital, aprov, ON, PN, valor_capital) ou None."""
    import re as _re
    from datetime import date as _d
    cod = {"3": ("Capital Integralizado", 0), "1": ("Capital Emitido", 1), "2": ("Capital Subscrito", 2)}
    prior = PRIOR
    if autorizado:      # marketdata (decisão do pesquisador, cartão 14/12/2026 08:22 UTC): só o quadro do capital autorizado, para conferir contra outro documento
        cod, prior = {"4": ("Capital Autorizado", 3)}, {"Capital Autorizado": 3}
    lin = []
    for n, b in blobs:
        if n == "CapitalSocial.xml":
            for m in _re.finditer(rb"<CapitalSocial>(.*?)</CapitalSocial>", b, _re.S):
                g = lambda t: ((_re.search(rb"<" + t + rb">(.*?)</" + t + rb">", m.group(1)) or [None, b""])[1]).decode("utf-8", "replace")
                c = g(b"CodigoTipoCapital").strip()
                if c in cod:
                    dt = g(b"DataAutorizacaoCapital")[:10]
                    lin.append((cod[c][1], dt, cod[c][0], _num_br(g(b"QuantidadeAcoesOrdinarias")), _num_br(g(b"QuantidadeAcoesPreferenciais")), _num_br(g(b"ValorCapitalSocial")), True, _classes_do_bloco(m.group(1))))
        for bl in _re.finditer(rb"<InformacoesCapitalSocial>(.*?)</InformacoesCapitalSocial>", b, _re.S):
            corpo = bl.group(1)
            ini = [m.start() for m in _re.finditer(rb"<TipoCapital>", corpo)] + [len(corpo)]
            for a_, b_ in zip(ini[:-1], ini[1:]):
                reg_ = corpo[a_:b_]
                g = lambda tag: (lambda m_: m_.group(1).decode("utf-8", "replace").strip() if m_ else None)(
                    _re.search(rb"<" + tag + rb">(.*?)</" + tag + rb">", reg_, _re.S))
                t = g(b"TipoCapital")
                if t in prior:
                    d = g(b"DataAutorizacao") or ""
                    iso = f"{d[6:10]}-{d[3:5]}-{d[0:2]}" if len(d) == 10 else ""
                    lin.append((prior[t], iso, t, _num_br(g(b"QtdAcoesOrdinarias")), _num_br(g(b"QtdAcoesPreferenciais")), _num_br(g(b"ValorCapital")), False, _classes_do_bloco(reg_)))
    if not lin:
        return None
    # formato antigo (CapitalSocial.xml): autorização mais recente, depois o tipo (integralizado > emitido > subscrito): a ordem validada na amostra do RAD
    # (ler_amostra_rad.py, 07/12/2026). Formato novo: tipo, depois a autorização mais recente (a mesma de fre_emitidas nos dados abertos). Data vazia por último.
    desc = lambda s: "".join(chr(0x10FFFF - ord(ch)) for ch in s) if s else "\U0010FFFF"
    lin.sort(key=lambda x: (desc(x[1]), x[0]) if x[6] else (x[0], desc(x[1])))
    p, dt, t, on, pn, vc, _ant, cls = lin[0]
    try:
        aprov = _d.fromisoformat(dt) if dt and not dt.startswith("0001") else None
    except ValueError:
        aprov = None
    return {"tipo_capital": t, "aprov": aprov, "ON": on, "PN": pn, "valor_capital": vc, "classes": cls, "quadros": [(x[4], x[7]) for x in sorted(lin, key=lambda x: (desc(x[1]), x[0])) if x[7]] or [(pn, {})]}


_SO_A_EMISSAO = set()                # marketdata (chave FRE_SO_O_AUMENTO_PELO_17_1): (company_id, doc_id, versao) dos FRE cujo próprio quadro mostra que o 17.1 lido é só a emissão


def _quadro_so_da_emissao(lido, blocos, itens, movimentos):
    """marketdata (chave FRE_SO_O_AUMENTO_PELO_17_1): o quadro 17.1 escolhido traz só a emissão nova, e o próprio FRE prova: a quantidade é a de um item do 17.2
    (ou a soma dos itens deliberados depois do bloco mais antigo), e há no 17.1 um bloco autorizado antes, com total maior em mais de 5%, sem desdobramento,
    grupamento, bonificação nem redução com data depois dele. Um aumento não deixa o total menor do que era. Só o capital emitido ou subscrito: o integralizado
    com a quantidade do 17.2 era o total nos casos lidos (012319, 015369). lido: (autorização, ON, PN, tipo do capital); blocos: (autorização, ON, PN);
    itens: (data, ON, PN); movimentos: datas do 17.3 e do 17.4. Igualdade de cada espécie medida contra o total, a 0,5%."""
    ap, on, pn, tipo = lido
    if tipo == "Capital Integralizado":
        return False
    tot = (on or 0.0) + (pn or 0.0)
    if ap is None or tot <= 0:
        return False
    igual = lambda a, b: abs(a - (on or 0.0)) <= 0.005 * tot and abs(b - (pn or 0.0)) <= 0.005 * tot
    for (d0, o_, p_) in blocos:
        if d0 is None or d0 >= ap or (o_ or 0.0) + (p_ or 0.0) <= 1.05 * tot or any(m > d0 for m in movimentos if m is not None):
            continue
        it = [((a or 0.0), (b or 0.0)) for (d, a, b) in itens if d is not None and d0 < d <= ap]
        if it and (any(igual(a, b) for a, b in it) or igual(sum(a for a, _ in it), sum(b for _, b in it))):
            return True
    return False


def _quadros_17_trecho(blobs):
    """blocos do 17.1 (menos o capital autorizado), itens do 17.2 e datas de movimento do 17.3 e do 17.4 de um FRE do RAD no formato antigo (o novo não tem os três)."""
    import re as _re
    from datetime import date as _d

    def dia(t):
        try:
            x = _d.fromisoformat((t or "")[:10])
        except ValueError:
            return None
        return x if x.year > 1 else None
    corpo = {n: b for n, b in blobs}
    campo = lambda b, t: (lambda m: m.group(1).decode("utf-8", "replace").strip() if m else "")(_re.search(rb"<" + t + rb">([^<]*)</" + t + rb">", b))
    limpo = lambda b: _re.sub(rb"<FormularioReferencia>.*?</FormularioReferencia>", b"", b, flags=_re.S)
    blocos = [(dia(campo(b, b"DataAutorizacaoCapital")), _num_br(campo(b, b"QuantidadeAcoesOrdinarias")), _num_br(campo(b, b"QuantidadeAcoesPreferenciais")))
              for b in _re.findall(rb"<CapitalSocial>(.*?)</CapitalSocial>", corpo.get("CapitalSocial.xml", b""), _re.S) if campo(b, b"CodigoTipoCapital") in ("1", "2", "3")]
    itens = []
    for b in _re.findall(rb"<HistoricoAcrescimoCapitalEmissor>(.*?)</HistoricoAcrescimoCapitalEmissor>", corpo.get("AumentoCapitalEmissor.xml", b""), _re.S):
        b = limpo(b)
        itens.append((dia(campo(b, b"DataDeliberacao")) or dia(campo(b, b"DataEmissao")), _num_br(campo(b, b"QuantidadeAcaoOrdinaria")), _num_br(campo(b, b"QuantidadeAcaoPreferencial"))))
    mov = [e_["aprov_ev"] for e_ in _eventos_17_3_trecho(blobs) or []]
    mov += [dia(x.decode("utf-8", "replace")) for x in _re.findall(rb"<DataDeliberacao>([^<]*)</DataDeliberacao>", corpo.get("ReducaoCapitalEmissor.xml", b""))]
    return blocos, itens, mov


def _so_da_emissao_nos_dados_abertos(E, f):
    """as leituras de fre_capital escolhidas em fre_emitidas (f) que são só a emissão nova, pelos quadros 17.1 a 17.4 do mesmo documento nos dados abertos."""
    dia = lambda c: pl.col(c).str.to_date(strict=False)
    on, pn = num("Quantidade_Acoes_Ordinarias"), num("Quantidade_Acoes_Preferenciais")
    por = lambda t: {k[0]: [r[1:] for r in g.rows()] for k, g in t.group_by(["ID_Documento"], maintain_order=True)}
    bl = por(E.ler_v2("fre_capital").filter(pl.col("Tipo_Capital").is_in(list(PRIOR))).select("ID_Documento", dia("Data_Autorizacao_Aprovacao"), on, pn))
    it = por(E.ler_v2("fre_aumento").filter(pl.col("Tipo_Subscricao") != "Sem emissão de ações").select(
        "ID_Documento", pl.coalesce(dia("Data_Deliberacao"), dia("Data_Emissao")).alias("d"), on, pn))
    mv = por(pl.concat([E.ler_v2("fre_desdobramento").select("ID_Documento", dia("Data_Aprovacao").alias("d")), E.ler_v2("fre_reducao").select("ID_Documento", dia("Data_Reducao").alias("d"))]))
    return {(c, str(i), int(v)) for (c, i, v, ap, o_, p_, t_) in f.select("company_id", "ID_Documento", "Versao", "aprov", on, pn, "Tipo_Capital").rows()
            if _quadro_so_da_emissao((ap, o_, p_, t_), bl.get(i, []), it.get(i, []), [m[0] for m in mv.get(i, [])])}


def _eventos_17_3_trecho(blobs):
    """quadro 17.3 (desdobramentos, grupamentos e bonificações) de um FRE do RAD no formato antigo (DesdobramentoGrupamentoBonificacao.xml; o formato novo, FRE da
    Resolução CVM 59, não tem o quadro). Cada evento é um <HistoricoEventoSocietario>: data de aprovação e quantidades antes e depois por espécie, inteiros sem
    separador. Devolve a lista de eventos (vazia se o quadro está vazio) ou None se o documento não tem o arquivo."""
    import re as _re
    from datetime import date as _d
    corpo = next((b for n, b in blobs if n == "DesdobramentoGrupamentoBonificacao.xml"), None)
    if corpo is None:
        return None
    evs = []
    for m in _re.finditer(rb"<HistoricoEventoSocietario>(.*?)</HistoricoEventoSocietario>", corpo, _re.S):
        b = m.group(1).split(b"</FormularioReferencia>")[-1]
        g = lambda t: (lambda m_: m_.group(1).decode("utf-8", "replace").strip() if m_ else "")(_re.search(rb"<" + t + rb">(.*?)</" + t + rb">", b, _re.S))
        q = lambda t: float(g(t)) if g(t) else None
        try:
            ap = _d.fromisoformat(g(b"DataAprovacao")[:10])
        except ValueError:
            continue
        if ap.year <= 1:
            continue
        evs.append({"aprov_ev": ap, "ON_a": q(b"QuantidadeAcaoOrdinariaAntesAprovacao"), "PN_a": q(b"QuantidadeAcaoPreferencialAntesAprovacao"),
                    "ON_d": q(b"QuantidadeAcaoOrdinariaDepoisAprovacao"), "PN_d": q(b"QuantidadeAcaoPreferencialDepoisAprovacao")})
    return evs


def _total_implicito_trecho(blobs):
    """total de ações implícito na distribuição de capital de um FRE do RAD (ações em circulação / percentual em circulação), a mesma conta de fre_emitidas sobre
    fre_distribuicao. Formato antigo (DistribuicaoCapitalSocial.xml, ponto decimal): QuantidadeTotalAcoes e PercentualTotalAcoes na raiz. Formato novo
    (DistribuicaoCapital_<n>, formato brasileiro): QtdTotalAcoes e PercentualTotalAcoes dentro de AcoesCirculacao. None sem o dado ou com percentual zero."""
    import re as _re
    for n, b in blobs:
        if n == "DistribuicaoCapitalSocial.xml":
            conv = lambda t: float(t) if t else None
            qt, pc = b"QuantidadeTotalAcoes", b"PercentualTotalAcoes"
        elif n.startswith("DistribuicaoCapital_"):
            m = _re.search(rb"<AcoesCirculacao>(.*?)</AcoesCirculacao>", b, _re.S)
            if m is None:
                continue
            b, conv = m.group(1), _num_br
            qt, pc = b"QtdTotalAcoes", b"PercentualTotalAcoes"
        else:
            continue
        g = lambda t: (lambda m_: m_.group(1).decode("utf-8", "replace").strip() if m_ else "")(_re.search(rb"<" + t + rb">(.*?)</" + t + rb">", b, _re.S))
        try:
            q, p = conv(g(qt)), conv(g(pc))
        except ValueError:
            return None
        return q / (p / 100) if q and p else None
    return None


def _tesouraria_fre_trecho(blobs, entrega, com_marca=False):
    """fase E, E5h (TESOURARIA_POSICAO_MAIS_RECENTE): a movimentação dos valores mobiliários mantidos em tesouraria de um FRE do RAD (trecho
    MovimentacaoValoresMobiliariosMantidosTesouraria.xml): só ações (CodigoValorMobiliario 1), espécie 1 = ON e 2 = PN, saldo final por exercício. Referência como em
    tesouraria_fre: min(fim do exercício, entrega), porque no exercício em curso o saldo final é o da entrega. As classes da mesma espécie somam. Movimentações em cadeia
    da mesma classe (FRE 8358 da 017655, 3.070.731 -> 3.036.149 -> 3.020.880) e blocos repetidos não somam (_saldos_sem_elos; E5i item 1, E5j).
    Devolve {(espécie, referência): quantidade}; com_marca: {(espécie, referência): (quantidade, posição sem data no XML)}."""
    import re as _re
    from datetime import date as _d
    lidos = []
    for n, b in blobs:
        if "MovimentacaoValoresMobiliariosMantidosTesouraria" not in n:
            continue
        for bl in _re.split(rb"<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>", b)[1:]:
            g = lambda tag: (lambda m_: m_.group(1).decode("utf-8", "replace").strip() if m_ else None)(_re.search(rb"<" + tag + rb">([^<]*)<", bl))
            if g(b"CodigoValorMobiliario") != "1" or g(b"CodigoEspecieAcao") not in ("1", "2"):
                continue
            q, fim = _num_br(g(b"QuantidadeFisicaSaldoFinal")), (g(b"DataFimExercicioSocial") or "")[:10]
            if q is None or len(fim) != 10:
                continue
            lidos.append(("ON" if g(b"CodigoEspecieAcao") == "1" else "PN", None if fim < "1900" else _d.fromisoformat(fim),
                          (g(b"CodigoClasseAcaoPreferencial"), _num_br(g(b"QuantidadeFisicaSaldoInicial")), q)))
    # exercício em curso sem data no XML (0001-01-01; E5k/E5l: 58 posições, saldo inicial = final do último exercício datado): referência = fim do exercício em curso
    # (último exercício datado do documento + 1 ano) ou a entrega, a menor; a posição datada da mesma referência vence (FRE que repete um saldo antigo: 020931)
    datados = [f for _e, f, _b in lidos if f is not None]
    u = max(datados) if datados else None
    em_curso = entrega if u is None else min(entrega, u.replace(year=u.year + 1, day=28) if (u.month, u.day) == (2, 29) else u.replace(year=u.year + 1))
    blocos = {}
    for esp, fim, bl in lidos:
        if fim is not None:
            blocos.setdefault((esp, min(fim, entrega)), []).append(bl)
    datadas = set(blocos)
    for esp, fim, bl in lidos:
        if fim is None and (esp, em_curso) not in datadas:
            blocos.setdefault((esp, em_curso), []).append(bl)
    out = {k: sum(bs[i][2] for i in _saldos_sem_elos(bs)) for k, bs in blocos.items()}
    return {k: (q, k not in datadas) for k, q in out.items()} if com_marca else out


def _saldos_sem_elos(bs):
    """fase E, E5i/E5j: blocos (classe, saldo inicial, saldo final) da mesma espécie e exercício de um FRE. Bloco repetido igual conta uma vez; bloco cujo saldo final é o
    saldo inicial de outro bloco da mesma classe é um elo de uma cadeia de movimentações (em qualquer ordem no documento: 017655 na ordem, 020974 na ordem inversa) e não
    conta; classes diferentes somam. Se todos os blocos de uma classe parecem elos (ciclo), vale o último. Devolve os índices dos blocos que contam."""
    vistos, uni = set(), []
    for i, b in enumerate(bs):
        if b not in vistos:
            vistos.add(b)
            uni.append(i)
    fica = [i for i in uni if not any(j != i and bs[j][0] == bs[i][0] and bs[j][1] is not None and bs[j][1] == bs[i][2] for j in uni)]
    for cl in {bs[i][0] for i in uni} - {bs[i][0] for i in fica}:
        fica.append(max(i for i in uni if bs[i][0] == cl))
    return sorted(fica)


def _tesouraria_fre_para_leitura(tes_fre, emit, itr, ev, tol=0.005, janela_emitidas=120):
    """fase E, E5i/E5j (TESOURARIA_POSICAO_MAIS_RECENTE; cartões do pesquisador de 15/12/2026, "FRE contraditório vai para leitura", e de 20/12/2026, tesouraria impossível):
    posições de tesouraria do FRE (dados abertos ou versão do RAD) que não podem ser usadas sem leitura, com a causa e a data desde a qual a causa é conhecida
    (leitura_desde). A posição continua na entrada; o e04, quando a escolhe para uma linha com data de informação >= leitura_desde, deixa a espécie indeterminada (valor NA,
    com a causa), em vez de cair para outra posição ou para tesouraria zero.
      * fre_contraditorio_entre_versoes: duas versões do mesmo FRE (companhia, espécie, exercício e ano do FRE) com quantidades que nenhuma base explica: a razão entre elas não
        é o fator dos eventos entre a referência e as entregas (tol), e a diferença passa de tol das emitidas da espécie no FRE. Conhecida na entrega da segunda versão;
      * tesouraria_negativa;
      * tesouraria_alcanca_as_emitidas: positiva e >= (1 - tol) das ações emitidas da espécie no mesmo FRE E no documento de referência mais próxima da posição, até
        janela_emitidas dias antes (entregue até o FRE; espécie ausente num documento conta zero; sem documento na janela, vale só o mesmo FRE);
      * tesouraria_em_especie_sem_acoes: positiva em espécie sem ação emitida no FRE nem no documento da data: só registrada (o e04 não deixa a espécie indeterminada,
        porque a tesouraria dessa espécie não entra no valor);
      * mesmo_saldo_na_outra_especie: o ITR/DFP da mesma data põe a mesma quantidade (tol) na outra espécie e não põe tesouraria positiva nesta.
    Devolve a lista (colunas de tes_fre + causa_leitura, leitura_desde, emitidas_no_fre, emitidas_na_data, tesouraria_outra_especie_itr)."""
    cum = _cum_eventos(ev)
    datas_ev = {}
    for (cid, esp), g in ev.group_by(["company_id", "especie"]):
        datas_ev[(cid, esp)] = sorted(g["data_ex"].to_list())
    linhas = tes_fre.with_row_index("_i").to_dicts()
    causa, desde = {}, {}

    def marca(r, c, d):
        if r["_i"] not in causa:
            causa[r["_i"]], desde[r["_i"]] = c, d

    def bases(r):
        ch = (r["company_id"], r["especie"])
        return [r["data_ref"]] + [t for t in datas_ev.get(ch, []) if r["data_pub"] is not None and r["data_ref"] < t <= r["data_pub"]]

    # emitidas no mesmo FRE e no documento mais próximo da posição (na janela, entregue até o FRE)
    em = emit.filter(~pl.col("descartado_por_inconsistencia").fill_null(False)) if "descartado_por_inconsistencia" in emit.columns else emit
    em = em.filter(pl.col("emitidas").is_not_null()).select("company_id", "especie", "tipo_doc", "doc_id", "data_ref", "data_pub", "emitidas")
    no_fre, por_doc = {}, {}
    for r in em.iter_rows(named=True):
        if r["tipo_doc"] == "FRE":
            k = (r["company_id"], str(r["doc_id"]))
            no_fre.setdefault(k, {}).setdefault(r["especie"], 0.0)
            no_fre[k][r["especie"]] = max(no_fre[k][r["especie"]], r["emitidas"])
        k = (r["company_id"], str(r["doc_id"]), r["data_ref"], r["data_pub"])
        por_doc.setdefault(k, {}).setdefault(r["especie"], 0.0)
        por_doc[k][r["especie"]] = max(por_doc[k][r["especie"]], r["emitidas"])
    docs_cia = {}
    for (cid, did, ref, pub), v in por_doc.items():
        docs_cia.setdefault(cid, []).append((ref, pub, v))
    itr_t, itr_pub = {}, {}
    cols_itr = ["company_id", "especie", "data_ref", "tesouraria"] + (["data_pub"] if "data_pub" in itr.columns else [])
    for r in itr.filter(pl.col("tesouraria").is_not_null()).select(cols_itr).iter_rows(named=True):
        k = (r["company_id"], r["especie"], r["data_ref"])
        itr_t[k] = max(itr_t.get(k, r["tesouraria"]), r["tesouraria"])
        if r.get("data_pub") is not None:
            itr_pub[k] = min(itr_pub.get(k, r["data_pub"]), r["data_pub"])
    extra = {}
    for r in linhas:
        nf = no_fre.get((r["company_id"], str(r["doc_id"])))
        e_fre = None if nf is None else nf.get(r["especie"], 0.0)
        e_ref = None
        if r["data_ref"] is not None:
            vs = [(ref, v.get(r["especie"], 0.0)) for ref, pub, v in docs_cia.get(r["company_id"], [])
                  if ref is not None and 0 <= (r["data_ref"] - ref).days <= janela_emitidas and (pub is None or r["data_pub"] is None or pub <= r["data_pub"])]
            if vs:
                rmax = max(x[0] for x in vs)
                e_ref = max(x[1] for x in vs if x[0] == rmax)
        extra[r["_i"]] = (e_fre, e_ref, itr_t.get((r["company_id"], "PN" if r["especie"] == "ON" else "ON", r["data_ref"])))

    def sem_acoes(r):
        e_fre, e_ref, _o = extra[r["_i"]]
        return e_fre == 0 and not e_ref

    def explicam(x, y):
        qx, qy = x["tesouraria"], y["tesouraria"]
        emits = [e for e in (extra[x["_i"]][0], extra[y["_i"]][0]) if e]
        if qx == qy or (emits and abs(qx - qy) <= tol * max(emits)):        # diferença imaterial: até tol das emitidas da espécie no FRE (020494, 800 ações)
            return True
        if not qx or not qy or qx < 0 or qy < 0:
            return abs(qx - qy) <= tol * max(abs(qx), abs(qy))
        ch = (x["company_id"], x["especie"])
        return any(abs(math.log(qy / qx) - (cum(ch, ty) - cum(ch, tx))) <= tol for tx in bases(x) for ty in bases(y))
    # 1. versões contraditórias do mesmo FRE
    grupos = {}
    for r in linhas:
        if r["tesouraria"] is not None and r["data_ref"] is not None:
            grupos.setdefault((r["company_id"], r["especie"], r["data_ref"], r["ano_fre"]), []).append(r)
    contra = {}
    for g in grupos.values():
        for ix, x in enumerate(g):
            for y in g[ix + 1:]:
                if x["doc_id"] != y["doc_id"] and not explicam(x, y):
                    d = max(x["data_pub"], y["data_pub"])
                    for z in (x, y):
                        contra[z["_i"]] = min(contra.get(z["_i"], d), d)
    for r in linhas:
        q = r["tesouraria"]
        if q is not None and q > 0 and sem_acoes(r):
            # espécie sem ação emitida documentada: a tesouraria não entra no valor; só registra (não deixa a espécie indeterminada)
            marca(r, "tesouraria_em_especie_sem_acoes", r["data_pub"])
        if r["_i"] in contra:
            marca(r, "fre_contraditorio_entre_versoes", contra[r["_i"]])
        if q is None:
            continue
        e_fre, e_ref, outra = extra[r["_i"]]
        if q < 0:
            marca(r, "tesouraria_negativa", r["data_pub"])
        elif q > 0 and e_fre is not None and q >= (1 - tol) * e_fre and (e_ref is None or q >= (1 - tol) * e_ref):
            marca(r, "tesouraria_alcanca_as_emitidas", r["data_pub"])
        elif q > 0 and outra is not None and abs(outra - q) <= tol * q and not (itr_t.get((r["company_id"], r["especie"], r["data_ref"])) or 0) > 0:
            # revisão do PR 114 (B1): conhecida quando os dois documentos estão entregues
            k_o = (r["company_id"], "PN" if r["especie"] == "ON" else "ON", r["data_ref"])
            marca(r, "mesmo_saldo_na_outra_especie", max(r["data_pub"], itr_pub.get(k_o, r["data_pub"])))
    sch = {**tes_fre.schema, "causa_leitura": pl.String, "leitura_desde": pl.Date, "emitidas_no_fre": pl.Float64, "emitidas_na_data": pl.Float64,
           "tesouraria_outra_especie_itr": pl.Float64}
    out = [{**{c: r[c] for c in tes_fre.columns}, "causa_leitura": causa[r["_i"]], "leitura_desde": desde[r["_i"]], "emitidas_no_fre": extra.get(r["_i"], (None,) * 3)[0],
            "emitidas_na_data": extra.get(r["_i"], (None,) * 3)[1], "tesouraria_outra_especie_itr": extra.get(r["_i"], (None,) * 3)[2]} for r in linhas if r["_i"] in causa]
    return pl.DataFrame(out, schema=sch)


def _versoes_rad(E):
    """v2.25 (d, mecanismo A; cartão do pesquisador de 07/12/2026, 18:22 UTC): para cada FRE/ITR/DFP cuja versão vigente na data não está nos dados abertos (a CVM guarda só a
    última versão), a versão vigente vem do RAD, baixada e guardada só como trechos (C:/motor_execucoes/fre_versoes_rad_20261207/trechos), com o sha256 de cada trecho
    conferido contra trechos.csv. A lista dos documentos (fontes/recuperacoes_v225/rad_versoes/lista.csv) vem da medição dos mecanismos. Se algum documento da lista não tem
    trecho conferido (não baixado, sha256 diferente, versão do pacote diferente da lista), a rodada PARA com a lista do que falta: não cai para o comportamento anterior.
    Documento com trecho completo mas sem quadro de capital emitido (formato antigo só com o capital autorizado) fica fora, registrado com a causa.
    A variante sem coleta ENET não lê o RAD (é coleta, como a D53). Devolve (fre_rad, itr_rad, registro)."""
    import hashlib as _h
    import json as _j
    import comum as _cm
    if "r" in _RAD_CACHE:
        return _RAD_CACHE["r"]
    sch_f = {"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_ref": pl.Date, "data_pub": pl.Date,
             "emitidas": pl.Float64, "tipo_capital": pl.String, "ano_fre": pl.Int32, "aprov": pl.Date, "valor_capital": pl.Float64}
    sch_i = {"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_ref": pl.Date, "data_pub": pl.Date,
             "pub_primeira": pl.Date, "versao_maxima": pl.Int64, "n_versoes_indice": pl.UInt32, "emitidas": pl.Float64, "tesouraria": pl.Float64}
    sch_t = {"company_id": pl.String, "especie": pl.String, "data_ref": pl.Date, "ano_fre": pl.Int32, "tesouraria": pl.Float64, "data_pub": pl.Date, "doc_id": pl.String,
             "versao": pl.Int64, "tipo_doc": pl.String, "sem_data": pl.Boolean}
    sch_r = {"id_rad": pl.String, "decisao": pl.String, "confirmado_por": pl.String, "confirmacao_data": pl.Date, "confirmacao_ON": pl.Float64,
             "confirmacao_PN": pl.Float64, "confirmacao_dias": pl.Int64, "confirmacao_posterior": pl.Boolean}
    vazio = (pl.DataFrame(schema=sch_f), pl.DataFrame(schema=sch_i), pl.DataFrame(schema=sch_r), pl.DataFrame(schema=sch_t))
    if not _cm.VERSOES_RAD or _cm.CRITERIO == "retrospectiva_sem_coleta_enet" or (_cm.CRITERIO != "contemporanea" and not _cm.RAD_NA_PRINCIPAL):
        # marketdata: chave VERSOES_RAD desligada = 2.24 (sem as versões do RAD)
        # v2.25 (revisão, item 1): RAD_NA_PRINCIPAL = False: as versões do RAD só entram na contemporânea até a decisão do pesquisador
        _RAD_CACHE["r"] = vazio
        _RAD_CACHE["autorizados"], _RAD_CACHE["classes"] = [], []
        _RAD_CACHE["dsd"], _RAD_CACHE["com_173"], _RAD_CACHE["ruins"] = [], set(), []
        return vazio
    import io as _io
    if not _cm.RAD_CONFERENCIA.exists():
        raise SystemExit(f"v2.25 (d): {_cm.RAD_CONFERENCIA} não existe (coleta do RAD não fechada). A rodada para.")
    conf = _j.loads(E.ler_bytes(_cm.RAD_CONFERENCIA))
    lb = E.ler_bytes(_cm.RAD_LISTA)
    lista = pl.read_csv(_io.BytesIO(lb), infer_schema_length=0)
    if _h.sha256(lb).hexdigest() != conf["lista_sha256"] or lista.height != int(conf["lista_linhas"]):
        raise SystemExit(f"v2.25 (d): lista do RAD difere da conferida na coleta (sha256/linhas: {lista.height} x {conf['lista_linhas']}). A rodada para.")
    idx = _cm.RAD_VERSOES / "trechos.csv"
    tb = E.ler_bytes(idx) if idx.exists() else b""
    if _h.sha256(tb).hexdigest() != conf["trechos_csv_sha256"]:
        raise SystemExit(f"v2.25 (d): {idx} difere do sha256 gravado no fim da coleta. A rodada para.")
    sq = _cm.RAD_SEM_QUADRO_CONFERIDOS
    sem_quadro_ok = set(pl.read_csv(_io.BytesIO(E.ler_bytes(sq)), infer_schema_length=0)["id_rad"].to_list()) if sq.exists() else set()
    so_autorizado = set()
    if sq.exists():
        _sq0 = pl.read_csv(_io.BytesIO(E.ler_bytes(sq)), infer_schema_length=0)
        if "causa" in _sq0.columns:
            so_autorizado = set(_sq0.filter(pl.col("causa").str.starts_with("so_capital_autorizado:"))["id_rad"].to_list())
    tre = pl.read_csv(_io.BytesIO(tb), infer_schema_length=0) if tb else pl.DataFrame(schema={c: pl.String for c in ("id_rad", "versao_confere", "bytes_identicos", "erro", "trechos_sha256", "conferencia")})
    tre = tre.unique("id_rad", keep="last")
    ok = tre.filter(pl.col("bytes_identicos") == "True", pl.col("versao_confere") == "True", pl.col("erro").fill_null("") == "")
    falta = lista.join(ok.select("id_rad"), on="id_rad", how="anti")
    # marketdata (fechamento da coleta do RAD, 14/12/2026): documento que o próprio RAD não entrega (página com erro, arquivo vazio), conferido à mão e listado
    # em sem_quadro_conferidos.csv com a causa documento_quebrado_no_rad, fica fora com a causa; qualquer outro que falte ainda para a rodada
    quebrados = set()
    if sq.exists():
        _sq = pl.read_csv(_io.BytesIO(E.ler_bytes(sq)), infer_schema_length=0)
        if "causa" in _sq.columns:
            quebrados = set(_sq.filter(pl.col("causa").str.starts_with("documento_quebrado_no_rad"))["id_rad"].to_list())
    fora_quebrados = falta.filter(pl.col("id_rad").is_in(sorted(quebrados)))
    falta = falta.filter(~pl.col("id_rad").is_in(sorted(quebrados)))
    if falta.height:
        destino = _cm.LOGS / "rad_versoes_faltantes.csv"
        falta.join(tre.select("id_rad", "conferencia", "versao_confere", "bytes_identicos", "erro"), on="id_rad", how="left").write_csv(destino)
        raise SystemExit(f"v2.25 (d): {falta.height} de {lista.height} documentos da lista do RAD sem trecho conferido; lista em {destino}. A rodada para (não usa o comportamento antigo).")
    sha = {r["id_rad"]: _j.loads(r["trechos_sha256"]) for r in ok.iter_rows(named=True)}
    rf, ri, reg, parar, autorizados, rt = [], [], [], [], [], []
    dsd_rad, com_173, ruins_rad, cls_rad = [], set(), [], []
    reg += [{"id_rad": i, "decisao": "documento_quebrado_no_rad (conferido em sem_quadro_conferidos.csv): fica fora"} for i in sorted(fora_quebrados["id_rad"].to_list())]
    for r in lista.join(fora_quebrados.select("id_rad"), on="id_rad", how="anti").sort("tipo_doc", "company_id", "data_entrega", "id_rad").iter_rows(named=True):
        d = _cm.RAD_VERSOES / "trechos" / r["id_rad"]
        blobs = []
        for nome, h in sorted(sha[r["id_rad"]].items()):
            b = (d / nome).read_bytes()
            if _h.sha256(b).hexdigest() != h:
                raise SystemExit(f"v2.25 (d): sha256 do trecho {d / nome} difere de trechos.csv; a rodada para.")
            blobs.append((nome.split("__")[-1], b))
        entrega = __import__("datetime").date.fromisoformat(r["data_entrega"][:10])
        if r["tipo_doc"] == "FRE":
            if _cm.TESOURARIA_POSICAO_MAIS_RECENTE:
                for (esp, ref), (q, sd) in sorted(_tesouraria_fre_trecho(blobs, entrega, com_marca=True).items()):
                    rt.append({"company_id": r["company_id"], "especie": esp, "data_ref": ref, "ano_fre": int(r["ano_fre"]) if r["ano_fre"] else None, "tesouraria": q,
                               "data_pub": entrega, "doc_id": r["id_rad"], "versao": int(r["versao"]), "tipo_doc": "FRE_tesouraria", "sem_data": sd})
            c = _capital_fre_trecho(blobs)
            if (c is None or c["ON"] is None) and r["id_rad"] in so_autorizado:
                ca = _capital_fre_trecho(blobs, autorizado=True)
                if ca is not None and ca["ON"] is not None:
                    autorizados.append((r, entrega, ca))
                    cls_rad.append((r["company_id"], str(r["id_rad"]), int(r["versao"]), entrega, ca["quadros"], True))
                    continue
            if c is None or c["ON"] is None:
                # v2.25 (revisão, item 3): só fica fora se conferido à mão (sem_quadro_conferidos.csv); senão a rodada para com a lista
                if r["id_rad"] in sem_quadro_ok:
                    reg.append({"id_rad": r["id_rad"], "decisao": "sem_quadro_de_capital_emitido (conferido em sem_quadro_conferidos.csv): fica fora"})
                else:
                    parar.append({"id_rad": r["id_rad"], "tipo_doc": "FRE", "causa": "sem_quadro_de_capital_emitido", "detalhe": ""})
                continue
            if _cm.FRE_SO_O_AUMENTO_PELO_17_1 and _quadro_so_da_emissao((c["aprov"], c["ON"], c["PN"], c["tipo_capital"]), *_quadros_17_trecho(blobs)):
                _SO_A_EMISSAO.add((r["company_id"], str(r["id_rad"]), int(r["versao"])))
            if _cm.C6_17_3_DO_RAD or _cm.VIZINHO_COM_QUADRO_DESATUALIZADO or _cm.DISTRIBUICAO_NO_RAD:
                ev3 = _eventos_17_3_trecho(blobs)
                if ev3 is not None:
                    com_173.add((r["company_id"], r["id_rad"], int(r["versao"])))
                    dsd_rad += [{"company_id": r["company_id"], "doc_id": r["id_rad"], "versao": int(r["versao"]), **e3} for e3 in ev3]
            if _cm.DISTRIBUICAO_NO_RAD:
                # marketdata (leitura da 016993, chave DISTRIBUICAO_NO_RAD): o mesmo teste de fre_emitidas (total do 17.1 contra o total implícito na distribuição
                # de capital do próprio FRE, |ln| > 2) também nas versões do RAD; aqui só a candidata, decidida em _distribuicao_confirmada contra os ITR/DFP
                ti, tot = _total_implicito_trecho(blobs), (c["ON"] or 0.0) + (c["PN"] or 0.0)
                if ti and tot > 0 and abs(math.log(tot / ti)) > 2:
                    ruins_rad.append({"company_id": r["company_id"], "ano_fre": r["ano_fre"], "ID_Documento": r["id_rad"], "Versao": str(r["versao"]), "entrega": entrega,
                                      "Quantidade_Total_Acoes": tot, "total_implicito": ti, "dif_log_distribuicao": math.log(tot / ti),
                                      "ON": c["ON"], "PN": c["PN"]})
            cls_rad.append((r["company_id"], str(r["id_rad"]), int(r["versao"]), entrega, c["quadros"], False))
            for esp in ("ON", "PN"):
                rf.append({"company_id": r["company_id"], "especie": esp, "tipo_doc": "FRE", "doc_id": r["id_rad"], "versao": int(r["versao"]), "data_ref": entrega,
                           "data_pub": entrega, "emitidas": c[esp], "tipo_capital": c["tipo_capital"], "ano_fre": int(r["ano_fre"]) if r["ano_fre"] else None,
                           "aprov": c["aprov"], "valor_capital": c["valor_capital"]})
            reg.append({"id_rad": r["id_rad"], "decisao": "incluido"})
        else:
            x = _capital_de_xml(blobs)
            on, pn = x.get("QuantidadeAcaoOrdinariaCapitalIntegralizado"), x.get("QuantidadeAcaoPreferencialCapitalIntegralizado")
            if on is None and pn is None:
                if r["id_rad"] in sem_quadro_ok:
                    reg.append({"id_rad": r["id_rad"], "decisao": "sem_composicao_do_capital (conferido em sem_quadro_conferidos.csv): fica fora"})
                else:
                    parar.append({"id_rad": r["id_rad"], "tipo_doc": r["tipo_doc"], "causa": "sem_composicao_do_capital", "detalhe": ""})
                continue
            if x.get("data_ref") not in (None, r["data_referencia"][:10]):
                # v2.25 (revisão, item 3): referência do XML diferente da lista = documento que falta (a rodada para)
                parar.append({"id_rad": r["id_rad"], "tipo_doc": r["tipo_doc"], "causa": "referencia_do_xml_difere_da_lista",
                              "detalhe": f"xml {x.get('data_ref')} x lista {r['data_referencia'][:10]}"})
                continue
            ref = __import__("datetime").date.fromisoformat(r["data_referencia"][:10])
            for esp, q, t in (("ON", on, x.get("QuantidadeAcaoOrdinariaTesouraria")), ("PN", pn, x.get("QuantidadeAcaoPreferencialTesouraria"))):
                ri.append({"company_id": r["company_id"], "especie": esp, "tipo_doc": r["tipo_doc"], "doc_id": r["id_rad"], "versao": int(r["versao"]), "data_ref": ref,
                           "data_pub": entrega, "pub_primeira": None, "versao_maxima": int(r["versao_maxima"]) if r["versao_maxima"] else None, "n_versoes_indice": None,
                           "emitidas": q, "tesouraria": t})
            reg.append({"id_rad": r["id_rad"], "decisao": "incluido"})
    if parar:
        destino = _cm.LOGS / "rad_versoes_sem_quadro_ou_referencia.csv"
        pl.DataFrame(parar, schema={"id_rad": pl.String, "tipo_doc": pl.String, "causa": pl.String, "detalhe": pl.String}).sort("id_rad").write_csv(destino)
        raise SystemExit(f"v2.25 (d): {len(parar)} documentos da lista do RAD sem quadro de capital (não conferidos) ou com referência diferente; lista em {destino}. "
                         "A rodada para.")
    out = (pl.DataFrame(rf, schema=sch_f), pl.DataFrame(ri, schema=sch_i), pl.DataFrame(reg, schema=sch_r), pl.DataFrame(rt, schema=sch_t))
    _RAD_CACHE["r"] = out
    _RAD_CACHE["dsd"], _RAD_CACHE["com_173"], _RAD_CACHE["ruins"] = dsd_rad, com_173, ruins_rad
    _RAD_CACHE["classes"] = cls_rad
    _RAD_CACHE["autorizados"] = autorizados      # decididos em _confirmar_autorizados, contra os documentos que a cadeia usa
    return out


def _itr_completo(E):
    """Os ITR/DFP que a cadeia usa (dados abertos, versões do RAD e arquivados/coletados no ENET), uma vez por rodada: (itr, reg_arq)."""
    if "itr" not in _RAD_CACHE:
        itr = itr_dfp(E)
        # v2.11 (T2.1): ITR/DFP arquivados ausentes dos dados abertos
        ja_ref = {(r["company_id"], r["tipo_doc"], r["data_ref"]) for r in itr.select("company_id", "tipo_doc", "data_ref").unique().iter_rows(named=True)}
        ja = set(itr["doc_id"].unique().to_list())                       # v2.12 (A3): identidade documental
        arqv, reg_arq = itr_dfp_arquivados(E, ja, ja_ref)
        _RAD_CACHE["itr"] = (pl.concat([itr, arqv.select(itr.columns).cast(itr.schema)], how="vertical_relaxed"), reg_arq)
    return _RAD_CACHE["itr"]


def _documentos_curados():
    """marketdata: {(company_id, doc_id)} das leituras e dos descartes curados das emitidas (o descarte só da tesouraria não diz nada do quadro de capital)."""
    import csv as _csv
    import comum as _cm_cur
    out = set()
    for arq in (_cm_cur.LEITURAS_CURADAS, _cm_cur.DESCARTES_CURADOS):
        if arq is not None:
            with open(arq, encoding="utf-8-sig", newline="") as f:
                out |= {(r["company_id"], r["doc_id"]) for r in _csv.DictReader(f) if "emitidas" in (r.get("campos") or "emitidas").split(";")}
    return out


def _distribuicao_confirmada(itr_docs):
    """marketdata (prova _r27a do PR 128 e revisão, chave DISTRIBUICAO_NO_RAD): a versão do FRE do RAD cujo total do quadro 17.1 difere do total implícito na
    distribuição de capital do próprio FRE (|ln| > 2) só sai quando um balanço da companhia confirma a distribuição. Os balanços são o ITR/DFP mais próximo
    antes e o mais próximo depois da entrega do FRE (pela referência, a qualquer distância), cada espécie levada até a entrega pelos eventos do razão. Sai
    quando um deles bate com o total implícito a 5% e nenhum bate com o total do quadro a 5%; senão a versão fica, com a causa no registro do RAD. O balanço
    que bate depois de multiplicado ou dividido por mil é o mesmo número em outra escala (ITR em milhares; 016993, 020370), como na N1 do PR 103; a escala
    de cada balanço é a primeira que bate com um dos dois lados, na ordem 1, 1.000, 1/1.000 (sem isso, quadro e distribuição a mil vezes um do outro
    seriam os dois confirmados). A versão cujo total do quadro é o de DEPOIS de um evento do próprio 17.3 aprovado até a entrega (0,2% ou 1.000 ações)
    fica: o quadro já está na base nova e a C6 o leva à base certa (011258 FRE 3744: quadro já depois do grupamento de 10.000:1, distribuição de antes).
    O total igual ao de ANTES de um evento do próprio 17.3 não protege (016993: quadro de 1998/1999, de antes do grupamento de 1.000:1 de 2007). Sem a confirmação, o teste tirava 393 versões e piorava 189 linhas (011258: quadro certo, distribuição de antes do grupamento). Devolve o conjunto
    (company_id, id_rad, versao) que sai e deixa em _RAD_CACHE["ruins"] só os que saem."""
    import bisect
    import comum as _cm_dist
    cand = _RAD_CACHE.get("ruins") or []
    if not cand:
        return set()
    cum = {}
    for (cid, esp), lst in (_EV_D225 or {}).items():
        ds, acc, cs = [], 0.0, []
        for dx, rz in sorted(lst):
            if rz and rz > 0:
                acc += math.log(rz)
                ds.append(dx)
                cs.append(acc)
        cum[(cid, esp)] = (ds, cs)

    def c_em(cid, esp, d):
        ds, cs = cum.get((cid, esp), ([], []))
        k = bisect.bisect_right(ds, d)
        return cs[k - 1] if k else 0.0
    docs, pub_ = {}, {}
    for r_ in itr_docs.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"]), pl.col("emitidas").is_not_null(), pl.col("emitidas") >= 0).iter_rows(named=True):
        k_ = (r_["data_ref"], r_["tipo_doc"], str(r_["doc_id"]), r_["versao"])
        docs.setdefault(r_["company_id"], {}).setdefault(k_, []).append((r_["especie"], r_["emitidas"]))
        if r_.get("data_pub") is not None:
            pub_[(r_["company_id"], k_)] = min(r_["data_pub"], pub_.get((r_["company_id"], k_), r_["data_pub"]))
    exp173 = {}
    for e_ in _RAD_CACHE.get("dsd") or []:
        t_ = (e_["ON_d"] or 0.0) + (e_["PN_d"] or 0.0)
        if t_ > 0:
            exp173.setdefault((e_["company_id"], str(e_["doc_id"]), int(e_["versao"])), []).append((t_, e_["aprov_ev"]))

    def lado(t, ti, tq):
        for f_ in (1.0, 1000.0, 0.001):
            d_, q_ = abs(math.log(t * f_ / ti)) <= 0.05, abs(math.log(t * f_ / tq)) <= 0.05
            if d_ or q_:
                return d_, q_
        return False, False
    sai, fica, curados = set(), [], _documentos_curados()
    for c_ in cand:
        cid, en = c_["company_id"], c_["entrega"]
        tq = c_["Quantidade_Total_Acoes"]
        # ensaio dos balanços de antes de 2020 (PR 152): o quadro com leitura ou descarte curado das emitidas já foi lido no documento, e a curadoria decide; julgado pela
        # quantidade crua, o FRE inteiro saía (014524 FRE 69050: o quadro traz só a emissão, corrigida de 9.193.408 para 118.497.924)
        if (cid, str(c_["ID_Documento"])) in curados:
            c_["causa_mantido"] = "leitura ou descarte curado"
            fica.append(c_)
            continue
        if any(abs(tq - t_) <= max(1000.0, 0.002 * tq) and ap_ <= en for t_, ap_ in exp173.get((cid, str(c_["ID_Documento"]), int(c_["Versao"])), [])):
            c_["causa_mantido"] = "quadro já depois de evento do próprio 17.3"
            fica.append(c_)
            continue
        lados = [sorted((k for k in docs.get(cid, {}) if (k[0] <= en) == antes), key=lambda k: (abs((k[0] - en).days), k[1:]))[:1] for antes in (True, False)]
        totais, com_fluxo, pela_excecao = [], False, set()
        so_aum_ = _cm_dist.DISTRIBUICAO_SEM_FLUXO_NO_MEIO and _quadro_e_aumento(cid, c_, en)
        for k in sum(lados, []):
            # leitura B1 da revisão do PR 128 (018309: único balanço é o ITR de 2020, depois dos aumentos de 2013 e 2015, que bate com a distribuição por
            # coincidência): os eventos levam o balanço até a entrega, os aumentos e reduções do FRE não; com um deles entre a referência e a entrega, o balanço
            # não decide (nem confirma a distribuição, nem o quadro)
            # prova _r29: não vale para o FRE cujo quadro é um aumento registrado ou uma soma de aumentos (informa só o aumento; 021300, 020370): quem
            # informa só o aumento tem, por construção, um aumento entre o balanço e a entrega
            if _cm_dist.DISTRIBUICAO_SEM_FLUXO_NO_MEIO and any(_fluxo_no_intervalo((cid, e_), min(k[0], en), max(k[0], en), None) for e_ in ("ON", "PN")):
                if not so_aum_:
                    com_fluxo = True
                    continue
                pela_excecao.add(k)
            t = sum(q * math.exp(c_em(cid, e_, en) - c_em(cid, e_, k[0])) for e_, q in docs[cid][k])
            if t > 0:
                totais.append((k, t))
        # revisão do PR 128 (B2; 016101 FRE 149426, 010960 FRE 57136): sem 17.3 (formato novo) ou sem o evento nele, o quadro pode já estar na base de um
        # evento com data ex até 120 dias depois da entrega (entregue entre a aprovação e a data ex): o balanço levado até depois dessa data ex bate com o quadro
        # e a distribuição é a de antes; a versão fica, e a C6/D35/ANTECIPADO_PELA_QUANTIDADE a levam à base certa
        exs_ = sorted({dx for (c2, _e2), (ds, _cs) in cum.items() if c2 == cid for dx in ds if en < dx <= en + __import__("datetime").timedelta(days=120)})
        adiantado = any(lado(sum(q * math.exp(c_em(cid, e_, dx) - c_em(cid, e_, k[0])) for e_, q in docs[cid][k]), c_["total_implicito"], tq)[1]
                        for k, _t in totais for dx in exs_)
        if adiantado:
            c_["causa_mantido"] = "quadro já depois de evento ainda não ex"
            fica.append(c_)
            continue
        lados_ = [(k, lado(t, c_["total_implicito"], tq)) for k, t in totais]
        conf_d = [k for k, (d_, q_) in lados_ if d_]
        conf_q = [k for k, (d_, q_) in lados_ if q_]
        if conf_d and not conf_q:
            sai.add((cid, str(c_["ID_Documento"]), int(c_["Versao"])))
            c_["confirmado_por_balanco"] = f"{conf_d[0][1]} {conf_d[0][2]} de {conf_d[0][0]}"
            # revisão do PR 128 (M1): data da prova = entrega do primeiro balanço que confirma a distribuição; posterior à entrega do FRE, as linhas da
            # contemporânea entre as duas datas usam informação posterior (o e04 grava a data e a marca, como no FRE desmentido)
            # revisão do PR 131 (A1; 014320 FRE 57690, 016390 FRE 19173): o balanço que só decide pela exceção do FRE que informa só o aumento depende também do
            # FRE que registra esse aumento: a data da prova é a mais tardia das duas entregas
            dp_ = {k: max(pub_[(cid, k)], so_aum_) if k in pela_excecao else pub_[(cid, k)] for k in conf_d if (cid, k) in pub_}
            kp_ = min(conf_d, key=lambda k: (dp_.get(k) or k[0], k[1:]))
            c_.update({"prova_tipo": kp_[1], "prova_doc_id": kp_[2], "prova_data_ref": kp_[0], "data_prova": dp_.get(kp_),
                       "aumento_registrado_em": so_aum_ if kp_ in pela_excecao else None})
        else:
            c_["causa_mantido"] = "balanço confirma o quadro" if conf_q else ("nenhum balanço confirma a distribuição" if totais else
                                                                          "balanço com aumento ou redução de capital no meio" if com_fluxo else "sem balanço da companhia")
            fica.append(c_)
    _RAD_CACHE["ruins"] = [c_ for c_ in cand if (c_["company_id"], str(c_["ID_Documento"]), int(c_["Versao"])) in sai]
    fre_rad, itr_rad, reg0, tes_rad = _RAD_CACHE["r"]
    reg = [{"id_rad": str(c_["ID_Documento"]), "decisao": "fora: total do capital incompatível com a distribuição de capital do próprio FRE (|ln| > 2), distribuição "
            f"confirmada pelo {c_['confirmado_por_balanco']}"} for c_ in _RAD_CACHE["ruins"]]
    reg += [{"id_rad": str(c_["ID_Documento"]), "decisao": "mantido: total do capital incompatível com a distribuição de capital do próprio FRE; "
             f"{c_['causa_mantido']}"} for c_ in fica]
    k_ = pl.DataFrame(sorted(sai), schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64}, orient="row")
    fre_rad = fre_rad.join(k_, on=["company_id", "doc_id", "versao"], how="anti")
    _RAD_CACHE["r"] = (fre_rad, itr_rad, pl.concat([reg0, pl.DataFrame(reg, schema=reg0.schema)]), tes_rad)
    return sai


def _quadro_e_aumento(cid, c_, en):
    """prova _r29 do PR 131 (021300, 020370, 020141, 016390, 014320, 021636): o quadro do FRE (o total, ou uma espécie positiva) é igual (0,5% ou 1.000 ações)
    a um aumento de capital do FRE com data até a entrega da versão, qualquer um, ou à soma de alguns dos 12 mais recentes (da espécie; no total, das duas):
    o FRE informa só o aumento, como na FRE_SO_O_AUMENTO. Devolve a data em que isso ficou conhecido (a entrega do primeiro FRE que registra o aumento; na soma,
    a do último aumento a ser registrado; entre os que batem, a mais antiga), ou None."""
    import itertools
    # prova _r29b: conta a DATA do aumento, não a entrega do FRE que o registra (020370 FRE 3961: quadro igual ao aumento de 14/12/2010, que só aparece no FRE
    # entregue em 16/02/2011). O mesmo aumento em vários FRE conta uma vez, pela primeira entrega
    fl_ = {}
    for e_ in ("ON", "PN"):
        reg_ = {}
        for (d, e, q) in (_FLUXOS_D42 or {}).get((cid, e_), []):
            if q > 0 and d <= en:
                reg_[(d, round(q))] = min(e, reg_.get((d, round(q)), e))
        fl_[e_] = sorted((d, q, e) for (d, q), e in reg_.items())

    def datas(x, xs):
        if x is None or x <= 0:
            return []
        u_, tol = xs[-12:], max(1000.0, 0.005 * x)
        cs_ = [(x_,) for x_ in xs] + [c for n_ in range(2, len(u_) + 1) for c in itertools.combinations(u_, n_)]
        return [max(e for _d, _q, e in c) for c in cs_ if abs(x - sum(q for _d, q, _e in c)) <= tol]
    return min(datas(c_.get("ON"), fl_["ON"]) + datas(c_.get("PN"), fl_["PN"]) + datas(c_["Quantidade_Total_Acoes"], sorted(fl_["ON"] + fl_["PN"])), default=None)


def _tabela_distribuicao_rad():
    """revisão do PR 128 (M1): as versões do FRE do RAD que a DISTRIBUICAO_NO_RAD tira, com as quantidades do quadro e o balanço que confirma a distribuição
    (data da prova = entrega dele). O e04 da contemporânea marca a linha que, entre a entrega do FRE e a da prova, usaria o FRE tirado."""
    sch = {"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_pub": pl.Date, "ON": pl.Float64, "PN": pl.Float64, "prova_tipo": pl.String,
           "prova_doc_id": pl.String, "prova_data_ref": pl.Date, "data_prova": pl.Date, "aumento_registrado_em": pl.Date}
    rs = [{"company_id": c_["company_id"], "doc_id": str(c_["ID_Documento"]), "versao": int(c_["Versao"]), "data_pub": c_["entrega"], "ON": c_.get("ON"),
           "PN": c_.get("PN"), "prova_tipo": c_.get("prova_tipo"), "prova_doc_id": c_.get("prova_doc_id"), "prova_data_ref": c_.get("prova_data_ref"),
           "aumento_registrado_em": c_.get("aumento_registrado_em"),
           "data_prova": c_.get("data_prova")} for c_ in (_RAD_CACHE.get("ruins") or [])]
    return pl.DataFrame(rs, schema=sch).sort("company_id", "doc_id", "versao") if rs else pl.DataFrame(schema=sch)


def _confirmar_autorizados(fre_docs, itr_docs):
    """FREs do RAD só com o capital autorizado (guardados por _versoes_rad), decididos contra os documentos que a cadeia usa: o FRE pela linha que a cadeia
    escolhe (fre_docs, um por documento) e os ITR/DFP dos dados abertos, do RAD e do ENET (itr_docs). Devolve as linhas do FRE confirmadas e acrescenta as decisões
    ao registro do RAD (acoes_docs_versoes_rad)."""
    autorizados = _RAD_CACHE.get("autorizados") or []
    fre_rad, itr_rad, reg0, tes_rad = _RAD_CACHE["r"]
    rf, reg = [], []
    # marketdata (decisão do pesquisador, cartão 14/12/2026 08:22 UTC): FRE do RAD com a quantidade só no campo do capital autorizado (conferido à mão em
    # sem_quadro_conferidos.csv, causa so_capital_autorizado) vale como ações emitidas só se outro documento da companhia (ITR/DFP, FRE dos dados abertos ou do RAD
    # com quadro de capital emitido), entregue até 400 dias antes ou depois, traz a mesma quantidade; senão fica fora com a causa.
    # Na medição de 14/12/2026, 78% das espécies comparáveis batiam: a companhia pôs as ações emitidas no campo do autorizado.
    # Revisão independente do PR 103 (15/12/2026): (A1) UM MESMO documento confirma todas as espécies: a positiva a 0,5% e a zerada ou vazia com zero ou vazio;
    # (A2) o registro grava o documento que confirmou (o mais próximo na entrega; no empate, o anterior), a data, as quantidades e se ele é posterior ao FRE
    # (confirmação posterior, como a data da prova do erro provado, 13/12/2026).
    if autorizados:
        # Revisão do PR 103 (19/12/2026, rodada _r2): os vizinhos são os documentos que a cadeia usa, cada um pela linha que ela escolhe (o FRE com duas linhas de
        # capital conta pela escolhida, não pela que bate), incluídas as versões coletadas no ENET (FRE 38803 e 41694 da 014460)
        _pv = lambda df_: (df_.filter(pl.col("data_pub").is_not_null())
                           .with_columns(pl.concat_str([pl.col("tipo_doc"), pl.lit(" "), pl.col("doc_id").cast(pl.String), pl.lit(" v"),
                                                        pl.col("versao").cast(pl.String).fill_null("")]).alias("fonte"))
                           .group_by("company_id", "fonte", "data_pub", "especie").agg(pl.col("emitidas").first())
                           .pivot(on="especie", index=["company_id", "fonte", "data_pub"], values="emitidas", aggregate_function="first"))
        vizinhos = pl.concat([_pv(df_.select("company_id", "tipo_doc", "doc_id", "versao", "data_pub", "especie", pl.col("emitidas").cast(pl.Float64)))
                              for df_ in (fre_docs, itr_docs) if df_.height], how="diagonal_relaxed")
        vizinhos = vizinhos.select("company_id", pl.col("data_pub").cast(pl.Date).alias("d"),
                                   *[(pl.col(e_) if e_ in vizinhos.columns else pl.lit(None)).cast(pl.Float64).alias(e_) for e_ in ("ON", "PN")], "fonte") \
            if vizinhos.height else pl.DataFrame(schema={"company_id": pl.String, "d": pl.Date, "ON": pl.Float64, "PN": pl.Float64, "fonte": pl.String})
        for r, entrega, ca in autorizados:
            v = vizinhos.filter(pl.col("company_id") == r["company_id"], (pl.col("d") - pl.lit(entrega)).dt.total_days().abs() <= 400)
            cond = []
            for esp in ("ON", "PN"):
                q = ca[esp] or 0.0
                cond.append((((pl.col(esp) / q) - 1).abs() <= 0.005).fill_null(False) if q > 0 else pl.col(esp).fill_null(0.0) == 0)
            positivo = any((ca[e_] or 0.0) > 0 for e_ in ("ON", "PN"))
            v = v.with_columns((pl.col("d") - pl.lit(entrega)).dt.total_days().alias("dias"), pl.all_horizontal(cond).alias("igual"))
            # Decisão do pesquisador (cartão Q1 da revisão, 15/12/2026 15:19 UTC): "Só sem documento contrário no meio": não vale a confirmação se um documento
            # com capital emitido, entregue entre o FRE e o que confirma, traz quantidade diferente; vale o confirmador mais próximo sem contrário no meio
            # Segunda conferência da revisão (N1, 19/12/2026): o vizinho que bate a 0,5% depois de multiplicado ou dividido por mil (ITR em milhares) é o mesmo
            # número em outra escala, não um contrário
            def _escala(f_):
                return pl.all_horizontal([(((pl.col(e_) * f_ / ca[e_]) - 1).abs() <= 0.005).fill_null(False) if (ca[e_] or 0.0) > 0
                                          else pl.col(e_).fill_null(0.0) == 0 for e_ in ("ON", "PN")])
            contrarios = v.filter(~pl.col("igual"), pl.col("ON").is_not_null() | pl.col("PN").is_not_null(), ~_escala(1000.0), ~_escala(0.001))
            k, barrado = None, None
            for k_ in (v.filter("igual").sort(pl.col("dias").abs(), "dias", "fonte").iter_rows(named=True) if positivo else ()):
                lo, hi = sorted((0, k_["dias"]))
                meio = contrarios.filter(pl.col("dias") > lo, pl.col("dias") < hi)
                if meio.height:
                    barrado = barrado or (k_, meio.sort(pl.col("dias").abs()).row(0, named=True))
                    continue
                k = k_
                break
            if k is not None:
                for esp in ("ON", "PN"):
                    rf.append({"company_id": r["company_id"], "especie": esp, "tipo_doc": "FRE", "doc_id": r["id_rad"], "versao": int(r["versao"]), "data_ref": entrega,
                               "data_pub": entrega, "emitidas": ca[esp], "tipo_capital": "Capital Autorizado (confirmado)",
                               "ano_fre": int(r["ano_fre"]) if r["ano_fre"] else None, "aprov": ca["aprov"], "valor_capital": ca["valor_capital"]})
                reg.append({"id_rad": r["id_rad"], "decisao": "incluido: capital autorizado confirmado por outro documento (0,5%, 400 dias)",
                            "confirmado_por": k["fonte"], "confirmacao_data": k["d"], "confirmacao_ON": k["ON"], "confirmacao_PN": k["PN"],
                            "confirmacao_dias": k["dias"], "confirmacao_posterior": k["dias"] > 0})
            elif barrado is not None:
                k_, m_ = barrado
                reg.append({"id_rad": r["id_rad"], "decisao": f"so_capital_autorizado_documento_contrario_no_meio ({m_['fonte']} de {m_['d']} entre o FRE e o confirmador): fica fora",
                            "confirmado_por": k_["fonte"], "confirmacao_data": k_["d"], "confirmacao_ON": k_["ON"], "confirmacao_PN": k_["PN"],
                            "confirmacao_dias": k_["dias"], "confirmacao_posterior": k_["dias"] > 0})
            else:
                reg.append({"id_rad": r["id_rad"], "decisao": "so_capital_autorizado_nao_confirmado (nenhum documento com todas as espécies iguais, a 0,5%, em 400 dias): fica fora"})
    sch_r = reg0.schema
    _RAD_CACHE["r"] = (pl.concat([fre_rad, pl.DataFrame(rf, schema=fre_rad.schema)]), itr_rad, pl.concat([reg0, pl.DataFrame(reg, schema=sch_r)]), tes_rad)
    _RAD_CACHE["autorizados"] = []
    return pl.DataFrame(rf, schema=fre_rad.schema)


def itr_dfp(E):
    c = E.ler_v2("cvm_composicao")
    iv = E.ler_v2("indice_versoes_cvm").select("company_id", "doc", pl.col("DT_REFER").alias("data_ref"), "versao", pl.col("ID_DOC").alias("doc_id"), pl.col("DT_RECEB").alias("data_pub_indice"))
    prim = iv.group_by("company_id", "doc", "data_ref").agg(pl.col("data_pub_indice").min().alias("pub_primeira"), pl.col("versao").max().alias("versao_maxima"), pl.len().alias("n_versoes_indice"))
    c = c.join(iv, on=["company_id", "doc", "data_ref", "versao"], how="left").join(prim, on=["company_id", "doc", "data_ref"], how="left")
    assert c["doc_id"].null_count() == 0
    mk = lambda esp, q, t: c.select("company_id", pl.lit(esp).alias("especie"), pl.col("doc").alias("tipo_doc"), "doc_id", "versao", "data_ref", pl.col("data_entrega").alias("data_pub"),
                                     pl.col("pub_primeira").cast(pl.Date), "versao_maxima", "n_versoes_indice", num(q).alias("emitidas"), num(t).alias("tesouraria"))
    out = pl.concat([mk("ON", "QT_ACAO_ORDIN_CAP_INTEGR", "QT_ACAO_ORDIN_TESOURO"), mk("PN", "QT_ACAO_PREF_CAP_INTEGR", "QT_ACAO_PREF_TESOURO")])
    out = out.with_columns(pl.col("data_pub").cast(pl.Date))
    # v2.25 (d, mecanismo A): versão vigente do ITR/DFP que os dados abertos não guardam, lida do trecho conferido do RAD; primeira entrega e nº de versões pelo índice da CVM
    itr_rad = _versoes_rad(E)[1]
    if itr_rad.height:
        itr_rad = itr_rad.drop("pub_primeira", "n_versoes_indice").join(prim.rename({"doc": "tipo_doc"}).select("company_id", "tipo_doc", "data_ref", "pub_primeira", "n_versoes_indice"),
                                                                        on=["company_id", "tipo_doc", "data_ref"], how="left").with_columns(pl.col("pub_primeira").cast(pl.Date))
        itr_rad = itr_rad.join(out.select("doc_id").unique(), on="doc_id", how="anti")
        out = pl.concat([out, itr_rad.select(out.columns).cast(out.schema)], how="vertical_relaxed")
    return out


def _xml_capital(E, caminho):
    """Lê um ITR/DFP do ENET: zip arquivado (caminho de arquivo) ou pasta com os XML extraídos na coleta da v2.12 (caminho de pasta). Devolve código CVM, data de referência,
    escala declarada e a composição do capital (ON/PN integralizado e em tesouraria)."""
    import io as _io
    import zipfile as _zf
    blobs = []

    def rec(z):
        for n in sorted(z.namelist()):
            b = z.read(n)
            if b[:2] == b"PK":
                try:
                    rec(_zf.ZipFile(_io.BytesIO(b)))
                    continue
                except _zf.BadZipFile:
                    pass
            blobs.append((n, b))
    if caminho.is_dir():
        for f in sorted(caminho.glob("*.xml")):
            blobs.append((f.name.split("__")[-1], E.ler_bytes(f)))
    else:
        rec(_zf.ZipFile(_io.BytesIO(E.ler_bytes(caminho))))
    return _capital_de_xml(blobs)


def _capital_de_xml(blobs):
    import re as _re
    out = {"codigo_cvm": None, "data_ref": None, "escala_declarada": None}
    for n, b in blobs:
        if not n.lower().endswith(".xml"):
            continue
        t = b.decode("utf-8", "replace")
        if n.startswith("FormularioDemonstracaoFinanceira"):
            m = _re.search(r"<DataReferenciaDocumento>(\d{4}-\d{2}-\d{2})", t)
            if m and not m.group(1).startswith("0001"):
                out["data_ref"] = m.group(1)
            m = _re.search(r"<CodigoEscalaQuantidade>(\d)</CodigoEscalaQuantidade>", t)
            if m:
                out["escala_declarada"] = m.group(1)
            m = _re.search(r"<CodigoCvm>([\d-]+)</CodigoCvm>", t)                # formato de 2021 em diante: "01945-3" (dígito após o hífen)
            if m:
                out["codigo_cvm"] = m.group(1).replace("-", "")
        # marketdata (fechamento da coleta do RAD, 14/12/2026): no formato pequeno do RAD (<cvm>ITR<dd-mm-aaaa>vN.xml, XML inteiro guardado como trecho), o
        # quadro <ComposicaoCapital> é o mesmo do trecho literal; antes, só o nome ComposicaoCapital_trecho era lido e o ITR ficava "sem composição"
        if n.startswith("ComposicaoCapital_trecho") or _re.fullmatch(r"\d{6}(ITR|DFP)\d{2}-\d{2}-\d{4}v\d+\.xml", n):   # v2.12: formato de 2021 em diante
            for bloco, sufixo in (("CaptalIntegralizado", "CapitalIntegralizado"), ("Tesouraria", "Tesouraria")):
                mb = _re.search(rf"<{bloco}>(.*?)</{bloco}>", t, _re.S)
                if mb:
                    for esp, nome in (("Ordinarias", "Ordinaria"), ("Preferenciais", "Preferencial")):
                        m = _re.search(rf"<{esp}>([\d.]+)</{esp}>", mb.group(1))
                        if m:
                            out[f"QuantidadeAcao{nome}{sufixo}"] = float(m.group(1))
        if n.startswith("ComposicaoCapitalSocial"):
            # v2.20 (DECLARACOES_V2_20.md, D54): o XML pode ter vários registros (versões sucessivas do preenchimento, NumeroIdentificacaoComposicaoCapitalSocial
            # crescente): vale o de MAIOR identificador e todos os campos vêm do mesmo registro (antes: a primeira ocorrência de cada campo)
            ids_ = [(int(m_.group(1)), m_.start()) for m_ in _re.finditer(r"<NumeroIdentificacaoComposicaoCapitalSocial>(\d+)</NumeroIdentificacaoComposicaoCapitalSocial>", t)]
            if len(ids_) > 1:
                pos_ = sorted(ids_, key=lambda z_: z_[1])
                k_ = max(range(len(pos_)), key=lambda j_: pos_[j_][0])
                t = t[pos_[k_][1]: pos_[k_ + 1][1] if k_ + 1 < len(pos_) else len(t)]
            for tag in ("QuantidadeAcaoOrdinariaCapitalIntegralizado", "QuantidadeAcaoPreferencialCapitalIntegralizado", "QuantidadeAcaoOrdinariaTesouraria",
                        "QuantidadeAcaoPreferencialTesouraria"):
                m = _re.search(rf"<{tag}>([\d.]+)</{tag}>", t)
                if m:
                    out[tag] = float(m.group(1))
    return out


def _companhia_pelo_indice(codigo_xml, doc_id, indice):
    """marketdata (chave COMPANHIA_PELO_INDICE): a companhia do índice da CVM, quando o código do XML é o CD_CVM com que o índice registra aquele documento (o registro da
    época); um código do XML que não é nem o da companhia nem esse para a rodada. O código provisório de seis dígitos (90212-3) aparece também sem o dígito final."""
    x, (cid, cd) = int(codigo_xml), indice.get(doc_id, (None, None))
    if cid is None or f"BR_CVM_{x:06d}" == cid:
        return cid
    if x == cd or (cd >= 900000 and x == cd // 10):
        return cid
    raise SystemExit(f"documento {doc_id}: o XML traz o código CVM {x:06d} e o índice da CVM, {cd:06d} ({cid})")


def itr_dfp_arquivados(E, ja, ja_ref=None):
    """T2.1 (v2.11): ITR/DFP arquivados no acervo que os dados abertos da CVM não trazem.
    v2.12 (PLANO_V2_12.md, A3/Q1): (a) deduplicação por IDENTIDADE documental — ja = conjunto de ID_DOC (cada versão é um documento; os dados abertos guardam só a última
    versão, então a primeira versão arquivada ou coletada entra com a sua própria entrega); ja_ref (empresa, tipo, referência) só marca no registro a versão que a regra da
    v2.11 descartava; (b) também lê os XML coletados no ENET em fontes/recuperacoes_v212/composicao/xml/<ID_DOC>/ (manifesto da coleta com status ok)."""
    import re as _re
    from comum import FONTES as _F
    iv = E.ler_v2("indice_versoes_cvm").select("ID_DOC", "DT_RECEB", "versao")
    ivd = {r["ID_DOC"]: (r["DT_RECEB"], r["versao"]) for r in iv.iter_rows(named=True)}
    cid_idx = None                                      # marketdata: ver _companhia_pelo_indice
    if __import__("comum").COMPANHIA_PELO_INDICE:
        cid_idx = {d_: (c_, int(k_)) for d_, c_, k_ in E.ler_v2("indice_versoes_cvm").select("ID_DOC", "company_id", "CD_CVM").iter_rows()}
    linhas, reg, vistos = [], [], set()
    fontes_docs = []
    _extra = __import__("comum").DOCUMENTOS_EXTRA      # fase E (E5u): pastas próprias de ITR/DFP baixados do RAD (chave "documentos_extra"), lidas como os zips arquivados
    for p in sorted(_F.glob("recuperacoes_*/**/docs/*.zip")) + [p for e_ in _extra for p in sorted(e_.glob("docs/*.zip"))]:
        m = _re.match(r"^([A-Z0-9]+)_(\d{4}-\d{2}-\d{2})_(ITR|DFP)_(\d+)\.zip$", p.name)
        if m:
            fontes_docs.append((p, m.group(4), m.group(3), m.group(2)))
    # v2.12 (Q1) e v2.13 (V3/V3b): XML coletados (só documentos com status ok no manifesto de cada coleta; um documento já lido não é lido de novo)
    # v2.14 (E3; D4): a variante retrospectiva_sem_coleta_enet retira EXATAMENTE os documentos do manifesto congelado (fontes/recuperacoes_v214/manifesto_sem_coleta_enet.csv)
    import comum as _cm
    sem_coleta = _cm.CRITERIO == "retrospectiva_sem_coleta_enet"
    retirar = set(E.ler_csv(_F / "recuperacoes_v214" / "manifesto_sem_coleta_enet.csv", infer_schema_length=0)["ID_DOC"].to_list()) if sem_coleta else set()
    retirados = set()
    # v2.19 (D44): lote recuperacoes_v219/composicao (ITR/DFP de TELB, DTCY e 008087); é coleta ENET -> fora da variante sem coleta (inteiro, além do manifesto congelado)
    # v2.20 (D51): lote recuperacoes_v220/composicao (80% da exposição), também fora da variante sem coleta
    for lote_c in ("recuperacoes_v212", "recuperacoes_v213") + (() if sem_coleta else ("recuperacoes_v219", "recuperacoes_v220")):
        man = _F / lote_c / "composicao" / "manifesto_coleta.csv"
        if not man.exists():
            continue
        for r in E.ler_csv(man, infer_schema_length=0).filter(pl.col("status") == "ok").unique("ID_DOC").sort("ID_DOC").iter_rows(named=True):
            pasta = _F / lote_c / "composicao" / "xml" / r["ID_DOC"]
            if pasta.is_dir():
                if r["ID_DOC"] in retirar:
                    retirados.add(r["ID_DOC"])
                    continue
                fontes_docs.append((pasta, r["ID_DOC"], r["doc"], r["DT_RECEB"]))
    if sem_coleta:
        # nenhum documento coletado fica; o conjunto retirado é o do manifesto congelado (nada a mais, nada a menos)
        assert retirados == retirar, f"manifesto congelado difere dos lotes: {len(retirar ^ retirados)} documentos"
        assert not any(p.is_dir() for p, *_ in fontes_docs), "documento coletado restante na variante sem coleta"
        print("E3 sem coleta ENET: documentos retirados", len(retirados))
    for p, doc_id, tipo, data_nome in fontes_docs:
        if doc_id in vistos:                    # o mesmo documento baixado em dois lotes
            continue
        vistos.add(doc_id)
        x = _xml_capital(E, p)
        cid = f"BR_CVM_{int(x['codigo_cvm']):06d}" if x["codigo_cvm"] else None
        cid = (_companhia_pelo_indice(x["codigo_cvm"], doc_id, cid_idx) or cid) if cid and cid_idx else cid
        dr = __import__("datetime").date.fromisoformat(x["data_ref"]) if x["data_ref"] else None
        pub_idx, ver = ivd.get(doc_id, (None, None))
        pub = pub_idx or __import__("datetime").date.fromisoformat(data_nome)
        # fase E (E5y): os zips de documentos_extra ficam fora das fontes; o registro guarda o caminho absoluto deles
        base = {"arquivo": (str(p.relative_to(_F)) if p.is_relative_to(_F) else p.as_posix()).replace("\\", "/"), "origem_arquivo": (next((f"coleta_enet_{v_}" for v_ in ("v220", "v219", "v213") if f"recuperacoes_{v_}" in str(p)), "coleta_enet_v212") if p.is_dir() else "zip_arquivado"), "company_id": cid, "tipo_doc": tipo, "doc_id": doc_id, "data_ref": dr, "data_pub": pub,
                "data_pub_fonte": "indice_versoes_cvm" if pub_idx else "nome_do_arquivo", "escala_declarada": x["escala_declarada"],
                "on_xml": x.get("QuantidadeAcaoOrdinariaCapitalIntegralizado"), "pn_xml": x.get("QuantidadeAcaoPreferencialCapitalIntegralizado"),
                "on_tes_xml": x.get("QuantidadeAcaoOrdinariaTesouraria"), "pn_tes_xml": x.get("QuantidadeAcaoPreferencialTesouraria")} | ({} if cid_idx is None else {"codigo_cvm_xml": x["codigo_cvm"]})
        if cid is None or dr is None or base["on_xml"] is None:
            reg.append({**base, "decisao": "nao_usado_xml_sem_composicao"})
            continue
        if doc_id in ja:
            reg.append({**base, "decisao": "ja_nos_dados_abertos"})
            continue
        # v2.12 (A3): outra versão do mesmo documento nos dados abertos — a regra da v2.11 descartava esta (registrado)
        reg.append({**base, "decisao": "incluido_versao_ausente_dos_dados_abertos" if (ja_ref and (cid, tipo, dr) in ja_ref) else "incluido"})
        for esp, q, t in (("ON", base["on_xml"], base["on_tes_xml"]), ("PN", base["pn_xml"], base["pn_tes_xml"])):
            linhas.append({"company_id": cid, "especie": esp, "tipo_doc": tipo, "doc_id": doc_id, "versao": int(ver or 1), "data_ref": dr, "data_pub": pub, "pub_primeira": pub,
                           "versao_maxima": int(ver or 1), "n_versoes_indice": 1, "emitidas": q, "tesouraria": t})
    sch = {"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_ref": pl.Date, "data_pub": pl.Date, "pub_primeira": pl.Date,
           "versao_maxima": pl.Int64, "n_versoes_indice": pl.UInt32, "emitidas": pl.Float64, "tesouraria": pl.Float64}
    return pl.DataFrame(linhas, schema=sch), pl.DataFrame(reg, infer_schema_length=None)


def quantidades_curadas(E):
    """T2.2 (v2.11): documentos de quantidade não estruturados (aviso de homologação, ata), com trecho conferido; tesouraria só quando o documento a informa."""
    from comum import FONTES as _F
    sch = {"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_ref": pl.Date, "data_pub": pl.Date, "pub_primeira": pl.Date,
           "versao_maxima": pl.Int64, "n_versoes_indice": pl.UInt32, "emitidas": pl.Float64, "tesouraria": pl.Float64}
    partes = []
    # v2.12 (A3): lotes curados da v2.11 e da v2.12 (cada um com a sua conferência por script)
    # v2.14 (C, I): lote v214 (verificações documentais da v2.14); conferência por script ou visual registrada pela base
    # v2.15 (D15): lote v215 (RUMO PN zero, LLIS3 FRE 2014 v8, NTCO3 dez/2019 e jan/2020)
    for v in ("v211", "v212", "v214", "v215", "v216"):          # v2.16 (D17): composição documental LLIS
        arq, conf = _F / f"recuperacoes_{v}" / "quantidades" / f"quantidades_documentais_{v}.csv", _F / f"recuperacoes_{v}" / "quantidades" / f"conferencia_trechos_{v}.csv"
        if not arq.exists():
            continue
        x_ = E.ler_csv(arq, infer_schema_length=0)
        ok = E.ler_csv(conf, infer_schema_length=0).filter(pl.col("conferencia") == "conferido").select("caso") if conf.exists() else pl.DataFrame(schema={"caso": pl.String})
        vis = _F / f"recuperacoes_{v}" / "quantidades" / f"conferencia_visual_{v}.csv"
        if vis.exists():
            ok = pl.concat([ok, E.ler_csv(vis, infer_schema_length=0).filter(pl.col("conferencia") == "conferido").select("caso")]).unique()
        partes.append(x_.join(ok, on="caso", how="inner"))
    from comum import QUANTIDADES_CURADAS as _QC         # marketdata: lote da 2.25, versionado no checkout (chave "quantidades_curadas"; sem ela, nenhum)
    if _QC is not None:
        partes.append(E.ler_csv(_QC, infer_schema_length=0))
    if not partes:
        return pl.DataFrame(schema=sch)
    x = pl.concat(partes, how="diagonal_relaxed")
    return x.select("company_id", "especie", "tipo_doc", "doc_id", pl.lit(1, pl.Int64).alias("versao"), pl.col("data_ref").str.to_date(), pl.col("data_pub").str.to_date(),
                    pl.col("data_pub").str.to_date().alias("pub_primeira"), pl.lit(1, pl.Int64).alias("versao_maxima"), pl.lit(1, pl.UInt32).alias("n_versoes_indice"),
                    pl.col("emitidas").cast(pl.Float64), pl.col("tesouraria").cast(pl.Float64, strict=False)).cast(sch)


def descartes_documentais(E):
    """v2.14 (C6): leituras de documento comprovadamente erradas (lote fontes/recuperacoes_v214/quantidades/descartes_documentais_v214.csv, trecho conferido por script);
    cada descarte vale a partir da data em que a evidência ficou pública (evidencia_disponivel_desde)."""
    from comum import FONTES as _F
    arq, conf = _F / "recuperacoes_v214" / "quantidades" / "descartes_documentais_v214.csv", _F / "recuperacoes_v214" / "quantidades" / "conferencia_trechos_v214.csv"
    sch = {"company_id": pl.String, "doc_id": pl.String, "especie": pl.String, "campos": pl.String, "evidencia_disponivel_desde": pl.Date}
    col = ["company_id", "doc_id", "especie", "campos", pl.col("evidencia_disponivel_desde").str.to_date()]
    from comum import DESCARTES_CURADOS as _DC           # marketdata: lote da 2.25, versionado no checkout (chave "descartes_curados"; sem ela, nenhum)
    novos = E.ler_csv(_DC, infer_schema_length=0).select(col) if _DC is not None else pl.DataFrame(schema=sch)
    if not arq.exists():
        return novos.cast(sch)
    x = E.ler_csv(arq, infer_schema_length=0)
    ok = E.ler_csv(conf, infer_schema_length=0).filter(pl.col("conferencia") == "conferido").select("caso") if conf.exists() else pl.DataFrame(schema={"caso": pl.String})
    return pl.concat([x.join(ok, on="caso", how="inner").select(col), novos.cast(sch)])


def descartes_no_corte(desc_doc, a):
    """Descartes que valem no corte a da contemporânea: os da 2.14, desde a evidência; marketdata: os de "descartes_curados", desde a entrega do próprio documento, com a
    data da prova marcada no e04 (regra do FRE desmentido, cartão do pesquisador de 20/12/2026 14:00 UTC, "Fora também antes, com a data")."""
    from comum import DESCARTES_CURADOS as _DC
    vale = pl.col("evidencia_disponivel_desde") <= a
    if _DC is None:
        return desc_doc.filter(vale)
    c = pl.read_csv(_DC, infer_schema_length=0).select("company_id", "doc_id", "especie", pl.lit(True).alias("_cur"))
    return desc_doc.join(c, on=["company_id", "doc_id", "especie"], how="left").filter(vale | pl.col("_cur").fill_null(False)).drop("_cur")


def descartes_sem_documento(emit):
    """marketdata: linhas de "descartes_curados" que não acham a leitura que tirariam (documento ou espécie errados no arquivo): a rodada para em vez de seguir sem o descarte."""
    from comum import DESCARTES_CURADOS as _DC
    if _DC is None:
        return []
    c = pl.read_csv(_DC, infer_schema_length=0).select("company_id", "doc_id", "especie")
    return c.join(emit.select("company_id", pl.col("doc_id").cast(pl.String), "especie").unique(), on=["company_id", "doc_id", "especie"], how="anti").rows()


def leituras_curadas(E):
    """marketdata (chave "leituras_curadas"): quantidade que o próprio documento, ou outro da época, prova estar escrita de outro jeito (quadro em milhares, ON e PN
    trocadas, só um dos blocos do 17.1): {(company_id, doc_id, especie): (lida, certa)}. Com a quantidade certa provada, a leitura é corrigida em vez de descartada."""
    from comum import LEITURAS_CURADAS as _LC
    if _LC is None:
        return {}
    return {(r["company_id"], r["doc_id"], r["especie"]): (float(r["quantidade_lida"]), float(r["quantidade_certa"])) for r in E.ler_csv(_LC, infer_schema_length=0).iter_rows(named=True)}


def corrigir_leituras(df, lc, feitas):
    """Troca em df (leituras de FRE ou de ITR/DFP antes da escala) a quantidade lida pela certa. A lida tem de ser a do arquivo, em unidades ou em milhares (a certa entra
    na mesma escala, e a regra da escala segue valendo); outra quantidade fica como está. feitas recebe as chaves corrigidas."""
    if not lc:
        return df
    q = df["emitidas"].to_list()
    for i, k in enumerate(zip(df["company_id"].to_list(), df["doc_id"].cast(pl.String).to_list(), df["especie"].to_list())):
        if k in lc and q[i] is not None:
            for esc in (1.0, 1000.0):
                if q[i] * esc == lc[k][0]:
                    q[i] = lc[k][1] / esc
                    feitas.add(k)
                    break
    return df.with_columns(pl.Series("emitidas", q, dtype=df.schema["emitidas"]))


def tesouraria_fre_curada(E):
    """marketdata (chave "tesouraria_fre_curada"): a movimentação da tesouraria do FRE traz numa linha só, a das ON, a soma das ON e das PN, e o quadro dos valores
    mantidos do mesmo documento traz cada espécie: {(company_id, doc_id, data_ref): (ON lida, ON certa, PN certa)}. Data sem a divisão no documento: certas None."""
    from comum import TESOURARIA_FRE_CURADA as _TC
    if _TC is None:
        return {}
    n = lambda v: float(v) if v else None
    return {(r["company_id"], r["doc_id"], r["data_ref"]): (float(r["on_lida"]), n(r["on_certa"]), n(r["pn_certa"])) for r in E.ler_csv(_TC, infer_schema_length=0).iter_rows(named=True)}


def dividir_tesouraria_fre(df, tc):
    """Troca em df (posições de tesouraria do FRE por espécie) a linha das ON que soma as duas espécies por uma linha de cada espécie; a data cuja divisão o documento não
    traz sai. A ON lida tem de ser a do arquivo e a PN não pode ter linha positiva própria. Interrompem a rodada a posição dividida que falte nos documentos e o documento
    fora do arquivo que traga a mesma soma, na mesma data da mesma companhia, só nas ON."""
    if not tc:
        return df
    linhas, feitas = [], set()
    pn_ = {(r["company_id"], str(r["doc_id"]), str(r["data_ref"])) for r in df.iter_rows(named=True) if r["especie"] == "PN" and (r["tesouraria"] or 0) > 0}
    for r in df.iter_rows(named=True):
        k = (r["company_id"], str(r["doc_id"]), str(r["data_ref"]))
        if k not in tc:
            linhas.append(r)
            continue
        lida, on, pn = tc[k]
        if k in pn_ or (r["especie"] == "ON" and r["tesouraria"] != lida):
            raise SystemExit(f"tesouraria_fre_curada: {k} já não traz {lida:.0f} só nas ON; a rodada para.")
        if r["especie"] == "ON":
            feitas.add(k)
            if on is not None:
                linhas += [{**r, "tesouraria": on}, {**r, "especie": "PN", "tesouraria": pn}]
    if sobra := sorted(k for k, v in tc.items() if v[1] is not None and k not in feitas):
        raise SystemExit(f"tesouraria_fre_curada: posição sem a leitura correspondente nos documentos: {sobra}")
    somas = {(c, ref, v[0]) for (c, _d, ref), v in tc.items()}
    if fora := sorted({(r["company_id"], str(r["doc_id"]), str(r["data_ref"])) for r in linhas if r["especie"] == "ON" and (r["company_id"], str(r["data_ref"]), r["tesouraria"]) in somas} - pn_):
        raise SystemExit(f"tesouraria_fre_curada: documento fora do arquivo com a mesma soma só nas ON: {fora}")
    return pl.DataFrame(linhas, schema=df.schema)


def eventos_especie(E):
    led = E.ler_dado("eventos_ledger")
    comp = _cm_b2.eventos_da_quantidade(E.ler_dado("eventos_composicao")).with_columns(pl.when(pl.col("classe") == "ON").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie"))
    import comum as _cm_uv
    if _cm_uv.EVENTO_DE_CLASSE_UMA_VEZ:
        # marketdata (revisão do PR 138, A2): o mesmo ato registrado em outra classe de PN com data ex a até 10 dias não entra de novo no acumulado da espécie
        from motor_quantidades import atos_da_especie
        ficam = {}
        for c_, e_, d_, k_, r_ in comp.filter(pl.col("especie") == "PN", pl.col("razao_composta") > 0).select("company_id", "especie", "data_ex", "classe", "razao_composta").iter_rows():
            ficam.setdefault(c_, []).append((d_, k_, r_))
        saem = [(c_, x_[0], x_[1]) for c_, l_ in ficam.items() for x_ in set(l_) - set(atos_da_especie(l_))]
        if saem:
            comp = comp.join(pl.DataFrame(saem, schema={"company_id": pl.String, "data_ex": pl.Date, "classe": pl.String}, orient="row"), on=["company_id", "data_ex", "classe"], how="anti")
    # razão da ESPÉCIE na data: composta por classe; classes PN simultâneas (PNA, PNB) NÃO se multiplicam: usa-se a média das razões compostas das classes com evento na data
    # (exata quando as razões coincidem, o caso dos dados; o motor de e03 trata cada classe separadamente)
    return comp.group_by("company_id", "especie", "data_ex").agg(pl.col("razao_composta").sort().mean().alias("razao")).sort("data_ex"), led


def escala(itr, fre, ev):
    """x1 ou x1000 pela aproximação ao FRE (mesma base de eventos). Duas decisões: contemporânea (FRE publicado até a publicação do documento) e retrospectiva (FRE mais próximo no tempo)."""
    cum = ev.with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum")).select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data")

    def com_cum(df, col, nome):
        return df.sort(col).join_asof(cum.rename({"data": col}), on=col, by=["company_id", "especie"], strategy="backward").with_columns(pl.col("_cum").fill_null(0.0).alias(nome)).drop("_cum")
    a = com_cum(itr.with_row_index("_i"), "data_ref", "_cum_a")
    f = com_cum(fre.filter(pl.col("emitidas") > 0).select("company_id", "especie", (pl.coalesce("ref_base_fre", "data_ref") if "ref_base_fre" in fre.columns else pl.col("data_ref")).alias("data_f"), pl.col("data_pub").alias("pub_f"), pl.col("emitidas").alias("q_f")).rename({"data_f": "data_ref"}), "data_ref", "_cum_f").rename({"data_ref": "data_f"})
    par = a.join(f, on=["company_id", "especie"], how="inner").with_columns((pl.col("data_ref") - pl.col("data_f")).dt.total_days().abs().alias("_dd"))
    par = par.with_columns((pl.col("q_f") * (pl.col("_cum_a") - pl.col("_cum_f")).exp()).alias("_ref")).with_columns(
        ((pl.col("emitidas") * 1000 / pl.col("_ref")).log().abs() < (pl.col("emitidas") / pl.col("_ref")).log().abs()).alias("milhares"))
    pos = par.filter(pl.col("emitidas") > 0)
    retro = pos.sort("_dd").unique("_i", keep="first").select("_i", pl.col("milhares").alias("milhares_retro"), pl.col("pub_f").alias("pub_fre_retro"))
    contemp = pos.filter(pl.col("pub_f") <= pl.col("data_pub")).sort("_dd").unique("_i", keep="first").select("_i", pl.col("milhares").alias("milhares_contemp"))
    a = a.join(retro, on="_i", how="left").join(contemp, on="_i", how="left")
    a = a.with_columns(pl.coalesce("milhares_contemp", "milhares_retro").fill_null(False).alias("escala_corrigida_x1000"),
                       pl.when(pl.col("milhares_contemp").is_not_null()).then(pl.lit("contemporanea")).when(pl.col("milhares_retro").is_not_null()).then(pl.lit("posterior")).otherwise(pl.lit("sem_fre_para_comparar")).alias("escala_evidencia"),
                       (pl.col("milhares_contemp").is_not_null() & pl.col("milhares_retro").is_not_null() & (pl.col("milhares_contemp") != pl.col("milhares_retro"))).alias("escala_decisoes_divergem"))
    m = pl.when(pl.col("escala_corrigida_x1000")).then(1000.0).otherwise(1.0)
    return a.with_columns(pl.col("emitidas") * m, pl.col("tesouraria") * m).drop("_i", "_cum_a", "milhares_retro", "milhares_contemp", "pub_fre_retro").select(itr.columns + ["escala_corrigida_x1000", "escala_evidencia", "escala_decisoes_divergem"])


_LIQUIDOS = []                       # registro dos balanços corrigidos por somar_tesouraria_do_liquido, na cadeia principal (acoes_docs_balanco_liquido)


def somar_tesouraria_do_liquido(itr, fre, ev):
    """marketdata (chave BALANCO_LIQUIDO_DA_TESOURARIA): há companhia que escreve no quadro do ITR/DFP, no lugar das ações emitidas, só as em circulação, e na linha
    de baixo a tesouraria; descontada de novo, a tesouraria sai duas vezes. O último FRE da mesma companhia e espécie, já entregue na data do balanço, diz qual é o
    caso: quando as emitidas do balanço mais a tesouraria dele dão as emitidas do FRE (até uma unidade da escala do documento), o quadro é líquido e vale a soma. Fica
    como está o balanço com tesouraria de até duas unidades da escala (indistinguível do arredondamento), com evento de ações entre as duas datas, com FRE a mais de
    JANELA_IMPOSSIVEL dias, ou cuja tesouraria seja a metade da do balanço anterior (até duas unidades): a companhia cancelou metade da tesouraria, as emitidas já caíram e a
    sobra é que coincide com a queda (revisão do PR 152, M1; 008087 03/2014), a não ser que o anterior também seja líquido. O anterior é o último com posição mais antiga e já entregue; se repete as mesmas emitidas e a
    mesma tesouraria, vale o que vem antes dele. Sem balanço anterior, a soma vale, e tesouraria_anterior fica vazia no registro."""
    fr, evs = {}, {}
    ref_ = pl.coalesce("ref_base_fre", "data_ref") if "ref_base_fre" in fre.columns else pl.col("data_ref")
    for c, e, p, d, v, q, r in fre.filter(pl.col("emitidas") > 0).select("company_id", "especie", "data_pub", pl.col("doc_id").cast(pl.String), "versao", "emitidas", ref_.alias("_r")).iter_rows():
        fr.setdefault((c, e), []).append((p, d, v, q, r))
    for l_ in fr.values():
        l_.sort(key=lambda x: (x[0], x[2], x[1]))
    for c, e, d in ev.select("company_id", "especie", "data_ex").iter_rows():
        evs.setdefault((c, e), []).append(d)
    bal = {}
    for c, e, d, p, v, q_, t_ in itr.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"])).select("company_id", "especie", "data_ref", "data_pub", "versao", "emitidas", "tesouraria").iter_rows():
        bal.setdefault((c, e), []).append((d, p, v, q_, t_))
    for l_ in bal.values():
        l_.sort(key=lambda x: x[:3], reverse=True)
    q = itr["emitidas"].to_list()
    for i, r in enumerate(itr.select("company_id", "especie", "tipo_doc", pl.col("doc_id").cast(pl.String), "versao", "data_ref", "data_pub", "emitidas", "tesouraria").iter_rows(named=True)):
        e_, t_, k = r["emitidas"], r["tesouraria"], (r["company_id"], r["especie"])
        if r["tipo_doc"] not in ("ITR", "DFP") or not e_ or not t_ or e_ < 0 or t_ < 0 or k not in fr:
            continue
        u = 1000.0 if e_ % 1000 == 0 and t_ % 1000 == 0 else 1.0
        antes = [x for x in fr[k] if x[0] <= r["data_pub"]]
        if t_ <= 2 * u or not antes:
            continue
        p, doc, _v, qf, rf = antes[-1]
        e0, t0 = next(((x[3], x[4]) for x in bal[k] if x[0] < r["data_ref"] and x[1] <= r["data_pub"] and x[4] is not None and x[3] and (abs(x[3] - e_) > u or abs(x[4] - t_) > u)), (None, None))
        lo, hi = sorted((rf or p, r["data_ref"]))
        if (abs(e_ + t_ - qf) > u or abs((r["data_ref"] - (rf or p)).days) > JANELA_IMPOSSIVEL or any(lo < d <= hi for d in evs.get(k, ()))
                or (t0 is not None and abs(t0 - 2 * t_) <= 2 * u and abs(e0 + t0 - qf) > u)):
            continue
        q[i] = e_ + t_
        if _CORTE_ATUAL is None:
            _LIQUIDOS.append({**{c_: r[c_] for c_ in ("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", "data_pub")}, "emitidas_no_balanco": e_, "tesouraria": t_,
                              "emitidas": e_ + t_, "tesouraria_anterior": t0, "fre_doc_id": doc, "fre_data_pub": p, "fre_emitidas": qf})
    return itr.with_columns(pl.Series("emitidas", q, dtype=itr.schema["emitidas"]))


def casos_escala(E, reg_arq, itr):
    """v2.13 (PLANO_V2_13.md, V2): casos da arbitragem de escala — (a) XML incluído cuja escala aplicada (regra contra o FRE) discorda da escala declarada no documento;
    (b) todo ITR/DFP de empresa com FRE de quantidade implausível (quantidades_implausiveis da versão anterior, mais as empresas nomeadas no plano: CEG e AMCE)."""
    from comum import FONTES as _F  # noqa: F401
    a = set()
    if reg_arq.height:
        inc = reg_arq.filter(pl.col("decisao").str.starts_with("incluido"), pl.col("escala_declarada").is_not_null())
        esc = itr.filter(pl.col("especie") == "ON").select("doc_id", "escala_corrigida_x1000", "escala_evidencia").unique("doc_id")
        inc = inc.select("company_id", "doc_id", "escala_declarada").join(esc, on="doc_id", how="inner").filter(
            pl.col("escala_evidencia").is_in(["contemporanea", "posterior"]), (pl.col("escala_declarada") == "2") != pl.col("escala_corrigida_x1000"))
        a |= {(r[0], r[1]) for r in inc.select("company_id", "doc_id").iter_rows()}
    impl = set(E.ler_anterior("quantidades_implausiveis")["company_id"].unique().to_list())
    # a base mestre (eA4) roda ANTES do e02; instrumentos (e03) ainda não existe numa rodada limpa
    impl |= set(E.ler_dado("base_mestre_diaria", columns=["ticker", "company_id"]).filter(pl.col("ticker").is_in(["CEGR3", "AMCE3"]))["company_id"].unique().to_list())
    b = {(r[0], r[1]) for r in itr.filter(pl.col("company_id").is_in(sorted(impl)), pl.col("tipo_doc").is_in(["ITR", "DFP"])).select("company_id", "doc_id").unique().iter_rows()}
    return a | b, sorted(impl)


def arbitro_escala(itr, fre, ev, casos):
    """v2.13 (PLANO_V2_13.md, V2): árbitro INTERNO da escala. Para cada ITR/DFP-caso (por espécie, quantidade positiva), o árbitro é o documento de quantidade mais próximo no
    tempo (data de referência) da mesma empresa e espécie que NÃO é caso e não é FRE publicado dentro do período dos casos da empresa (FRE com erro de unidade conhecido não arbitra).
    A quantidade do árbitro é levada à data do caso pelos eventos do razão. Entre as leituras x1 e x1000 do caso fica a de menor |ln(leitura / árbitro)|; se as duas ficam a mais de
    x5 do árbitro, o caso é inconclusivo e mantém a regra atual. A troca vale para emitidas e tesouraria do mesmo documento (as duas espécies seguem a decisão da ON quando ela decide;
    senão a da PN). Devolve (itr arbitrado, registro)."""
    cum_em = _cum_eventos(ev)
    L5 = math.log(5)
    ck = {d for _, d in casos}
    cia_casos = {}
    for c, d in casos:
        cia_casos.setdefault(c, set()).add(d)
    docs = pl.concat([itr.select("company_id", "especie", "tipo_doc", "doc_id", "data_ref", "data_pub", "emitidas"),
                      fre.select("company_id", "especie", pl.lit("FRE").alias("tipo_doc"), "doc_id", "data_ref", "data_pub", "emitidas")], how="vertical_relaxed").filter(
        pl.col("emitidas") > 0, pl.col("company_id").is_in(sorted(cia_casos)))
    janela = {}
    for c, ds in cia_casos.items():
        x = itr.filter(pl.col("company_id") == c, pl.col("doc_id").is_in(sorted(ds)))
        if x.height:
            janela[c] = (x["data_ref"].min(), x["data_pub"].max())
    reg = []
    for r in itr.filter(pl.col("doc_id").is_in(sorted(ck)), pl.col("emitidas") > 0).sort("company_id", "doc_id", "especie").iter_rows(named=True):
        c, esp = r["company_id"], r["especie"]
        ini, fim = janela.get(c, (None, None))
        cand = docs.filter(pl.col("company_id") == c, pl.col("especie") == esp, ~pl.col("doc_id").is_in(sorted(ck)),
                           ~((pl.col("tipo_doc") == "FRE") & (pl.col("data_pub") >= ini) & (pl.col("data_pub") <= fim)) if ini else pl.lit(True))
        if cand.height == 0:
            reg.append({**{k: r[k] for k in ("company_id", "especie", "tipo_doc", "doc_id", "data_ref")}, "leitura_atual": r["emitidas"], "x1000_atual": r["escala_corrigida_x1000"],
                        "arbitro_doc_id": None, "arbitro_tipo": None, "arbitro_data_ref": None, "arbitro_projetado": None, "decisao": "inconclusivo_sem_arbitro"})
            continue
        cand = cand.with_columns((pl.col("data_ref") - pl.lit(r["data_ref"])).dt.total_days().abs().alias("_dd")).sort("_dd", "doc_id")
        a = cand.row(0, named=True)
        q_arb = a["emitidas"] * math.exp(cum_em((c, esp), r["data_ref"]) - cum_em((c, esp), a["data_ref"]))
        atual = r["emitidas"]
        alt = atual / 1000 if r["escala_corrigida_x1000"] else atual * 1000
        d_at, d_alt = abs(math.log(atual / q_arb)), abs(math.log(alt / q_arb))
        dec = "inconclusivo_longe_do_arbitro" if min(d_at, d_alt) > L5 else ("mantem" if d_at <= d_alt else "troca")
        reg.append({**{k: r[k] for k in ("company_id", "especie", "tipo_doc", "doc_id", "data_ref")}, "leitura_atual": atual, "x1000_atual": r["escala_corrigida_x1000"],
                    "arbitro_doc_id": a["doc_id"], "arbitro_tipo": a["tipo_doc"], "arbitro_data_ref": a["data_ref"], "arbitro_projetado": q_arb, "decisao": dec})
    sch = {"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "data_ref": pl.Date, "leitura_atual": pl.Float64, "x1000_atual": pl.Boolean,
           "arbitro_doc_id": pl.String, "arbitro_tipo": pl.String, "arbitro_data_ref": pl.Date, "arbitro_projetado": pl.Float64, "decisao": pl.String}
    rg = pl.DataFrame(reg, schema=sch)
    # decisão por documento: a da ON quando decisiva; senão a da PN
    pri = {"ON": 0, "PN": 1}
    por_doc = {}
    for x in sorted(rg.filter(pl.col("decisao").is_in(["mantem", "troca"])).iter_rows(named=True), key=lambda x: (x["doc_id"], pri[x["especie"]])):
        por_doc.setdefault(x["doc_id"], x["decisao"])
    trocar = sorted(d for d, v in por_doc.items() if v == "troca")
    t = pl.col("doc_id").is_in(trocar)
    out = itr.with_columns(pl.when(t & pl.col("escala_corrigida_x1000")).then(pl.col("emitidas") / 1000).when(t).then(pl.col("emitidas") * 1000).otherwise(pl.col("emitidas")).alias("emitidas"),
                           pl.when(t & pl.col("escala_corrigida_x1000")).then(pl.col("tesouraria") / 1000).when(t).then(pl.col("tesouraria") * 1000).otherwise(pl.col("tesouraria")).alias("tesouraria"),
                           pl.when(t).then(~pl.col("escala_corrigida_x1000")).otherwise(pl.col("escala_corrigida_x1000")).alias("escala_corrigida_x1000"),
                           pl.when(t).then(pl.lit("arbitro_interno")).otherwise(pl.col("escala_evidencia")).alias("escala_evidencia"))
    rg = rg.with_columns(pl.col("doc_id").is_in(trocar).alias("escala_trocada_no_documento"))
    return out, rg


import comum as _cm_b2  # noqa: E402


LIVRADO = {"livrado_do_documento": pl.String, "livrado_ln_razao": pl.Float64, "livrado_para_leitura": pl.String}
_LIVRADOS = []                       # registro dos documentos que a regra livra, por corte (acoes_docs_livrados_triagem)
ESQUEMA_LIVRADOS = {"corte": pl.Date, "company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64,
                    "data_ref_efetiva": pl.Date, "data_pub": pl.Date, "emitidas": pl.Float64, "vizinho_restante": pl.String, "ln_razao_restante": pl.Float64, **LIVRADO}


def _sem_balanco_antigo(g, i, rp, rn, ev_tipo):
    """marketdata (fase E, E5av; chave REAPRESENTACAO_ANTIGA_NAO_CONDENA; cartão do pesquisador de 22/12/2026, "Não pode, em nenhuma companhia"): o ITR/DFP reapresentado
    (versao > 1) com referência anterior à do documento julgado é o balanço de uma data antiga e não o condena. Refaz o julgamento do documento já condenado sem ele, contra
    o outro vizinho (desvio > x50); só livra documento, nunca descarta outro, e por isso vale só na
    triagem final: o FRE que caiu na primeira passada não serve de comparação para a quantidade impossível (011215, FRE 105171). O livrado guarda quem deixou de condená-lo e a razão (ln) e vai para leitura quando não sobra
    vizinho que o julgue ou quando a razão é de mil vezes (0,5%), que é a do erro de unidade. Devolve (descartado, evidencia, (documento, ln da razão, causa da leitura))."""
    refs = g["data_ref_efetiva"]
    velho = lambda j: g["tipo_doc"][j] in ("ITR", "DFP") and g["versao"][j] > 1 and None not in (refs[i], refs[j]) and refs[j] < refs[i]
    lados = [(j, r_, velho(j)) for j, r_ in ((i - 1, rp), (i + 1, rn)) if r_ is not None]
    fora, resto = [x for x in lados if x[2]], [x for x in lados if not x[2]]
    if not fora:
        return True, ev_tipo, (None, None, None)
    if any(abs(r_) > math.log(50) for _, r_, _v in resto):
        return True, "contemporanea" if resto[0][0] < i else "posterior", (None, None, None)
    nome = lambda j: f"{g['tipo_doc'][j]} {g['doc_id'][j]} v{g['versao'][j]}"
    razao = max((r_ for _, r_, _v in fora), key=abs)
    causas = (["sem_outro_vizinho"] if not resto else []) + (["razao_de_mil"] if any(abs(abs(r_) - math.log(1000)) <= 0.005 for _, r_, _v in fora) else [])
    livre = (" | ".join(nome(j) for j, _r, _v in fora), razao, "+".join(causas) or None)
    _LIVRADOS.append((_CORTE_ATUAL, *(g[k][i] for k in ("company_id", "especie", "tipo_doc")), str(g["doc_id"][i]), g["versao"][i], refs[i],
                      g["data_pub"][i], g["emitidas"][i], nome(resto[0][0]) if resto else None, resto[0][1] if resto else None, *livre))
    return False, "nenhuma", livre


def triagem(emit, ev, primeira=False):
    """Valor isolado incompatível com os vizinhos (> x5 de AMBOS, vizinhos concordantes em x2; ou > x50 do único vizinho) é erro de unidade/data da fonte e não é usado.
    evidencia_exclusao: contemporanea = bastaria o documento ANTERIOR (desvio >= x50 contra o anterior); posterior = depende do documento seguinte.
    v2.25 (b, regra B2; cartão do pesquisador de 07/12/2026, 18:22 UTC): para um FRE, o vizinho SEGUINTE (na ordem de entrega) não conta quando a referência dele é anterior à
    data de aprovação do capital que o FRE informa (quadro 17.1): esse documento descreve o capital de antes da aprovação, e não serve para julgar o FRE. O FRE é então
    julgado só contra o anterior (desvio > x50), como na regra de vizinho único."""
    cum = ev.with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum")).select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data")
    tot = cum.group_by("company_id", "especie").agg(pl.col("_cum").max().alias("_tot"))
    e = emit.filter(pl.col("emitidas") > 0).sort("data_ref_efetiva").join_asof(cum.rename({"data": "data_ref_efetiva"}), on="data_ref_efetiva", by=["company_id", "especie"], strategy="backward").join(tot, on=["company_id", "especie"], how="left")
    e = e.with_columns((pl.col("_tot").fill_null(0.0) - pl.col("_cum").fill_null(0.0)).alias("_depois")).with_columns((pl.col("emitidas") * pl.col("_depois").exp()).alias("q_normalizada")).sort(*ORDEM_DOCS)
    L5, L50, L2 = math.log(5), math.log(50), math.log(2)
    res = []
    for (cid, esp), g in e.group_by(["company_id", "especie"], maintain_order=True):
        q = g["q_normalizada"].to_list()
        n = len(q)
        for i in range(n):
            rp = math.log(q[i] / q[i - 1]) if i > 0 and q[i - 1] > 0 else None
            rn = math.log(q[i] / q[i + 1]) if i < n - 1 and q[i + 1] > 0 else None
            rn_b2 = None
            if _QUADRO_DESATUALIZADO:          # marketdata (chave VIZINHO_COM_QUADRO_DESATUALIZADO): FRE com quadro 17.1 desatualizado não julga o vizinho
                dz_ = lambda j: g["tipo_doc"][j] == "FRE" and (cid, str(g["doc_id"][j]), g["versao"][j], esp) in _QUADRO_DESATUALIZADO
                if rp is not None and dz_(i - 1):
                    rp = None
                if rn is not None and dz_(i + 1):
                    rn = None
            if _cm_b2.B2_REFERENCIA_ANTES_DA_APROVACAO and rn is not None and g["tipo_doc"][i] == "FRE":      # v2.25 (b): B2 (marketdata: com chave)
                ap = g["data_autorizacao_17_1"][i]
                if ap is not None and g["data_ref_efetiva"][i + 1] < ap:
                    rn_b2, rn = rn, None
            flag, ev_tipo = False, "nenhuma"
            if rp is not None and rn is not None:
                viz = abs(math.log(q[i - 1] / q[i + 1])) if q[i - 1] > 0 and q[i + 1] > 0 else 99
                flag = abs(rp) > L5 and abs(rn) > L5 and viz <= L2
                if flag:
                    ev_tipo = "contemporanea" if abs(rp) >= L50 else "posterior"
            elif rp is not None:
                flag = abs(rp) > L50
                ev_tipo = "contemporanea" if flag else "nenhuma"
            elif rn is not None:
                flag = abs(rn) > L50
                ev_tipo = "posterior" if flag else "nenhuma"
            if flag and rn_b2 is not None and _cm_b2.B2_VIZINHO_CONCORDANTE and abs(rn_b2) <= L2:
                # item 8 (medição): o vizinho do B2 não condena o FRE, mas, se concorda com ele (até 2x), o FRE não cai
                flag, ev_tipo = False, "nenhuma"
            livre = ()
            if _cm_b2.REAPRESENTACAO_ANTIGA_NAO_CONDENA:
                livre = (None, None, None)
                if flag and not primeira:             # E5aw (011215): na primeira passada o livrado viraria a régua da quantidade impossível e condenaria outros
                    flag, ev_tipo, livre = _sem_balanco_antigo(g, i, rp, rn, ev_tipo)
            res.append((cid, esp, g["doc_id"][i], g["versao"][i], g["tipo_doc"][i], flag, ev_tipo, rp, rn, *livre))
    r = pl.DataFrame(res, schema=["company_id", "especie", "doc_id", "versao", "tipo_doc", "descartado_por_inconsistencia", "evidencia_exclusao", "ln_razao_anterior", "ln_razao_proximo"]
                     + (list(LIVRADO) if _cm_b2.REAPRESENTACAO_ANTIGA_NAO_CONDENA else []), orient="row", schema_overrides=LIVRADO if _cm_b2.REAPRESENTACAO_ANTIGA_NAO_CONDENA else None,
                     infer_schema_length=None)
    out = emit.join(r, on=["company_id", "especie", "doc_id", "versao", "tipo_doc"], how="left").join(e.select("company_id", "especie", "doc_id", "versao", "tipo_doc", "q_normalizada"), on=["company_id", "especie", "doc_id", "versao", "tipo_doc"], how="left")
    return out.with_columns(pl.col("descartado_por_inconsistencia").fill_null(False), pl.col("evidencia_exclusao").fill_null("nenhuma"))


def valor_capital_por_doc(fre):
    """v2.25 (revisão, item 5): valor do capital (R$) de cada FRE, com ordenação completa e a primeira linha (determinístico)."""
    v = fre.filter(pl.col("valor_capital").is_not_null()).select(pl.col("doc_id").cast(pl.String), "versao", "valor_capital")
    v = v.sort("doc_id", "versao", "valor_capital").unique("doc_id", keep="first", maintain_order=True)
    return {r_["doc_id"]: r_["valor_capital"] for r_ in v.iter_rows(named=True)}


def impossiveis_contra_fre(emit, ev, kd):
    """v2.25 (a; cartão do pesquisador de 07/12/2026, 17:51 UTC: "os três critérios, janela 400 dias"). Regra igual para todas as companhias, por espécie de cada ITR/DFP
    com quantidade positiva: quando a quantidade é IMPOSSÍVEL diante do FRE entregue até a entrega do próprio ITR/DFP, o ITR/DFP não é usado nessa espécie e vale o
    documento seguinte (em geral o FRE). Mecanismo: o ITR pede a quantidade em unidades, mas a companhia às vezes digita em milhares, repete a outra espécie ou põe o
    valor do capital em reais no campo de quantidade; o FRE do mesmo período, que tem o quadro do capital, mostra o número certo.
      FRE de comparação: o FRE da mesma espécie de entrega mais recente até a entrega do ITR/DFP (desempate: maior versão, doc_id), não descartado antes da triagem, com
      referência a até 400 dias da referência do ITR/DFP e sem conversão entre espécies (conversoes_classe) entre as duas referências.
      Quantidade esperada na referência do ITR/DFP: a do FRE pela normalização de eventos da triagem (q_normalizada); com aumento/redução do FRE entre as referências
      (entregue até a entrega do ITR/DFP), a do FRE levada pelos eventos e somada aos fluxos (cada conjunto possível de fluxos é uma candidata).
      Impossível (basta um): (i) ITR / esperada = 10^k, k != 0, a 2%; (ii) o FRE traz zero na espécie, o ITR traz quantidade positiva, sem aumento da espécie entre as
      referências, e a quantidade é a da outra espécie do MESMO documento x 10^k a 2%; (iii) a quantidade é o valor do capital do FRE em reais ou em milhares de reais a 0,5%
      e difere da esperada por 2 vezes ou mais.
    Devolve as chaves (kd + especie) descartadas e guarda o registro em _IMPOSSIVEIS_D225."""
    global _IMPOSSIVEIS_D225
    from datetime import timedelta as _td
    cum = ev.with_columns(pl.col("razao").log().cum_sum().over("company_id", "especie").alias("_cum")).select("company_id", "especie", pl.col("data_ex").alias("data"), "_cum").sort("data")
    tot = cum.group_by("company_id", "especie").agg(pl.col("_cum").max().alias("_tot"))
    e = emit.filter(pl.col("emitidas") >= 0).sort("data_ref_efetiva").join_asof(cum.rename({"data": "data_ref_efetiva"}), on="data_ref_efetiva", by=["company_id", "especie"],
                                                                                 strategy="backward").join(tot, on=["company_id", "especie"], how="left")
    e = e.with_columns((pl.col("emitidas") * (pl.col("_tot").fill_null(0.0) - pl.col("_cum").fill_null(0.0)).exp()).alias("_qn"))
    itr = e.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"]), pl.col("emitidas") > 0)
    fre = e.filter(pl.col("tipo_doc") == "FRE")
    if itr.height == 0 or fre.height == 0:
        _IMPOSSIVEIS_D225 = []
        return pl.DataFrame(schema={**{k: emit.schema[k] for k in kd}, "especie": pl.String})
    outra = e.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"])).select(*kd, pl.when(pl.col("especie") == "ON").then(pl.lit("PN")).otherwise(pl.lit("ON")).alias("especie"),
                                                                      pl.col("emitidas").alias("_q_outra"))
    fre_s = fre.sort("company_id", "especie", "data_pub", "versao", "doc_id").select(
        "company_id", "especie", pl.col("data_pub").alias("_pub_f"), pl.col("doc_id").alias("doc_fre"), pl.col("versao").alias("versao_fre"),
        pl.col("data_ref_efetiva").alias("ref_fre"), pl.col("emitidas").alias("q_fre"), pl.col("_qn").alias("_qn_fre")).unique(["company_id", "especie", "_pub_f"], keep="last", maintain_order=True)
    c = itr.with_columns(pl.col("data_pub").alias("_pub_f")).sort("_pub_f").join_asof(fre_s.sort("_pub_f"), on="_pub_f", by=["company_id", "especie"], strategy="backward")
    c = c.filter(pl.col("doc_fre").is_not_null()).join(outra, on=kd + ["especie"], how="left")
    reg, fora = [], []
    L10 = math.log(10)
    for r in c.iter_rows(named=True):
        ri, rf = r["data_ref_efetiva"], r["ref_fre"]
        if ri is None or rf is None or abs((rf - ri).days) > JANELA_IMPOSSIVEL:
            continue
        lo, hi = min(ri, rf), max(ri, rf)
        if any(lo < dc <= hi for dc in _CONV_D225.get(r["company_id"], [])):
            continue
        chave = (r["company_id"], r["especie"])
        corte = r["data_pub"]
        q_itr, q_fre = r["emitidas"], r["q_fre"]
        F = math.exp(sum(math.log(x) for (dx, x) in _EV_D225.get(chave, []) if lo < dx <= hi))
        somas = _somas_fluxos(chave, lo, hi, corte) if corte is not None else [0.0]     # item 2: sem data de entrega nada é conhecido
        if somas == [0.0] and r["_qn_fre"] and r["_qn_fre"] > 0:
            esperadas = [q_itr * r["_qn_fre"] / r["_qn"]]
        else:
            esperadas = [(q_fre * F + s_) if rf <= ri else (q_fre - s_) / F for s_ in somas]
        esperadas = [x for x in esperadas if x and x > 0]
        crit = None
        for x in esperadas:
            lr = math.log(q_itr / x)
            k = round(lr / L10)
            if 1 <= abs(k) <= 3 and abs(lr - k * L10) <= _TOL_P10:          # item 2: só x10, x100, x1000 (decisão de 07/12)
                crit = f"escala_10^{k}"
                break
        if crit is None and q_fre == 0 and not any(lo < d_ <= hi and e_ is not None and corte is not None and e_ <= corte and q_ > 0 for (d_, e_, q_) in (_FLUXOS_D42 or {}).get(chave, [])):
            qo = r["_q_outra"]
            if qo and qo > 0:
                l10 = math.log10(q_itr / qo)
                if abs(round(l10)) <= 3 and abs(l10 - round(l10)) <= math.log10(1.02):
                    crit = "classe_copia_da_outra_especie"
        if crit is None:
            vc = _VALOR_CAPITAL_D225.get(str(r["doc_fre"]))
            if vc and vc > 0 and esperadas and min(abs(math.log(q_itr / x)) for x in esperadas) >= math.log(2):
                if abs(q_itr - vc) <= _TOL_CAPITAL_REAIS * vc or abs(q_itr - vc / 1000) <= _TOL_CAPITAL_REAIS * vc / 1000:
                    crit = "capital_em_reais"
        if crit is None:
            continue
        # item 2: a potência de 10 vem só do evento? (sem os eventos entre as referências, a razão ITR/FRE não seria 10^k): registrado à parte
        so_ev = False
        if crit.startswith("escala") and abs(math.log(F)) > 1e-9:
            brutas = [x for x in ((q_fre + s_) if rf <= ri else (q_fre - s_) for s_ in somas) if x and x > 0]
            so_ev = not any(1 <= abs(round(math.log(q_itr / x) / L10)) <= 3 and abs(math.log(q_itr / x) - round(math.log(q_itr / x) / L10) * L10) <= _TOL_P10
                            for x in brutas)
            # medição (chave REGRA_A_POTENCIA_BRUTA, padrão desligada): a potência vinda do evento só vale se o evento explica sozinho (ITR igual ao FRE bruto e fator 10^k)
            if so_ev and _cm_b2.REGRA_A_POTENCIA_BRUTA:
                l10f = math.log10(F)
                if not (abs(round(l10f)) >= 1 and abs(l10f - round(l10f)) <= math.log10(1 + _TOL_P10) and any(abs(math.log(q_itr / x)) <= _TOL_P10 for x in brutas)):
                    continue
        fora.append({**{k: r[k] for k in kd}, "especie": r["especie"]})
        reg.append({**{k: r[k] for k in kd}, "especie": r["especie"], "data_ref_efetiva": ri, "data_pub": r["data_pub"], "emitidas": q_itr, "criterio": crit,
                    "doc_fre": str(r["doc_fre"]), "versao_fre": r["versao_fre"], "ref_fre": rf, "emitidas_fre": q_fre,
                    "esperada": esperadas[0] if esperadas else None, "valor_capital_fre": _VALOR_CAPITAL_D225.get(str(r["doc_fre"])),
                    "fator_eventos": F, "potencia_so_por_evento": so_ev})
    _IMPOSSIVEIS_D225 = reg
    return pl.DataFrame(fora, schema={**{k: emit.schema[k] for k in kd}, "especie": pl.String})


def corroboracao(emit, led):
    """Marca documentos ITR/DFP com versão > 1 cujo valor armazenado é corroborado por outro documento publicado até pub_primeira."""
    cand = emit.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"]), pl.col("versao") > 1, pl.col("pub_primeira").is_not_null()).select(
        "company_id", "especie", "doc_id", "versao", "data_ref", "pub_primeira", pl.col("emitidas").alias("q_c"))
    outros = emit.select("company_id", "especie", pl.col("doc_id").alias("doc_o"), pl.col("data_ref").alias("ref_o"), pl.col("data_pub").alias("pub_o"), pl.col("emitidas").alias("q_o"))
    j = cand.join(outros, on=["company_id", "especie"]).filter(pl.col("doc_o") != pl.col("doc_id"), pl.col("pub_o") <= pl.col("pub_primeira"), (pl.col("ref_o") - pl.col("data_ref")).dt.total_days().abs() <= DIAS_CORROB)
    j = j.filter(((pl.col("q_c") / pl.col("q_o")) - 1).abs() <= TOL_CORROB)
    # sem evento de ações da empresa entre as referências
    ev = led.select("company_id", pl.col("data_ex").alias("d_ex"))
    ok = []
    evd = {k[0]: v["d_ex"].to_list() for k, v in ev.group_by("company_id")}
    for r in j.iter_rows(named=True):
        lo, hi = sorted([r["data_ref"], r["ref_o"]])
        if not any(lo < d <= hi for d in evd.get(r["company_id"], [])):
            ok.append((r["company_id"], r["especie"], r["doc_id"], r["versao"], str(r["doc_o"]), r["pub_o"], r["ref_o"]))
    # v2.22 (DECLARACOES_V2_22.md, D60): o corroborante MAIS CEDO (menor entrega; desempate pelo doc_id) fica registrado como fonte comprobatória (critérios inalterados)
    k = pl.DataFrame(ok, schema={"company_id": pl.String, "especie": pl.String, "doc_id": emit.schema["doc_id"], "versao": pl.Int64, "corroboracao_doc_id": pl.String,
                                 "corroboracao_publicacao": pl.Date, "corroboracao_data_ref": pl.Date}, orient="row").sort(
        "company_id", "especie", "doc_id", "versao", "corroboracao_publicacao", "corroboracao_doc_id", "corroboracao_data_ref").unique(
        ["company_id", "especie", "doc_id", "versao"], keep="first", maintain_order=True).with_columns(pl.lit(True).alias("corroborado_por_documento_contemporaneo")) if ok else \
        pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "doc_id": emit.schema["doc_id"], "versao": pl.Int64, "corroboracao_doc_id": pl.String,
                             "corroboracao_publicacao": pl.Date, "corroboracao_data_ref": pl.Date, "corroborado_por_documento_contemporaneo": pl.Boolean})
    return emit.join(k, on=["company_id", "especie", "doc_id", "versao"], how="left").with_columns(pl.col("corroborado_por_documento_contemporaneo").fill_null(False))


_VERIF = None      # v2.16 (D19): na variante só documentadas, {(company_id, doc_id, regra)} verificados por leitura; None = todas as regras valem


_FLUXOS_D42 = None          # v2.19 (D42): {(empresa, espécie): [(data do aumento/redução, entrega do FRE)]}
_D43_REG = []               # v2.19 (D43): candidatos dos aumentos informados por mais de um FRE
import comum as _cm49
_D49_ATIVA = _cm49.CRITERIO not in ("contemporanea", "retrospectiva_so_documentadas")      # v2.19 (D49): fora da contemporânea (e do T4) e da sensibilidade só documentadas


_EV_D225 = {}                        # v2.25 (a): razões dos eventos por (companhia, espécie)


def carregar_datas_fluxos(E):
    """v2.19 (D42): datas dos aumentos e reduções do FRE (dados abertos), com a entrega, para a confirmação da D10 não atravessar mudança de capital."""
    global _FLUXOS_D42
    a = E.ler_v2("fre_aumento").filter(pl.col("Tipo_Subscricao") != "Sem emissão de ações").with_columns(
        pl.coalesce(pl.col("Data_Emissao").str.to_date(strict=False), pl.col("Data_Deliberacao").str.to_date(strict=False)).alias("data"),
        pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
    r = E.ler_v2("fre_reducao").with_columns(pl.col("Data_Reducao").str.to_date(strict=False).alias("data"), pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
    partes = []
    for t, sinal in ((a, 1.0), (r, -1.0)):
        for esp, col in (("ON", "Quantidade_Acoes_Ordinarias"), ("PN", "Quantidade_Acoes_Preferenciais")):
            partes.append(t.filter(num(col).fill_null(0) > 0).select("company_id", pl.lit(esp).alias("especie"), "data", "entrega", "ID_Documento", (num(col) * sinal).alias("q")))
    # v2.19 (D49): soma por FRE (empresa, espécie, data, documento) e entrega; cada FRE é um candidato para a data
    x = pl.concat(partes).filter(pl.col("data").is_not_null(), pl.col("entrega").is_not_null()).group_by("company_id", "especie", "data", "ID_Documento").agg(
        pl.col("entrega").min(), pl.col("q").sort().sum()).sort("company_id", "especie", "data", "entrega", "q")
    d = {}
    for row in x.iter_rows(named=True):
        d.setdefault((row["company_id"], row["especie"]), []).append((row["data"], row["entrega"], row["q"]))
    _FLUXOS_D42 = d


def _fluxo_no_intervalo(chave, d0, d1, corte):
    """v2.19 (D42): há aumento ou redução do FRE (entregue até o corte) com data em (d0, d1]?"""
    return bool(_FLUXOS_D42) and any(d0 < d <= d1 and (corte is None or e <= corte) for (d, e, _q) in _FLUXOS_D42.get(chave, []))


def _fluxo_alem_do_evento(chave, d0, d1, corte, q0, fator):
    """v2.23 (DECLARACOES_V2_23.md, D65): como _fluxo_no_intervalo, mas a data cujo aumento/redução do FRE é o PRÓPRIO evento (acréscimo = q0 x (fator − 1), 1%; bonificação
    registrada no FRE como aumento, que o motor já desconsidera como duplicata de bonificação) não conta como fluxo."""
    datas = {}
    for (d, e, q) in (_FLUXOS_D42 or {}).get(chave, []):
        if d0 < d <= d1 and (corte is None or e <= corte):
            datas.setdefault(d, []).append(q)
    inc = (q0 or 0.0) * ((fator or 1.0) - 1.0)
    return any(not (abs(inc) > 0 and any(abs(q / inc - 1) <= 0.01 for q in qs)) for qs in datas.values())


def _somas_fluxos(chave, d0, d1, corte):
    """v2.19 (D49): somas possíveis dos aumentos/reduções do FRE com data em (d0, d1] (cada data: um conjunto de um FRE; até 64 combinações)."""
    import itertools
    por_data = {}
    for (d, e, q) in (_FLUXOS_D42 or {}).get(chave, []):
        if d0 < d <= d1 and (corte is None or e <= corte):
            por_data.setdefault(d, set()).add(round(q))
    if not por_data:
        return [0.0]
    opcoes = [sorted(v) for _, v in sorted(por_data.items())]
    if math.prod(len(o) for o in opcoes) > 64:
        opcoes = [[o[-1]] for o in opcoes]
    return sorted({float(sum(c)) for c in itertools.product(*opcoes)})


def _aut_ok_d41(doc, dx):
    """v2.19 (D41): FRE só vale como base pós-evento antecipada (ou como confirmação dela) se a autorização do quadro 17.1 for no máximo 120 dias anterior à data ex;
    ITR/DFP e documentos curados não têm o quadro e valem como estão."""
    if doc["tipo_doc"] != "FRE":
        return True
    au = doc.get("data_autorizacao_17_1")
    return au is not None and au >= dx - __import__("datetime").timedelta(days=120)


_APROV_D35 = {}      # marketdata (D35_QUADRO_DEPOIS_DA_APROVACAO): {(company_id, data_ex): data de aprovação do evento no razão}


def _aut_depois_da_aprovacao_d35(doc, cid, dx):
    """marketdata (leitura da 025461 2026-10, chave D35_QUADRO_DEPOIS_DA_APROVACAO): na D35, o FRE só é base pós-evento (ou a confirma) se o quadro 17.1 foi
    autorizado na data de aprovação do evento ou depois; quadro autorizado antes da aprovação não pode trazer o número de depois do evento (025461: quadro de
    30/04/2026, grupamento 1:20 aprovado em 27/07 e ex em 28/08; v7 e v8 iguais ao v6 só porque nenhum dos três mudou o quadro). Sem a data de aprovação no
    razão, vale como antes. ITR/DFP e documentos curados não têm o quadro e valem como estão."""
    import comum as _cm
    if not _cm.D35_QUADRO_DEPOIS_DA_APROVACAO or doc["tipo_doc"] != "FRE":
        return True
    ap = _APROV_D35.get((cid, dx))
    au = doc.get("data_autorizacao_17_1")
    return ap is None or (au is not None and au >= ap)


def alinhar_base(emit, ev):
    """BASE DA CAPA do ITR/DFP: a composição do capital da capa pode estar na base ANTERIOR ou POSTERIOR a um desdobramento/grupamento/bonificação ocorrido entre a data do balanço e a entrega
    (MGLU 3T20 e Sinqia 3T19 em base posterior; LCAM 3T19 e Méliuz 3T21 v1 em base anterior). Decide-se com o documento ANTERIOR da mesma espécie, publicado até a entrega (evidência contemporânea):
    se q/q_anterior projetado até a data do balanço bate (<1%) = base anterior; se bate só projetado até a entrega (<1%) = base posterior (a referência efetiva passa a ser a entrega, pois os eventos
    já estão na quantidade); senão indeterminada (referência do balanço, com marca)."""
    import bisect
    cumd = {}
    for (cid, esp), g in ev.group_by(["company_id", "especie"]):
        gg = g.sort("data_ex")
        cum, acc = [], 0.0
        for r in gg.iter_rows(named=True):
            acc += math.log(r["razao"])
            cum.append((r["data_ex"], acc))
        cumd[(cid, esp)] = ([x[0] for x in cum], [x[1] for x in cum])

    def cum_em(chave, data):
        if chave not in cumd:
            return 0.0
        ds, cs = cumd[chave]
        i = bisect.bisect_right(ds, data)
        return cs[i - 1] if i else 0.0
    linhas = []
    exd = {}
    for (cid, esp), g in ev.group_by(["company_id", "especie"]):
        exd[(cid, esp)] = sorted(zip(g["data_ex"].to_list(), g["razao"].to_list()))
    corte_fl = emit["data_pub"].max()            # v2.19 (D42): na contemporânea, só fluxos de FRE entregues até o último documento em uso
    for (cid, esp), g in emit.sort("data_ref", "data_pub").group_by(["company_id", "especie"], maintain_order=True):
        docs = g.to_dicts()
        chave = (cid, esp)
        for i, x in enumerate(docs):
            base, ref_ef, ln_pre, ln_post, fator_base = "sem_evento_no_intervalo", x["data_ref"], None, None, None
            if x["tipo_doc"] == "FRE" and x.get("ref_base_fre") is not None:
                base, ref_ef = "pre_evento_quadro_17_1_desatualizado", x["ref_base_fre"]          # v2.14 (C5)
            elif x["tipo_doc"] == "FRE" and x.get("evento_pos_razao") is not None and x["emitidas"]:
                # v2.14 (C6, GRND3): quadro 17.1 já na base posterior a evento aprovado antes da entrega e com data ex DEPOIS dela -> referência efetiva = data ex
                for (dx, rz) in exd.get(chave, []):
                    # o MESMO evento do 17.3: data ex entre a aprovação e 120 dias depois dela (eventos recorrentes de mesma razão em outros anos não contam)
                    if x["data_ref"] < dx <= x["evento_pos_aprovado_em"] + __import__("datetime").timedelta(days=120) and dx >= x["evento_pos_aprovado_em"] and rz                             and abs(math.log(rz / x["evento_pos_razao"])) < 0.01:
                        # o número é levado à base de ANTES do evento e vale na véspera da data ex (o evento entra pelo motor na data ex, como os demais);
                        # o valor do documento fica em emitidas_no_documento
                        base, ref_ef, fator_base = "pos_evento_quadro_17_1_antecipado", dx - __import__("datetime").timedelta(days=1), rz
                        # marketdata (leitura da 012653 FRE 34021, chave C6_17_3_DO_RAD): outro evento da espécie com data ex entre a referência do FRE e a data
                        # ex deste (desdobramento 5:1 ex 25/03/2014 antes da bonificação ex 26/03) não está no número do FRE: a véspera da data ex o contaria como
                        # já aplicado; o número levado à base anterior vale então na própria referência do FRE
                        if _cm_b2.C6_17_3_DO_RAD and any(x["data_ref"] < d2 < dx for (d2, r2) in exd.get(chave, []) if r2 and abs(math.log(r2)) > 0.005):
                            ref_ef = x["data_ref"]
                        break
            # v2.16 (D19): na variante só documentadas a D10 só vale para documento verificado por leitura
            if x["tipo_doc"] == "FRE" and base == "sem_evento_no_intervalo" and x.get("data_autorizacao_17_1") is not None and x["emitidas"] and x["emitidas"] > 0 \
                    and (_VERIF is None or (cid, str(x["doc_id"]), "D10") in _VERIF):
                # v2.15 (D10, CTSA 2023 e BLAU3 2025): o 17.3 do próprio FRE não decide -> a base do número é escolhida pelo documento ANTERIOR da espécie (referência antes da
                # do FRE, publicado até a entrega), levado a cada data candidata: (a) a autorização do quadro 17.1 e cada data ex entre ela e a referência (número desatualizado);
                # (b) cada data ex DEPOIS da entrega, até 120 dias da autorização (número já depois de evento aprovado e ainda não ex: C6 sem 17.3); a referência do FRE também é
                # candidata (sem mudança). A melhor a <1% decide; sem reconciliação, nada muda.
                au_ = x["data_autorizacao_17_1"]
                _td = __import__("datetime").timedelta
                exs_ = [dx for (dx, rz) in exd.get(chave, []) if au_ < dx <= x["data_ref"]]
                # v2.19 (D42): datas ex da mesma espécie a até 5 dias uma da outra são o MESMO evento em classes diferentes (011398: grupamento 100:1 da PNA em 19/01/2015 e
                # da PNB em 20/01/2015); a data intermediária não é candidata (estado parcial)
                exs_ = [dx for dx in exs_ if not any(dx < d2 <= dx + _td(days=5) for (d2, _r) in exd.get(chave, []))]
                pos_ = [(dx, rz) for (dx, rz) in exd.get(chave, []) if dx > max(x["data_pub"], x["data_ref"]) and au_ <= dx <= au_ + _td(days=120) and rz]
                ant_ = [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0]
                if (exs_ or pos_) and ant_:
                    # v2.19 (DECLARACOES_V2_19.md, D42): comparadores = o documento anterior E o último com referência até a autorização do 17.1 (o número do quadro é o da
                    # autorização; mudança de capital entre a autorização e o documento anterior — 008087: cancelamento de tesouraria no 1T14 — não pode esconder a defasagem)
                    melhor = None
                    # marketdata (chave D42_UM_SO_ATE_O_QUADRO): se o anterior já é o último até a autorização, não há segundo comparador; o penúltimo pode ter por acaso o número
                    # do quadro (024112: 55,08 tri na ata de 12/01/2026, 693,98 tri no FRE de 26/01 e 54,73 tri no de 27/02, já grupado 75:1)
                    so_ = _cm_b2.D42_UM_SO_ATE_O_QUADRO and ant_[-1]["data_ref"] <= au_
                    for y in [ant_[-1]] + ([] if so_ else [y_ for y_ in reversed(ant_) if y_["data_ref"] <= au_ and y_ is not ant_[-1]][:1]):
                        yref = y.get("_ref_ef_v215") or y["data_ref"]
                        y_q = y["emitidas"] / (y.get("_fator_v215") or 1.0)
                        c_y = cum_em(chave, yref)
                        cands = [(math.log(x["emitidas"] / (y_q * math.exp(cum_em(chave, t_) - c_y))), t_, None) for t_ in [x["data_ref"], au_] + exs_]
                        cands += [(math.log(x["emitidas"] / (y_q * math.exp(cum_em(chave, dx) - c_y))), dx, rz) for (dx, rz) in pos_]
                        m_ = min(cands, key=lambda z: abs(z[0]))
                        if melhor is None or abs(m_[0]) < abs(melhor[0]):
                            melhor = m_
                    # confirmação pelo ITR/DFP SEGUINTE (referência depois da do FRE): a base escolhida tem de explicar a quantidade dele melhor que a referência do próprio FRE
                    # (008575: evento 3:1 de 2012 no razão sem efeito nas quantidades dos ITR até 2017 — o 17.1 não estava desatualizado). Sem ITR/DFP seguinte, vale a escolha.
                    # O número do ITR/DFP pode estar na base da referência ou da entrega (base da capa): cada hipótese usa a mais próxima das duas; o primeiro ITR/DFP que
                    # DISCRIMINA as hipóteses (diferença dos erros > 0,5%) decide; se nenhum discrimina, vale a escolha.
                    if abs(melhor[0]) < 0.01:
                        b_com = (melhor[1] - _td(days=1), x["emitidas"] / melhor[2]) if melhor[2] is not None else (melhor[1], x["emitidas"])
                        # v2.19 (DECLARACOES_V2_19.md, D42): ITR/DFP separado da data candidata (ou da referência do FRE) por aumento/redução do FRE não discrimina (TELB 2016:
                        # o ITR seguinte de 2019 atravessava os aumentos de 2018 e rejeitava a base certa)
                        for z_ in [z for z in docs[i + 1:] if z["tipo_doc"] in ("ITR", "DFP") and z["data_ref"] > x["data_ref"] and z["emitidas"] and z["emitidas"] > 0
                                   and not _fluxo_no_intervalo(chave, min(b_com[0], x["data_ref"]), z["data_ref"], corte_fl)]:
                            err = lambda d0, q0: min(abs(math.log(z_["emitidas"] / (q0 * math.exp(cum_em(chave, t_) - cum_em(chave, d0))))) for t_ in (z_["data_ref"], z_["data_pub"]))
                            e_com, e_sem = err(*b_com), err(x["data_ref"], x["emitidas"])
                            if abs(e_com - e_sem) > 0.005:
                                if not e_com < e_sem:
                                    melhor = (1.0, melhor[1], melhor[2])      # não confirmada: nada muda
                                break
                    if abs(melhor[0]) < 0.01 and melhor[2] is not None:
                        base, ref_ef, fator_base = "pos_evento_quadro_17_1_antecipado_sem_17_3", melhor[1] - _td(days=1), melhor[2]
                    elif abs(melhor[0]) < 0.01 and abs(cum_em(chave, melhor[1]) - cum_em(chave, x["data_ref"])) > 1e-12:
                        base, ref_ef = "fre_quadro_17_1_base_anterior_reconciliada", melhor[1]
            # marketdata (decisão do pesquisador, cartão de 20/12/2026 02:31 UTC: "Não subtrair"; chave QUADRO_ANTES_DO_FLUXO): o FRE é datado pela entrega, mas o
            # quadro 17.1 pode ter sido aprovado antes de um aumento/redução registrado até a entrega. Se o quadro repete a quantidade do documento anterior (0,5%,
            # sem evento entre os dois), o número é o de antes do fluxo: a referência efetiva vai para a véspera do primeiro fluxo depois da autorização do quadro (e
            # do documento anterior), e o motor não desconta na projeção para trás um aumento que o quadro não inclui (020362 FRE 90666: 87,8 mi ON, quadro de
            # 2008, aumento de 54 mi em 31/01/2020)
            if _cm_b2.QUADRO_ANTES_DO_FLUXO and x["tipo_doc"] == "FRE" and base == "sem_evento_no_intervalo" and x.get("data_autorizacao_17_1") is not None \
                    and x["emitidas"] and x["emitidas"] > 0:
                ant_q = [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0]
                if ant_q:
                    y = ant_q[-1]
                    d0_ = max(x["data_autorizacao_17_1"], y["data_ref"])
                    todos_ = [(d, q) for (d, e, q) in (_FLUXOS_D42 or {}).get(chave, []) if corte_fl is None or e <= corte_fl]
                    fls_ = [(d, q) for (d, q) in todos_ if d0_ < d <= x["data_ref"] and abs(q) > 0.005 * x["emitidas"]]
                    # 2ª prova do PR 117: a projeção (fluxos) data o aumento pela data mais antiga entre os FRE que o informam (mesma quantidade a 1%, 400 dias;
                    # 002437: emissão 16/03/2011 num FRE, deliberação 11/01/2011 noutro): a véspera é a dessa data. Fluxo que zera ou deixa negativa a
                    # quantidade depois dele (redução que os FRE seguintes não confirmam, 014915) não move a referência.
                    dproj_ = [min(d2 for (d2, q2) in todos_ if abs(q2 / q - 1) <= 0.01 and abs((d2 - d).days) <= 400) for (d, q) in fls_]
                    soma_ = sum({d: q for (d, q) in sorted(fls_, reverse=True)}.values())
                    # 4ª/5ª prova: "aumento" igual ao total de ações de outro FRE da companhia (007811 FRE 46808 informa o total do quadro no campo do aumento) não move.
                    # Só quando o total desse FRE (de referência na data do fluxo ou depois, entregue até o corte) não é menor que o quadro, pois o total depois do
                    # aumento não diminui, e quadro + aumento não aparece em nenhum outro documento entregue até o corte com referência até 800 dias depois do fluxo; senão é o FRE que pôs só o aumento como
                    # total (020362, 014320, 008605)
                    def _visto(z):
                        return z["doc_id"] != x["doc_id"] and z["emitidas"] and z["emitidas"] > 0 and (corte_fl is None or z["data_pub"] <= corte_fl)

                    total_no_aumento_ = any(
                        any(z["tipo_doc"] == "FRE" and _visto(z) and z["data_ref"] >= d and abs(abs(q) / z["emitidas"] - 1) <= 0.01 and z["emitidas"] >= x["emitidas"]
                            for z in docs)
                        and not any(_visto(w) and d <= w["data_ref"] <= d + __import__("datetime").timedelta(days=800)
                                    and abs(w["emitidas"] / (x["emitidas"] + q) - 1) <= 0.005 for w in docs if x["emitidas"] + q > 0)
                        for (d, q) in fls_)
                    if fls_ and not total_no_aumento_ and min(dproj_) > y["data_ref"] and x["emitidas"] + soma_ > 0 \
                            and abs(cum_em(chave, x["data_ref"]) - cum_em(chave, y["data_ref"])) <= 1e-12 and abs(x["emitidas"] / y["emitidas"] - 1) <= 0.005:
                        base, ref_ef = "pre_fluxo_quadro_17_1_desatualizado", min(dproj_) - __import__("datetime").timedelta(days=1)
            if x["tipo_doc"] in ("ITR", "DFP") and x["emitidas"] and x["emitidas"] > 0:
                c_ref, c_pub = cum_em(chave, x["data_ref"]), cum_em(chave, x["data_pub"])
                # v2.19 (DECLARACOES_V2_19.md, D49): sem evento no intervalo, aumento/redução do FRE entre o balanço e a entrega -> a capa pode estar na data da entrega
                # D49 usa aumento informado em FRE entregue depois da capa (evidência posterior): só nas execuções retrospectivas com regras inferidas
                if _D49_ATIVA and abs(c_pub - c_ref) <= 1e-12 and _fluxo_no_intervalo(chave, x["data_ref"], x["data_pub"], corte_fl):
                    ant = [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0]
                    if ant:
                        y = ant[-1]
                        d10_ = y.get("_base_v215") in ("fre_quadro_17_1_base_anterior_reconciliada", "pos_evento_quadro_17_1_antecipado_sem_17_3", "pos_evento_antecipado_pela_quantidade")
                        yref = y["_ref_ef_v215"] if (d10_ or y.get("_base_v215") in ("pos_evento", "pos_fluxo_na_entrega")) else y["data_ref"]
                        y_q = y["emitidas"] / (y.get("_fator_v215") or 1.0) if d10_ else y["emitidas"]
                        f_ = math.exp(c_ref - cum_em(chave, yref))
                        e_ref = min(abs(math.log(x["emitidas"] / q_)) for q_ in [y_q * f_ + s_ for s_ in _somas_fluxos(chave, yref, x["data_ref"], corte_fl)] if q_ > 0) \
                            if any(y_q * f_ + s_ > 0 for s_ in _somas_fluxos(chave, yref, x["data_ref"], corte_fl)) else 9.0
                        qs_ = [y_q * f_ + s_ for s_ in _somas_fluxos(chave, yref, x["data_pub"], corte_fl)]
                        e_pub = min([abs(math.log(x["emitidas"] / q_)) for q_ in qs_ if q_ > 0] or [9.0])
                        if e_pub <= 0.005 < e_ref:
                            base, ref_ef = "pos_fluxo_na_entrega", x["data_pub"]
                # v2.20 (DECLARACOES_V2_20.md, D52): capa DEFASADA — balanço depois de evento, quantidade igual à do documento anterior (base pré-evento) e documento seguinte
                # (sem aumento/redução do FRE nem evento no intervalo) igual ao anterior vezes a razão do evento -> a capa está na base de antes do evento. Usa o documento
                # seguinte: só nas execuções retrospectivas com regras inferidas (o mesmo escopo da D49)
                if _D49_ATIVA and base == "sem_evento_no_intervalo" and abs(c_pub - c_ref) <= 1e-12:
                    ant = [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0]
                    # v2.20 (desvio da D52): o comparador é o ÚLTIMO documento ANTERIOR ao evento (021490 2T23: entre o 1T23 e o 2T23 há FRE já pós-evento), na base pré-evento,
                    # sem aumento/redução do FRE entre ele e a capa
                    _td52 = __import__("datetime").timedelta
                    e0_ = [dx for (dx, rz) in exd.get(chave, []) if x["data_ref"] - _td52(days=400) < dx <= x["data_ref"] and rz and abs(math.log(rz)) > 0.01]
                    ant = [y_ for y_ in ant if e0_ and y_["data_ref"] < min(e0_)]
                    if ant and ant[-1].get("_base_v215") in ("sem_evento_no_intervalo", "pre_evento") and (ant[-1].get("_ref_ef_v215") or ant[-1]["data_ref"]) == ant[-1]["data_ref"]                             and not _fluxo_alem_do_evento(chave, ant[-1]["data_ref"], x["data_ref"], corte_fl, ant[-1]["emitidas"],
                                                           math.exp(c_ref - cum_em(chave, ant[-1]["data_ref"]))):     # v2.23 (D65)
                        y = ant[-1]
                        evs_ = [dx for (dx, rz) in exd.get(chave, []) if y["data_ref"] < dx <= x["data_ref"] and rz and abs(math.log(rz)) > 0.01]
                        if evs_ and abs(math.log(x["emitidas"] / y["emitidas"])) < 0.002:
                            fat_ = math.exp(c_ref - cum_em(chave, y["data_ref"]))
                            _td52 = __import__("datetime").timedelta
                            # v2.24 (decisão do pesquisador, 07/12/2026): o documento seguinte que confirma a capa defasada pode ser ITR, DFP ou FRE, como no controle H27
                            seg_ = [z for z in docs[i + 1:] if z["tipo_doc"] in ("ITR", "DFP", "FRE") and x["data_ref"] < z["data_ref"] <= x["data_ref"] + _td52(days=400) and z["emitidas"] and z["emitidas"] > 0
                                    and not _fluxo_no_intervalo(chave, x["data_ref"], z["data_ref"], corte_fl)
                                    and abs(cum_em(chave, z["data_ref"]) - c_ref) <= 1e-12 and str(z["doc_id"]) != str(x["doc_id"])]
                            if seg_ and abs(math.log(seg_[0]["emitidas"] / (y["emitidas"] * fat_))) <= 0.01:
                                base, ref_ef = "pre_evento_capa_defasada", min(evs_) - _td52(days=1)
                if abs(c_pub - c_ref) > 1e-12:
                    ant = [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0]
                    if ant:
                        y = ant[-1]
                        # v2.15 (D10): documento anterior corrigido pela D10 entra na base corrigida (referência efetiva e quantidade na base anterior ao evento)
                        d10_ = y.get("_base_v215") in ("fre_quadro_17_1_base_anterior_reconciliada", "pos_evento_quadro_17_1_antecipado_sem_17_3", "pos_evento_antecipado_pela_quantidade")
                        c_y = cum_em(chave, y["_ref_ef_v215"] if d10_ else y["data_ref"])
                        y_q = y["emitidas"] / (y.get("_fator_v215") or 1.0) if d10_ else y["emitidas"]
                        ln_pre = math.log(x["emitidas"] / (y_q * math.exp(c_ref - c_y)))
                        ln_post = math.log(x["emitidas"] / (y_q * math.exp(c_pub - c_y)))
                        if abs(ln_pre) < 0.01:
                            base = "pre_evento"
                        elif abs(ln_post) < 0.01:
                            base, ref_ef = "pos_evento", x["data_pub"]
                        else:
                            base = "indeterminada"
                    else:
                        base = "indeterminada"
            # v2.18 (DECLARACOES_V2_18.md, D35): base POSTERIOR a evento aprovado e ainda não ex, sem documento anterior que decida (LEVE: FRE 16301 entregue em 19/04/2012
            # já com o grupamento 100:1 e o desdobramento 1:300 aprovados em 10/04, ex 15/05). Os DOIS documentos seguintes (referências depois do evento) são iguais a X e o
            # único evento entre X e o seguinte tem razão R (|ln R| > 0,005): X vale na véspera da data ex dividido por R, e o evento entra pelo motor. Usa documentos
            # posteriores: na contemporânea vale só quando os dois estão publicados (estados por intervalo); na sensibilidade sem regras inferidas, só documento verificado.
            if base == "sem_evento_no_intervalo" and x["emitidas"] and x["emitidas"] > 0 and (_VERIF is None or (cid, str(x["doc_id"]), "D35") in _VERIF):
                seg_ = [z for z in docs[i + 1:] if z["data_ref"] > x["data_ref"] and str(z["doc_id"]) != str(x["doc_id"]) and z["emitidas"] and z["emitidas"] > 0]
                if len(seg_) >= 2:
                    y_, z_ = seg_[0], seg_[1]
                    evs_ = [(dx, rz) for (dx, rz) in exd.get(chave, []) if x["data_ref"] < dx <= y_["data_ref"] and rz and abs(math.log(rz)) > 0.005]
                    # v2.19 (DECLARACOES_V2_19.md, D41): FRE com o 17.1 autorizado mais de 120 dias antes da data ex está DEFASADO (TELB 47975/55304/65188, DTCY, 008087):
                    # não é base pós-evento nem a confirma
                    if len(evs_) == 1 and z_["data_ref"] > evs_[0][0] and abs(math.log(y_["emitidas"] / x["emitidas"])) < 0.002 \
                            and abs(math.log(z_["emitidas"] / x["emitidas"])) < 0.002 and all(_aut_ok_d41(d_, evs_[0][0]) for d_ in (x, y_, z_)) \
                            and all(_aut_depois_da_aprovacao_d35(d_, cid, evs_[0][0]) for d_ in (x, y_, z_)):
                        dx, rz = evs_[0]
                        base, ref_ef, fator_base = "pos_evento_antecipado_confirmado", dx - __import__("datetime").timedelta(days=1), rz
            # fase E, E5x (cartão do pesquisador de 20/12/2026 23:58 UTC, "Tratar como já na base nova"; chave ANTECIPADO_PELA_QUANTIDADE): documento entregue antes
            # da data ex de um evento de ações (até 120 dias antes dela) cuja quantidade é a de um documento dos 400 dias anteriores, entregue até ele, vezes a razão do
            # evento (1%), e não a mesma quantidade, já está na base nova: vale na véspera da data ex dividido pela razão, como o antecipado da D35, e não prova a base
            # antiga para os documentos seguintes. Pega o FRE que atualiza a quantidade sem atualizar a data de autorização do 17.1 (a D41 o trata como defasado):
            # 025399 FRE 141742 de 16/09/2024 (grupamento 25:1, ex 08/10/2024)
            if _cm_b2.ANTECIPADO_PELA_QUANTIDADE and base == "sem_evento_no_intervalo" and x["emitidas"] and x["emitidas"] > 0:
                _td_aq = __import__("datetime").timedelta
                lim_ = max(x["data_pub"], x["data_ref"])
                evs_aq = [(dx, rz) for (dx, rz) in exd.get(chave, []) if lim_ < dx <= lim_ + _td_aq(days=120) and rz and abs(math.log(rz)) > 0.005]
                if evs_aq:
                    dx, rz = evs_aq[0]
                    c_v = cum_em(chave, dx - _td_aq(days=1))
                    for y in reversed(docs[:i]):
                        if not (x["data_ref"] - _td_aq(days=400) <= y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["emitidas"] and y["emitidas"] > 0) \
                                or y.get("_base_v215") == "pos_evento_antecipado_pela_quantidade":
                            continue
                        y_q = y["emitidas"] / (y.get("_fator_v215") or 1.0)
                        y_v = y_q * math.exp(c_v - cum_em(chave, y.get("_ref_ef_v215") or y["data_ref"]))      # o anterior na véspera da data ex
                        # E5y (revisão do PR 127): o documento mais recente que já traz a MESMA quantidade prova que ela não é nova (000094: aumento de capital
                        # que coincide com a bonificação; 021490: ITR desatualizado); a busca para no primeiro documento igual, sem marcar
                        if abs(math.log(x["emitidas"] / y_v)) < 0.01:
                            break
                        if abs(math.log(x["emitidas"] / (y_v * rz))) < 0.01:
                            base, ref_ef, fator_base = "pos_evento_antecipado_pela_quantidade", dx - _td_aq(days=1), rz
                            ln_post = math.log(x["emitidas"] / (y_v * rz))
                            break
            linhas.append((cid, esp, x["doc_id"], x["versao"], x["tipo_doc"], base, ref_ef, ln_pre, ln_post, fator_base))
            x["_ref_ef_v215"], x["_fator_v215"], x["_base_v215"] = ref_ef, fator_base, base
    r = pl.DataFrame(linhas, schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64, "tipo_doc": pl.String, "base_do_documento": pl.String,
                                     "data_ref_efetiva": pl.Date, "ln_base_pre": pl.Float64, "ln_base_pos": pl.Float64, "fator_para_base_anterior": pl.Float64}, orient="row")      # v2.12: tipos explícitos
    out = emit.join(r, on=["company_id", "especie", "doc_id", "versao", "tipo_doc"], how="left").with_columns(pl.col("emitidas").alias("emitidas_no_documento"))
    return out.with_columns(pl.when(pl.col("fator_para_base_anterior").is_not_null()).then(pl.col("emitidas") / pl.col("fator_para_base_anterior")).otherwise(pl.col("emitidas")).alias("emitidas"))


def _cum_eventos(ev):
    import bisect
    cumd = {}
    for (cid, esp), g in ev.group_by(["company_id", "especie"]):
        acc, ds, cs = 0.0, [], []
        for r in g.sort("data_ex").iter_rows(named=True):
            acc += math.log(r["razao"])
            ds.append(r["data_ex"])
            cs.append(acc)
        cumd[(cid, esp)] = (ds, cs)

    def cum_em(chave, data):
        if chave not in cumd or data is None:
            return 0.0
        ds, cs = cumd[chave]
        i = bisect.bisect_right(ds, data)
        return cs[i - 1] if i else 0.0
    return cum_em


def CHAVES_E5Z():
    """fase E, E5z: alguma das três regras da tesouraria conferida pelas vizinhas ligada (a coluna conferencia_tesouraria_vizinhos só existe com elas)."""
    import comum as _cm_z
    return (_cm_z.TESOURARIA_ESCALA_PELOS_VIZINHOS or _cm_z.TESOURARIA_NEGATIVA_PELO_MODULO or _cm_z.TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR
            or _cm_z.TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA)


TES_ACIMA_DAS_EMITIDAS_E5Z = 0.10      # fase E, E5z: tesouraria x1000 acima desta fração das emitidas do mesmo documento é conferida pelas vizinhas
DIAS_VIZINHA_E5Z = 400                 # distância máxima (referência) da posição vizinha


def _item_15_1(corte):
    """fase E (TESOURARIA_ITEM_15_1_CONFIRMA): linha AcoesTesouraria do item 15.1 (posição acionária) dos FRE, por companhia e espécie: [(entrega, quantidade, documento)],
    só dos FRE entregues até o corte. O item não traz data: a referência é a entrega. Com a chave ligada, o arquivo curado é obrigatório."""
    import csv as _csv
    from datetime import date as _d

    import comum as _cm_i
    out = {}
    with open(_cm_i.TESOURARIA_ITEM_15_1, encoding="utf8", newline="") as f:
        for r in _csv.DictReader(f):
            e_ = _d.fromisoformat(r["data_entrega"])
            if (corte is None or e_ <= corte) and r["quantidade"]:
                out.setdefault((r["company_id"], r["especie"]), []).append((e_, float(r["quantidade"]), r["id_rad"]))
    return {k: sorted(v) for k, v in out.items()}


def _conferir_tesouraria_pelos_vizinhos(tes, emit, ev, corte=None):
    """fase E, E5z (cartões do pesquisador de 21/12/2026 09:17 UTC). Confere a tesouraria do ITR/DFP pelas posições vizinhas da mesma companhia e espécie (qualquer fonte:
    ITR, DFP ou FRE; outro documento; positiva; referência a até DIAS_VIZINHA_E5Z dias; levada pelos eventos de ações entre as referências). Vizinhas = a posição de
    referência mais recente até a da posição e a mais antiga a partir dela. Na contemporânea a função roda em cada corte, só com os documentos entregues até ele.
      * TESOURARIA_ESCALA_PELOS_VIZINHOS ("O valor que bate com os vizinhos"): tesouraria do ITR/DFP corrigida x1000 e acima de 10% das emitidas do mesmo documento.
        Vale o x1000 se fica na ordem de grandeza (até 10x) de uma vizinha e mais perto delas do que o valor sem correção; senão vale o valor sem correção, se ele
        fica na ordem de uma vizinha (escala do documento, em unidades: 006505 06/2021, 019615 2019); senão a posição fica indeterminada (NA, com a causa). As
        vizinhas não incluem outra posição na mesma situação (x1000 acima de 10%).
      * TESOURARIA_NEGATIVA_PELO_MODULO ("Sem sinal, se um vizinho confirmar"): tesouraria negativa do ITR/DFP vale sem o sinal quando o valor sem sinal é igual (1%) a
        uma das vizinhas (o ITR copiou o saldo com o sinal da conta redutora do patrimônio: 022349 2020, 023507 2023); senão fica indeterminada (NA, com a causa).
      * TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA (cartão de 21/12/2026 11:50 UTC, "NA até um documento confirmar"): depois das duas acima, tesouraria do ITR/DFP acima de
        10% das emitidas do mesmo documento, nova ou que sobe (mais de 2% acima da posição anterior de qualquer fonte, zero inclusive, a até DIAS_VIZINHA_E5Z dias; sem
        posição anterior, nova), fica indeterminada (NA, com a causa) se nenhuma das vizinhas traz o mesmo número (2%): 013986 ITR 156475 (um dígito a mais), 027910
        06 e 09/2025 (campos trocados). Volta quando o documento que confirma é entregue.
      * TESOURARIA_VIZINHA_DISTANTE_IGUAL (revisão do PR 129, M1; 002429 PN 2020): nas regras da escala e dos 10%, sem vizinha positiva a até DIAS_VIZINHA_E5Z dias, a
        posição mais próxima de cada lado, a qualquer distância, confirma o valor (com ou sem o x1000) quando traz o mesmo número (2%), levada pelos eventos. Um zero mais
        próximo daquele lado impede. Só a igualdade serve; a ordem de grandeza continua limitada a DIAS_VIZINHA_E5Z dias.
      * TESOURARIA_ITEM_15_1_CONFIRMA (revisão do PR 129, M5; 011991): nas mesmas duas regras, sem vizinha positiva a até DIAS_VIZINHA_E5Z dias, também confirma, pelo mesmo
        número (2%), a tesouraria do item 15.1 (posição acionária) do FRE entregue mais perto da referência, de cada lado, a até DIAS_VIZINHA_E5Z dias (e até o corte).
        O item só confirma: não vira posição. Se uma fonte confirma o x1000 e outra o valor sem correção, a posição segue indeterminada.
      * TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR ("A do FRE ou do anterior"): ITR/DFP com tesouraria positiva numa espécie e zero na outra, cujo ITR/DFP anterior (já
        conferido) tem a mesma quantidade (2%, ou 1000x; 012653 DFP 2013 difere 1,65% do ITR anterior) na outra espécie e zero nesta: o saldo pulou de espécie. Vale a espécie do FRE da mesma referência que traz
        essa quantidade; sem esse FRE, a do documento anterior (024112 DFP 2020, 012653 DFP 2013). Se o FRE traz a quantidade na espécie do próprio documento, fica; também fica
        quando o próprio documento não tem ação emitida na outra espécie.
    Devolve tes com tesouraria, escala_corrigida_x1000 e estado_tesouraria conferidos e a coluna conferencia_tesouraria_vizinhos (a regra aplicada, ou nula).
    Posição indeterminada: estado_tesouraria começa com "indeterminada_" (o e04 deixa a espécie NA, com a causa, quando a escolhe)."""
    import comum as _cm_z
    esc_on, neg_on, esp_on = _cm_z.TESOURARIA_ESCALA_PELOS_VIZINHOS, _cm_z.TESOURARIA_NEGATIVA_PELO_MODULO, _cm_z.TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR
    tes = tes.with_columns(pl.lit(None, pl.String).alias("conferencia_tesouraria_vizinhos"))
    if not (esc_on or neg_on or esp_on or _cm_z.TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA) or tes.height == 0:
        return tes
    cum = _cum_eventos(ev)
    em = {}
    for r in emit.filter(pl.col("emitidas").is_not_null()).select("company_id", "especie", "tipo_doc", "doc_id", "versao", "emitidas").iter_rows():
        em[(r[0], r[1], r[2], str(r[3]), r[4])] = r[5]
    L = tes.select("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", "data_pub", "tesouraria", "escala_corrigida_x1000", "estado_tesouraria").to_dicts()
    for r in L:
        r["_conf"] = None
    itr_dfp = ("ITR", "DFP")

    def suspeita(r):
        e_ = em.get((r["company_id"], r["especie"], r["tipo_doc"], str(r["doc_id"]), r["versao"]))
        return (r["tipo_doc"] in itr_dfp and r["data_ref"] is not None and r["escala_corrigida_x1000"] and r["tesouraria"] is not None and r["tesouraria"] > 0 and e_ is not None and e_ > 0
                and r["tesouraria"] > TES_ACIMA_DAS_EMITIDAS_E5Z * e_)
    por = {}
    for r in L:
        por.setdefault((r["company_id"], r["especie"]), []).append(r)

    def vizinhas(r, excluir_suspeitas):
        """valores das vizinhas (anterior e seguinte), levados à referência de r pelos eventos de ações."""
        ch = (r["company_id"], r["especie"])
        ant, seg = None, None
        for p in por.get(ch, []):
            if str(p["doc_id"]) == str(r["doc_id"]) or p["tesouraria"] is None or p["tesouraria"] <= 0 or p["data_ref"] is None \
                    or p["estado_tesouraria"].startswith("indeterminada_") or abs((p["data_ref"] - r["data_ref"]).days) > DIAS_VIZINHA_E5Z \
                    or (excluir_suspeitas and p.get("_suspeita")):
                continue
            k_ = (p["data_ref"], p["data_pub"] or p["data_ref"], str(p["doc_id"]), p["versao"] or 0)
            if p["data_ref"] <= r["data_ref"] and (ant is None or k_ > ant[0]):
                ant = (k_, p)
            if p["data_ref"] >= r["data_ref"] and (seg is None or (k_[0], -k_[1].toordinal(), k_[2], k_[3]) < (seg[0][0], -seg[0][1].toordinal(), seg[0][2], seg[0][3])):
                seg = (k_, p)
        return [p["tesouraria"] * math.exp(cum(ch, r["data_ref"]) - cum(ch, p["data_ref"])) for p in (x[1] for x in (ant, seg) if x is not None)]

    def distantes(r, excluir_suspeitas):
        """valores (levados pelos eventos) da posição mais próxima de cada lado, a qualquer distância, zero inclusive: um zero no meio quebra a continuidade do saldo."""
        ch = (r["company_id"], r["especie"])
        ant, seg = None, None
        for p in por.get(ch, []):
            if str(p["doc_id"]) == str(r["doc_id"]) or p["tesouraria"] is None or p["tesouraria"] < 0 or p["data_ref"] is None \
                    or p["estado_tesouraria"].startswith("indeterminada_") or (excluir_suspeitas and p.get("_suspeita")):
                continue
            desemp = ((p["data_pub"] or p["data_ref"]).toordinal(), str(p["doc_id"]), p["versao"] or 0)
            if p["data_ref"] <= r["data_ref"] and (ant is None or (p["data_ref"].toordinal(), *desemp) > ant[0]):
                ant = ((p["data_ref"].toordinal(), *desemp), p)
            if p["data_ref"] >= r["data_ref"] and (seg is None or (-p["data_ref"].toordinal(), *desemp) > seg[0]):
                seg = ((-p["data_ref"].toordinal(), *desemp), p)
        return [x[1]["tesouraria"] * math.exp(cum(ch, r["data_ref"]) - cum(ch, x[1]["data_ref"])) for x in (ant, seg) if x is not None and x[1]["tesouraria"] > 0]

    item = _item_15_1(corte) if _cm_z.TESOURARIA_ITEM_15_1_CONFIRMA else {}

    def confirmam(r, excluir_suspeitas):
        """[(valor, causa)] que confirmam pelo mesmo número quando não há vizinha: a posição distante e o item 15.1 do FRE."""
        out = [(v, "vizinha_distante") for v in distantes(r, excluir_suspeitas)] if _cm_z.TESOURARIA_VIZINHA_DISTANTE_IGUAL else []
        ch = (r["company_id"], r["especie"])
        perto = [x for x in item.get(ch, []) if abs((x[0] - r["data_ref"]).days) <= DIAS_VIZINHA_E5Z]
        lados = [x for x in perto if x[0] <= r["data_ref"]][-1:] + [x for x in perto if x[0] > r["data_ref"]][:1]
        return out + [(q_ * math.exp(cum(ch, r["data_ref"]) - cum(ch, e_)), "item_15_1_do_fre") for e_, q_, _ in lados if q_ > 0]

    def causa_igual(valor, fontes):
        return next((c for v, c in fontes if abs(valor / v - 1) <= 0.02), None)

    # 1. escala
    if esc_on:
        for r in L:
            r["_suspeita"] = suspeita(r)
        for r in L:
            if not r["_suspeita"]:
                continue
            vs = vizinhas(r, True)
            c_, u_ = r["tesouraria"], r["tesouraria"] / 1000.0
            dc = min((abs(math.log10(c_ / v)) for v in vs), default=None)
            du = min((abs(math.log10(u_ / v)) for v in vs), default=None)
            fontes = confirmam(r, True) if not vs else []
            ic, iu = causa_igual(c_, fontes), causa_igual(u_, fontes)
            if ic and not iu:
                r["_conf"] = f"escala_x1000_igual_a_{ic}"
            elif iu and not ic:
                r["tesouraria"], r["escala_corrigida_x1000"], r["_conf"] = u_, False, f"escala_do_documento_igual_a_{iu}"
            elif not vs:
                r["estado_tesouraria"] = r["_conf"] = "indeterminada_escala_sem_vizinha"
            elif dc <= 1 and dc <= du:
                r["_conf"] = "escala_x1000_na_ordem_da_vizinha"
            elif du <= 1:
                r["tesouraria"], r["escala_corrigida_x1000"], r["_conf"] = u_, False, "escala_do_documento_na_ordem_da_vizinha"
            else:
                r["estado_tesouraria"] = r["_conf"] = "indeterminada_escala_fora_da_ordem_das_vizinhas"
    # 2. sinal
    if neg_on:
        for r in L:
            if r["tipo_doc"] not in itr_dfp or r["data_ref"] is None or r["tesouraria"] is None or r["tesouraria"] >= 0:
                continue
            m_ = -r["tesouraria"]
            if any(abs(m_ / v - 1) <= 0.01 for v in vizinhas(r, False)):
                r["tesouraria"], r["estado_tesouraria"], r["_conf"] = m_, "positivo", "negativa_pelo_modulo_igual_a_vizinha"
            else:
                r["estado_tesouraria"] = r["_conf"] = "indeterminada_negativa_sem_vizinha_igual"
    # 2b. tesouraria nova ou que sobe acima de 10% das emitidas, sem outro documento com o mesmo número
    if _cm_z.TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA:
        marcar = []
        for r in L:
            if r["tipo_doc"] not in itr_dfp or r["data_ref"] is None or r["tesouraria"] is None or r["tesouraria"] <= 0 \
                    or r["estado_tesouraria"].startswith("indeterminada_"):
                continue
            e_ = em.get((r["company_id"], r["especie"], r["tipo_doc"], str(r["doc_id"]), r["versao"]))
            if e_ is None or e_ <= 0 or r["tesouraria"] <= TES_ACIMA_DAS_EMITIDAS_E5Z * e_:
                continue
            ch = (r["company_id"], r["especie"])
            # posição anterior (qualquer fonte, outro documento, zero inclusive, até DIAS_VIZINHA_E5Z dias): se a tesouraria não sobe (2%), não é nova
            ant = None
            for p in por.get(ch, []):
                if str(p["doc_id"]) == str(r["doc_id"]) or p["tesouraria"] is None or p["tesouraria"] < 0 or p["data_ref"] is None \
                        or p["estado_tesouraria"].startswith("indeterminada_") or not (0 <= (r["data_ref"] - p["data_ref"]).days <= DIAS_VIZINHA_E5Z):
                    continue
                k_ = (p["data_ref"], p["data_pub"] or p["data_ref"], str(p["doc_id"]), p["versao"] or 0)
                if ant is None or k_ > ant[0]:
                    ant = (k_, p)
            if ant is not None and r["tesouraria"] <= ant[1]["tesouraria"] * math.exp(cum(ch, r["data_ref"]) - cum(ch, ant[1]["data_ref"])) * 1.02:
                continue
            vs = vizinhas(r, False)
            if any(abs(r["tesouraria"] / v - 1) <= 0.02 for v in vs):
                continue
            ig = causa_igual(r["tesouraria"], confirmam(r, False)) if not vs else None
            if ig:
                r["_conf"] = r["_conf"] or f"acima_de_10pct_igual_a_{ig}"
                continue
            marcar.append(r)
        for r in marcar:
            r["estado_tesouraria"] = r["_conf"] = "indeterminada_acima_de_10pct_sem_documento_que_confirme"
    # 3. espécie
    if esp_on:
        def igual(a_, b_):
            return a_ > 0 and b_ > 0 and any(abs(a_ * f_ / b_ - 1) <= 0.02 for f_ in (1.0, 1000.0, 0.001))
        fre_ref = {}
        for r in L:
            if r["tipo_doc"] == "FRE_tesouraria" and r["tesouraria"] is not None and r["tesouraria"] > 0 and not r["estado_tesouraria"].startswith("indeterminada_"):
                fre_ref.setdefault((r["company_id"], r["data_ref"]), []).append(r)
        docs = {}
        for r in L:
            if r["tipo_doc"] in itr_dfp and r["data_ref"] is not None:
                docs.setdefault((r["company_id"], r["data_ref"], r["data_pub"] or r["data_ref"], r["tipo_doc"], str(r["doc_id"]), r["versao"] or 0), {})[r["especie"]] = r
        ult = {}                                       # companhia -> (referência, {espécie: tesouraria}) do último ITR/DFP com tesouraria positiva
        for k in sorted(docs):
            cid, ref = k[0], k[1]
            d_ = docs[k]
            on_, pn_ = d_.get("ON"), d_.get("PN")
            if on_ is not None and pn_ is not None and on_["tesouraria"] is not None and pn_["tesouraria"] is not None \
                    and not on_["estado_tesouraria"].startswith("indeterminada_") and not pn_["estado_tesouraria"].startswith("indeterminada_"):
                ant = ult.get(cid)
                for a_, b_ in ((on_, pn_), (pn_, on_)):
                    if not (a_["tesouraria"] > 0 and b_["tesouraria"] == 0) or ant is None or ant[0] >= ref:
                        continue
                    if not (igual(ant[1].get(b_["especie"], 0.0), a_["tesouraria"]) and ant[1].get(a_["especie"], 0.0) == 0):
                        continue
                    e_b = em.get((cid, b_["especie"], b_["tipo_doc"], str(b_["doc_id"]), b_["versao"]))
                    if e_b is not None and e_b <= 0:
                        continue                       # E5z2: o próprio documento não tem ação emitida na outra espécie (024112 ITR 03/2026)
                    fre_ = [f_["especie"] for f_ in fre_ref.get((cid, ref), []) if igual(f_["tesouraria"], a_["tesouraria"])]
                    if a_["especie"] in fre_ and b_["especie"] not in fre_:
                        break                          # o FRE da mesma referência confirma a espécie do próprio documento
                    causa_ = "especie_do_fre_da_mesma_referencia" if b_["especie"] in fre_ else "especie_do_documento_anterior"
                    b_["tesouraria"], a_["tesouraria"] = a_["tesouraria"], 0.0
                    b_["estado_tesouraria"], a_["estado_tesouraria"] = "positivo", "zero_documentado"
                    b_["_conf"] = a_["_conf"] = causa_
                    break
            pos_ = {e_: x_["tesouraria"] for e_, x_ in d_.items() if x_["tesouraria"] is not None and not x_["estado_tesouraria"].startswith("indeterminada_")}
            if any(v_ > 0 for v_ in pos_.values()):
                ult[cid] = (ref, pos_)
    conf = pl.DataFrame([{"company_id": r["company_id"], "especie": r["especie"], "tipo_doc": r["tipo_doc"], "doc_id": r["doc_id"], "versao": r["versao"],
                          "data_ref": r["data_ref"], "_t": r["tesouraria"], "_x": r["escala_corrigida_x1000"], "_s": r["estado_tesouraria"], "_c": r["_conf"]}
                         for r in L if r["_conf"] is not None],
                        schema={"company_id": pl.String, "especie": pl.String, "tipo_doc": pl.String, "doc_id": tes.schema["doc_id"], "versao": tes.schema["versao"],
                                "data_ref": pl.Date, "_t": pl.Float64, "_x": pl.Boolean, "_s": pl.String, "_c": pl.String})
    if conf.height == 0:
        return tes
    k_ = ["company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref"]
    return tes.join(conf, on=k_, how="left").with_columns(
        pl.coalesce("_t", "tesouraria").alias("tesouraria"), pl.coalesce("_x", "escala_corrigida_x1000").alias("escala_corrigida_x1000"),
        pl.coalesce("_s", "estado_tesouraria").alias("estado_tesouraria"), pl.col("_c").alias("conferencia_tesouraria_vizinhos")).drop("_t", "_x", "_s", "_c")


def alinhar_base_tesouraria(tes, emit, ev):
    """v2.4 (achado MGLU 3T20): a base (antes/depois de evento entre o balanço e a entrega) é decidida SEPARADAMENTE para a tesouraria. A v2.3 alinhava só as emitidas e projetava a
    tesouraria a partir da data do balanço, aplicando o desdobramento de out/2020 a uma tesouraria já expressa depois dele (23,03 M -> 92,1 M).
    Regra: com evento entre data_ref e data_pub, compara a tesouraria com a do documento de tesouraria ANTERIOR (publicado até a entrega) projetada até o balanço (pre) e até a entrega (pos);
    escolhe a menor distância |ln| (base_tesouraria = pre_evento/pos_evento, origem = documento_anterior). Sem documento anterior positivo: herda a base das emitidas do MESMO documento
    (origem = herdada_das_emitidas); tesouraria zero: base irrelevante. Cada quantidade é transformada uma única vez: a referência efetiva da tesouraria é a entrega se pos_evento."""
    cum_em = _cum_eventos(ev)
    datas_ev = {}
    for (cid, esp), g in ev.group_by(["company_id", "especie"]):
        datas_ev[(cid, esp)] = sorted(g["data_ex"].to_list())
    base_emit = {(r["company_id"], r["especie"], r["doc_id"], r["versao"]): (r["base_do_documento"], r["data_ref_efetiva"], r["fator_para_base_anterior"]) for r in
                 emit.select("company_id", "especie", "doc_id", "versao", "base_do_documento", "data_ref_efetiva", "fator_para_base_anterior").iter_rows(named=True)}
    linhas = []
    for (cid, esp), g in tes.sort("data_ref", "data_pub").group_by(["company_id", "especie"], maintain_order=True):
        docs = g.to_dicts()
        chave = (cid, esp)
        for i, x in enumerate(docs):
            base, origem, ref_ef, ln_pre, ln_pos, fator_tes = "sem_evento_no_intervalo", "n.a.", x["data_ref"], None, None, None
            c_ref, c_pub = cum_em(chave, x["data_ref"]), cum_em(chave, x["data_pub"])
            be_aq = base_emit.get((cid, esp, x["doc_id"], x["versao"]))
            if _cm_b2.ANTECIPADO_PELA_QUANTIDADE and _cm_b2.TESOURARIA_BASE_DAS_EMITIDAS and x["tipo_doc"] in ("ITR", "DFP") and x["tesouraria"] \
                    and be_aq and be_aq[0] == "pos_evento_antecipado_pela_quantidade":
                # fase E, E5x (cartões de 20/12/2026): o ITR/DFP antecipado está inteiro na base nova; a tesouraria, do mesmo quadro, também (véspera da data ex, dividida
                # pela razão, como as emitidas)
                base, origem, ref_ef, fator_tes = be_aq[0], "mesma_base_das_emitidas", be_aq[1], be_aq[2]
            elif abs(c_pub - c_ref) > 1e-12:
                if not x["tesouraria"]:
                    base, origem = "irrelevante_tesouraria_zero", "n.a."
                elif _cm_b2.TESOURARIA_BASE_DAS_EMITIDAS and x["tipo_doc"] in ("ITR", "DFP"):
                    # fase E, E5v (cartão do pesquisador de 20/12/2026, "A mesma base das emitidas"; chave TESOURARIA_BASE_DAS_EMITIDAS): no ITR/DFP a tesouraria e as
                    # emitidas vêm do mesmo quadro de composição do capital, na mesma data, e por isso estão na mesma base. A tesouraria muda com recompras e
                    # cancelamentos, de modo que compará-la com a anterior prova pouco (020842 DFP 53954 de 31/12/2015: 1.300.000 ações antes do grupamento 5:1
                    # de 15/01/2016, lidas como posteriores contra os 15.508.800 do ITR 51710, cancelados em 12/11/2015). Segue a base das emitidas quando o
                    # alinhar_base a provou (pre_evento ou pos_evento); sem essa prova, fica na data do balanço
                    be = base_emit.get((cid, esp, x["doc_id"], x["versao"]))
                    if be and be[0] in ("pre_evento", "pos_evento"):
                        base, origem = be[0], "mesma_base_das_emitidas"
                        if base == "pos_evento":
                            ref_ef = x["data_pub"]
                    else:
                        base, origem = "pre_evento", "data_do_balanco_sem_prova_nas_emitidas"
                else:
                    # comparador: entrega ANTERIOR da MESMA referência (mesmo número, só a base pode mudar); senão o documento de referência anterior publicado até a entrega
                    mesma = [y for y in docs[:i] if y["data_ref"] == x["data_ref"] and y["data_pub"] < x["data_pub"] and y["tesouraria"] and y["tesouraria"] > 0]
                    ant = mesma or [y for y in docs[:i] if y["data_ref"] < x["data_ref"] and y["data_pub"] <= x["data_pub"] and y["tesouraria"] and y["tesouraria"] > 0]
                    if ant:
                        y = ant[-1]
                        c_y = cum_em(chave, y.get("_ref_ef") or y["data_ref"])
                        # bases candidatas: a referência e logo após cada evento entre a referência e a entrega (FREs tardios reexpressam números antigos em bases intermediárias)
                        cands = [x["data_ref"]] + [t for t in datas_ev.get(chave, []) if x["data_ref"] < t <= x["data_pub"]]
                        lns = [(math.log(x["tesouraria"] / (y["tesouraria"] * math.exp(cum_em(chave, t) - c_y))), t) for t in cands]
                        ln_pre, ln_pos = lns[0][0], lns[-1][0]
                        melhor = min(lns, key=lambda z: abs(z[0]))
                        ref_ef = melhor[1]
                        base = "pre_evento" if ref_ef == x["data_ref"] else ("pos_evento" if ref_ef == cands[-1] else "intermediaria")
                        origem = "entrega_anterior_da_mesma_referencia" if mesma else "documento_anterior"
                    else:
                        be = base_emit.get((cid, esp, x["doc_id"], x["versao"]))
                        base = be[0] if be and be[0] in ("pre_evento", "pos_evento") else "indeterminada"
                        origem = "herdada_das_emitidas" if be and be[0] in ("pre_evento", "pos_evento") else "sem_documento_anterior"
                        if base == "pos_evento":
                            ref_ef = x["data_pub"]
            x["_ref_ef"] = ref_ef
            if fator_tes:
                x["tesouraria"] = x["tesouraria"] / fator_tes          # o comparador dos seguintes fica na base anterior, como as emitidas
            linhas.append((cid, esp, x["doc_id"], x["versao"], x["tipo_doc"], x["data_ref"], base, origem, ref_ef, ln_pre, ln_pos, fator_tes))
    r = pl.DataFrame(linhas, schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64, "tipo_doc": pl.String, "data_ref": pl.Date, "base_tesouraria": pl.String, "origem_base_tesouraria": pl.String, "data_ref_efetiva": pl.Date, "ln_tes_base_pre": pl.Float64, "ln_tes_base_pos": pl.Float64, "fator_tes_base_anterior": pl.Float64}, orient="row")
    out = tes.join(r, on=["company_id", "especie", "doc_id", "versao", "tipo_doc", "data_ref"], how="left")
    if _cm_b2.ANTECIPADO_PELA_QUANTIDADE:
        out = out.with_columns(pl.when(pl.col("fator_tes_base_anterior").is_not_null()).then(pl.col("tesouraria") / pl.col("fator_tes_base_anterior")).otherwise(pl.col("tesouraria")).alias("tesouraria"))
    out = out.drop("fator_tes_base_anterior")
    return out.with_columns(pl.concat_str([pl.when(pl.col("escala_corrigida_x1000")).then(pl.lit("escala_x1000;")).otherwise(pl.lit("")),
                                           pl.when(pl.col("data_ref_efetiva") != pl.col("data_ref")).then(pl.lit("referencia_efetiva_") + pl.col("base_tesouraria")).otherwise(pl.lit(""))]).alias("transformacoes_aplicadas"))


def indice_fre(E):
    """Índice de TODAS as entregas do FRE (dados abertos da CVM: fre_cia_aberta_AAAA.csv traz cada versão com DT_RECEB). Os valores só existem para a versão armazenada; o índice dá a data
    da primeira entrega de cada referência e a data de cada atualização."""
    import io
    import zipfile
    from comum import PROJ, V1
    pastas = [__import__("comum").INSUMOS_V224 / "fre"]       # v2.24: FRE 2010-2026 baixados em 07/12/2026 (fre_capital_20261207), versões com DT_RECEB até 30/11/2026
    cn = E.ler_v2("fre_capital", columns=["cnpj14", "company_id"]).unique()
    partes = []
    for ano in range(2010, 2027):
        arq = next((p / f"fre_cia_aberta_{ano}.zip" for p in pastas if (p / f"fre_cia_aberta_{ano}.zip").exists()), None)
        if arq is None:
            continue
        z = zipfile.ZipFile(io.BytesIO(E.ler_bytes(arq)))
        d = pl.read_csv(io.BytesIO(z.read(f"fre_cia_aberta_{ano}.csv")), separator=";", encoding="latin1", infer_schema_length=0)
        partes.append(d.select(pl.col("CNPJ_CIA").str.replace_all(r"\D", "").alias("cnpj14"), pl.col("DT_REFER").str.to_date().alias("dt_refer"), pl.col("VERSAO").cast(pl.Int64).alias("versao"),
                               pl.col("ID_DOC").alias("doc_id"), pl.col("DT_RECEB").str.to_date().alias("dt_receb"), pl.lit(ano).alias("ano_fre")))
    ix = pl.concat(partes).unique().join(cn, on="cnpj14", how="inner")
    return ix.with_columns(pl.col("dt_receb").min().over("company_id", "dt_refer").alias("pub_primeira_fre"), pl.col("versao").max().over("company_id", "dt_refer").alias("versao_maxima_fre")).sort("company_id", "dt_refer", "versao")


PADRAO_CAPITAL = r"(?i)aumento d[eo] capital|homologa|subscri[çc]|redu[çc][ãa]o d[eo] capital|cancelamento de a[çc]|desdobramento|grupamento|bonifica|convers[ãa]o de a[çc]|incorpora[çc][ãa]o de a[çc]"


def ipe_capital(E):
    """Divulgações eventuais (IPE) sobre capital: atas, avisos aos acionistas, fatos relevantes e comunicados cujo assunto trata de aumento/redução de capital, homologação, subscrição,
    desdobramento, grupamento, bonificação ou conversão. O índice do IPE NÃO traz quantidades: prova a EXISTÊNCIA e a data da divulgação, não o número de ações."""
    import io
    import zipfile

    import pandas as pd
    from comum import V21
    cn = E.ler_v2("fre_capital", columns=["cnpj14", "company_id"]).unique()
    partes = []
    for ano in range(2010, 2027):
        arq = V21 / "fontes" / "ipe" / f"ipe_cia_aberta_{ano}.zip"
        if not arq.exists():
            continue
        z = zipfile.ZipFile(io.BytesIO(E.ler_bytes(arq)))
        d = pl.from_pandas(pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep=";", encoding="latin1", dtype=str))
        d = d.with_columns(pl.col("CNPJ_Companhia").str.replace_all(r"\D", "").alias("cnpj14"))
        d = d.filter(pl.concat_str([pl.col("Tipo").fill_null(""), pl.col("Assunto").fill_null("")], separator=" ").str.contains(PADRAO_CAPITAL))
        partes.append(d.select("cnpj14", pl.col("Data_Entrega").str.to_date(strict=False).alias("data_entrega_ipe"), pl.col("Data_Referencia").str.to_date(strict=False).alias("data_referencia_ipe"),
                               pl.col("Categoria").alias("categoria"), pl.col("Tipo").alias("tipo"), pl.col("Assunto").alias("assunto"), pl.col("Protocolo_Entrega").alias("protocolo"), pl.col("Link_Download").alias("link")))
    return pl.concat(partes).join(cn, on="cnpj14", how="inner").drop("cnpj14").unique().sort("company_id", "data_entrega_ipe")


def corroborar_tesouraria(tes, ev):
    """Tesouraria cujo valor armazenado é de versão posterior (ITR/DFP versão > 1 ou FRE com atualizações): vale desde a PRIMEIRA entrega só se outro documento publicado até ela
    (referência a até 130 dias, sem evento de ações entre as referências) traz a mesma tesouraria (0,2%, ou ambas zero). Senão vale desde a entrega da versão armazenada."""
    cum_em = _cum_eventos(ev)
    cand = tes.filter(pl.col("pub_primeira").is_not_null(), pl.col("pub_primeira") < pl.col("data_pub"))
    outros = tes.select("company_id", "especie", pl.col("doc_id").alias("doc_o"), pl.col("data_ref").alias("ref_o"), pl.col("data_pub").alias("pub_o"), pl.col("tesouraria").alias("t_o"))
    j = cand.select("company_id", "especie", "doc_id", "versao", "tipo_doc", "data_ref", "pub_primeira", "tesouraria").join(outros, on=["company_id", "especie"]).filter(
        (pl.col("doc_o") != pl.col("doc_id")) | (pl.col("ref_o") != pl.col("data_ref")), pl.col("pub_o") <= pl.col("pub_primeira"), (pl.col("ref_o") - pl.col("data_ref")).dt.total_days().abs() <= DIAS_CORROB)
    j = j.filter(((pl.col("tesouraria") == 0) & (pl.col("t_o") == 0)) | (((pl.col("tesouraria") / pl.col("t_o")) - 1).abs() <= TOL_CORROB))
    ok = set()
    for r in j.iter_rows(named=True):
        if abs(cum_em((r["company_id"], r["especie"]), r["data_ref"]) - cum_em((r["company_id"], r["especie"]), r["ref_o"])) < 1e-12:
            ok.add((r["company_id"], r["especie"], r["doc_id"], r["versao"], r["tipo_doc"], r["data_ref"], str(r["doc_o"]), r["pub_o"], r["ref_o"]))
    # v2.22 (D60): o corroborante MAIS CEDO fica registrado (fonte comprobatória); critérios inalterados
    k = pl.DataFrame(sorted(ok, key=lambda t_: tuple(str(x_) for x_ in t_)), schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64,
                                                                                    "tipo_doc": pl.String, "data_ref": pl.Date, "corroboracao_doc_id": pl.String,
                                                                                    "corroboracao_publicacao": pl.Date, "corroboracao_data_ref": pl.Date}, orient="row").sort(
        "company_id", "especie", "doc_id", "versao", "tipo_doc", "data_ref", "corroboracao_publicacao", "corroboracao_doc_id", "corroboracao_data_ref").unique(
        ["company_id", "especie", "doc_id", "versao", "tipo_doc", "data_ref"], keep="first", maintain_order=True).with_columns(pl.lit(True).alias("tesouraria_corroborada")) if ok else \
        pl.DataFrame(schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64, "tipo_doc": pl.String, "data_ref": pl.Date,
                             "corroboracao_doc_id": pl.String, "corroboracao_publicacao": pl.Date, "corroboracao_data_ref": pl.Date, "tesouraria_corroborada": pl.Boolean})
    out = tes.join(k, on=["company_id", "especie", "doc_id", "versao", "tipo_doc", "data_ref"], how="left").with_columns(pl.col("tesouraria_corroborada").fill_null(False))
    return out.with_columns(pl.when(pl.col("tesouraria_corroborada")).then(pl.col("pub_primeira")).otherwise(pl.col("data_pub")).alias("utilizavel_desde"))


def comprovar_fluxos(fl, emit, ix_fre, ipe):
    """Prova temporal de cada aumento/redução (item 1 da auditoria):
      publicado_em               = entrega da versão armazenada do FRE que traz o fluxo (o número de ações só é comprovado a partir daí);
      fre_atualizacao_presumida  = primeira entrega do MESMO FRE (mesma referência) feita depois da data do fluxo (a norma exige atualizar o FRE após alteração do capital, mas o conteúdo
                                   dessa versão não está nos dados abertos: é presunção, não prova);
      ipe_divulgacao_*           = documento IPE sobre capital entregue entre 30 dias antes e 30 dias depois do fluxo (prova a existência e a data, não a quantidade).
    Também detecta o erro de preenchimento 'quantidade total após o aumento' informada no lugar do delta (GFSA3 07/08/2020: 290.731.951 = total do ITR de 30/09/2020; delta real ~170,7 M):
      delta_parece_total_apos = delta igual (0,2%) às emitidas do primeiro documento de referência posterior ao fluxo E documento anterior com quantidade positiva;
      delta_corrigido = emitidas posteriores − emitidas anteriores − outros fluxos do intervalo (só para a série RECONSTRUÍDA: depende de documento posterior)."""
    docmap = ix_fre.select("company_id", "doc_id", "dt_refer").unique()
    fl = fl.join(docmap, on=["company_id", "doc_id"], how="left")
    pres = fl.select("company_id", "doc_id", "dt_refer", "data").unique().join(ix_fre.select("company_id", "dt_refer", "dt_receb"), on=["company_id", "dt_refer"], how="left").filter(
        pl.col("dt_receb") >= pl.col("data")).group_by("company_id", "doc_id", "dt_refer", "data").agg(pl.col("dt_receb").min().alias("fre_atualizacao_presumida"))
    fl = fl.join(pres, on=["company_id", "doc_id", "dt_refer", "data"], how="left")
    ip = ipe.select("company_id", "data_entrega_ipe", "categoria", "assunto", "protocolo")
    m = fl.select("company_id", "data").unique().join(ip, on="company_id").filter(((pl.col("data_entrega_ipe") - pl.col("data")).dt.total_days()).is_between(-30, 30))
    m = m.sort("data_entrega_ipe", "protocolo", "categoria", "assunto", nulls_last=True).group_by("company_id", "data").agg(pl.col("data_entrega_ipe").first().alias("ipe_divulgacao_data"), pl.col("protocolo").first().alias("ipe_divulgacao_protocolo"),
                                                                      (pl.col("categoria").first() + pl.lit(": ") + pl.col("assunto").first().fill_null("")).alias("ipe_divulgacao_assunto"), pl.len().alias("ipe_divulgacoes_no_intervalo"))
    fl = fl.join(m, on=["company_id", "data"], how="left").rename({"data_pub_primeira": "publicado_em"})
    # delta informado como total após o aumento
    e = emit.filter(~pl.col("descartado_por_inconsistencia"), pl.col("emitidas") > 0).select("company_id", "especie", pl.col("data_ref_efetiva").alias("ref"), pl.col("emitidas").alias("q"), pl.col("utilizavel_desde").alias("pub"))
    linhas = []
    ed = {k: sorted(zip(g["ref"].to_list(), g["q"].to_list(), g["pub"].to_list())) for k, g in e.group_by(["company_id", "especie"])}
    fld = {k: sorted(zip(g["data"].to_list(), g["delta"].to_list())) for k, g in fl.group_by(["company_id", "especie"])}
    for r in fl.iter_rows(named=True):
        docs = ed.get((r["company_id"], r["especie"]), [])
        ant = [x for x in docs if x[0] < r["data"]]
        pos = [x for x in docs if x[0] >= r["data"]]
        flag, corr = False, None
        if r["tipo_fluxo"] == "aumento" and ant and pos and ant[-1][1] > 0 and abs(r["delta"] / pos[0][1] - 1) <= TOL_CORROB:
            outros = sum(d for (t, d) in fld.get((r["company_id"], r["especie"]), []) if ant[-1][0] < t <= pos[0][0] and not (t == r["data"] and d == r["delta"]))
            corr = pos[0][1] - ant[-1][1] - outros
            flag = corr > 0 and abs(corr / r["delta"] - 1) > TOL_CORROB
        linhas.append((r["company_id"], r["especie"], r["data"], r["delta"], flag, corr if flag else None, pos[0][2] if flag else None))
    k = pl.DataFrame(linhas, schema={"company_id": pl.String, "especie": pl.String, "data": pl.Date, "delta": pl.Float64, "delta_parece_total_apos": pl.Boolean, "delta_corrigido": pl.Float64,
                                     "delta_corrigido_disponivel_em": pl.Date}, orient="row").unique(["company_id", "especie", "data", "delta"])
    return fl.join(k, on=["company_id", "especie", "data", "delta"], how="left")


def comprovar_eventos(led, ipe, E):
    """Prova temporal dos eventos de ações: fonte B3 (cadastro de eventos corporativos da bolsa, divulgado até a data ex) ou curado com documento oficial -> comprovado na data ex;
    só FRE -> primeira entrega armazenada do FRE que o registra; antes disso, aviso/fato/ata no IPE sobre o tipo de evento a até 60 dias da data ex (existência e data, razão presumida)."""
    fd = E.ler_v2("fre_desdobramento", columns=["company_id", "Data_Aprovacao", "data_entrega"]).with_columns(pl.col("Data_Aprovacao").str.to_date(strict=False).alias("data_aprovacao"),
                                                                                                     pl.col("data_entrega").str.to_date(strict=False).alias("entrega")).group_by("company_id", "data_aprovacao").agg(pl.col("entrega").min().alias("fre_publicado_em"))
    l = led.join(fd, on=["company_id", "data_aprovacao"], how="left")
    ip = ipe.filter(pl.concat_str([pl.col("assunto").fill_null(""), pl.col("categoria").fill_null("")], separator=" ").str.contains(r"(?i)desdobramento|grupamento|bonifica|convers")).select("company_id", "data_entrega_ipe", "protocolo")
    m = l.select("evento_id", "company_id", "data_ex").join(ip, on="company_id").filter(((pl.col("data_entrega_ipe") - pl.col("data_ex")).dt.total_days()).is_between(-60, 60)).sort("data_entrega_ipe", "protocolo", nulls_last=True) \
        .group_by("evento_id").agg(pl.col("data_entrega_ipe").first().alias("ipe_evento_data"), pl.col("protocolo").first().alias("ipe_evento_protocolo"))
    l = l.join(m, on="evento_id", how="left")
    # v2.11 (T1.2): evento documentado por documento arquivado (lotes R5 e v2.11) é comprovado na data ex, como o curado: o pregão já negocia ex (regra dos eventos, MGLU 2019)
    b3 = pl.col("fontes").str.contains("B3|CURADO|documento")
    dx = pl.col("data_ex")
    return l.select("evento_id", "company_id", "classe", "data_ex", "fontes", "fre_publicado_em", "ipe_evento_data", "ipe_evento_protocolo",
                    *([c for c in ["documento_entregue_em"] if c in l.columns])).with_columns(
        pl.when(b3).then(dx).otherwise(pl.col("fre_publicado_em")).alias("comprovado_em"),
        pl.when(b3).then(pl.lit("fonte_B3_ou_curada")).when(pl.col("fre_publicado_em").is_not_null()).then(pl.lit("FRE_publicado")).otherwise(pl.lit("sem_publicacao_localizada")).alias("nivel_prova"),
        pl.when(b3).then(dx).otherwise(pl.min_horizontal(pl.col("fre_publicado_em"), pl.max_horizontal(pl.col("ipe_evento_data"), pl.col("data_ex")))).alias("comprovado_ou_divulgado_em"))


def tesouraria_fre(E):
    t = E.ler_v2("fre_tesouraria").filter(pl.col("Valor_Mobiliario") == "Ações")
    # exercício em curso: o FRE informa a tesouraria "final" na data da ENTREGA (fim do exercício ainda não ocorreu) -> referência = min(fim do exercício, entrega)
    t = t.with_columns(pl.min_horizontal(pl.col("Data_Fim_Exercicio_Social").str.to_date(strict=False), pl.col("data_entrega").str.to_date(strict=False)).alias("data_ref"), pl.col("data_entrega").str.to_date(strict=False).alias("data_pub"),
                       pl.when(pl.col("Especie_Acao") == "Ordinária").then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("especie"), num("Quantidade_Final").alias("q"),
                       pl.col("Tipo_Classe_Acao_Preferencial").alias("classe_texto"))
    import comum as _cm
    if _cm.TESOURARIA_POSICAO_MAIS_RECENTE:
        # fase E, E5j: nos dados abertos também, movimentação em cadeia da mesma classe e bloco repetido igual não somam (_saldos_sem_elos; 009415 PN 30.625 x 19.548)
        t = t.with_row_index("_i").with_columns(num("Quantidade_Inicial").alias("_ini") if "Quantidade_Inicial" in t.columns else pl.lit(None, pl.Float64).alias("_ini"))
        gk = ["company_id", "especie", "data_ref", "ano_fre", "ID_Documento"]
        mult = t.filter(pl.len().over(gk) > 1)
        tira = []
        for _k, d in mult.sort("_i").group_by(gk, maintain_order=True):
            rs = d.to_dicts()
            bs = [((r["classe_texto"], r["Descricao_Valor_Mobiliario"]), r["_ini"], r["q"]) for r in rs]
            fica = set(_saldos_sem_elos(bs))
            tira += [r["_i"] for ix, r in enumerate(rs) if ix not in fica]
        t = t.filter(~pl.col("_i").is_in(tira)).drop("_i", "_ini")
    # v2.4: cada ENTREGA (FRE de cada ano) que reporta o exercício é um documento próprio, com sua data. A v2.3 guardava só o FRE mais recente que reportava o exercício
    # (.last() por ano do FRE), com a data de entrega desse FRE tardio, e assim descartava a informação já disponível nas entregas anteriores.
    t = t.group_by("company_id", "especie", "data_ref", "classe_texto", "Descricao_Valor_Mobiliario", "ano_fre").agg(
        pl.col("q").sort().sum(), pl.col("data_pub").max(), pl.col("ID_Documento").first().alias("doc_id"), pl.col("Versao").first().cast(pl.Int64).alias("versao"))
    por_classe = t.filter(pl.col("data_ref").is_not_null())
    esp = por_classe.group_by("company_id", "especie", "data_ref", "ano_fre").agg(pl.col("q").sort().sum().alias("tesouraria"), pl.col("data_pub").max(), pl.col("doc_id").first(), pl.col("versao").max()) \
        .with_columns(pl.lit("FRE_tesouraria").alias("tipo_doc"))
    if _cm.TESOURARIA_POSICAO_MAIS_RECENTE:
        # fase E, E5h: a tesouraria de cada versão do FRE do RAD (a vigente na sua entrega), que os dados abertos não guardam; versão já nos dados abertos não repete
        rad = _versoes_rad(E)[3].join(esp.select("doc_id").unique(), on="doc_id", how="anti")
        # E5m/E5n: posição sem data no XML (exercício em curso): a lista vai ao e04, onde perde para a posição datada da mesma data (qualquer documento) já entregue na
        # data de informação da linha (020931, dezembro de 2011)
        E.gravar(rad.filter(pl.col("sem_data")).select("company_id", "especie", "doc_id", "versao", "data_ref", "data_pub"), "acoes_docs_tesouraria_fre_sem_data")
        esp = pl.concat([esp, rad.select(esp.columns).cast(esp.schema)], how="vertical_relaxed")
    return esp, por_classe


_COLS_D43 = ["conflito_entre_fre", "delta_primeiro_fre", "entrega_primeiro_fre", "delta_ultimo_fre", "entrega_ultimo_fre", "sequencia_entregas_fre"]


def candidatos_cronologia(rows, igual):
    """v2.21 (DECLARACOES_V2_21.md, D57): separa a DEDUPLICAÇÃO dos valores da ORDEM das entregas. rows: um registro por FRE, na ordem das entregas (_ent, ID_Documento),
    com _ds (quantidades) e _s (soma). Devolve (cands, rot, seq): cands = conjuntos distintos de quantidades na ordem da primeira entrega, cada um com _ent (primeira
    entrega), _ent_ult (última entrega) e _n (FRE que o trazem); rot = candidato de cada FRE; seq = [(entrega, candidato)] com repetições consecutivas colapsadas.
    O FRE mais recente é rows[-1] e o seu candidato é rot[-1] (numa sequência A->B->A, o A)."""
    cands, rot = [], []
    for r_ in rows:
        k_ = next((i_ for i_, c_ in enumerate(cands) if igual(list(r_["_ds"]), list(c_["_ds"]))), None)
        if k_ is None:
            cands.append(dict(r_, _ent_ult=r_["_ent"], _n=1))
            k_ = len(cands) - 1
        else:
            cands[k_]["_ent_ult"] = max(cands[k_]["_ent_ult"], r_["_ent"])
            cands[k_]["_n"] += 1
        rot.append(k_)
    seq = []
    for r_, k_ in zip(rows, rot):
        if not seq or seq[-1][1] != k_:
            seq.append((r_["_ent"], k_))
    return cands, rot, seq


def _um_aumento_um_fre(E, a, emit):
    """v2.19 (DECLARACOES_V2_19.md, D43): aumento (empresa, espécie, data) informado por mais de um FRE com conjuntos de quantidades diferentes (>1% em algum item, ou
    itens diferentes): conta o conjunto de UM FRE. Escolha (principal): o candidato que confere com o lote curado da v2.4 (documento contemporâneo); senão o único cuja
    soma reconcilia o documento anterior com o seguinte (0,5%; demais fluxos e eventos do intervalo); senão o FRE mais recente. A linha guarda também o primeiro e o
    último FRE (a contemporânea usa, em cada data, o mais recente já entregue: e04). Candidatos em _D43_REG."""
    global _D43_REG
    import comum as _cm
    from datetime import date as _date
    g = a.group_by("company_id", "especie", "data", "ID_Documento").agg(pl.col("delta_informado").sort().alias("_ds"), pl.col("entrega").min().alias("_ent"),
                                                                       pl.col("delta_informado").sort().sum().alias("_s"), pl.col("_delta_vp").sort().sum().alias("_svp"),
                                                                       pl.col("quantidade_especie_limitada_pelo_total").any().alias("_lim"))
    multi = g.group_by("company_id", "especie", "data").agg(pl.len().alias("_n")).filter(pl.col("_n") > 1).drop("_n")
    cand = g.join(multi, on=["company_id", "especie", "data"], how="inner")
    igual = lambda x, y: len(x) == len(y) and all(abs(u / v - 1) <= 0.01 for u, v in zip(x, y))
    conflitos = []
    for (cid, esp, dt), gg in sorted(cand.group_by(["company_id", "especie", "data"]), key=lambda t_: t_[0]):
        rows = sorted(gg.iter_rows(named=True), key=lambda r_: (r_["_ent"], str(r_["ID_Documento"])))
        if not all(igual(list(r_["_ds"]), list(rows[0]["_ds"])) for r_ in rows[1:]):
            # candidato = conjunto DISTINTO de quantidades; v2.21 (D57): a cronologia (primeira e última entrega de cada candidato e a sequência) fica separada
            conflitos.append(((cid, esp, dt), candidatos_cronologia(rows, igual)))
    reg = []
    if not conflitos:
        _D43_REG = reg
        return a.with_columns(pl.lit(False).alias("conflito_entre_fre"), pl.lit(None, pl.Float64).alias("delta_primeiro_fre"), pl.lit(None, pl.Date).alias("entrega_primeiro_fre"),
                              pl.lit(None, pl.Float64).alias("delta_ultimo_fre"), pl.lit(None, pl.Date).alias("entrega_ultimo_fre"), pl.lit(None, pl.String).alias("sequencia_entregas_fre"))
    # documentos (referência efetiva, quantidade), eventos e demais fluxos para a reconciliação
    rc = "data_ref_efetiva" if "data_ref_efetiva" in emit.columns else "data_ref"
    em = emit.filter(~pl.col("descartado_por_inconsistencia"), pl.col("emitidas") > 0) if "descartado_por_inconsistencia" in emit.columns else emit.filter(pl.col("emitidas") > 0)
    ed = {k: sorted(zip(gx[rc].to_list(), gx["emitidas"].to_list())) for k, gx in em.group_by(["company_id", "especie"])}
    cum = _cum_eventos(eventos_especie(E)[0])
    lat = g.sort("_ent").group_by("company_id", "especie", "data").agg(pl.col("_s").last())
    fd = {}
    for r_ in lat.iter_rows(named=True):
        fd.setdefault((r_["company_id"], r_["especie"]), []).append((r_["data"], r_["_s"]))
    cur = {}
    arq_fc = _cm.FONTES / "fluxos_v24" / "fluxos_curados_v24.csv"
    if arq_fc.exists():
        for r_ in E.ler_csv(arq_fc, infer_schema_length=0).iter_rows(named=True):
            if (r_.get("confere_com_fre") or "").strip().lower() == "sim" and r_.get("delta_fre"):
                try:
                    cur.setdefault((r_["company_id"], r_["especie"], _date.fromisoformat(r_["data_fluxo"][:10])), []).append(float(r_["delta_fre"]))
                except ValueError:
                    pass
    novas, fora = [], []
    for (cid, esp, dt), (rows, rot_, seq_) in conflitos:
        ch = (cid, esp)
        docs_ = ed.get(ch, [])
        ant = [d_ for d_ in docs_ if d_[0] < dt]
        pos = [d_ for d_ in docs_ if d_[0] >= dt]
        errs = [None] * len(rows)
        if ant and pos:
            r0, r2 = ant[-1], pos[0]
            c2 = cum(ch, r2[0])
            base_ = r0[1] * math.exp(c2 - cum(ch, r0[0])) + sum(s_ * math.exp(c2 - cum(ch, d_)) for (d_, s_) in fd.get(ch, []) if r0[0] < d_ <= r2[0] and d_ != dt)
            errs = [abs(math.log(r2[1] / (base_ + r_["_s"] * math.exp(c2 - cum(ch, dt))))) for r_ in rows]
        cur_ = [k for k, r_ in enumerate(rows) if any(abs(r_["_s"] / v - 1) <= 0.01 for v in cur.get((cid, esp, dt), []))]
        ok_ = [k for k, e_ in enumerate(errs) if e_ is not None and e_ <= 0.005]
        if len(cur_) == 1:
            k, mot = cur_[0], "confere_com_lote_curado_v24"
        elif len(ok_) == 1:
            k, mot = ok_[0], "unico_que_reconcilia_com_documento_seguinte"
        else:
            # v2.21 (D57): o candidato do FRE ENTREGUE POR ÚLTIMO (antes: o último candidato distinto, que numa sequência A->B->A era o B)
            k, mot = rot_[-1], "fre_mais_recente" + ("_sem_documentos_vizinhos" if errs[0] is None else ("_nenhum_reconcilia" if not ok_ else "_mais_de_um_reconcilia"))
        ch_ = rows[k]
        sq_ = ";".join(f"{e_.isoformat()}@{rows[j_]['_s']!r}" for (e_, j_) in seq_)
        novas.append({"company_id": cid, "data": dt, "entrega": ch_["_ent"], "especie": esp, "delta_informado": ch_["_s"], "_delta_vp": ch_["_svp"],
                      "ID_Documento": ch_["ID_Documento"], "quantidade_especie_limitada_pelo_total": ch_["_lim"], "conflito_entre_fre": True,
                      "delta_primeiro_fre": rows[0]["_s"], "entrega_primeiro_fre": rows[0]["_ent"], "delta_ultimo_fre": rows[rot_[-1]]["_s"],
                      "entrega_ultimo_fre": seq_[-1][0], "sequencia_entregas_fre": sq_})
        fora.append((cid, esp, dt))
        for j_, r_ in enumerate(rows):
            reg.append({"company_id": cid, "especie": esp, "data": dt, "doc_id": str(r_["ID_Documento"]), "entrega": r_["_ent"], "quantidades": ";".join(f"{v:.0f}" for v in r_["_ds"]),
                        "soma": r_["_s"], "erro_reconciliacao": errs[j_], "confere_com_lote_curado": j_ in cur_, "escolhido": j_ == k, "motivo": mot,
                        "entrega_ultima": r_["_ent_ult"], "n_fre_com_o_conjunto": r_["_n"], "sequencia_entregas_fre": sq_})
    _D43_REG = reg
    fora_df = pl.DataFrame(fora, schema={"company_id": pl.String, "especie": pl.String, "data": pl.Date}, orient="row")
    a = a.join(fora_df, on=["company_id", "especie", "data"], how="anti").with_columns(
        pl.lit(False).alias("conflito_entre_fre"), pl.lit(None, pl.Float64).alias("delta_primeiro_fre"), pl.lit(None, pl.Date).alias("entrega_primeiro_fre"),
        pl.lit(None, pl.Float64).alias("delta_ultimo_fre"), pl.lit(None, pl.Date).alias("entrega_ultimo_fre"), pl.lit(None, pl.String).alias("sequencia_entregas_fre"))
    return pl.concat([a, pl.DataFrame(novas).cast({c_: a.schema[c_] for c_ in a.columns}).select(a.columns)], how="vertical_relaxed")


def fluxos(E, led, emit, corte=None):
    """Aumentos e reduções de capital como fluxos de quantidade (delta em ações na unidade da data do fluxo), deduplicados contra bonificações do ledger."""
    a = E.ler_v2("fre_aumento").filter(pl.col("Tipo_Subscricao") != "Sem emissão de ações")
    if corte is not None:                             # v2.15 (T4): só FRE entregues até o corte
        a = a.filter(pl.col("data_entrega").str.to_date(strict=False) <= corte)
    a = a.with_columns(pl.coalesce(pl.col("Data_Emissao").str.to_date(strict=False), pl.col("Data_Deliberacao").str.to_date(strict=False)).alias("data"), pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
    # v2.4: coerência INTERNA do próprio documento: quantidade x valor total da emissão / preço de emissão. Erro de preenchimento "TOTAL de ações após o aumento no lugar do delta"
    # (LAME 08 e 15/09/2017: 1,59 bi informadas; valor/preço = 6,9 M e 5,7 M) reconhecido quando, cumulativamente, a quantidade informada é >= 3 x valor/preço E >= 50% das ações
    # da espécie antes do aumento. Critério calibrado na reconciliação com o documento seguinte (nessa combinação valor/preço reconcilia melhor em 35 de 41 casos; fora dela, o valor
    # informado reconcilia melhor). Nesses casos o delta passa a ser valor/preço, repartido entre ON e PN na proporção informada (delta_por_valor_preco = True).
    a = a.with_columns(num("Quantidade_Total_Acoes").alias("_qt"), (num("Valor_Total_Emissao") / (num("Preco_Emissao") / pl.when(pl.col("Fator_Cotacao").str.contains("Mil")).then(1000.0).otherwise(1.0))).alias("_q_vp"),
                       num("Quantidade_Acoes_Ordinarias").fill_null(0).alias("_on"), num("Quantidade_Acoes_Preferenciais").fill_null(0).alias("_pn"))
    # v2.4: quantidade de uma espécie MAIOR que o total de ações da própria linha é inconsistente (MGLU 27/09/2017 nos FRE 2019 e 2020: ON = 1.144.000.000 = valor em R$, total = 17.600.000):
    # a espécie é limitada a total − outra espécie (marca quantidade_especie_limitada_pelo_total). Sem isso o mesmo aumento entrava duas vezes (a deduplicação é por quantidade).
    lim = (pl.col("_qt") > 0) & ((pl.col("_on") > pl.col("_qt") * 1.001) | (pl.col("_pn") > pl.col("_qt") * 1.001))
    a = a.with_columns(lim.fill_null(False).alias("quantidade_especie_limitada_pelo_total"))
    a = a.with_columns(pl.when(pl.col("quantidade_especie_limitada_pelo_total") & (pl.col("_on") > pl.col("_qt") * 1.001)).then(pl.max_horizontal(pl.col("_qt") - pl.col("_pn"), pl.lit(0.0))).otherwise(pl.col("_on")).alias("_on"))
    a = a.with_columns(pl.when(pl.col("quantidade_especie_limitada_pelo_total") & (pl.col("_pn") > pl.col("_qt") * 1.001)).then(pl.max_horizontal(pl.col("_qt") - pl.col("_on"), pl.lit(0.0))).otherwise(pl.col("_pn")).alias("_pn"))
    fat = pl.when((pl.col("_q_vp") > 0) & (pl.col("_qt") > 0)).then(pl.col("_q_vp") / pl.col("_qt"))
    a = pl.concat([a.select("company_id", "data", "entrega", pl.lit("ON").alias("especie"), pl.col("_on").alias("delta_informado"), (pl.col("_on") * fat).alias("_delta_vp"), "ID_Documento", "quantidade_especie_limitada_pelo_total"),
                   a.select("company_id", "data", "entrega", pl.lit("PN").alias("especie"), pl.col("_pn").alias("delta_informado"), (pl.col("_pn") * fat).alias("_delta_vp"), "ID_Documento", "quantidade_especie_limitada_pelo_total")]
                  ).filter(pl.col("delta_informado") > 0, pl.col("data").is_not_null())
    # v2.19 (DECLARACOES_V2_19.md, D43): um aumento informado por mais de um FRE conta pelos números de UM FRE (nunca pela união)
    a = _um_aumento_um_fre(E, a, emit)
    # v2.4: o mesmo aumento repetido em FREs de anos diferentes com quantidade ligeiramente diferente (LUPA3 30/09/2014: 4.539.400.000 e 4.539.300.000) é UM aumento: na mesma
    # empresa/espécie/data, quantidades a até 1% formam um grupo representado pela da entrega mais antiga
    a = a.sort("company_id", "especie", "data", "delta_informado").with_columns(
        ((pl.col("delta_informado") / pl.col("delta_informado").shift().over("company_id", "especie", "data") - 1).abs().fill_null(9.0) > 0.01).cum_sum().over("company_id", "especie", "data").alias("_c"))
    rep = a.sort("entrega").group_by("company_id", "especie", "data", "_c").agg(pl.col("delta_informado").first().alias("_rep"), pl.col("_delta_vp").first().alias("_rep_vp"))
    a = a.join(rep, on=["company_id", "especie", "data", "_c"]).with_columns(pl.col("_rep").alias("delta_informado"), pl.col("_rep_vp").alias("_delta_vp")).drop("_c", "_rep", "_rep_vp")
    a = a.sort("company_id", "especie", "delta_informado", "data").with_columns(((pl.col("data").diff().over("company_id", "especie", "delta_informado").dt.total_days().fill_null(9999)) > 400).cum_sum().over("company_id", "especie", "delta_informado").alias("_g"))
    # marketdata (revisão do PR 117, M3; chave FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE): a data mais antiga e a entrega do FRE que a informa (002437: deliberação de
    # 11/01/2011 só no FRE de 28/05/2012; a entrega de 18/05/2011 é de outro FRE, com a emissão de 16/03/2011); desligada, a entrega mais antiga do grupo
    ent_ = pl.col("entrega").sort_by("data", "entrega").first() if _cm_b2.FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE else pl.col("entrega").min()
    a = a.group_by("company_id", "especie", "delta_informado", "_g").agg(pl.col("_delta_vp").first(), pl.col("data").min(), ent_.alias("data_pub_primeira"), pl.col("quantidade_especie_limitada_pelo_total").any(),
                                                                        pl.col("ID_Documento").sort_by("entrega").first().alias("doc_id"), pl.col("conflito_entre_fre").any(),
                                                                        *[pl.col(c_).drop_nulls().first() for c_ in _COLS_D43[1:]]).drop("_g").sort("company_id", "especie", "data")
    # quantidade anterior = emitidas do último documento com referência <= data (mesma espécie)
    e = emit.filter(~pl.col("descartado_por_inconsistencia"), pl.col("emitidas") > 0).sort("data_ref").select("company_id", "especie", "data_ref", "emitidas")
    a = a.sort("data").join_asof(e, left_on="data", right_on="data_ref", by=["company_id", "especie"], strategy="backward")
    a = a.with_columns(((pl.col("_delta_vp") > 0) & (pl.col("delta_informado") >= 3 * pl.col("_delta_vp")) & (pl.col("delta_informado") >= 0.5 * pl.col("emitidas"))).fill_null(False).alias("delta_por_valor_preco"))
    a = a.with_columns(pl.when(pl.col("delta_por_valor_preco")).then(pl.col("_delta_vp")).otherwise(pl.col("delta_informado")).alias("delta")).drop("_delta_vp")
    a = a.with_columns((1 + pl.col("delta") / pl.col("emitidas")).alias("razao_implicita"))
    bon = led.filter(pl.col("label") == "BONIFICACAO").select("company_id", "especie", pl.col("data_ex").alias("d_ex"), pl.col("razao").alias("r_led"), pl.col("evento_id"))
    m = a.with_columns(pl.int_range(pl.len()).alias("_k")).join(bon, on=["company_id", "especie"], how="left").filter(
        ((pl.col("d_ex") - pl.col("data")).dt.total_days().abs() <= 200), ((pl.col("razao_implicita") / pl.col("r_led")) - 1).abs() < 0.03)
    if _cm_b2.FLUXO_TOTAL_APOS_O_EVENTO:
        # marketdata (005380, FRE 75517): a bonificação informada no 17.2 com o total de ações depois dela (975.000 ON x 10 = 9.750.000) no lugar das ações novas; a
        # razão implícita fica 1 + r, a regra acima não a reconhece, e o aumento somado ao evento dava 11 x 10. Vale para bonificação e desdobramento
        evs_ = led.filter(pl.col("razao") > 1.0).select("company_id", "especie", pl.col("data_ex").alias("d_ex"), pl.col("razao").alias("r_led"), pl.col("evento_id"))
        t_ = a.with_columns(pl.int_range(pl.len()).alias("_k")).join(evs_, on=["company_id", "especie"], how="left").filter(
            (pl.col("d_ex") - pl.col("data")).dt.total_days().abs() <= 60, (pl.col("delta_informado") / (pl.col("emitidas") * pl.col("r_led")) - 1).abs() <= 0.005)
        m = pl.concat([m, t_.select(m.columns)], how="vertical_relaxed")
    dup = m.sort("_k", (pl.col("d_ex") - pl.col("data")).dt.total_days().abs()).unique("_k", keep="first").select("_k", pl.col("evento_id").alias("evento_duplicado"))
    a = a.with_columns(pl.int_range(pl.len()).alias("_k")).join(dup, on="_k", how="left").drop("_k", "data_ref")
    a = a.with_columns(pl.col("evento_duplicado").is_not_null().alias("duplicata_de_bonificacao"), pl.lit("aumento").alias("tipo_fluxo"))
    r = E.ler_v2("fre_reducao").with_columns(pl.col("Data_Reducao").str.to_date(strict=False).alias("data"), pl.col("data_entrega").str.to_date(strict=False).alias("entrega"))
    if corte is not None:
        r = r.filter(pl.col("entrega") <= corte)
    r = pl.concat([r.select("company_id", "data", "entrega", pl.lit("ON").alias("especie"), (-num("Quantidade_Acoes_Ordinarias")).alias("delta"), "ID_Documento"),
                   r.select("company_id", "data", "entrega", pl.lit("PN").alias("especie"), (-num("Quantidade_Acoes_Preferenciais")).alias("delta"), "ID_Documento")]).filter(pl.col("delta") < 0, pl.col("data") >= pl.date(2010, 1, 1))
    r = r.group_by("company_id", "especie", "delta", "data").agg(pl.col("entrega").min().alias("data_pub_primeira"), pl.col("ID_Documento").first().alias("doc_id")).with_columns(
        pl.lit(None, pl.Float64).alias("emitidas"), pl.lit(None, pl.Float64).alias("razao_implicita"), pl.lit(None, pl.String).alias("evento_duplicado"), pl.lit(False).alias("duplicata_de_bonificacao"), pl.lit("reducao").alias("tipo_fluxo"),
        pl.col("delta").alias("delta_informado"), pl.lit(False).alias("delta_por_valor_preco"), pl.lit(False).alias("quantidade_especie_limitada_pelo_total"),
        pl.lit(False).alias("conflito_entre_fre"), pl.lit(None, pl.Float64).alias("delta_primeiro_fre"), pl.lit(None, pl.Date).alias("entrega_primeiro_fre"),
        pl.lit(None, pl.Float64).alias("delta_ultimo_fre"), pl.lit(None, pl.Date).alias("entrega_ultimo_fre"), pl.lit(None, pl.String).alias("sequencia_entregas_fre"))
    return pl.concat([a.select(r.columns), r.select(r.columns)]).sort("company_id", "especie", "data")


_DESMENTIDOS_D225 = []      # marketdata: registro da última cadeia (a principal é gravada em acoes_docs_fre_desmentido)


_CORTE_ATUAL = None         # revisão do PR 117 (N4): corte da contemporânea em curso (estados_contemporaneos); None na principal
_SO_PRINCIPAL = []          # N4: por companhia refeita em cada corte, os FRE que só o registro da principal tira (o registro do próprio corte não tiraria)
_SO_CORTE = []              # marca do documento depois retificado (008672): por companhia refeita em cada corte, os FRE que o registro do corte tira e a principal mantém
_VERSAO_FINAL = {}          # (companhia, tipo, referência) -> entrega da última versão do ITR/DFP na cadeia principal
_DES_PRINCIPAL = None       # revisão do PR 117 (A3): chaves dos FRE desmentidos na cadeia principal (todos os documentos), aplicadas em cada corte da contemporânea
_CONFIRMADOS_D225 = []      # revisão do PR 117 (N2): FRE que repetem número já desmentido e que o ITR/DFP seguinte confirma (valem desde a entrega)


def fre_desmentidos(emit, kd, ev=None, tes=None):
    """marketdata (decisão do pesquisador, cartão de 20/12/2026 02:31 UTC: "Fora se o seguinte desmente"; chave FRE_DESMENTIDO_PELO_SEGUINTE): o FRE que muda a
    quantidade de ações em relação ao documento anterior e não é repetido pelo primeiro ITR/DFP entregue até 200 dias depois dele, que repete a quantidade
    antiga, fica fora (todas as espécies), com a causa e a data da prova (a entrega do ITR/DFP). Igualdade a 0,5% em cada espécie (zero com zero). O ITR/DFP que
    bate com o FRE em outra escala de mil não desmente (N1 da revisão do PR 103). "Os dois", "nenhum" e FRE sem ITR/DFP seguinte não mudam. Só prova o ITR/DFP
    com data de referência igual ou posterior à aprovação do capital no quadro 17.1 do FRE (2ª prova do PR 117) e à entrega do FRE (3ª prova); FRE sem a data
    de aprovação fica. A diferença de cada espécie é medida contra o total de ações (3ª prova).
    Devolve as chaves (kd + especie) e guarda o registro em _DESMENTIDOS_D225."""
    global _DESMENTIDOS_D225, _CONFIRMADOS_D225
    if "data_autorizacao_17_1" not in emit.columns:
        emit = emit.with_columns(pl.lit(None, pl.Date).alias("data_autorizacao_17_1"))
    aprov = emit.group_by(kd).agg(pl.col("data_autorizacao_17_1").max().alias("_aprov"))
    doc = (emit.group_by(*kd, "data_pub", "data_ref", "especie").agg(pl.col("emitidas").first())
           .pivot(on="especie", index=[*kd, "data_pub", "data_ref"], values="emitidas", aggregate_function="first")).join(aprov, on=kd, how="left")
    # revisão do PR 117 (5ª prova): tesouraria do próprio ITR/DFP (balanço que informa as ações sem a tesouraria confirma o FRE, não o desmente)
    if tes is not None and tes.height:
        tp = tes.group_by(*kd, "especie").agg(pl.col("tesouraria").first()).pivot(on="especie", index=kd, values="tesouraria", aggregate_function="first")
        tp = tp.rename({e_: "T_" + e_ for e_ in ("ON", "PN") if e_ in tp.columns})
        doc = doc.join(tp.cast({k: doc.schema[k] for k in kd}), on=kd, how="left")
    for e_ in ("T_ON", "T_PN"):
        if e_ not in doc.columns:
            doc = doc.with_columns(pl.lit(None, pl.Float64).alias(e_))
    for e_ in ("ON", "PN"):
        if e_ not in doc.columns:
            doc = doc.with_columns(pl.lit(None, pl.Float64).alias(e_))

    def igual(a, b, f=1.0, tol=0.005, minimo=0.0):
        # 3ª prova do PR 117: diferença de cada espécie medida contra o total de ações (ON + PN) do maior dos dois, a 0,5% (Vale: 12 PN em bilhões não é mudança)
        tot = max(sum(max(a[e_] or 0.0, 0.0) for e_ in ("ON", "PN")), sum(max(b[e_] or 0.0, 0.0) * f for e_ in ("ON", "PN")))
        if tot <= 0:
            return True
        return all(abs(max(a[e_] or 0.0, 0.0) - max(b[e_] or 0.0, 0.0) * f) <= max(tol * tot, minimo) for e_ in ("ON", "PN"))
    td = __import__("datetime").timedelta
    reg, fora, conf_ = [], [], []
    for (cid,), g in doc.sort("company_id", "data_pub", "data_ref", "tipo_doc", "doc_id", "versao").group_by(["company_id"], maintain_order=True):
        ds = g.to_dicts()
        des_cia = []                                   # desmentidos já registrados na companhia: (FRE, prova)
        # revisão do PR 117 (M2): evento de ações (desdobramento, grupamento, bonificação) entre o documento anterior e a prova que EXPLICA o FRE
        # (FRE = anterior x fator dos eventos do intervalo, 0,5%) impede o desmentido: o ITR/DFP é que está atrasado (021490: FRE com a bonificação de
        # 04/2023, ITR de 06/2023 com a quantidade antiga). Evento que não explica o FRE não impede (025658: FRE com o número de antes do grupamento)
        evs = ([(r_["data_ex"], r_["especie"], r_["razao"]) for r_ in ev.filter(pl.col("company_id") == cid).iter_rows(named=True)
                if r_["data_ex"] is not None and r_["razao"]] if ev is not None and ev.height else [])

        def confirma(z_, f_):
            """o ITR/DFP repete o FRE: na mesma escala, em escala de mil (N1) ou somada a própria tesouraria (balanço sem a tesouraria: 021350)"""
            if any(igual(z_, f_, k) for k in (1.0, 1000.0, 0.001)):
                return True
            # revisão do PR 117 (N3): também confirma quando o balanço é o FRE vezes o fator dos eventos de ações com data em (referência do FRE,
            # entrega do balanço] (021180: DFP 12/2022 depois do grupamento de 50 para 1 de 27/01/2023). A 010472 (35 para 1 em 23/12/2021) não muda: o
            # primeiro balanço depois do FRE 108752 é o ITR 09/2021, anterior ao grupamento, e o desmente; só a DFP 12/2021, o segundo, confirma
            fat_ = {e_: math.prod(r_ for (d_, es_, r_) in evs if es_ == e_ and f_["data_ref"] < d_ <= z_["data_pub"]) for e_ in ("ON", "PN")}
            if any(fat_[e_] != 1.0 for e_ in fat_) and igual(z_, {e_: (f_[e_] or 0.0) * fat_[e_] for e_ in ("ON", "PN")}):
                return True
            if (z_.get("T_ON") or 0.0) <= 0 and (z_.get("T_PN") or 0.0) <= 0:
                return False
            # soma a 0,01% do total, mínimo de 1.000 ações pelo arredondamento de mil (a soma do balanço sem tesouraria bate exata; 020524/99470: 4,9 mi de tesouraria perto de 5 mi de diferença por acaso)
            return igual({e_: (z_[e_] or 0.0) + max(z_.get("T_" + e_) or 0.0, 0.0) for e_ in ("ON", "PN")}, f_, tol=0.0001, minimo=1000.0)

        def explicado(f_, a_, d0, d1):
            fat = {e_: math.prod(r_ for (d_, es_, r_) in evs if es_ == e_ and d0 < d_ <= d1) for e_ in ("ON", "PN")}
            return any(fat[e_] != 1.0 for e_ in fat) and igual(f_, {e_: (a_[e_] or 0.0) * fat[e_] for e_ in ("ON", "PN")})
        for i, f in enumerate(ds):
            if f["tipo_doc"] != "FRE":
                continue
            # 2ª prova do PR 117: só prova o ITR/DFP cuja data de referência não é anterior à aprovação do capital no quadro 17.1 do FRE (balanço anterior
            # não podia trazer a mudança); FRE sem data de aprovação não tem prova possível e fica
            if f["_aprov"] is None:
                continue
            # revisão do PR 117 (A1): o documento anterior não é outra versão do mesmo FRE (FRE com a mesma aprovação e a mesma quantidade); senão a
            # reapresentação do FRE errado compara com a primeira versão e escapa
            ant = [y for y in ds[:i] if y["data_pub"] < f["data_pub"] and not (y["tipo_doc"] == "FRE" and y["_aprov"] == f["_aprov"] and igual(y, f))]
            # 3ª prova do PR 117: e com data de referência igual ou posterior à entrega do FRE (balanço entre a aprovação e a entrega trocou quantidade certa
            # por errada em 21 linhas: a emissão aprovada pode ainda não estar homologada na data do balanço)
            seg_ap = [z for z in ds[i + 1:] if z["tipo_doc"] in ("ITR", "DFP") and f["data_pub"] < z["data_pub"] <= f["data_pub"] + td(days=200)
                      and z["data_ref"] >= f["_aprov"]]
            seg = [z for z in seg_ap if z["data_ref"] >= f["data_pub"]]
            # 4ª prova do PR 117: a referência na entrega só é exigida para desmentir; balanço entre a aprovação e a entrega que repete o FRE confirma
            if any(confirma(z, f) for z in seg_ap if z["data_ref"] < f["data_pub"]):
                continue
            p_ = ant[-1] if ant else None
            n_ = seg[0] if seg else None
            causa = None
            if p_ is not None and n_ is not None and explicado(f, p_, p_["data_ref"], n_["data_pub"]):
                continue
            ult_ = [y for y in ant if y["tipo_doc"] in ("ITR", "DFP")]
            if p_ is not None and n_ is not None and not igual(f, p_) and igual(n_, p_) and not confirma(n_, f):
                causa = "desmentido_pelo_itr_dfp_seguinte"
                # prova _r14 (d): a prova confirma o FRE descontados os aumentos/reduções registrados com data em (entrega do FRE, referência da prova]
                # (020990: 887.385.359 + 19.725.682 = 907.111.041 do ITR 03/2022, cancelamento informado só no FRE de 20/05/2022): não desmente; o FRE
                # vale desde a entrega com a data da confirmação (a entrega mais tardia entre a prova e os fluxos usados) e a marca de confirmação posterior
                sm_, ent_ = {}, [n_["data_pub"]]
                for e_ in ("ON", "PN"):
                    pd_ = {}
                    for (d_, en_, q_) in (_FLUXOS_D42 or {}).get((cid, e_), []):
                        if f["data_pub"] < d_ <= n_["data_ref"] and d_ not in pd_:
                            pd_[d_] = (q_, en_)
                    sm_[e_] = sum(q_ for (q_, _en) in pd_.values())
                    ent_ += [en_ for (_q, en_) in pd_.values()]
                if any(sm_[e_] != 0 for e_ in sm_) and igual({e_: (f[e_] or 0.0) + sm_[e_] for e_ in ("ON", "PN")}, n_, tol=0.0001, minimo=1000.0):
                    conf_.append({**{k: f[k] for k in kd}, "data_pub": f["data_pub"], "ON": f["ON"], "PN": f["PN"], "confirmacao_tipo": n_["tipo_doc"],
                                  "confirmacao_doc_id": str(n_["doc_id"]), "data_confirmacao": max(ent_), "motivo": "prova_com_fluxos_posteriores"})
                    causa = None
                    continue
            elif not (n_ is not None and confirma(n_, f)) and not (ult_ and confirma(ult_[-1], f)):
                # (A2 não vale quando o último ITR/DFP antes do FRE já confirma o número dele: 021350/90192, 021180/61427)
                # revisão do PR 117 (A2): o FRE que repete, com a mesma aprovação, a quantidade de um FRE da companhia já desmentido por prova entregue antes
                # dele fica fora desde a entrega, com a prova do anterior (020362: cada FRE novo traz de novo 54 mi); volta se o ITR/DFP seguinte o confirmar
                ja = [(g_, pr_) for (g_, pr_) in des_cia if g_["_aprov"] == f["_aprov"] and igual(g_, f) and pr_["data_pub"] < f["data_pub"]]
                pa_ = ({"tipo_doc": ja[-1][0]["_ant_tipo"], "doc_id": ja[-1][0]["_ant_doc"], "data_pub": ja[-1][0]["_ant_pub"], "data_ref": ja[-1][0]["_ant_ref"],
                        "ON": ja[-1][0]["_ant_ON"], "PN": ja[-1][0]["_ant_PN"]} if ja else None)
                if ja and not explicado(f, pa_, pa_["data_ref"], f["data_pub"]):
                    g_, n_ = ja[-1]
                    p_ = pa_
                    causa = "repete_fre_ja_desmentido"
            # cartão do pesquisador de 21/12/2026 00:14 UTC ("Tirar sem limite de dias"): sem ITR/DFP em 200 dias, a prova do "só o aumento" é o primeiro ITR/DFP
            # entregue depois do FRE, a qualquer distância, com referência igual ou posterior à aprovação e à entrega (014524, 021091: anos sem balanço)
            n_s = n_ if n_ is not None else next((z for z in ds[i + 1:] if z["tipo_doc"] in ("ITR", "DFP") and z["data_pub"] > f["data_pub"]
                                                  and z["data_ref"] >= max(f["_aprov"], f["data_pub"])), None)
            if causa is None and _cm_b2.FRE_SO_O_AUMENTO and n_s is not None and not confirma(n_s, f):
                # cartão do pesquisador de 20/12/2026 16:55 UTC ("Fora, com a data da prova"; chave FRE_SO_O_AUMENTO): o FRE informa só o aumento no lugar do
                # total (020362: 54 mi = aumento de 31/01/2020; total 141,8 mi) quando a quantidade é a de um aumento/redução registrado com data até a entrega
                # do FRE e o ITR/DFP seguinte (a prova do desmentido) é o anterior + esse fluxo; anterior = último documento entregue antes do FRE com
                # referência até a data do fluxo e quantidade diferente do fluxo. Fluxos de qualquer entrega: a data da prova é a mais tardia entre o ITR/DFP e o
                # FRE que registra o fluxo (marca de prova posterior no e04). Prova sem limite de dias (cartão de 21/12): também o anterior + o fluxo + os
                # fluxos registrados com data em (entrega do FRE, referência da prova] (0,01% ou 1.000 ações, como o ajuste (d))
                fl_ = {e_: (_FLUXOS_D42 or {}).get((cid, e_), []) for e_ in ("ON", "PN")}
                sm_p, ent_p = {}, []
                for e_ in ("ON", "PN"):
                    pd_ = {}
                    for (d_, en_, q_) in fl_[e_]:
                        if f["data_pub"] < d_ <= n_s["data_ref"] and d_ not in pd_:
                            pd_[d_] = (q_, en_)
                    sm_p[e_] = sum(q_ for (q_, _en) in pd_.values())
                    ent_p += [en_ for (_q, en_) in pd_.values()]
                for d_fl in sorted({d_ for e_ in fl_ for (d_, _en, _q) in fl_[e_] if d_ <= f["data_pub"]}, reverse=True):
                    aum_, ent_a = {}, []
                    for e_ in ("ON", "PN"):
                        qs_ = sorted(((q_, en_) for (d_, en_, q_) in fl_[e_] if d_ == d_fl), key=lambda t_: abs(t_[0] - (f[e_] or 0.0)))
                        aum_[e_] = qs_[0][0] if qs_ else 0.0
                        ent_a += [qs_[0][1]] if qs_ else []
                    if not igual(f, aum_):
                        continue
                    pa_ = [y for y in ant if y["data_ref"] <= d_fl and not igual(y, aum_)]
                    if not pa_:
                        continue
                    alvo_ = {e_: (pa_[-1][e_] or 0.0) + aum_[e_] for e_ in ("ON", "PN")}
                    if igual(n_s, alvo_):
                        causa, p_ = "fre_informa_so_o_aumento", pa_[-1]
                        n_ = {**n_s, "data_pub": max([n_s["data_pub"], *ent_a])}
                        break
                    if n_ is None and any(sm_p[e_] != 0 for e_ in sm_p) and igual({e_: alvo_[e_] + sm_p[e_] for e_ in ("ON", "PN")}, n_s, tol=0.0001, minimo=1000.0):
                        causa, p_ = "fre_informa_so_o_aumento", pa_[-1]
                        n_ = {**n_s, "data_pub": max([n_s["data_pub"], *ent_a, *ent_p])}
                        break
            if causa is None and _cm_b2.FRE_SO_O_AUMENTO_PELO_17_1 and (cid, str(f["doc_id"]), int(f["versao"])) in _SO_A_EMISSAO and not (ult_ and confirma(ult_[-1], f)):
                # chave FRE_SO_O_AUMENTO_PELO_17_1: o próprio FRE prova que o 17.1 lido é só a emissão nova; fica fora desde a entrega, sem prova posterior. O
                # ITR/DFP que repete a quantidade confirma o FRE (017450: redução que o FRE não registra); confirmado só depois, vale com a data da confirmação
                if n_s is not None and confirma(n_s, f):
                    conf_.append({**{k: f[k] for k in kd}, "data_pub": f["data_pub"], "ON": f["ON"], "PN": f["PN"], "confirmacao_tipo": n_s["tipo_doc"],
                                  "confirmacao_doc_id": str(n_s["doc_id"]), "data_confirmacao": n_s["data_pub"], "motivo": "so_a_emissao_no_17_1_confirmado_pelo_seguinte"})
                    continue
                causa, n_ = "fre_informa_so_o_aumento_pelo_proprio_17_1", f
                p_ = p_ or {"tipo_doc": None, "doc_id": "", "data_pub": None, "data_ref": f["data_ref"], "ON": None, "PN": None}
            if causa is None and n_ is not None and confirma(n_, f) and not (ult_ and confirma(ult_[-1], f)) \
                    and any(g_["_aprov"] == f["_aprov"] and igual(g_, f) and pr_["data_pub"] < f["data_pub"] for (g_, pr_) in des_cia):
                # N2: repete número já desmentido, mas o ITR/DFP seguinte confirma: vale desde a entrega, com a data da confirmação (marca de confirmação posterior)
                conf_.append({**{k: f[k] for k in kd}, "data_pub": f["data_pub"], "ON": f["ON"], "PN": f["PN"], "confirmacao_tipo": n_["tipo_doc"],
                              "confirmacao_doc_id": str(n_["doc_id"]), "data_confirmacao": n_["data_pub"], "motivo": "repete_desmentido_confirmado_pelo_seguinte"})
            if causa is None:
                continue
            f = {**f, "_ant_tipo": p_["tipo_doc"], "_ant_doc": p_["doc_id"], "_ant_pub": p_["data_pub"], "_ant_ref": p_["data_ref"], "_ant_ON": p_["ON"], "_ant_PN": p_["PN"]}
            des_cia.append((f, n_))
            fora.append({k: f[k] for k in kd})
            reg.append({**{k: f[k] for k in kd}, "data_pub": f["data_pub"], "data_ref": f["data_ref"], "data_autorizacao_17_1": f["_aprov"], "ON": f["ON"], "PN": f["PN"], "causa": causa,
                        "anterior_tipo": p_["tipo_doc"], "anterior_doc_id": str(p_["doc_id"]), "anterior_data_pub": p_["data_pub"], "anterior_ON": p_["ON"], "anterior_PN": p_["PN"],
                        "prova_tipo": n_["tipo_doc"], "prova_doc_id": str(n_["doc_id"]), "prova_data_ref": n_.get("data_ref"), "data_prova": n_["data_pub"], "prova_ON": n_["ON"], "prova_PN": n_["PN"]})
    _DESMENTIDOS_D225, _CONFIRMADOS_D225 = reg, conf_
    chaves = pl.DataFrame(fora, schema={k: emit.schema[k] for k in kd}) if fora else pl.DataFrame(schema={k: emit.schema[k] for k in kd})
    return emit.select(*kd, "especie").join(chaves, on=kd, how="inner").unique()


def cadeia(itr, fre, ev, led, reg_arq, qc, com_pn, itr_arb=None, desc_doc=None):
    """Cadeia de decisões sobre os documentos de quantidade, com os documentos RECEBIDOS (todos, na principal; os publicados até a data de corte, na contemporânea):
    escala x1/x1000 (regra contra o FRE; escala declarada sem FRE), árbitro (só quando adotado: itr_arb), lote curado, errata por reapresentação, base da capa,
    descartes antes da triagem (composição zero, PN duplicada, errata), triagem de coerência e corroboração. Devolve (itr, emit, errata, zt, dup)."""
    itr = escala(itr, fre, ev)
    if reg_arq.height:
        mil = reg_arq.filter(pl.col("escala_declarada") == "2", pl.col("decisao").str.starts_with("incluido"))["doc_id"].unique().implode()
        sem = (pl.col("escala_evidencia") == "sem_fre_para_comparar") & pl.col("doc_id").is_in(mil)
        itr = itr.with_columns(pl.when(sem).then(pl.col("emitidas") * 1000).otherwise(pl.col("emitidas")).alias("emitidas"),
                               pl.when(sem).then(pl.col("tesouraria") * 1000).otherwise(pl.col("tesouraria")).alias("tesouraria"),
                               (pl.col("escala_corrigida_x1000") | sem).alias("escala_corrigida_x1000"),
                               pl.when(sem).then(pl.lit("escala_declarada_no_documento")).otherwise(pl.col("escala_evidencia")).alias("escala_evidencia"))
    if itr_arb is not None:
        itr = itr_arb
    if _cm_b2.BALANCO_LIQUIDO_DA_TESOURARIA:
        itr = somar_tesouraria_do_liquido(itr, fre, ev)
    qc_ = qc.cast({k: itr.schema[k] for k in qc.columns}).with_columns(pl.lit(False).alias("escala_corrigida_x1000"), pl.lit("n.a. (documento em unidades)").alias("escala_evidencia"),
                                                                   pl.lit(False).alias("escala_decisoes_divergem"))
    itr = pl.concat([itr, qc_.select(itr.columns)], how="vertical_relaxed")
    kk = ["company_id", "tipo_doc", "data_ref", "especie"]
    base_v = itr.filter(pl.col("tipo_doc").is_in(["ITR", "DFP"]))
    ult = base_v.sort(*kk, "versao", "doc_id").group_by(kk).agg(
        pl.col("emitidas").last().alias("_e_ult"), pl.col("tesouraria").last().alias("_t_ult"), pl.col("doc_id").last().alias("doc_id_reapresentado"),
        pl.col("versao").last().alias("_v_ult"), pl.col("doc_id").n_unique().alias("_n"))
    dif = lambda a_, b_: ((pl.col(a_) - pl.col(b_)).abs() > pl.max_horizontal(pl.lit(1000.0), 0.002 * pl.col(b_).abs())).fill_null(False)
    errata = base_v.select(*kk, "doc_id", "versao", "emitidas", "tesouraria").join(ult.filter(pl.col("_n") > 1), on=kk, how="inner").filter(
        pl.col("doc_id") != pl.col("doc_id_reapresentado"), pl.col("versao") < pl.col("_v_ult")).with_columns(
        dif("emitidas", "_e_ult").alias("errata_emitidas"), dif("tesouraria", "_t_ult").alias("errata_tesouraria")).filter(
        pl.col("errata_emitidas") | pl.col("errata_tesouraria")).drop("_n", "_v_ult")
    itr_e = itr.select("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", "data_pub", "pub_primeira", "versao_maxima", "emitidas", pl.lit(None, pl.String).alias("tipo_capital"), pl.lit(None, pl.Int32).alias("ano_fre"),
                       "escala_corrigida_x1000", "escala_evidencia", pl.lit(None, pl.Date).alias("ref_base_fre"), pl.lit(None, pl.Date).alias("evento_pos_aprovado_em"),
                       pl.lit(None, pl.Float64).alias("evento_pos_razao"), pl.lit(None, pl.Date).alias("data_autorizacao_17_1"))
    fre_e = fre.with_columns(pl.lit(False).alias("escala_corrigida_x1000"), pl.lit("n.a.").alias("escala_evidencia"), pl.lit(None, pl.Date).alias("pub_primeira"), pl.col("versao").alias("versao_maxima")).select(itr_e.columns)
    emit = pl.concat([itr_e, fre_e]).filter(pl.col("emitidas") >= 0).sort(*ORDEM_DOCS)        # zeros documentados PRESERVADOS
    emit = emit.with_columns(pl.when(pl.col("emitidas") == 0).then(pl.lit("zero_documentado")).otherwise(pl.lit("positivo")).alias("estado_emitidas"))
    emit = alinhar_base(emit, ev)
    kd = ["company_id", "tipo_doc", "doc_id", "versao"]
    zt = emit.group_by(kd).agg(pl.col("emitidas").sort().sum().alias("_tot")).filter(pl.col("_tot") == 0).select(kd)
    on_ = emit.filter(pl.col("especie") == "ON").select(*kd, pl.col("emitidas").alias("_on"))
    dup = emit.filter(pl.col("especie") == "PN", pl.col("emitidas") > 0, ~pl.col("company_id").is_in(com_pn)).select(*kd, "emitidas").join(on_, on=kd, how="inner").filter(
        pl.col("emitidas") == pl.col("_on")).select(kd).with_columns(pl.lit("PN").alias("especie"))
    er_e = errata.filter(pl.col("errata_emitidas")).select("company_id", "tipo_doc", "doc_id", "versao", "especie")
    # v2.14 (C6): leitura comprovadamente errada pelo próprio documento ou por documento contemporâneo (lote de descartes documentais conferido)
    dd_e = None
    if desc_doc is not None and desc_doc.height:
        dd_e = emit.select(*kd, "especie", "data_pub").join(desc_doc.filter(pl.col("campos").str.contains("emitidas")).select("company_id", "doc_id", "especie", "evidencia_disponivel_desde"),
                                                          on=["company_id", "doc_id", "especie"], how="inner").with_columns(
            pl.when(pl.col("evidencia_disponivel_desde") <= pl.col("data_pub")).then(pl.lit("documental_contemporanea")).otherwise(pl.lit("documental_posterior")).alias("_ev"),
            pl.lit(3).alias("_p")).select(*kd, "especie", "_ev", "_p")
    # v2.25 (a): quantidade impossível contra o FRE, com os documentos que não saem pelos descartes acima. O FRE de comparação também não pode ter saído:
    # nem pelos descartes acima nem pela triagem feita sem a regra (primeira passada). É o FRE que a medição de 07/12 usou (estado válido, não descartado);
    # sem isso, um quadro 17.1 defasado (FRE com a quantidade de antes de um grupamento já aplicado) tornaria "impossíveis" os ITR corretos seguintes.
    pre0 = pl.concat([emit.select(*kd, "especie").join(zt, on=kd, how="inner"), dup, er_e] + ([dd_e.select(*kd, "especie")] if dd_e is not None else []), how="vertical_relaxed")
    emit0 = emit.join(pre0, on=kd + ["especie"], how="anti")
    if not _cm_b2.QUANTIDADE_IMPOSSIVEL_CONTRA_FRE:                        # marketdata: chave desligada = 2.24 (nenhum descarte por quantidade impossível)
        fre_fora = None
    elif _cm_b2.REGRA_A_DUAS_PASSADAS:
        fre_fora = triagem(emit0, ev, primeira=True).filter(pl.col("tipo_doc") == "FRE", pl.col("descartado_por_inconsistencia")).select(*kd, "especie")
    else:                                                                   # chave desligada: FRE de comparação sem a 1ª triagem
        fre_fora = emit0.select(*kd, "especie").clear()
    imp = (impossiveis_contra_fre(emit0.join(fre_fora, on=kd + ["especie"], how="anti"), ev, kd) if fre_fora is not None
           else pl.DataFrame(schema={**{k: emit.schema[k] for k in kd}, "especie": pl.String}))
    # marketdata (cartão de 20/12/2026 02:31 UTC): FRE desmentido pelo ITR/DFP seguinte, entre os documentos que não saíram acima
    # revisão do PR 117 (A3, cartão do pesquisador de 20/12/2026 14:00 UTC, "Fora também antes, com a data"): nos cortes da contemporânea vale o registro da cadeia
    # principal (o FRE desmentido não vale em mês nenhum, nem antes da entrega da prova; o e04 grava a data da prova e a marca de prova posterior)
    # diagnóstico do documento retificado (022055/68802): ITR/DFP com alguma espécie tirada acima (reapresentação, descarte documental, quantidade impossível)
    # não entra inteiro na comparação do desmentido: a espécie que sobra, comparada com a que falta como zero, desmentia o FRE (versão 1 excluída como prova)
    parc_ = pl.concat([er_e.select(kd), imp.select(kd)] + ([dd_e.select(kd)] if dd_e is not None else []), how="vertical_relaxed").filter(
        pl.col("tipo_doc").is_in(["ITR", "DFP"])).unique()
    fd_in = emit0.join(imp, on=kd + ["especie"], how="anti").join(parc_.cast({k: emit0.schema[k] for k in kd}), on=kd, how="anti")
    if _CORTE_ATUAL is None and _cm_b2.FRE_DESMENTIDO_PELO_SEGUINTE:
        global _VERSAO_FINAL
        _VERSAO_FINAL = {(r_["company_id"], r_["tipo_doc"], r_["data_ref"]): r_["data_pub"] for r_ in base_v.sort("versao", "data_pub").group_by(
            "company_id", "tipo_doc", "data_ref").agg(pl.col("data_pub").last()).iter_rows(named=True)}
    if not _cm_b2.FRE_DESMENTIDO_PELO_SEGUINTE:
        des = pl.DataFrame(schema={**{k: emit.schema[k] for k in kd}, "especie": pl.String})
    elif _DES_PRINCIPAL is not None:
        des = emit0.select(*kd, "especie").join(_DES_PRINCIPAL.cast({k: emit.schema[k] for k in kd}), on=kd, how="inner").unique()
        if _CORTE_ATUAL is not None:
            # revisão do PR 117 (N4): o registro do próprio corte (só documentos entregues até ele) diz quais FRE já sairiam com a informação da data; os
            # que só a principal tira são os que dependem de prova posterior (o e04 marca a linha só quando um deles seria o documento usado)
            global _DESMENTIDOS_D225, _CONFIRMADOS_D225
            g_ = (_DESMENTIDOS_D225, _CONFIRMADOS_D225)
            proprio = fre_desmentidos(fd_in, kd, ev, itr.select(*kd, "especie", "tesouraria"))
            reg_p = {(r_["company_id"], str(r_["doc_id"]), r_["versao"]): r_ for r_ in _DESMENTIDOS_D225}
            _DESMENTIDOS_D225, _CONFIRMADOS_D225 = g_
            so_ = des.select(*kd).unique().join(proprio.select(*kd).unique(), on=kd, how="anti")
            por_ = {}
            for r_ in so_.iter_rows(named=True):
                por_.setdefault(r_["company_id"], []).append(r_)
            for c_ in emit0["company_id"].unique().sort():
                _SO_PRINCIPAL.extend([{"company_id": c_, "corte": _CORTE_ATUAL, "doc_id": str(r_["doc_id"]), "versao": r_["versao"]} for r_ in por_.get(c_, [])]
                                     or [{"company_id": c_, "corte": _CORTE_ATUAL, "doc_id": None, "versao": None}])
            # marca do documento depois retificado (008672 08/2022: o ITR 06/2022 v1 desmentia os FRE no corte; a v4, entregue em 13/09/2022, os confirma): FRE
            # que o registro do próprio corte tira e a principal mantém; data da informação posterior = entrega da última versão do ITR/DFP que era a prova no
            # corte, quando posterior a ela (sem retificação identificada, a data fica vazia)
            mant_ = proprio.select(*kd).unique().join(des.select(*kd).unique(), on=kd, how="anti")
            por_m = {}
            for r_ in mant_.iter_rows(named=True):
                rp_ = reg_p.get((r_["company_id"], str(r_["doc_id"]), r_["versao"]), {})
                vf_ = _VERSAO_FINAL.get((r_["company_id"], rp_.get("prova_tipo"), rp_.get("prova_data_ref")))
                por_m.setdefault(r_["company_id"], []).append({**r_, "_dt": vf_ if vf_ is not None and rp_.get("data_prova") is not None and vf_ > rp_["data_prova"] else None})
            for c_ in emit0["company_id"].unique().sort():
                _SO_CORTE.extend([{"company_id": c_, "corte": _CORTE_ATUAL, "doc_id": str(r_["doc_id"]), "versao": r_["versao"], "data_informacao_posterior": r_["_dt"]}
                                  for r_ in por_m.get(c_, [])] or [{"company_id": c_, "corte": _CORTE_ATUAL, "doc_id": None, "versao": None, "data_informacao_posterior": None}])
    else:
        des = fre_desmentidos(fd_in, kd, ev, itr.select(*kd, "especie", "tesouraria"))
    pre = pl.concat([emit.select(*kd, "especie").join(zt, on=kd, how="inner").with_columns(pl.lit("interna_composicao_total_zero").alias("_ev"), pl.lit(0).alias("_p")),
                     dup.with_columns(pl.lit("interna_classe_pn_duplicada").alias("_ev"), pl.lit(1).alias("_p")),
                     er_e.with_columns(pl.lit("posterior_reapresentacao_do_documento").alias("_ev"), pl.lit(2).alias("_p"))] + ([dd_e] if dd_e is not None else [])
                    + [imp.with_columns(pl.lit("interna_quantidade_impossivel_contra_fre").alias("_ev"), pl.lit(4).alias("_p")),
                       des.with_columns(pl.lit("posterior_fre_desmentido_pelo_itr_dfp_seguinte").alias("_ev"), pl.lit(5).alias("_p"))], how="vertical_relaxed").sort(
        *kd, "especie", "_p").unique(kd + ["especie"], keep="first", maintain_order=True).drop("_p").sort(*kd, "especie")
    emit_x = emit.join(pre, on=kd + ["especie"], how="inner").with_columns(pl.lit(True).alias("descartado_por_inconsistencia"),
                                                                          pl.col("_ev").alias("evidencia_exclusao")).drop("_ev")
    emit = pl.concat([triagem(emit.join(pre.select(*kd, "especie"), on=kd + ["especie"], how="anti"), ev), emit_x], how="diagonal_relaxed").sort(*ORDEM_DOCS)
    emit = corroboracao(emit, led)
    emit = emit.with_columns((pl.col("versao") > 1).alias("versao_maior_que_1"),
                             pl.when(pl.col("tipo_doc").is_in(["ITR", "DFP"]) & pl.col("corroborado_por_documento_contemporaneo") & pl.col("pub_primeira").is_not_null() & (pl.col("pub_primeira") < pl.col("data_pub")))
                             .then(pl.col("pub_primeira")).otherwise(pl.col("data_pub")).alias("utilizavel_desde"),
                             (pl.col("corroborado_por_documento_contemporaneo") & pl.col("pub_primeira").is_not_null() & (pl.col("pub_primeira") < pl.col("data_pub"))).alias("uso_de_versao_posterior_possivel"))
    emit = emit.sort(*ORDEM_DOCS).with_columns(pl.col("data_pub").shift(-1).over("company_id", "especie").alias("vigencia_fim"), pl.col("utilizavel_desde").alias("vigencia_inicio"))
    return itr, emit, errata, zt, dup, pre


def cadeia_tesouraria(itr, tes_fre, emit, errata, zt, dup, ev, desc_doc=None, corte=None):
    """tesouraria dos documentos recebidos: ITR/DFP (escala do próprio documento) e FRE, sem os documentos/espécies descartados antes da triagem (composição zero, PN duplicada,
    errata da tesouraria); base antes/depois de evento decidida separadamente; corroboração."""
    kd = ["company_id", "tipo_doc", "doc_id", "versao"]
    tes = pl.concat([itr.select("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", "data_pub", "pub_primeira", "tesouraria", "escala_corrigida_x1000"),
                     tes_fre.select("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", "data_pub", pl.col("pub_primeira_fre").alias("pub_primeira"), "tesouraria", pl.lit(False).alias("escala_corrigida_x1000"))]) \
        .filter(pl.col("tesouraria").is_not_null()).join(zt.select(kd), on=kd, how="anti").join(dup.select(*kd, "especie"), on=kd + ["especie"], how="anti").join(
            errata.filter(pl.col("errata_tesouraria")).select("company_id", "tipo_doc", "doc_id", "versao", "especie"), on=kd + ["especie"], how="anti").join(
            (desc_doc.filter(pl.col("campos").str.contains("tesouraria")).select("company_id", "doc_id", "especie") if desc_doc is not None and desc_doc.height
             else pl.DataFrame(schema={"company_id": pl.String, "doc_id": pl.String, "especie": pl.String})), on=["company_id", "doc_id", "especie"], how="anti").with_columns(pl.when(pl.col("tesouraria") == 0).then(pl.lit("zero_documentado")).when(pl.col("tesouraria") > 0).then(pl.lit("positivo")).otherwise(pl.lit("negativo_inconsistente")).alias("estado_tesouraria")).sort(*ORDEM_DOCS)
    if CHAVES_E5Z():
        tes = _conferir_tesouraria_pelos_vizinhos(tes, emit, ev, corte)
    tes = alinhar_base_tesouraria(tes, emit, ev)
    return corroborar_tesouraria(tes, ev)


# v2.14 (T1): campos que formam o ESTADO de um documento numa data (o que a contemporânea pode decidir de outro modo antes de toda a evidência existir)
CAMPOS_ESTADO_E = ["data_pub", "data_ref", "emitidas", "escala_corrigida_x1000", "escala_evidencia", "base_do_documento", "data_ref_efetiva", "descartado_por_inconsistencia", "evidencia_exclusao", "estado_emitidas"]
if _cm_b2.REAPRESENTACAO_ANTIGA_NAO_CONDENA:
    CAMPOS_ESTADO_E += list(LIVRADO)
CAMPOS_ESTADO_T = ["data_pub", "tesouraria", "escala_corrigida_x1000", "base_tesouraria", "data_ref_efetiva", "estado_tesouraria"]
CHAVE_E = ["company_id", "especie", "tipo_doc", "doc_id", "versao"]
CHAVE_T = ["company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref"]


def cortes_mensais(ini, fim):
    """fins de mês de ini a fim (datas de informação das requisições mensais e de 30/jun do B/M)."""
    from datetime import date as _d, timedelta as _td
    out, y, m = [], ini.year, ini.month
    while True:
        nx = _d(y + (m == 12), m % 12 + 1, 1)
        f = nx - _td(days=1)
        if f > fim:
            break
        out.append(f)
        y, m = nx.year, nx.month
    return out


def estados_contemporaneos(itr_bruto, fre, tes_fre, ev, led, reg_arq, qc, com_pn, cortes, desc_doc):
    """T1 (contemporânea): em cada data de corte, a cadeia é refeita SÓ com os documentos publicados até ela (data_pub <= corte), por empresa, e só para as empresas com
    documento novo desde o corte anterior. Devolve os estados por intervalo [desde, ate) de emitidas e tesouraria. Uma versão posterior não antecipa o valor (sem uso por
    corroboração antes da própria entrega: utilizavel_desde = data_pub)."""
    pub_e = pl.concat([itr_bruto.select("company_id", "data_pub"), fre.select("company_id", "data_pub"), qc.select("company_id", "data_pub"),
                       tes_fre.select("company_id", "data_pub")]).drop_nulls()
    est_e, est_t = {}, {}
    ant = None
    for a in cortes:
        f_novo = (pl.col("data_pub") <= a) if ant is None else ((pl.col("data_pub") > ant) & (pl.col("data_pub") <= a))
        cias = pub_e.filter(f_novo)["company_id"].unique().sort()
        ant = a
        if cias.len() == 0:
            continue
        ci = cias.implode()
        f = (pl.col("data_pub") <= a) & pl.col("company_id").is_in(ci)
        itr_a, fre_a, qc_a, tf_a = itr_bruto.filter(f), fre.filter(f), qc.filter(f), tes_fre.filter(f)
        if itr_a.height + fre_a.height + qc_a.height == 0:
            continue
        dd_a = descartes_no_corte(desc_doc, a)
        global _CORTE_ATUAL
        _CORTE_ATUAL = a
        it, em, err, zt, dup, _ = cadeia(itr_a, fre_a, ev, led, reg_arq, qc_a, com_pn, desc_doc=dd_a)
        _CORTE_ATUAL = None
        em = em.with_columns(pl.col("data_pub").alias("utilizavel_desde"))
        ts = cadeia_tesouraria(it, tf_a, em, err, zt, dup, ev, dd_a, corte=a)
        for r in em.select(CHAVE_E + CAMPOS_ESTADO_E).iter_rows():
            k, v = r[:len(CHAVE_E)], r[len(CHAVE_E):]
            h = est_e.setdefault(k, [])
            if not h or h[-1][1] != v:
                h.append((a, v))
        vistos = set()
        for r in ts.select(CHAVE_T + CAMPOS_ESTADO_T).iter_rows():
            k, v = r[:len(CHAVE_T)], r[len(CHAVE_T):]
            vistos.add(k)
            h = est_t.setdefault(k, [])
            if not h or h[-1][1] != v:
                h.append((a, v))
        # tesouraria que deixa de valer (errata posterior): estado "ausente" a partir do corte
        cset = set(cias.to_list())
        for k, h in est_t.items():
            if k[0] in cset and k not in vistos and h[-1][1] is not None:
                h.append((a, None))

    def tabela(est, chave, campos, sch):
        linhas = []
        for k, h in est.items():
            for j, (desde, v) in enumerate(h):
                ate = h[j + 1][0] if j + 1 < len(h) else None
                if v is None:
                    continue
                linhas.append((*k, desde, ate, *v))
        return pl.DataFrame(linhas, schema={**{c: sch[c] for c in chave}, "estado_desde": pl.Date, "estado_ate": pl.Date, **{c: sch[c] for c in campos}}, orient="row").sort(*chave, "estado_desde")
    return est_e, est_t, tabela


def main():
    import comum as _cm
    with Etapa(__file__) as E:
        ev, led = eventos_especie(E)
        if _cm.SERIE_DE_REFERENCIA_PELO_RAZAO:
            E.gravar(ev, "eventos_especie")            # marketdata (E5aj): o v2_08 refaz a série de referência com estes eventos
        carregar_datas_fluxos(E)                       # v2.19 (D42)
        # v2.25 (a): conversões entre espécies (e01) e eventos por espécie para a quantidade esperada
        global _CONV_D225, _EV_D225, _VALOR_CAPITAL_D225
        cv = (E.ler_dado("conversoes_classe") if _cm.QUANTIDADE_IMPOSSIVEL_CONTRA_FRE      # marketdata: só com a regra (a) ligada
              else pl.DataFrame(schema={"company_id": pl.String, "data_vigencia": pl.Date, "primeiro_pregao_novo": pl.Date})).select("company_id", pl.coalesce("data_vigencia", "primeiro_pregao_novo").alias("d")).drop_nulls()
        _CONV_D225 = {}
        for r_ in cv.iter_rows(named=True):
            _CONV_D225.setdefault(r_["company_id"], []).append(r_["d"])
        _EV_D225 = {}
        for r_ in ev.sort("company_id", "especie", "data_ex").iter_rows(named=True):
            _EV_D225.setdefault((r_["company_id"], r_["especie"]), []).append((r_["data_ex"], r_["razao"]))
        global _APROV_D35
        _APROV_D35 = {}
        for r_ in led.filter(pl.col("data_aprovacao").is_not_null()).group_by("company_id", "data_ex").agg(pl.col("data_aprovacao").min()).iter_rows(named=True):
            _APROV_D35[(r_["company_id"], r_["data_ex"])] = r_["data_aprovacao"]
        fre, ruins = fre_emitidas(E)
        _VALOR_CAPITAL_D225 = valor_capital_por_doc(fre)
        if not _cm.QUANTIDADE_IMPOSSIVEL_CONTRA_FRE:
            fre = fre.drop("valor_capital")                             # marketdata: a coluna só serve à regra (a); desligada, as tabelas são as da 2.24
        E.extra["chaves_v2_25"] = dict(_cm.CHAVES_V2_25)                 # v2.25 (revisão, item 1): chaves e caminho do RAD no manifesto
        itr, reg_arq = _itr_completo(E)          # marketdata: dados abertos + RAD + arquivados (T2.1), uma vez por rodada
        lc_, feitas_ = leituras_curadas(E), set()
        fre, itr = corrigir_leituras(fre, lc_, feitas_), corrigir_leituras(itr, lc_, feitas_)
        if sobra_ := sorted(set(lc_) - feitas_):
            raise SystemExit(f"leituras_curadas: linha sem a leitura correspondente nos documentos: {sobra_}")
        _SO_A_EMISSAO.difference_update({x_ for x_ in _SO_A_EMISSAO if any(k_[:2] == x_[:2] for k_ in lc_)})   # a leitura corrigida já não é só a emissão nova (021636 FRE 11417)
        itr_bruto = itr
        # v2.13 (V2): árbitro interno da escala, avaliado com TODOS os documentos (critério de adoção pré-registrado: troca decidida); a decisão de adoção é uma escolha de
        # regra (não informação datada) e vale para todos os critérios
        itr_esc = escala(itr, fre, ev)
        if reg_arq.height:
            mil = reg_arq.filter(pl.col("escala_declarada") == "2", pl.col("decisao").str.starts_with("incluido"))["doc_id"].unique().implode()
            sem = (pl.col("escala_evidencia") == "sem_fre_para_comparar") & pl.col("doc_id").is_in(mil)
            itr_esc = itr_esc.with_columns(pl.when(sem).then(pl.col("emitidas") * 1000).otherwise(pl.col("emitidas")).alias("emitidas"),
                                           pl.when(sem).then(pl.col("tesouraria") * 1000).otherwise(pl.col("tesouraria")).alias("tesouraria"),
                                           (pl.col("escala_corrigida_x1000") | sem).alias("escala_corrigida_x1000"),
                                           pl.when(sem).then(pl.lit("escala_declarada_no_documento")).otherwise(pl.col("escala_evidencia")).alias("escala_evidencia"))
        casos, cias_impl = casos_escala(E, reg_arq, itr_esc)
        itr_arb, reg_esc = arbitro_escala(itr_esc, fre, ev, casos)
        n_troca = int(reg_esc["escala_trocada_no_documento"].sum()) if reg_esc.height else 0
        adotar = n_troca > 0
        reg_esc = reg_esc.with_columns(pl.lit(adotar).alias("regra_adotada_como_principal"), pl.col("company_id").is_in(cias_impl).alias("empresa_com_fre_implausivel"))
        E.gravar(reg_esc.sort("company_id", "doc_id", "especie"), "escala_arbitrada")
        print("V2 árbitro interno:", reg_esc["decisao"].value_counts().sort("decisao").to_dicts() if reg_esc.height else 0, "| documentos com escala trocada:",
              reg_esc.filter(pl.col("escala_trocada_no_documento"))["doc_id"].n_unique() if reg_esc.height else 0, "| adotada:", adotar)
        qc = quantidades_curadas(E)
        # v2.14: documento do lote curado já lido pela base (mesma empresa, espécie e doc_id em ITR/DFP/FRE) não entra de novo (identidade documental)
        ja_lidos = pl.concat([itr_bruto.select("company_id", "especie", pl.col("doc_id").cast(pl.String)), fre.select("company_id", "especie", pl.col("doc_id").cast(pl.String))]).unique()
        n_qc = qc.height
        qc = qc.join(ja_lidos, on=["company_id", "especie", "doc_id"], how="anti")
        if _cm.CRITERIO == "retrospectiva_sem_coleta_enet":
            # E3 (D4): o lote curado que reapresenta um documento do manifesto congelado (o mesmo ID_DOC) também sai — senão o efeito da coleta ficaria subestimado
            man_sc = E.ler_csv(_cm.FONTES / "recuperacoes_v214" / "manifesto_sem_coleta_enet.csv", infer_schema_length=0)["ID_DOC"].implode()
            n_sc = qc.height
            qc = qc.filter(~pl.col("doc_id").str.replace("^notas_", "").is_in(man_sc))
            print("E3: linhas do lote curado retiradas por reapresentarem documento do manifesto:", n_sc - qc.height)
        print("lotes curados: linhas", n_qc, "| já lidas pela base (não duplicadas):", n_qc - qc.height)
        desc_doc = descartes_documentais(E)
        global _VERIF
        _VERIF = _cm.verificados_por_leitura(E) if _cm.SO_DOCUMENTADAS else None
        print("descartes documentais (v2.14):", desc_doc.height)
        cls = E.ler_dado("base_mestre_diaria", columns=["company_id", "classe"]).unique()
        com_pn = cls.filter(pl.col("classe").is_in(["PN", "PNA", "PNB", "PNC", "UNT"]))["company_id"].unique().implode()
        itr, emit, errata, zt, dup, pre = cadeia(itr_bruto, fre, ev, led, reg_arq, qc, com_pn, itr_arb if adotar else None, desc_doc=desc_doc)
        if sobra_ := descartes_sem_documento(emit):
            raise SystemExit(f"descartes_curados: linha sem a leitura correspondente nos documentos: {sobra_}")
        # v2.25 (a): registro dos descartes por quantidade impossível (cadeia com todos os documentos recebidos); (d): registro das versões do RAD
        if _cm.QUANTIDADE_IMPOSSIVEL_CONTRA_FRE:                         # marketdata: as tabelas novas só existem com a regra ligada
            E.gravar(pl.DataFrame(_IMPOSSIVEIS_D225, infer_schema_length=None).sort("company_id", "tipo_doc", "doc_id", "versao", "especie") if _IMPOSSIVEIS_D225 else pl.DataFrame(schema={"company_id": pl.String, "doc_id": pl.String, "especie": pl.String, "criterio": pl.String}),
                     "acoes_docs_quantidade_impossivel")
        if _cm.FRE_DESMENTIDO_PELO_SEGUINTE:                             # marketdata (cartão de 20/12/2026): FRE desmentido pelo ITR/DFP seguinte
            E.gravar(pl.DataFrame(_DESMENTIDOS_D225, infer_schema_length=None).sort("company_id", "doc_id", "versao") if _DESMENTIDOS_D225
                     else pl.DataFrame(schema={"company_id": pl.String, "doc_id": pl.String, "data_prova": pl.Date}), "acoes_docs_fre_desmentido")
            E.gravar(pl.DataFrame(_CONFIRMADOS_D225, infer_schema_length=None).sort("company_id", "doc_id", "versao") if _CONFIRMADOS_D225
                     else pl.DataFrame(schema={"company_id": pl.String, "doc_id": pl.String, "data_confirmacao": pl.Date}), "acoes_docs_fre_confirmado_depois")
            print("FRE desmentidos pelo ITR/DFP seguinte:", len(_DESMENTIDOS_D225), "| repetem número desmentido e são confirmados depois (N2):", len(_CONFIRMADOS_D225))
            if _cm.CRITERIO == "contemporanea":              # A3: o registro da principal vale em cada corte
                global _DES_PRINCIPAL
                _DES_PRINCIPAL = (pl.DataFrame([{k: r_[k] for k in ("company_id", "tipo_doc", "doc_id", "versao")} for r_ in _DESMENTIDOS_D225]).unique()
                                  if _DESMENTIDOS_D225 else pl.DataFrame(schema={"company_id": pl.String, "tipo_doc": pl.String, "doc_id": pl.String, "versao": pl.Int64}))
        if _cm.BALANCO_LIQUIDO_DA_TESOURARIA:                            # marketdata: balanços com as emitidas já sem a tesouraria
            E.gravar(pl.DataFrame(_LIQUIDOS, infer_schema_length=None).sort("company_id", "doc_id", "versao", "especie") if _LIQUIDOS
                     else pl.DataFrame(schema={"company_id": pl.String, "doc_id": pl.String, "especie": pl.String}), "acoes_docs_balanco_liquido")
            print("balanços com as emitidas líquidas da tesouraria:", len(_LIQUIDOS), "linhas de documento e espécie")
        if _cm.VERSOES_RAD:
            E.gravar(_versoes_rad(E)[2], "acoes_docs_versoes_rad")
        if _cm.DISTRIBUICAO_NO_RAD:                                     # revisão do PR 128 (M1): versões do RAD tiradas pela distribuição, com a prova
            E.gravar(_tabela_distribuicao_rad(), "acoes_docs_fre_rad_distribuicao")
        print("v2.25 (a) quantidade impossível contra o FRE:", len(_IMPOSSIVEIS_D225), "| (d) versões do RAD:", _versoes_rad(E)[2]["decisao"].value_counts().to_dicts() if _versoes_rad(E)[2].height else 0)
        if reg_arq.height:
            esc = itr.filter(pl.col("doc_id").is_in(reg_arq["doc_id"].implode())).group_by("doc_id").agg(pl.col("escala_corrigida_x1000").any().alias("escala_x1000_aplicada"),
                                                                                                         pl.col("escala_evidencia").first())
            reg_arq = reg_arq.join(esc, on="doc_id", how="left")
        E.gravar(pl.concat([reg_arq.with_columns(pl.lit("zip_enet_arquivado").alias("origem")),
                            qc.select("company_id", "tipo_doc", "doc_id", "data_ref", "data_pub", "especie", "emitidas", "tesouraria").with_columns(
                                pl.lit("lote_curado_v211").alias("origem"), pl.lit("incluido").alias("decisao"))], how="diagonal_relaxed").sort("origem", "company_id", "data_ref"),
                 "acoes_docs_arquivados")
        print("T2.1 ITR/DFP arquivados:", reg_arq["decisao"].value_counts().to_dicts() if reg_arq.height else 0, "| T2.2 curados:", qc.height)
        print("ITR/DFP com escala corrigida x1000:", int(itr["escala_corrigida_x1000"].sum()), "de", itr.height, "| evidência da escala:", itr["escala_evidencia"].value_counts().to_dicts(),
              "| decisões divergentes:", int(itr["escala_decisoes_divergem"].sum()), "| posições FRE descartadas (distribuição interna):", ruins.height)
        E.gravar(errata.rename({"_e_ult": "emitidas_versao_final", "_t_ult": "tesouraria_versao_final"}).sort("company_id", "data_ref", "doc_id", "especie"),
                 "acoes_docs_errata_reapresentacao")
        print("V1 errata por reapresentação: documentos", errata["doc_id"].n_unique(), "| emitidas", int(errata["errata_emitidas"].sum()), "| tesouraria", int(errata["errata_tesouraria"].sum()))
        print('base da capa:', emit.filter(pl.col('tipo_doc').is_in(['ITR', 'DFP']))['base_do_documento'].value_counts().to_dicts())
        print("descartes antes da triagem:", pre["_ev"].value_counts().sort("_ev").to_dicts(), "| documentos com composição total zero:", zt.height,
              "| PN duplicada do ON:", dup.height, "| errata por reapresentação (emitidas):", errata.filter(pl.col("errata_emitidas")).height)
        if _cm.CRITERIO == "contemporanea":
            # contemporânea: nenhuma versão posterior é usada antes da sua própria entrega (sem uso por corroboração)
            emit = emit.with_columns(pl.col("data_pub").alias("utilizavel_desde"), pl.lit(False).alias("uso_de_versao_posterior_possivel"), pl.col("data_pub").alias("vigencia_inicio"))
        print("documentos descartados pela triagem:", int(emit["descartado_por_inconsistencia"].sum()), emit.filter(pl.col("descartado_por_inconsistencia"))["evidencia_exclusao"].value_counts().to_dicts(),
              "| zeros documentados mantidos:", int((emit["estado_emitidas"] == "zero_documentado").sum()), "| ITR/DFP versão>1:", int(((emit["tipo_doc"].is_in(["ITR", "DFP"])) & (emit["versao"] > 1)).sum()),
              "| corroborados:", int(emit["corroborado_por_documento_contemporaneo"].sum()))
        E.gravar(emit, "acoes_docs_emitidas")
        ix_fre = indice_fre(E)
        E.gravar(ix_fre, "fre_indice_versoes")
        ipe = ipe_capital(E)
        E.gravar(ipe, "ipe_divulgacoes_capital")
        print("índice do FRE:", ix_fre.height, "entregas;", ix_fre.select(pl.struct("company_id", "dt_refer").n_unique()).item(), "referências | IPE sobre capital:", ipe.height, "documentos")
        tes_fre, tes_cls = tesouraria_fre(E)
        tes_fre = dividir_tesouraria_fre(tes_fre, tesouraria_fre_curada(E))
        prim_fre = ix_fre.select("company_id", "doc_id", "pub_primeira_fre", "dt_refer").unique(["company_id", "doc_id"])
        tes_fre = tes_fre.join(prim_fre, on=["company_id", "doc_id"], how="left")
        if _cm.TESOURARIA_POSICAO_MAIS_RECENTE:          # fase E, E5h: versão do RAD fora do índice dos dados abertos vale desde a própria entrega
            tes_fre = tes_fre.with_columns(pl.coalesce(pl.col("pub_primeira_fre").cast(pl.Date), pl.col("data_pub")).alias("pub_primeira_fre"))
            # fase E, E5i/E5j: posição contraditória ou impossível vai para leitura (a lista; o e04 deixa a espécie indeterminada quando a escolhe)
            itr_l = itr
            if _cm.TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR:
                # fase E, E5z: o ITR/DFP com o saldo devolvido à espécie certa não marca o FRE da mesma data como "mesmo saldo na outra espécie"
                tes_c = cadeia_tesouraria(itr, tes_fre, emit, errata, zt, dup, ev, desc_doc).filter(pl.col("conferencia_tesouraria_vizinhos").str.starts_with("especie_"))
                itr_l = itr.join(tes_c.select("company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref", pl.col("tesouraria").alias("_tc")),
                                 on=["company_id", "especie", "tipo_doc", "doc_id", "versao", "data_ref"], how="left").with_columns(
                    pl.coalesce("_tc", "tesouraria").alias("tesouraria")).drop("_tc")
            tes_leitura = _tesouraria_fre_para_leitura(tes_fre, emit, itr_l, ev)
            E.gravar(tes_leitura, "acoes_docs_tesouraria_fre_para_leitura")
            print("fase E (E5i): posições de tesouraria do FRE para leitura:", tes_leitura["causa_leitura"].value_counts().sort("causa_leitura").to_dicts() if tes_leitura.height else 0)
        tes = cadeia_tesouraria(itr, tes_fre, emit, errata, zt, dup, ev, desc_doc)
        if _cm.CRITERIO == "contemporanea":
            tes = tes.with_columns(pl.col("data_pub").alias("utilizavel_desde"))
        print("tesouraria: base", tes["base_tesouraria"].value_counts().sort("count", descending=True).to_dicts(), "| corroboradas (vale desde a 1ª entrega):", int(tes["tesouraria_corroborada"].sum()))
        E.gravar(tes, "acoes_docs_tesouraria")
        if _cm.CRITERIO == "contemporanea":
            from datetime import date as _d
            cortes = cortes_mensais(_d(2009, 1, 1), _d(2026, 11, 30))      # v2.24: corte em 30/11/2026
            est_e, est_t, tabela = estados_contemporaneos(itr_bruto, fre, tes_fre, ev, led, reg_arq, qc, com_pn, cortes, desc_doc)
            if _cm.FRE_DESMENTIDO_PELO_SEGUINTE:                         # revisão do PR 117 (N4): FRE que só a principal tira, por companhia refeita em cada corte
                E.gravar(pl.DataFrame(_SO_PRINCIPAL, schema={"company_id": pl.String, "corte": pl.Date, "doc_id": pl.String, "versao": pl.Int64}).sort(
                    "company_id", "corte", "doc_id", nulls_last=True), "acoes_docs_fre_desmentido_so_pela_principal")
                E.gravar(pl.DataFrame(_SO_CORTE, schema={"company_id": pl.String, "corte": pl.Date, "doc_id": pl.String, "versao": pl.Int64,
                                                         "data_informacao_posterior": pl.Date}).sort("company_id", "corte", "doc_id", nulls_last=True),
                         "acoes_docs_fre_mantido_so_pela_principal")
            if _cm.REAPRESENTACAO_ANTIGA_NAO_CONDENA:                     # fase E (E5av): documentos que a triagem deixou de descartar, por corte
                liv_ = pl.DataFrame(_LIVRADOS, schema=ESQUEMA_LIVRADOS, orient="row").unique().sort(*list(ESQUEMA_LIVRADOS)[:6], nulls_last=True)
                E.gravar(liv_, "acoes_docs_livrados_triagem")
                print("triagem: documentos livrados do balanço antigo reapresentado:", liv_.select("company_id", "especie", "doc_id", "versao").n_unique(), "| para leitura:",
                      liv_.filter(pl.col("livrado_para_leitura").is_not_null()).select("company_id", "especie", "doc_id", "versao").n_unique())
            # v2.14 (T4): entradas da cadeia, para o teste de truncamento recalcular com os documentos publicados até cada corte
            E.gravar(itr_bruto, "cadeia_entradas_itr")
            E.gravar(fre, "cadeia_entradas_fre")
            E.gravar(qc, "cadeia_entradas_curados")
            E.gravar(tes_fre, "cadeia_entradas_tesouraria_fre")
            E.gravar(desc_doc, "cadeia_entradas_descartes")
            E.gravar(reg_arq, "cadeia_entradas_registro_arquivados")
            E.gravar(pl.DataFrame({"company_id": com_pn.explode()}), "cadeia_entradas_empresas_com_pn")
            te = tabela(est_e, CHAVE_E, CAMPOS_ESTADO_E, emit.schema)
            tt = tabela(est_t, CHAVE_T, CAMPOS_ESTADO_T, tes.schema)
            E.gravar(te, "acoes_docs_emitidas_temporal")
            E.gravar(tt, "acoes_docs_tesouraria_temporal")
            print("contemporânea: cortes", len(cortes), "| estados de emitidas", te.height, "em", te.select(CHAVE_E).n_unique(), "documentos | estados de tesouraria", tt.height)
        E.gravar(tes_cls, "acoes_docs_tesouraria_fre_classe")
        cl = E.ler_v2("fre_capital_classe")
        certos_ = {}
        if _cm.CLASSES_DO_CAPITAL_EMITIDO:
            if _cm.LEITURAS_CURADAS is not None:                         # o total de PN que a cadeia adota no lugar do quadro lido
                certos_ = {(r_["company_id"], str(r_["doc_id"])): float(r_["quantidade_certa"]) for r_ in E.ler_csv(_cm.LEITURAS_CURADAS, infer_schema_length=0).iter_rows(named=True)
                           if r_["especie"] == "PN" and float(r_["quantidade_certa"]) > 0}
            # os FRE só com o autorizado que a cadeia usa, porque outro documento traz a mesma quantidade como emitida (tipo gravado por _confirmar_autorizados)
            aut_ = {(c_, str(d_)) for c_, d_ in _versoes_rad(E)[0].filter(pl.col("tipo_capital") == "Capital Autorizado (confirmado)").select("company_id", "doc_id").iter_rows()}
            antes_ = cl.select("company_id", "ID_Documento").n_unique()
            cl = classes_do_capital_emitido(cl, E.ler_v2("fre_capital"), certos_, aut_)
            print("classes de PN: documentos dos dados abertos com quadro de capital emitido:", cl.select("company_id", "ID_Documento").n_unique(), "de", antes_)
        cl = cl.with_columns(pl.col("data_entrega").str.to_date(strict=False).alias("data_pub"), pl.col("Quantidade_Acoes").cast(pl.Float64, strict=False).alias("q"), pl.col("Tipo_Classe_Acao_Preferencial").str.extract(r"Classe (\w+)").alias("letra"))
        cl = cl.filter(pl.col("Tipo_Classe_Acao_Preferencial").str.starts_with("Preferencial"), pl.col("q") > 0).with_columns((pl.lit("PN") + pl.col("letra")).alias("classe"))
        totais_ = {(c_, str(d_)): q_ for c_, d_, q_ in cl.select("company_id", "ID_Documento", "pn_total").iter_rows()} if _cm.CLASSES_DO_CAPITAL_EMITIDO else {}
        cl = cl.group_by("company_id", "ID_Documento", "Versao", "data_pub", "classe").agg(pl.col("q").max()).with_columns((pl.col("q") / pl.col("q").sort().sum().over("company_id", "ID_Documento", "Versao")).alias("proporcao")) \
            .rename({"ID_Documento": "doc_id", "Versao": "versao"}).sort("company_id", "data_pub")
        if _cm.CLASSES_DAS_VERSOES_DO_RAD:                               # marketdata (002437 10/2026): e a das versões do RAD
            _versoes_rad(E)
            fora_ = {(c_, str(d_)) for (c_, d_, _v) in _SO_A_EMISSAO} - set(certos_)
            if _cm.DESCARTES_CURADOS is not None:
                fora_ |= {(r_["company_id"], str(r_["doc_id"])) for r_ in E.ler_csv(_cm.DESCARTES_CURADOS, infer_schema_length=0).iter_rows(named=True)
                          if r_["especie"] == "PN" and r_.get("campos") != "tesouraria"}
            ab_ = {}
            for c_, d_, v_, p_, k_, q_ in cl.select("company_id", "doc_id", "versao", "data_pub", "classe", "q").iter_rows():
                ab_.setdefault((c_, str(d_), int(v_), p_), {})[k_] = q_
            ac_, reg_cl, saem_ = classes_das_versoes_do_rad(
                [(*k_, totais_.get(k_[:2]), cls_) for k_, cls_ in ab_.items()],
                [(c_, d_, v_, p_, *quadro_das_classes(qs_, certos_.get((c_, d_)))) for (c_, d_, v_, p_, qs_, so_aut_) in _RAD_CACHE.get("classes") or []
                 if not so_aut_ or (c_, d_) in aut_], fora_, set(certos_))
            cl = cl.filter(~pl.struct("company_id", "doc_id").map_elements(lambda x_: (x_["company_id"], str(x_["doc_id"])) in saem_, return_dtype=pl.Boolean))
            n_ab = cl.height
            cl = pl.concat([cl, pl.DataFrame(ac_, orient="row", schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_pub": pl.Date, "classe": pl.String,
                                                                        "q": pl.Float64}).with_columns(
                (pl.col("q") / pl.col("q").sum().over("company_id", "doc_id", "versao")).alias("proporcao")).select(cl.columns).cast(cl.schema)]).sort("company_id", "data_pub", "doc_id", "classe")
            reg_cl = pl.DataFrame(reg_cl, orient="row", schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64, "data_pub": pl.Date, "fonte": pl.String, "decisao": pl.String})
            E.gravar(reg_cl, "acoes_docs_classes_rad")
            print("classes de PN das versões do RAD: linhas", cl.height - n_ab, "| decisões:", reg_cl.group_by("fonte", "decisao").len().sort("fonte", "decisao").to_dicts())
        E.gravar(cl, "acoes_docs_classes")
        fl = fluxos(E, led, emit)
        fl = comprovar_fluxos(fl, emit, ix_fre, ipe)
        E.gravar(fl, "acoes_docs_fluxos")
        # v2.19 (D43): candidatos dos aumentos informados por mais de um FRE, com a escolha e o motivo
        E.gravar(pl.DataFrame(_D43_REG, schema={"company_id": pl.String, "especie": pl.String, "data": pl.Date, "doc_id": pl.String, "entrega": pl.Date, "quantidades": pl.String,
                                                "soma": pl.Float64, "erro_reconciliacao": pl.Float64, "confere_com_lote_curado": pl.Boolean, "escolhido": pl.Boolean,
                                                "motivo": pl.String, "entrega_ultima": pl.Date, "n_fre_com_o_conjunto": pl.Int64, "sequencia_entregas_fre": pl.String}),
                 "fluxos_conflitantes_entre_fre")
        evc = comprovar_eventos(led, ipe, E)
        E.gravar(evc, "eventos_comprovacao")
        E.gravar(ruins, "acoes_docs_descartados")
        print("fluxos:", fl.group_by("tipo_fluxo", "duplicata_de_bonificacao").len().to_dicts(), "| delta informado como total após o aumento:", int(fl["delta_parece_total_apos"].fill_null(False).sum()),
              "| com divulgação IPE em ±30 dias:", int(fl["ipe_divulgacao_data"].is_not_null().sum()), "| eventos por nível de prova:", evc["nivel_prova"].value_counts().to_dicts())


if __name__ == "__main__":
    main()
