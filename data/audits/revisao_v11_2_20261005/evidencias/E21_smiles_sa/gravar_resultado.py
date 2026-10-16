"""E21: monta resultado.json (itens {id, decisao, achado, evidencias}) a partir das saídas dos outros scripts do tema.

Executar da raiz do projeto, por último (ordem completa em LEIA_ME.md):
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/gravar_resultado.py
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SERIE = ROOT / "data/research/serie_b3_smiles_v11_2_20261005"
rel = lambda p: str(Path(p).relative_to(ROOT)).replace("\\", "/")


def main():
    ident = json.loads((O / "identidade.json").read_text("utf8"))
    rule = json.loads((O / "documentos_regra.json").read_text("utf8"))
    prov = json.loads((O / "proventos_conferencia.json").read_text("utf8"))
    manifest = json.loads((SERIE / "manifest.json").read_text("utf8"))
    yahoo = json.loads((O / "yahoo_SMLE3.json").read_text("utf8"))
    coll = json.loads((O / "colisoes_candidato.json").read_text("utf8"))
    docs = pl.read_csv(O / "documentos_cvm.csv", infer_schema_length=0)
    over = pl.read_csv(O / "sobreposicao_24252.csv", infer_schema_length=0)
    jan = pl.read_csv(O / "janelas_candidatas.csv", infer_schema_length=0)
    cand = pl.read_csv(O / "candidato_smle3.csv", infer_schema_length=0).row(0, named=True)
    reg = {r["arquivo"]: r for r in json.loads((O / "fontes.json").read_text("utf8"))}
    src = lambda stem: {k: reg[f"fontes/{stem}.pdf"][k] for k in ("arquivo", "url", "sha256", "data_disponibilidade")}
    reorg = ident["reorganizacao_2017"]
    s23140 = docs.filter(pl.col("CD_CVM") == "23140")
    v1_sem_dre = s23140.filter(pl.col("lucro_presente") == "false").select("tipo", "DT_REFER", "VERSAO", "ID_DOC").to_dicts()
    zero = s23140.filter((pl.col("lucro_presente") == "true") & (pl.col("lucro_diferente_de_zero") == "false")).select("tipo", "DT_REFER", "VERSAO", "ID_DOC").to_dicts()
    no_break = jan.filter(pl.col("quebra_na_janela") == "false")
    itens = [
        {"id": "E21-01", "decisao": "emissor_autonomo_nao_financeiro",
         "achado": (f"Smiles S.A., CNPJ {ident['cnpj']}, CVM {ident['codigo_cvm']}: registro em {ident['data_registro_cvm']} (categoria A), cancelado em "
                    f"{ident['data_cancelamento_cvm']} por '{ident['motivo_cancelamento']}'; situação {ident['situacao_registro_cvm']}; setor '{ident['setor_atividade_cvm']}' "
                    f"(não financeiro); constituída em {ident['data_constituicao']}. Reorganização de 2017: {reorg['quem_incorporou_quem']}; AGE da Smiles S.A. em "
                    f"30/06/2017, AGE da incorporadora (eficácia) em 01/07/2017; {reorg['troca_de_acoes']}. A Smiles Fidelidade (024252, CNPJ "
                    f"{ident['sucessora']['cnpj']}, constituída em {ident['sucessora']['data_constituicao']} como Webjet) só obteve registro em "
                    f"{ident['sucessora']['data_registro_cvm']}. São emissores distintos: não juntar SMLE3 com SMLS3."),
         "evidencias": {"identidade": "identidade.json", "cadastro": ident["fonte_cadastro"], "cadastro_sha256": ident["fonte_cadastro_sha256"],
                        "documentos": [src(s) for s in ("SMLE_2017-06-06_FR_reorganizacao_v2", "SMLE_2017-06-30_AGE_ata", "SMLE_2017-07-01_FR_aprovacao_incorporacao",
                                                         "SMLE_2017-08-04_FR_termino_retirada", "SMLE_2017-10-18_FR_novo_ticker", "SMLS_2017-07-01_AGE_ata_abertura_capital")],
                        "citacoes": ["FR de 06/06/2017, item 2.1: '123.856.952 ... novas ações ordinárias ... da Incorporadora em substituição às ações da Smiles ... na proporção "
                                     "de 1 (uma) ação ordinária de emissão da Incorporadora para cada 1 (uma) ação ordinária de emissão da Smiles'.",
                                     "FR de 18/10/2017 (Smiles Fidelidade): 'o último dia de negociação com as ações de emissão da Smiles na B3 será 20 de outubro de 2017 "
                                     "e em 23 de outubro de 2017 serão iniciados os negócios com as ações de emissão da Smiles Fidelidade na B3 sob o código SMLS3'; registro "
                                     "categoria A em 10/10/2017. O mesmo PDF (mesmo sha256) foi arquivado sob as duas companhias (protocolos 583028 e 583029)."]}},
        {"id": "E21-02", "decisao": "passa_regra_escrita_com_ressalva",
         "achado": (f"{rule['documentos_23140']} documentos DFP/ITR da 023140 nos ZIPs locais (documentos_cvm.csv). Anos com 3.11 presente (DRE ÚLTIMO, não nulo): "
                    f"DFP {rule['anos_com_lucro_presente']['dfp']}, ITR {rule['anos_com_lucro_presente']['itr']}: {rule['n_anos']['dfp']} e {rule['n_anos']['itr']}, "
                    "a regra escrita de 5/5 entre 2011 e 2025 passa (mesma contagem de data/audits/v11_2_20261005/montar_universo_v11_2.py). RESSALVA: a DFP 2012 "
                    f"({zero}) tem receita 3.01 e lucro 3.11 iguais a zero (exercício de 10/06/2012 a 31/12/2012, companhia pré-operacional, constituída em 10/06/2012); "
                    f"pela contagem estrita (lucro diferente de zero) seriam DFP {rule['anos_com_lucro_diferente_de_zero']['dfp']} (4 anos) e a regra NÃO passaria. "
                    f"Decisão do usuário. Versões 1 sem linhas de DRE no dado aberto (a versão 2 tem): {v1_sem_dre}."),
         "evidencias": {"documentos_cvm": "documentos_cvm.csv", "regra": "documentos_regra.json", "script": "documentos.py", "zips": rule["zips_lidos"]}},
        {"id": "E21-03", "decisao": "sem_dupla_contagem",
         "achado": ("Os documentos da 024252 de 2016–2017 entregues em 13/10/2017 (DFP 2016 id 69097, ITR 1T17 id 69098 e 2T17 id 69099) são as demonstrações "
                    "próprias da Webjet Participações/Smiles Fidelidade antes da incorporação: receita 3.01 zero e prejuízo (DFP 2016 -18.892; 1T17 -2.085; 2T17 "
                    "acumulado -4.444, mil R$), contra receita de 1.548.109 e lucro de 548.273 na DFP 2016 da 023140 (sobreposicao_24252.csv). No ITR 3T17 da 024252 (id 69467) o acumulado de 2017 é igual ao "
                    "trimestre (receita 440.793): a incorporadora só absorve a Smiles a partir de 01/07/2017, e o 1º semestre de 2017 não é reapresentado. "
                    f"Emissores e números distintos, nada é somado. Na base_principal v11.1 a BR_CVM_024252 tem {ident['base_principal_v11_1']['linhas_024252']} linhas, a primeira em "
                    f"{ident['base_principal_v11_1']['primeira_formacao_024252']}; nenhuma nas formações de 2015-06-30 a 2017-06-30 "
                    f"({ident['base_principal_v11_1']['linhas_024252_formacoes_2015_06_30_a_2017_06_30']}); a 023140 tem "
                    f"{ident['base_principal_v11_1']['linhas_023140']}. O candidato SMLS3 da 024252 começa em 23/10/2017; o SMLE3 termina em 20/10/2017."),
         "evidencias": {"sobreposicao": "sobreposicao_24252.csv", "base_principal": ident["base_principal_v11_1"]}},
        {"id": "E21-04", "decisao": "candidato_montado_sem_colisao",
         "achado": (f"candidato_smle3.csv no esquema de candidatos_formacao_v11_1.csv: {cand}. valid_from/valid_to = primeiro e último pregão do ISIN "
                    f"{cand['isin']} na COTAHIST à vista (mercado 010, BDI 02, {ident['instrumento']['pregoes']} pregões, nenhum pregão do código com outro ISIN). "
                    "Nenhuma colisão de company_id, ticker, ISIN, provider_symbol ou instrument_id com os "
                    f"{coll['candidatos_linhas']} candidatos da v11.1 nem com as séries B3 existentes; o intervalo não sobrepõe o SMLS3. A linha SMLE3 de "
                    "descartados_v11.csv é um descarte sob a 024252 (ticker_de_outro_emissor), não um candidato."),
         "evidencias": {"candidato": "candidato_smle3.csv", "colisoes": "colisoes_candidato.json", "script": "identidade_candidato.py"}},
        {"id": "E21-05", "decisao": "yahoo_sem_serie",
         "achado": (f"Consulta diagnóstica única ao endpoint chart do Yahoo ({yahoo['symbol']}, period1=0) em {yahoo['consultado_em']}: HTTP {yahoo['http_status']}, "
                    f"{yahoo['yahoo_error']}. Não existe série no Yahoo; a fonte de preço prevista é a série B3 (COTAHIST com proventos documentados)."),
         "evidencias": {"resumo": "yahoo_SMLE3.json", "resposta": "fontes/yahoo_chart_SMLE3.SA.json", "sha256": yahoo["sha256"], "script": "yahoo_diagnostico.py"}},
        {"id": "E21-06", "decisao": "proventos_documentados_completos",
         "achado": (f"{prov['proventos']} proventos em dinheiro em {prov['datas_ex']} datas ex ({prov['por_tipo']}), um para cada uma das "
                    f"{prov['mudancas_distribuicao_smle3']} mudanças do número de distribuição do SMLE3 na COTAHIST (2013-08-09 tem dividendo e JCP); faltantes: "
                    f"{len(prov['mudancas_sem_provento_documentado'])}. Cada valor aparece literalmente no aviso/fato relevante; a data ex do documento é o pregão "
                    "com a marca (D/J/R); a data com fica entre o pregão anterior e o ex (30/12/2016 não teve pregão). A restituição de 2014 (R$ 8,170105919, "
                    "ER em 04/07/2014) entra como REST CAP DIN. O JCP com ex em 05/10/2017 foi declarado pela Smiles Fidelidade e pago aos titulares do SMLE3. "
                    f"Maior |ln| bruto no dia ex: {prov['max_abs_ln_bruto_ex']:.4f}. Gravados no esquema dos eventos em dinheiro da B3 (13 colunas) mais colunas "
                    "de documentação; closingPricePriorExDate vem da COTAHIST, não da B3."),
         "evidencias": {"proventos": ["proventos_documentados.csv", "proventos_documentados.parquet"], "conferencia": "proventos_conferencia.json",
                        "script": "proventos.py", "ipe": "ipe_smiles.csv"}},
        {"id": "E21-07", "decisao": "serie_sem_quebra",
         "achado": (f"SMLE3.B3: {manifest['bars']} barras de {manifest['bars_by_symbol']['SMLE3.B3'][1]} a {manifest['bars_by_symbol']['SMLE3.B3'][2]}; "
                    f"{manifest['cash_events']} proventos ligados ({manifest['documentary_identity']['ex_equal']} no pregão ex do documento); quebras "
                    f"{manifest['segment_breaks']}; mudanças de distribuição sem evento {manifest['distribution_changes_without_bound_event']}; marcas de dinheiro "
                    f"sem provento {manifest['cash_marked_bars_without_cash_event']}; saltos |ln|>0,4 {manifest['jumps']}."),
         "evidencias": {"pasta": rel(SERIE), "manifest": rel(SERIE / "manifest.json"), "manifest_sha256": compute_file_sha256(SERIE / "manifest.json"),
                        "series_b3_sha256": manifest["outputs_sha256"]["series_b3.parquet"]}},
        {"id": "E21-08", "decisao": "janelas_sem_quebra",
         "achado": (f"{no_break.height} de {jan.height} janelas candidatas sem quebra ({', '.join(no_break['formation_date'].to_list())}); entradas e saídas iguais "
                    "às da auditoria independente. Sem os proventos documentados, 5 delas (2015-09-30, 2016-03-31, 2016-09-30, 2016-12-31, mais nenhuma outra) "
                    "quebrariam por provento sem registro. A janela de 2017-06-30 (2017-07-03 a 2017-10-02) fica inteira depois da extinção da 023140 em "
                    "01/07/2017: o SMLE3 seguiu negociado como 'ações de emissão da Smiles' até 20/10/2017 e foi trocado 1:1 por SMLS3; a série não é afetada, "
                    "mas a inclusão dessa formação é decisão do usuário."),
         "evidencias": {"janelas": "janelas_candidatas.csv", "script": "janelas.py"}},
    ]
    broken_without = jan.filter(pl.col("quebraria_sem_proventos_documentados") == "true")["formation_date"].to_list()
    itens[7]["achado"] = itens[7]["achado"].replace("5 delas (2015-09-30, 2016-03-31, 2016-09-30, 2016-12-31, mais nenhuma outra)",
                                                    f"{len(broken_without)} delas ({', '.join(broken_without)})")
    out = {"tema": "E21_smiles_sa", "revisao": "v11.2", "data": "2026-10-05",
           "resumo": (f"Smiles S.A. original (CVM 023140, CNPJ {ident['cnpj']}, SMLE3/{cand['isin']}), comércio, registro {ident['data_registro_cvm']} a "
                      f"{ident['data_cancelamento_cvm']}, incorporada pela Smiles Fidelidade (024252) com troca 1:1; SMLE3 de {cand['valid_from']} a {cand['valid_to']}. "
                      f"Regra 5/5 passa pela regra escrita (DFP 2012 com lucro zero; estrita dá 4 DFP). {prov['proventos']} proventos documentados, 0 faltantes; "
                      f"série SMLE3.B3 sem quebra; {no_break.height}/{jan.height} janelas sem quebra (2017-06-30 depois da extinção: decisão do usuário). Yahoo sem série."),
           "itens": itens}
    (O / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(out["resumo"])


if __name__ == "__main__":
    main()
