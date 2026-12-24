"""A configuração de uma rodada da FF3 pelo pacote (``config/ff3/<rótulo>.json``) e a resolução dos caminhos que as etapas leem.

Chaves (caminho relativo vale a partir de ``raiz``, salvo ``insumos_declarados``, relativo ao checkout do projeto):

- ``raiz``: a pasta que contém o FF3 e o projeto (no PC, ``.../Mestrado/CIÊNCIAS E DADOS APLICADA``);
- ``ff3``: a pasta do FF3 (``Trabalho Fama 3 Fatores``); ``versao``: a pasta da versão cujas ``fontes/`` e insumos são lidos (só lida);
- ``insumos`` e ``restaurados``: os insumos cortados da versão e os restaurados do git; ``projeto``: o projeto de origem (``Trabalho em Grupo``);
- ``saida``: a pasta onde a rodada grava (``camada_dados/``, ``dados/``, ``logs/``, ``aberturas/``, ``manifest.json``); nunca dentro da versão;
- ``criterio``: o critério de evidência das quantidades (``contemporanea`` é o que a base consome);
- ``versao_rotulos``: ``rotulo``, ``rotulo_anterior`` e ``pacote``, que o ``versao.py`` do FF3 trazia fixos;
- ``python``: o interpretador das etapas (o do FF3; vazio = o que roda o pacote);
- ``insumos_declarados``: o CSV com as colunas ``caminho`` (relativo a ``raiz``), ``sha256`` e ``bytes`` de tudo que a cadeia pode ler, além da própria
  saída; a etapa ``insumos`` confere cada um antes da cadeia;
- ``espelhos``: prefixo relativo a ``raiz`` -> pasta absoluta com a cópia byte a byte (opcional);
- ``datados``: os caminhos que a 2.24 escrevia com pasta datada (``E08``, ``E19``, ``EVIDENCIAS_TG``, ``EVENTOS_B``, ``CENSO``, ``CADASTRO``,
  ``DECISOES_RETORNO``, ``CANDIDATOS``): o pacote não escreve caminho de pasta datada (C4 do plano), então eles vêm daqui;
- ``constantes`` e ``constantes_camada``: troca de caminho por nome de constante de ``etapas/comum.py`` e ``camada/comum.py`` (opcional);
- ``referencia``: as pastas da rodada que a do pacote deve reproduzir (``camada`` e ``dados``), para ``conferir``.
"""
import csv
import json
from dataclasses import dataclass
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[2]
PASTA = Path(__file__).resolve().parent
OBRIGATORIAS = ("raiz", "ff3", "versao", "insumos", "restaurados", "projeto", "saida", "criterio", "versao_rotulos", "insumos_declarados", "datados", "regras")
# As regras da 2.25 (decisões do pesquisador de 07/12/2026), cada uma atrás de uma chave com nome, todas explícitas na configuração: com todas desligadas (e
# ZERO_REGRA "atual"), a cadeia é a da 2.24. e02_documentos_acoes: QUANTIDADE_IMPOSSIVEL_CONTRA_FRE (a), REGRA_A_DUAS_PASSADAS e REGRA_A_POTENCIA_BRUTA (variantes
# da a), B2_REFERENCIA_ANTES_DA_APROVACAO e B2_VIZINHO_CONCORDANTE (b), VERSOES_RAD (d, mecanismo A) e RAD_NA_PRINCIPAL. Camada v2_06_acoes: ZERO_E_PASSO,
# ZERO_REGRA e REINICIO_COM_TESTES (a), FRE_TODA_HISTORIA e PORTAO_FRE_CONFIRMADO (b), ANCORA_NA_DATA_EX (c), CAPITAL_EM_REAIS_IGNORADO (d),
# ITR_CONTRA_FRE_ZERO e EMPATE_ITR_ANTES_DO_FRE. O texto de cada regra está nos scripts e em docs/operacao/FF3.md.
REGRAS = {"QUANTIDADE_IMPOSSIVEL_CONTRA_FRE": bool, "REGRA_A_DUAS_PASSADAS": bool, "REGRA_A_POTENCIA_BRUTA": bool, "B2_REFERENCIA_ANTES_DA_APROVACAO": bool,
          "B2_VIZINHO_CONCORDANTE": bool, "VERSOES_RAD": bool, "RAD_NA_PRINCIPAL": bool, "ZERO_E_PASSO": bool, "ZERO_REGRA": str, "REINICIO_COM_TESTES": bool,
          "FRE_TODA_HISTORIA": bool, "PORTAO_FRE_CONFIRMADO": bool, "ANCORA_NA_DATA_EX": bool, "CAPITAL_EM_REAIS_IGNORADO": bool, "ITR_CONTRA_FRE_ZERO": bool,
          "EMPATE_ITR_ANTES_DO_FRE": bool, "TESOURARIA_POSICAO_MAIS_RECENTE": bool,
          # marketdata (cartões do pesquisador de 20/12/2026 02:31 UTC), e02: FRE desmentido pelo ITR/DFP seguinte fica fora; quadro 17.1 aprovado antes de um
          # aumento/redução registrado até a entrega não o inclui (a referência efetiva vai para a véspera do fluxo)
          "FRE_DESMENTIDO_PELO_SEGUINTE": bool, "QUADRO_ANTES_DO_FLUXO": bool,
          # marketdata (cartão do pesquisador de 20/12/2026 16:55 UTC, "Fora, com a data da prova"): FRE que informa só o aumento no lugar do total
          "FRE_SO_O_AUMENTO": bool,
          # marketdata (leitura O1 de 22/12/2026; 017973, 021636), e02: o mesmo, provado pelo próprio FRE (17.1 a 17.4), sem esperar o ITR/DFP seguinte
          "FRE_SO_O_AUMENTO_PELO_17_1": bool,
          # marketdata (leitura dos dezembros de 22/12/2026): aumento que é o total depois da bonificação (e02, 005380)
          # e conversão inferida pelo preço que o balanço seguinte desmente (e04, 008818)
          "FLUXO_TOTAL_APOS_O_EVENTO": bool, "CONVERSAO_DESMENTIDA_PELO_BALANCO": bool,
          # fase E, E5v (cartão do pesquisador de 20/12/2026): a tesouraria do ITR/DFP fica na base (antes/depois do evento) das emitidas do mesmo documento
          "TESOURARIA_BASE_DAS_EMITIDAS": bool,
          # marketdata (revisão do PR 117, M3; 002437 12/2010), e02: o fluxo que junta o mesmo aumento de vários FRE fica com a data e a entrega do MESMO FRE
          # (a data mais antiga e a entrega do FRE que a informa; antes, a entrega mais antiga de outro FRE antecipava a data)
          "FLUXO_DATA_E_ENTREGA_DO_MESMO_FRE": bool,
          # fase E, E5x (cartão do pesquisador de 20/12/2026 23:58 UTC): documento entregue antes da data ex que já traz a quantidade nova está na base nova
          "ANTECIPADO_PELA_QUANTIDADE": bool,
          # marketdata (leitura da 025461 2026-10, pendências finais da 2.25), e02: na D35 o FRE só é base pós-evento (ou a confirma) com o quadro 17.1 autorizado
          # na aprovação do evento ou depois
          "D35_QUADRO_DEPOIS_DA_APROVACAO": bool,
          # marketdata (leituras da 011258, 016993 e 013765, pendências finais da 2.25), e02: C5/C6 com o 17.3 da própria versão do RAD (e a C6 não usa a véspera
          # da data ex quando outro evento da espécie fica no meio); teste da distribuição de capital também nas versões do RAD, quando um balanço confirma a distribuição;
          # FRE com quadro 17.1 desatualizado
          # pelo próprio 17.3 não julga os vizinhos na triagem
          "C6_17_3_DO_RAD": bool, "DISTRIBUICAO_NO_RAD": bool, "VIZINHO_COM_QUADRO_DESATUALIZADO": bool,
          # marketdata (leitura da 012653 03/2014, revisão do PR 128), e02: as versões do FRE baixadas no ENET (v1 da D39, intermediárias da D48) usam na C5/C6 o
          # 17.3 da última versão do mesmo FRE (dados abertos), só com os eventos aprovados até a entrega delas
          "VERSOES_ENET_COM_17_3_DA_ULTIMA": bool,
          # fase E, E5z (cartões do pesquisador de 21/12/2026 09:17 UTC), e02: tesouraria do ITR/DFP conferida pelas posições vizinhas. Escala: o x1000 da tesouraria
          # acima de 10% das emitidas só vale se cair na ordem das vizinhas ("O valor que bate com os vizinhos"); espécie: saldo que pula de espécie fica na do FRE da
          # mesma data ou do documento anterior ("A do FRE ou do anterior"); sinal: negativa vale sem o sinal se uma vizinha confirma ("Sem sinal, se um vizinho confirmar")
          "TESOURARIA_ESCALA_PELOS_VIZINHOS": bool,
          "TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR": bool,
          "TESOURARIA_NEGATIVA_PELO_MODULO": bool,
          # fase E, E5z (cartão do pesquisador de 21/12/2026 11:50 UTC, "NA até um documento confirmar"), e02: tesouraria do ITR/DFP nova ou que sobe acima de 10%
          # das emitidas fica NA até outro documento trazer o mesmo número
          "TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA": bool,
          # marketdata (leitura B1 da revisão do PR 128, 018309), e02: na DISTRIBUICAO_NO_RAD, balanço com aumento ou redução de capital do FRE entre a
          # referência dele e a entrega da versão não confirma nem desmente (os eventos levam o balanço, os aumentos não)
          "DISTRIBUICAO_SEM_FLUXO_NO_MEIO": bool,
          # marketdata (revisão do PR 131, 018309 2013-2015), e04: linha que mudaria acima do limite com um aumento ou redução que só um FRE entregue depois da data de
          # informação registra, sem documento da época que o prove, fica sem valor, com a causa e a data da prova
          "MOVIMENTO_SEM_DOCUMENTO_NA": bool,
          # marketdata (medição D1 de 21/12/2026; 015458 12/2018), e04: ON e PN de documentos diferentes que concordam no total e não na divisão vêm do mesmo documento
          "EMITIDAS_DO_MESMO_DOCUMENTO": bool,
          # fase E (revisão do PR 129, M1; 002429 PN 2020), e02: sem vizinha a até 400 dias, a posição mais próxima com o mesmo número (2%) confirma a qualquer distância
          "TESOURARIA_VIZINHA_DISTANTE_IGUAL": bool,
          # fase E (revisão do PR 129, M5; 011991), e02: a tesouraria do item 15.1 do FRE (curada em rad_conferencia) confirma pelo mesmo número; não vira posição
          "TESOURARIA_ITEM_15_1_CONFIRMA": bool,
          # fase E (E5ac; cartão do pesquisador de 21/12/2026 23:48 UTC, 011312), e04: emitidas e tesouraria de documentos diferentes, e a posição seguinte prova que a
          # tesouraria estava defasada (muda o mesmo que as emitidas mudaram): vale a posição seguinte, com a data da prova
          "TESOURARIA_DA_SERIE_DAS_EMITIDAS": bool,
          # fase E (E5ad; cartão do pesquisador de 22/12/2026 01:08 UTC, "Corrigir com ato ou prova"), e04: cancelamento de ações em tesouraria seguido de recompra; a
          # tesouraria antiga perde a queda das emitidas quando um ato ou FRE lido (cancelamentos_curados) prova o cancelamento
          "TESOURARIA_SEM_O_CANCELADO": bool,
          # fase E (E5ah, 021636 2018-11 a 2020-05), motor do e04: sem a divisão da PN em classes, o mesmo ato registrado em duas classes (PN e unit, PNA e PNB; data ex a
          # até 10 dias, razão igual a 1%) multiplica a espécie uma vez, e não duas
          "EVENTO_DE_CLASSE_UMA_VEZ": bool,
          # fase E (E5aj), v2_08 e e04: a série mensal de referência (mktcap_serie_v2, só alertas) refeita depois do e02 com os eventos do razão, que trazem os curados
          "SERIE_DE_REFERENCIA_PELO_RAZAO": bool,
          # marketdata (025640 03 e 04/2021), e04: na troca de companhia, a unit não entra ao lado das ações de que é feita
          "SUCESSAO_SEM_A_UNIT": bool,
          # fase E (E5ap, 011070), só no e04: o preço sem negócio desde antes da data ex vai à base de d também pelo evento registrado na PN com outra letra (ou sem letra)
          "PRECO_COM_EVENTO_DA_CLASSE_PN": bool,
          "ANCORA_COM_QUADRO_ANTERIOR": bool, "QUANTIDADE_DESMENTIDA_DEPOIS": bool,
          # fase E (revisão do PR 144, 021636 12/2019), motor do e04: a projeção para trás desfaz a conversão parcial que tem quantidade e razão em documento
          "CONVERSAO_PARCIAL_DESFEITA": bool,
          # fase E (E5av, 027626 02/2025), triagem do e02: o ITR/DFP reapresentado de uma data antiga não condena documento com referência posterior
          "REAPRESENTACAO_ANTIGA_NAO_CONDENA": bool,
          # e02 (Dommo Energia, 023493 e 027740; Multilaser, 902123 e 026034): a companhia do ITR/DFP arquivado é a do índice da CVM, que liga os dois registros pelo CNPJ
          "COMPANHIA_PELO_INDICE": bool,
          # e02 (006211, 010880, 021016 e outras): ITR/DFP com as emitidas já sem a tesouraria, provado pela soma igual à do último FRE: a tesouraria não sai duas vezes
          "BALANCO_LIQUIDO_DA_TESOURARIA": bool,
          # e02 (002437 10/2026): os dados abertos só guardam a última versão do FRE de cada ano; a divisão das classes de PN vem também das versões do RAD
          "CLASSES_DAS_VERSOES_DO_RAD": bool,
          # e02 (004782): a divisão das classes sai de um quadro só do FRE (integralizado, emitido ou subscrito), sem o capital autorizado
          "CLASSES_DO_CAPITAL_EMITIDO": bool,
          # e02 (024112, 02 a 04/2026): o documento anterior já é o último até a autorização do quadro 17.1; o penúltimo não serve de segundo comparador na regra D42
          "D42_UM_SO_ATE_O_QUADRO": bool}
REGRAS_2_24 = {k: ("atual" if t is str else False) for k, t in REGRAS.items()}
DATADOS = ("E08", "E19", "EVIDENCIAS_TG", "EVENTOS_B", "CENSO", "CADASTRO", "DECISOES_RETORNO", "CANDIDATOS")
# arquivos curados e versionados no checkout (caminho relativo a ele): são insumo declarado, porque a configuração os cita e o git guarda os bytes
CURADOS = ("conversoes_curadas", "fluxos_curados", "descartes_curados", "tesouraria_fre_curada", "leituras_curadas", "quantidades_curadas", "eventos_sem_quantidade",
           "eventos_data_ex", "cancelamentos_curados")
CRITERIOS = ("reconstruida_retrospectiva", "contemporanea", "retrospectiva_sem_coleta_enet", "retrospectiva_so_documentadas")


@dataclass
class Config:
    arquivo: Path
    dados: dict

    def caminho(self, valor) -> Path:
        """Caminho relativo vale a partir de ``raiz``; um prefixo listado em ``espelhos`` é trocado pela cópia (por exemplo a pasta da versão copiada para
        C:/motor_execucoes, fora do OneDrive, que guarda os arquivos só na nuvem e os baixa um a um)."""
        p = Path(valor)
        if p.is_absolute():
            return p
        texto = p.as_posix()
        for prefixo, destino in sorted(self.dados.get("espelhos", {}).items(), key=lambda kv: -len(kv[0])):
            prefixo = prefixo.rstrip("/")
            if texto == prefixo or texto.startswith(prefixo + "/"):
                return Path(destino) / texto[len(prefixo):].lstrip("/")
        return Path(self.dados["raiz"]) / p

    def do_projeto(self, valor) -> Path:
        p = Path(valor)
        return p if p.is_absolute() else CODE_ROOT / p

    @property
    def saida(self) -> Path:
        return self.caminho(self.dados["saida"])

    @property
    def python(self) -> str:
        return self.dados.get("python") or ""

    def caminhos(self) -> dict:
        """A configuração resolvida que as etapas leem (MARKETDATA_FF3_CAMINHOS)."""
        d = self.dados
        out = {"ff3": self.caminho(d["ff3"]), "versao": self.caminho(d["versao"]), "insumos": self.caminho(d["insumos"]),
               "restaurados": self.caminho(d["restaurados"]), "projeto": self.caminho(d["projeto"]), "saida": self.saida,
               "camada": self.saida / "camada_dados", "camada_dados": self.saida / "camada_dados" / "dados"}
        out = {k: str(v) for k, v in out.items()}
        out["criterio"] = d["criterio"]
        out["versao_rotulos"] = d["versao_rotulos"]
        # as pastas que o comum monta a partir do projeto também passam pelos espelhos (comum._espelho): original absoluto -> cópia
        out["espelhos"] = {str(Path(d["raiz"]) / pre): str(Path(dest)) for pre, dest in d.get("espelhos", {}).items()}
        out["regras"] = d["regras"]
        if d.get("rad_versoes"):
            out["rad_versoes"] = str(self.caminho(d["rad_versoes"]))
        if d.get("rad_conferencia"):        # a conferência da coleta do RAD é curada e versionada: caminho relativo vale a partir do checkout
            out["rad_conferencia"] = str(self.do_projeto(d["rad_conferencia"]))
        if d.get("conversoes_curadas"):     # fase E (E5o): conversões entre espécies curadas e versionadas no checkout; sem a chave, o arquivo original do FF3
            out["conversoes_curadas"] = str(self.do_projeto(d["conversoes_curadas"]))
        if d.get("fluxos_curados"):        # documentos da época que provam aumentos registrados só em FRE posterior: curado e versionado no checkout
            out["fluxos_curados"] = str(self.do_projeto(d["fluxos_curados"]))
        if d.get("descartes_curados"):     # leituras de documento provadamente erradas, com a data da prova: curado e versionado no checkout
            out["descartes_curados"] = str(self.do_projeto(d["descartes_curados"]))
        if d.get("tesouraria_fre_curada"):   # tesouraria do FRE que soma ON e PN na linha das ON, dividida pelo próprio documento: curado e versionado no checkout
            out["tesouraria_fre_curada"] = str(self.do_projeto(d["tesouraria_fre_curada"]))
        if d.get("leituras_curadas"):      # leituras de documento corrigidas pela quantidade provada, com a data da prova: curado e versionado no checkout
            out["leituras_curadas"] = str(self.do_projeto(d["leituras_curadas"]))
        if d.get("quantidades_curadas"):   # total de ações escrito em ata, proposta ou aviso, quando não há FRE nem ITR/DFP da época: curado e versionado no checkout
            out["quantidades_curadas"] = str(self.do_projeto(d["quantidades_curadas"]))
        if d.get("eventos_sem_quantidade"):   # eventos que não mudam o total de ações da companhia: curado e versionado no checkout
            out["eventos_sem_quantidade"] = str(self.do_projeto(d["eventos_sem_quantidade"]))
        if d.get("eventos_data_ex"):       # data ex, escrita em documento da época, dos eventos de ações que só o FRE 17.3 registra: curado e versionado no checkout
            out["eventos_data_ex"] = str(self.do_projeto(d["eventos_data_ex"]))
        if d.get("cancelamentos_curados"):  # fase E (E5ad): cancelamentos de ações em tesouraria provados por ato ou FRE, curados e versionados no checkout
            out["cancelamentos_curados"] = str(self.do_projeto(d["cancelamentos_curados"]))
        if d.get("documentos_extra"):      # fase E (E5t/E5u): pasta de ITR/DFP baixados do RAD fora das fontes do FF3 (docs/<código>_<data>_<ITR|DFP>_<ID>.zip), declarados arquivo a arquivo
            pastas = d["documentos_extra"]     # uma pasta ou uma lista delas
            out["documentos_extra"] = [str(self.caminho(p)) for p in ([pastas] if isinstance(pastas, str) else pastas)]
        for chave in ("constantes", "constantes_camada", "datados"):
            out[chave] = {k: ([str(self.caminho(x)) for x in v] if isinstance(v, list) else str(self.caminho(v))) for k, v in d.get(chave, {}).items()}
        # o eB2 lê a COTAHIST com o parser do MarketData; no FF3, o do projeto de origem (PROJ/marketdata). No pacote, o do próprio checkout: o
        # marketdata/sources/b3/cotahist.py daqui é o mesmo arquivo da 2.24 (sha256 com CRLF igual ao do manifesto; teste em test_ff3_pacote.py).
        out["constantes"].setdefault("MARKETDATA", str(CODE_ROOT / "marketdata"))
        return out

    def curados(self) -> list:
        """Os arquivos curados do checkout que a configuração cita (``CURADOS``). O sha256 de cada um fica em ``codigo_da_rodada.json``."""
        return [self.do_projeto(self.dados[k]) for k in CURADOS if self.dados.get(k)]

    def declarados_csv(self) -> list:
        """As linhas do CSV declarado: caminho (relativo a ``raiz``), sha256 e bytes esperados."""
        with open(self.do_projeto(self.dados["insumos_declarados"]), encoding="utf8", newline="") as f:
            return [r for r in csv.DictReader(f) if r.get("caminho")]

    def declarados(self) -> list:
        """Os caminhos que a cadeia pode ler, resolvidos. A configuração, a saída e o código entram pela vigia (executar.py)."""
        return [str(self.caminho(r["caminho"])) for r in self.declarados_csv()]


def load(arquivo) -> Config:
    arquivo = Path(arquivo)
    dados = json.loads(arquivo.read_text(encoding="utf8"))
    faltam = [k for k in OBRIGATORIAS if k not in dados]
    if faltam:
        raise SystemExit(f"configuração da FF3 sem {faltam}: {arquivo}")
    if dados["criterio"] not in CRITERIOS:
        raise SystemExit(f"critério desconhecido: {dados['criterio']} (conhecidos: {CRITERIOS})")
    for k in ("rotulo", "rotulo_anterior", "pacote"):
        if k not in dados["versao_rotulos"]:
            raise SystemExit(f"versao_rotulos sem {k}: {arquivo}")
    faltam = [k for k in DATADOS if k not in dados["datados"]]
    if faltam:
        raise SystemExit(f"configuração da FF3 sem os caminhos datados {faltam}: {arquivo}")
    regras = dados["regras"]
    if set(regras) != set(REGRAS):
        raise SystemExit(f"'regras' da configuração da FF3 deve trazer exatamente {sorted(REGRAS)} (faltam {sorted(set(REGRAS) - set(regras))}, "
                         f"sobram {sorted(set(regras) - set(REGRAS))}): {arquivo}")
    for k, t in REGRAS.items():
        if type(regras[k]) is not t:
            raise SystemExit(f"regra {k} deve ser {t.__name__}: {arquivo}")
    if regras["ZERO_REGRA"] not in ("atual", "i", "ii", "iii"):
        raise SystemExit(f"ZERO_REGRA desconhecida: {regras['ZERO_REGRA']}")
    # uma regra que depende de outra desligada não roda: ligada, o manifesto diria "ligada" para uma regra que não rodou (revisão de 13/12/2026, M3)
    dependem = {"REGRA_A_DUAS_PASSADAS": "QUANTIDADE_IMPOSSIVEL_CONTRA_FRE", "REGRA_A_POTENCIA_BRUTA": "QUANTIDADE_IMPOSSIVEL_CONTRA_FRE",
                "B2_VIZINHO_CONCORDANTE": "B2_REFERENCIA_ANTES_DA_APROVACAO", "RAD_NA_PRINCIPAL": "VERSOES_RAD", "REINICIO_COM_TESTES": "ZERO_E_PASSO",
                "TESOURARIA_POSICAO_MAIS_RECENTE": "VERSOES_RAD", "CLASSES_DAS_VERSOES_DO_RAD": "CLASSES_DO_CAPITAL_EMITIDO",
                "PORTAO_FRE_CONFIRMADO": "FRE_TODA_HISTORIA"}
    sem_efeito = [f"{k} (pede {m})" for k, m in dependem.items() if regras[k] and not regras[m]]
    if regras["ZERO_REGRA"] != "atual" and not regras["ZERO_E_PASSO"]:
        sem_efeito.append("ZERO_REGRA diferente de 'atual' (pede ZERO_E_PASSO)")
    if sem_efeito:
        raise SystemExit(f"regras ligadas sem efeito na configuração da FF3: {sem_efeito}: {arquivo}")
    if regras["VERSOES_RAD"] and not dados.get("rad_versoes"):
        raise SystemExit(f"VERSOES_RAD ligada pede 'rad_versoes' (a pasta dos trechos conferidos do RAD): {arquivo}")
    c = Config(arquivo.resolve(), dados)
    versao, saida = c.caminho(dados["versao"]).resolve(), c.saida.resolve()
    if saida == versao or versao in saida.parents or saida in versao.parents:
        raise SystemExit(f"a saída ({saida}) não pode estar dentro da pasta da versão nem contê-la ({versao}): a versão é só lida")
    return c
