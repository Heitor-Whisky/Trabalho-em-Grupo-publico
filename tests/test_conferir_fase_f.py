"""A conferência inicial da rodada (marketdata/live/conferir_inicial.py, e scripts/conferir_fase_f.py, que a chama para a rodada6) roda no contêiner sem dados do PC e acompanha as regras de versionado/live."""
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _modulo():
    from marketdata.live import conferir_inicial

    return conferir_inicial


def _par():
    from marketdata.live.conferir_rodada import parametros

    return parametros("rodada6", "inicial")


def _script():
    spec = importlib.util.spec_from_file_location("conferir_fase_f", ROOT / "scripts/conferir_fase_f.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_configuracao_da_fase_f_le_e_cita_arquivos_que_existem():
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    assert (ROOT / cfg["f1_ff3"]["config"]).exists()
    assert (ROOT / cfg["f4_base"]["cadeia_modelo"]).exists()
    for path in cfg["f3_motor"]["regras_release_novas"]:
        assert (ROOT / path).exists(), path
    # regra de release nova que não está na lista deixa as células dela sem causa na publicação: fora da lista só ficam as da rodada5 e a que a 20261213b substituiu
    todas = {p.name for p in (ROOT / "versionado/live/regras_release").glob("*.json")}
    antigas = {nome for nome in todas if re.search(r"_(\d{8})", nome)[1] < "20261213"} | {"veiculo_20261213.json"}
    listadas = {Path(p).name for p in cfg["f3_motor"]["regras_release_novas"]}
    assert todas - antigas - listadas == set()
    ids = [b["id"] for b in cfg["portao"]["bloqueios"]]
    assert len(ids) == len(set(ids))


def test_a_conferencia_roda_sem_o_pc_e_da_um_estado_a_cada_item():
    mod = _modulo()
    rel = mod.conferir(_par(), no_pc=False, sha=False)
    assert set(rel["resumo"].values()) <= {mod.OK, mod.PENDENTE, mod.FORA, mod.A_MAO}
    assert rel["itens"]["disco"]["estado"] == mod.FORA
    # todo caminho relativo do registro fora de data/ existe no checkout
    faltando = [l for l in rel["itens"]["insumos"]["linhas"] if l["estado"] == mod.PENDENTE]
    assert not faltando, faltando


def test_toda_regra_de_versionado_live_aparece_na_conferencia_das_releases():
    mod = _modulo()
    par = _par()
    item = mod.regras_vivas(par, mod.configuracao(par))
    vistos = {l["arquivo"] for l in item["linhas"]} | set(par["nao_sao_regra"])
    assert {p.name for p in (ROOT / "versionado/live").glob("*.json")} <= vistos


def test_o_b1_fecha_pela_prova_do_pc_e_nao_pela_existencia_de_regra_antiga(tmp_path, monkeypatch):
    """Revisão do PR 115, M2: o B1 fica ok quando a saída de provar_b1.py traz todo documento refeito ou em dia e as contagens esperadas."""
    mod = _modulo()
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    b1 = next(b for b in cfg["portao"]["bloqueios"] if b["id"] == "B1")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    assert mod.prova_b1(cfg)["ok"] is False
    saida = tmp_path / b1["prova"]
    saida.parent.mkdir(parents=True)
    contagem = {"documentos_na_rodada": 2573, "regras_na_rodada": 25035,
                "documentos_de_regra_fora_da_rodada": {"125703 v1": 1, "143189 v1": 2, "161641 v1": 2, "161867 v1": 8, "162005 v1": 4, "162007 v1": 2, "162016 v1": 8, "162085 v1": 3, "162212 v1": 2, "162250 v1": 2, "162281 v1": 11, "162293 v1": 1, "162311 v1": 4, "162317 v1": 2, "162324 v1": 2, "162334 v1": 2, "162336 v1": 1, "162349 v1": 8, "162430 v1": 4, "162463 v1": 4, "162487 v1": 1, "162496 v1": 2, "162498 v1": 7, "162505 v1": 4, "162550 v1": 1, "162560 v1": 2, "162570 v1": 24, "162571 v1": 1, "162572 v1": 2, "162590 v1": 2, "162632 v1": 6, "162660 v1": 6, "162661 v1": 5, "162684 v1": 31, "162698 v1": 10, "162721 v1": 16, "162722 v1": 1, "162730 v1": 10, "162798 v2": 2, "163164 v1": 4}}
    saida.write_text(json.dumps({"estados": {"refeito": 60, "em_dia": 1}, "controles": {"regras_na_rodada": contagem}, "regras_nao_aplicadas": []}), encoding="utf8")
    assert mod.prova_b1(cfg)["ok"] is True
    saida.write_text(json.dumps({"estados": {"refeito": 60, "em_dia_pela_marca": 1}, "controles": {"regras_na_rodada": contagem}}), encoding="utf8")
    assert mod.prova_b1(cfg)["ok"] is False


def test_o_esperado_no_preparo_e_a_prova_b1_sem_as_versoes_fora():
    """Definitiva de 25/12/2026: a prova B1 conta o documento que o preparo tira por versoes_fora.json; o número do preparo desconta as regras dele."""
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    b1 = next(b for b in cfg["portao"]["bloqueios"] if b["id"] == "B1")
    ler = lambda p: json.loads((ROOT / p).read_text("utf8"))
    por_doc = Counter(f"{r['match']['document_id']} v{r['match']['filing_version']}" for r in ler("versionado/live/regras_curadas.json")["rules"])
    tiradas = {"{} v{}".format(*reversed(v["document_key"].split("|")[-2:])) for v in ler("versionado/live/versoes_fora.json")["versoes"]} & set(por_doc)
    prova, preparo = b1["esperado"], b1["esperado_no_preparo"]
    menos = sum(por_doc[d] for d in tiradas)
    assert preparo["rodada6_0"] == {"documentos_na_rodada": prova["documentos_na_rodada"] - len(tiradas), "regras_na_rodada": prova["regras_na_rodada"] - menos}
    fora = preparo["rodada6_1"]["documentos_de_regra_fora_da_rodada"]
    assert set(fora) >= tiradas
    assert preparo["rodada6_1"]["documentos_na_rodada"] == len(por_doc) - len(fora)
    assert preparo["rodada6_1"]["regras_na_rodada"] == sum(por_doc.values()) - sum(por_doc[d] for d in fora)


def test_b3_so_fecha_com_a_cadeia_da_rodada6_ligando_as_decisoes_do_roteiro(tmp_path, monkeypatch):
    mod = _modulo()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "marketdata/cadeia_base").mkdir(parents=True)
    (tmp_path / "marketdata/cadeia_base/decisoes.py").write_text("debt_without_leases fca_situation", "utf8")
    esperado = {"debt_without_leases": True, "fca_situation": True}
    cfg = {"rotulos": {"rodada": "rodada6"}, "f4_base": {"cadeia": "cadeia.json", "campos_que_mudam": {"decisoes_da_base": esperado}}}
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.PENDENTE  # ainda não escrita
    (tmp_path / "cadeia.json").write_text(json.dumps({"decisoes_da_base": {"debt_without_leases": True}}), "utf8")
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.PENDENTE
    (tmp_path / "cadeia.json").write_text(json.dumps({"decisoes_da_base": esperado}), "utf8")
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.OK


def _rodada_anterior(tmp_path, cfg):
    configs = tmp_path / f"vivo_{cfg['rotulos']['anterior']}" / "configs"
    configs.mkdir(parents=True)
    cfg["pc"]["motor"] = str(tmp_path)
    return configs


def test_o_dicionario_da_rodada_e_o_de_origem_mais_as_chaves_do_roteiro(tmp_path):
    mod = _modulo()
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    assert mod.dicionario(cfg, no_pc=False)["estado"] == mod.OK
    novo = json.loads((ROOT / cfg["f3_motor"]["dicionario_novo"]).read_text("utf8"))
    assert novo["features"]["cash_with_investments"] and novo["dda_dfc_alternatives"] and novo["disclosed_ebitda_last_resort"]["enabled"]
    # no PC: a origem tem de ser o que a rodada anterior leu; a obra de concessão e a versão não contam
    configs = _rodada_anterior(tmp_path, cfg)
    origem = json.loads((ROOT / cfg["f3_motor"]["dicionario_de_origem"]).read_text("utf8"))
    lido = tmp_path / "lido.json"
    (configs / "current_config_v17.json").write_text(json.dumps({"dictionary": str(lido)}), encoding="utf8")
    lido.write_text(json.dumps(origem | {"version": "x", "capex_concession_works": {"enabled": True}}), encoding="utf8")
    assert mod.dicionario(cfg, no_pc=True)["estado"] == mod.OK
    velho = ROOT / "versionado/audits/ebitda_dfc_20261128/current_dictionary_20261128.json"
    # o caminho de antes de 13/12/2026, em data/, é achado em versionado/, onde o arquivo está hoje
    (configs / "current_config_v17.json").write_text(json.dumps({"dictionary": str(ROOT / "data" / velho.relative_to(ROOT / "versionado"))}), encoding="utf8")
    assert mod.dicionario(cfg, no_pc=True)["estado"] == mod.PENDENTE
    (configs / "current_config_v17.json").write_text(json.dumps({"dictionary": str(lido)}), encoding="utf8")
    lido.write_text(velho.read_text("utf8"), encoding="utf8")
    item = mod.dicionario(cfg, no_pc=True)
    assert item["estado"] == mod.PENDENTE and "dda_dfc_alternatives" in item["diferentes_da_rodada_anterior"]


def test_b6_fecha_quando_toda_chave_documental_e_o_id_de_um_registro_do_catalogo(tmp_path):
    import hashlib

    mod = _modulo()
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    assert mod.contas_documentais(cfg, no_pc=False)["estado"] == mod.FORA
    configs = _rodada_anterior(tmp_path, cfg)
    assert mod.contas_documentais(cfg, no_pc=True)["estado"] == mod.PENDENTE  # sem configuração, não fecha
    registro = {"id": "a", "source": {"local_file": "C:\\x\\a.pdf"}}
    chave = "documentary:" + hashlib.sha256(json.dumps(registro, sort_keys=True).encode()).hexdigest()
    catalogo = tmp_path / "catalogo.json"
    catalogo.write_text(json.dumps({"records": [registro]}), encoding="utf8")
    config = {"documentary_accounts": str(catalogo), "precision_evidence": {chave: {}, "outra": {}}}
    (configs / "current_config_v17.json").write_text(json.dumps(config), encoding="utf8")
    assert mod.contas_documentais(cfg, no_pc=True)["estado"] == mod.OK
    # o caminho regravado no catálogo muda o id, e a chave da configuração deixa de achar a conta
    catalogo.write_text(json.dumps({"records": [registro | {"source": {"local_file": "D:/a.pdf"}}]}), encoding="utf8")
    item = mod.contas_documentais(cfg, no_pc=True)
    assert item["estado"] == mod.PENDENTE and item["configs"][0]["sem_registro"] == 1


def test_a_cadeia_e_o_mercado_da_rodada6_estao_prontos_e_dizem_a_mesma_coleta():
    mod = _modulo()
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    cadeia, mercado = mod.cadeia_base_opcoes(cfg), mod.mercado_da_rodada(cfg, no_pc=False)
    assert cadeia["estado"] == mod.OK, cadeia
    assert mercado["estado"] == mod.OK, mercado


def test_campo_por_preencher_ou_coleta_diferente_deixa_pendente(tmp_path, monkeypatch):
    mod = _modulo()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    cfg = json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))
    f4 = cfg["f4_base"]
    cadeia = json.loads((ROOT / f4["cadeia"]).read_text("utf8"))
    for p in (f4["mercado"], f4["series"], f4["cadeia"], cadeia["retornos_novos"]["declaracao"], "marketdata/cadeia_base/decisoes.py"):
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text((ROOT / p).read_text("utf8"), "utf8")
    assert mod.mercado_da_rodada(cfg, no_pc=False)["estado"] == mod.OK
    cadeia["mercado_estendido"]["outros"]["risk_free"] = "data/research/cdi_bcb_20270104/cdi_diario.parquet"
    cadeia["recibos"] = f4["campos_que_mudam"]["recibos"] = "data/audits/rodada6_base_<AAAAMMDD>"
    (tmp_path / f4["cadeia"]).write_text(json.dumps(cadeia), "utf8")
    assert not mod.mercado_da_rodada(cfg, no_pc=False)["testes"]["uma_coleta_so"]
    item = mod.cadeia_base_opcoes(cfg)
    assert item["estado"] == mod.PENDENTE and item["cadeia"]["por_preencher"] == ["recibos: data/audits/rodada6_base_<AAAAMMDD>"]


def test_a_saida_e_1_com_item_pendente(monkeypatch, capsys):
    from marketdata.live import conferir_rodada

    mod, script = _modulo(), _script()
    for estado, saida in ((mod.PENDENTE, 1), (mod.A_MAO, 0)):
        monkeypatch.setattr(mod, "conferir", lambda *a: {"resumo": {"x": estado}})
        assert script.main([]) == saida == conferir_rodada.main(["inicial", "rodada6"])


def test_lista_vazia_de_insumos_ou_de_regras_deixa_pendente(tmp_path, monkeypatch):
    """Um registro ou uma pasta de regras vazios não têm o que faltar: sem este teste, passariam em branco."""
    mod, par = _modulo(), _par()
    cfg = mod.configuracao(par)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    (tmp_path / "config").mkdir()
    (tmp_path / "config/insumos.json").write_text("{}", "utf8")
    assert mod.insumos_registrados(par, no_pc=False, sha=False)["estado"] == mod.PENDENTE
    assert mod.regras_vivas(par, cfg)["estado"] == mod.PENDENTE


def test_o_plano_b_so_tira_o_mercado_novo_e_passa_na_mesma_conferencia():
    """Sem licença da B3 e do Yahoo a base para em 25/11/2026: a cadeia do plano B é a da rodada6 sem o mercado estendido, com nomes próprios."""
    mod = _modulo()
    cfg = mod.configuracao(_par(), ROOT / "config/fase_f/rodada6_ate_20261125.json")
    assert mod.cadeia_base_opcoes(cfg)["estado"] == mod.OK and mod.mercado_da_rodada(cfg, no_pc=False)["estado"] == mod.OK
    plena, parada = (json.loads((ROOT / f"config/cadeia_base/{n}.json").read_text("utf8")) for n in ("rodada6_base", "rodada6_base_ate_20261125"))
    assert {k for k in {*plena, *parada} if plena.get(k) != parada.get(k)} == {"descricao", "recibos", "base_nova", "rotulos_da_trava", "mercado_estendido", "retornos_novos"}
    assert {k for k in plena["retornos_novos"] if plena["retornos_novos"][k] != parada["retornos_novos"][k]} == {"series_b3"}
    assert mod.configuracao(_par()) == json.loads((ROOT / "config/fase_f/rodada6.json").read_text("utf8"))


def test_o_plano_b_com_o_mercado_estendido_ligado_fica_pendente():
    mod = _modulo()
    ler = lambda p: json.loads((ROOT / p).read_text("utf8"))
    cadeia = ler("config/cadeia_base/rodada6_base.json")
    item = mod.mercado_parado(ler("config/fase_f/series_canonicas.json"), cadeia, ler(cadeia["retornos_novos"]["declaracao"]))
    assert item["estado"] == mod.PENDENTE and not item["testes"]["a_cadeia_nao_estende_o_mercado"]


def test_a_variante_so_b3_esta_desligada_e_so_troca_a_montagem():
    mod = _modulo()
    cfg, normal = mod.configuracao(_par(), ROOT / "config/fase_f/rodada6_so_b3.json"), mod.configuracao(_par())
    assert {k for k in normal["f4_base"] if normal["f4_base"][k] != cfg["f4_base"][k]} == {"mercado"} and normal["f4_base"]["mercado"] == "config/mercado/rodada6.json"
    assert mod.mercado_da_rodada(cfg, no_pc=False)["estado"] == mod.OK
    a, b = (json.loads((ROOT / f"config/mercado/{n}.json").read_text("utf8")) for n in ("rodada6", "rodada6_so_b3"))
    assert {k for k in {*a, *b} if a.get(k) != b.get(k)} == {"yahoo", "precos_da_b3"} and a["yahoo"]


def test_o_cadastro_vazio_deixa_a_conferencia_pendente(monkeypatch):
    from marketdata.live import ingest

    mod = _modulo()
    assert mod.cadastro(no_pc=False)["estado"] == mod.FORA

    def sem_arquivo(root, targets):
        raise ValueError("Identificadores_CVM linha 2: companhia não resolvida")

    monkeypatch.setattr(ingest, "load_reference", sem_arquivo)
    item = mod.cadastro(no_pc=True)
    assert item["estado"] == mod.PENDENTE and "não resolvida" in item["causa"]
    monkeypatch.setattr(ingest, "load_reference", lambda root, targets: {"Empresas": [{"internal_company_id": c, "selected": True} for c in targets]})
    assert mod.cadastro(no_pc=True)["estado"] == mod.OK
    monkeypatch.setattr(ingest, "load_reference", lambda root, targets: {"Empresas": [{"internal_company_id": c, "selected": True} for c in sorted(targets)[1:]]})
    item = mod.cadastro(no_pc=True)
    assert item["estado"] == mod.PENDENTE and len(item["sem_cadastro"]) == 1
