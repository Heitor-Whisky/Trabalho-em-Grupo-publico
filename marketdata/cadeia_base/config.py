"""A configuração de uma cadeia da base: o que muda de uma rodada para a outra, num arquivo JSON versionado (config/cadeia_base/<rótulo>.json).

Até 12/12/2026 cada rodada copiava a pasta de scripts da anterior e trocava as constantes do comum.py dela. Aqui as constantes viram campos do
JSON, com os mesmos nomes de antes como atributos (``c.PANEL``, ``c.OLD_BASE``...), para que cada etapa leia como o script lia. Caminho relativo
é relativo à raiz do projeto (a pasta de onde a cadeia roda, como os scripts); absoluto fica como está (o staging em C:/motor_execucoes).

O mecanismo, em português simples. Uma base nasce de um painel (release). Quando sai um painel novo, a cadeia refaz a base da anterior sobre
ele, trocando só o que decorre do painel: as formações A e B, as quatro camadas (linhagem, revisões, catálogo B3, marcas), os documentos, o painel
de escala e as correções da v17 cuja célula mudou. Cada etapa compara a sua saída com a da base anterior e dá a cada diferença uma causa; a trava
reprova o que não tem causa. O que a cadeia lê está declarado por etapa (``insumos.py``) e conferido pelo sha256 que o preflight gravou.
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from marketdata.utils.paths import localizar

# os campos obrigatórios do JSON
REQUIRED = ("rotulo", "anterior", "rotulo_base", "motor", "recibos", "base_anterior", "base_nova", "staging_anterior", "recibos_anterior", "rodada_anterior", "rotulo_rodada_anterior",
            "configuracao_da_linhagem", "fontes_marcas", "amostra_principal_esperada", "regra_da_trava", "rotulos_da_trava", "cadeia_antiga", "log_auditoria", "log_marca", "trava")
# as três chaves decididas da trava, sempre explícitas: sem elas a trava não tem omissão (revisão independente do PR 75, M2)
TRAVA_KEYS = ("so_elegibilidade", "motivos_proprios", "nome_pela_trilha")
FLAG_FIELDS = ("fixed", "units", "capitalization_v15", "capitalization_v15_3", "capitalization_v17", "cfo_levels", "successions", "anchor")


@dataclass
class Cadeia:
    """Uma cadeia configurada. ``arquivo`` é o JSON de origem (entra na identidade de cada etapa); ``raw`` é o conteúdo lido."""
    arquivo: Path
    raw: dict
    ROOT: Path = field(default_factory=Path.cwd)

    def __post_init__(self):
        missing = [k for k in REQUIRED if k not in self.raw]
        if missing:
            raise SystemExit(f"{self.arquivo}: campos ausentes na configuração da cadeia: {missing}")
        missing = [k for k in TRAVA_KEYS if k not in (self.raw["trava"] or {})]
        if missing:
            raise SystemExit(f"{self.arquivo}: chaves ausentes em \"trava\" (as três são decisões, sem omissão): {missing}")
        r, path = self.raw, self.path
        self.LIVE = self.ROOT / "data/live"  # releases e catálogo vivo, gerados (fora do git)
        self.CURATED_LIVE = self.ROOT / "versionado/live"  # as regras curadas do motor vivo (no git; em data/live até 13/12/2026)
        self.ENGINE = path(r["motor"])
        # "catalogo" só na prova de equivalência: o catálogo como estava quando a cadeia dos scripts rodou (a base já registrada não o deixa igual)
        self.CATALOG = path(r["catalogo"]) if r.get("catalogo") else self.LIVE / "catalogo_live.json"
        # "prova": a cadeia refaz uma base já registrada para conferir bytes; não copia nem registra, e a release registrada não a para
        self.PROVA = bool(r.get("prova"))
        self.O = path(r["recibos"]).resolve()
        self.LABEL, self.PREVIOUS, self.BASE_LABEL = r["rotulo"], r["anterior"], r["rotulo_base"]
        self.RUN = path(r.get("rodada") or self.ENGINE / f"vivo_{self.LABEL}")
        self.TRAIL = self.RUN / "pit/reintegrado/analytical_long.parquet"
        self.RUN_PIT = self.RUN / "configs/run_pit.json"
        self.RUN_RESTATED = self.RUN / "configs/run_restated.json"
        self.PUBLICATION = self.RUN / "publicacao"
        self.PANEL = self.LIVE / self.LABEL / "painel_fundamentos.parquet"
        self.OLD_PANEL = self.LIVE / self.PREVIOUS / "painel_fundamentos.parquet"
        self.DOCUMENTS = self.LIVE / self.LABEL / "documentos.parquet"
        self.LINEAGE = self.LIVE / self.LABEL / "linhagem_pit.parquet"
        self.CHANGES = self.LIVE / self.LABEL / f"mudancas_vs_{self.PREVIOUS}.parquet"
        self.RECEIPT = self.LIVE / self.LABEL / "release.json"
        self.DICTIONARY = self.LIVE / self.LABEL / "dicionario.parquet"
        self.OLD_BASE, self.NEW_BASE = path(r["base_anterior"]), path(r["base_nova"])
        self.OLD_STAGING = path(r["staging_anterior"])
        self.OLD_FORMATION, self.OLD_LAYERS = self.OLD_STAGING / "formacao", self.OLD_STAGING / "camadas"
        self.OLD_CHAIN = path(r["recibos_anterior"])
        self.OLD_RUN = path(r["rodada_anterior"])  # a rodada do painel em que a base anterior foi feita (o controle das marcas)
        self.OLD_RUN_LABEL = r["rotulo_rodada_anterior"]  # o release dessa rodada em data/live (linhagem e documentos do controle)
        self.BASE_STAGING = path(r.get("staging") or self.ENGINE / f"vivo_{self.BASE_LABEL}")
        self.FORMATION, self.LAYERS, self.RUN_BASE = self.BASE_STAGING / "formacao", self.BASE_STAGING / "camadas", self.BASE_STAGING / "base"
        self.LINEAGE_CONFIG = path(r["configuracao_da_linhagem"])
        fs = r["fontes_marcas"]
        self.FLAG_PATHS = {k: path(fs[k]) for k in FLAG_FIELDS}
        # os logs da curadoria viva da capitalização: os do Bloco 8 (fontes_marcas.live_capitalization), o da auditoria de 28/11/2026 e o da marca da regra b
        # da capunica, nesta ordem (a de controle_marcas_rodada5.flag_sources)
        self.AUDIT_LOG, self.CAP_LOG = path(r["log_auditoria"]), path(r["log_marca"])
        self.LIVE_CAPITALIZATION = (*(path(p) for p in fs["live_capitalization"]), self.AUDIT_LOG, self.CAP_LOG)
        self.CORRECTIONS_NAME = r.get("nome_correcoes", f"correcoes_valor_{self.LABEL}.csv")
        self.CORRECOES_V17 = r.get("correcoes_v17", "so_sobre_valor_corrigido")
        # as correções documentadas que esta base acrescenta às que herda (versionado/live/correcoes_valor); sem a chave, só as herdadas
        self.NEW_CORRECTIONS = path(r["correcoes_novas"]) if r.get("correcoes_novas") else None
        self.NEW_DOCS_CAUSE = f"{self.LABEL}: documentos novos ou reapresentados da companhia"
        self.EXPECTED_SAMPLE = dict(r["amostra_principal_esperada"])
        self.RULE_ID = r["regra_da_trava"]
        self.LOCK_LABELS = dict(r["rotulos_da_trava"])
        self.FORMATION_DROPPED = list(r.get("colunas_retiradas_da_formacao") or [])
        self.STALE = tuple(r["cadeia_antiga"])
        # as capturas da recontagem dos cenários, no motor (rodada5: rodada5_base_cenarios_4)
        self.CAPTURE = self.ENGINE / ((r.get("trava") or {}).get("pasta_dos_cenarios") or f"{self.BASE_LABEL}_cenarios")
        self.WRITABLE = [self.BASE_STAGING, self.O, self.NEW_BASE, self.NEW_BASE.with_name(self.NEW_BASE.name + ".partial"), self.CAPTURE]

    def path(self, value) -> Path:
        text = str(value)
        p = Path(text)
        # "C:/..." é absoluto no Windows, onde a cadeia roda; fora dele (CI) também é tratado como absoluto, e não como relativo à raiz
        # relativo: data/x ou versionado/x onde o arquivo estiver (utils.paths.localizar; o rastreado mudou para versionado/ em 13/12/2026)
        # absoluto dentro do projeto (as configurações do motor citam o projeto assim) também: localizar não troca o que está fora dele
        if re.match(r"^[A-Za-z]:[/\\]", text) and not p.is_absolute():
            return p
        return localizar(p, self.ROOT)

    def flag_sources(self, documents):
        """As tabelas curadas das marcas: as da v17 (controle_camadas.SOURCES do Bloco 8) com as sucessões vivas, a âncora e os logs da curadoria viva
        (os do Bloco 8, o da auditoria e o da marca da regra b), e os documentos do release, que ligam as marcas do plano. O mesmo objeto que
        controle_marcas_rodada5.flag_sources montava sobre montar.SOURCES."""
        from marketdata.live import base as live_base

        return live_base.FlagSources(**self.FLAG_PATHS, live_capitalization=self.LIVE_CAPITALIZATION, documents=documents)

    def curated_files(self) -> list:
        return [*self.FLAG_PATHS.values(), *self.LIVE_CAPITALIZATION]


def load(arquivo) -> Cadeia:
    arquivo = Path(arquivo)
    return Cadeia(arquivo=arquivo, raw=json.loads(arquivo.read_text("utf8")))
