"""Gera docs/operacao/CLI.md do argparse de marketdata/cli.py, com uma nota em português por comando da pesquisa.

Uso, da raiz: python scripts/gerar_referencia_cli.py            # grava o arquivo
              python scripts/gerar_referencia_cli.py --conferir # sai com erro se o arquivo não for o que o código gera

marketdata/cli.py monta o parser dentro de main(), sem função própria. Por isso o script lê o código-fonte e executa só os comandos de
main() anteriores a parser.parse_args(), que usam apenas argparse e Path: nada do pacote é importado (nem polars, nem duckdb), e a
referência pode ser gerada durante uma rodada. Se main() deixar de ter esse formato, o script para com erro, em vez de gerar menos.
"""
import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "marketdata/cli.py"
TARGET = ROOT / "docs/operacao/CLI.md"

RESEARCH = ["research", "prepare-research", "regenerate-derived", "reintegrate", "audit-gaps", "audit-continuity", "staging-copy", "staging-remove",
            "release-panel", "deliver-panel", "formation", "prepare-estimation", "cadeia-base", "ff3", "quality-gate", "estimate", "conferir", "backup"]
EXTRACTOR = ["consulta", "estudo", "fontes", "atualizar", "extract", "export-snapshot", "reported-query", "reference"]
LOCAL = ["gui", "status", "validate", "rebuild-local", "update", "download-cvm", "download-b3", "build-financials", "build-prices", "build-fundamentals"]
GROUPS = [("Pesquisa, na ordem de uma versão", RESEARCH), ("Extrator", EXTRACTOR), ("Geração local e interface", LOCAL)]

NOTES = {
    "research": "Extração isolada e retomável, com piloto obrigatório: o piloto passa pelo portão antes da etapa completa. Nunca publica a geração ativa. Sai com código 1 se uma partição falhar.",
    "regenerate-derived": "Refaz as camadas analíticas configuradas de cada companhia selecionada a partir dos caches locais, sem download, em saída isolada. `--policy` é a política de comparabilidade, e `--scope-policy`, a de herança do individual. A retomada é por assinatura: código, configurações e entradas. Rodada completa: `executar_limitado.py`, com vigia de memória, e `REGEN_WORKERS=2` nesta máquina ([regras](ORGANIZACAO.md)).",
    "reintegrate": "Reaplica um contrato de dependências versionado a partições analíticas congeladas, sem extrair nem reconstruir trimestres. O JSON declara `source_partitions`, `output`, `contract` e `workers` (1 a 4), com caminhos relativos a ele. É aqui que a soma aceita preenche o TTM ([consistência das séries](../pesquisa/consistencia_das_series.md)).",
    "staging-copy": "Copia as saídas finais de uma rodada de `C:/motor_execucoes` para o projeto e confere cada arquivo por sha256.",
    "staging-remove": "Remove a pasta temporária depois de uma cópia idêntica; recusa junções e registra o que saiu em CSV.",
    "release-panel": "Entrega uma versão do painel largo a partir do painel anterior e das rodadas, com a configuração (`marketdata/services/panel_release.py`). Compara cada coluna das chaves anteriores por companhia e para em mudança sem causa ou em falha na trava de lacunas. Com `quality_gate` na configuração, roda o portão sobre a entrega.",
    "formation": "Monta o painel de formação: datas comuns, instrumento, liquidez e retorno do trimestre seguinte, usando só informação datada até a formação (`marketdata/services/formation_panel.py`).",
    "prepare-estimation": "Prepara a base didática de um painel congelado por uma configuração achatada, sem `extends` (`examples/prepare_didactic_panel_*.json`). Filtra, winsoriza e grava a saída declarada; não escolhe regressoras por significância. Saída existente com outro conteúdo é recusada.",
    "cadeia-base": "A cadeia da base de uma rodada no pacote (`marketdata/cadeia_base`), configurada por um JSON (`config/cadeia_base/<rodada>.json`): preflight, células do painel, formação, camadas, configuração da base, trava, a capitalização nova (quando a configuração traz `capitalizacao_nova`: `configurar-capitalizacao`, as duas `formation`, `conferir-formacao-capitalizacao`, o `prepare-estimation` e `conferir-capitalizacao`), o mercado estendido (quando ela traz `mercado_estendido`: as mesmas cinco etapas, `configurar-mercado`, `conferir-formacao-mercado` e `conferir-mercado`), os retornos novos (quando ela traz `retornos_novos`: `configurar-retornos`, as duas `formation`, `conferir-formacao-retornos`, o `prepare-estimation` e `conferir-retornos`), o momento e os betas pela B3 (quando ela traz `sinais_b3`: `configurar-sinais`, `conferir-formacao-sinais` e `conferir-sinais`, com as mesmas etapas do motor), as decisões da base (quando a configuração liga `decisoes_da_base`: `configurar-decisoes`, o `prepare-estimation` da base com elas e `conferir-decisoes`) e cópia, na ordem de `plano`. Cada etapa declara seus insumos e grava em `<recibos>/aberturas/<etapa>.csv` o que leu; abrir arquivo de dados fora da lista interrompe a etapa, salvo com `--so-registrar`, que só lista. As etapas `formation` e `prepare-estimation` rodam pelos próprios comandos, com a configuração que a cadeia grava.",
    "ff3": "A cadeia da capitalização da FF3 no pacote (`marketdata/ff3`), configurada por um JSON (`config/ff3/<rodada>.json`): a camada de quantidades e as etapas até a capitalização documental, com os scripts do FF3 2.24 sem mudança de cálculo. Cada etapa roda num processo próprio, no interpretador da configuração, e grava em `<saída>/aberturas/<etapa>.csv` o que leu; abrir arquivo fora de `insumos_declarados` interrompe a etapa, salvo com `--so-registrar`. `cadeia` roda todas na ordem (`--desde` retoma), e `conferir` compara cada tabela com a da rodada de referência pelo sha256 de conteúdo do FF3 ([FF3.md](FF3.md)).",
    "quality-gate": "Só confere; nenhum dado muda. Grava `qualidade.json` e as tabelas dos casos em `--saida`. Cada checagem dá `ok`, `alerta` ou `falha`; com `--exigir`, o comando sai com erro numa `falha`.",
    "estudo": "Cria, prepara, estima e lê um estudo sobre um release fixado, com indicadores novos como regressoras e a declaração travada antes do resultado.",
    "atualizar": "A rodada contábil como um comando: prepara insumos e configurações, roda com o vigia de memória e compara com a v17. `capitalizacao` aplica as partes A, B e C da capitalização única com as regras de `versionado/live/capitalizacao` ([ATUALIZACAO.md](ATUALIZACAO.md)).",
    "conferir": "Roda o script de uma conferência no PC com a trava de trabalho pesado (uma conferência por vez, e nunca durante `atualizar rodar`, que pega a mesma trava) e com teto de memória na árvore de processos do script: acima do teto, encerra e sai com código 4; ocupado, sai com código 3, ou espera a vez com `--esperar`. Cada execução vai a `conferencias.jsonl`, com o pico. Nos scripts, `aplicar_contrato`, `tarefa` e `comparar_celulas` de `marketdata/live/conferencia.py` chamam o motor como a rodada, um processo por companhia ([ORGANIZACAO.md](ORGANIZACAO.md)).",
    "backup": "Guarda fora do git, no Google Drive (pasta do app, unidade `G:`), as saídas das rodadas e as fontes, com um índice sha256 por arquivo que entra no git em `versionado/indices_drive/`. `inventario` não segue junção e, com `--repo`, pula o que o git rastreia; `copiar` anda em lotes, recomeça de onde parou, não copia origem que mudou desde o inventário e para (código 3) durante rodada pesada ou com o disco abaixo do piso; `conferir` relê o destino inteiro e sai com código 1 se faltar ou diferir um arquivo. Nada é apagado na origem ([BACKUP_DRIVE.md](BACKUP_DRIVE.md)).",
    "fontes": "Guarda uma safra datada do NEFIN ou do CDI, com sha256. Uma safra existente nunca é sobrescrita. `fontes rad` baixa os documentos de uma lista do RAD da CVM, com retomada ([ATUALIZACAO.md](ATUALIZACAO.md)). Sai com 0 quando nada falta pedir, 1 quando falta rodar de novo, 2 quando a lista não serve e 3 quando parou (recusa, disco ou falhas seguidas).",
    "consulta": "Lê um painel entregue: valor, série, corte, ficha, origem da célula ou dicionário, com `--as-of` sem look-ahead e razões livres. Guia: [CONSULTA.md](CONSULTA.md).",
    "estimate": "Estima uma base congelada em um comando: `grade`, `mesma_amostra` e `analises`, conforme `stages` (`examples/estimate_*.json`). Grava em `<saida>.partial` e publica no fim. Recusa uma pasta de saída que já exista. O `manifest.json` da saída guarda o sha256 da base, da configuração, do código e de cada saída.",
}

HEADER = """# Referência da linha de comando

Gerada por [scripts/gerar_referencia_cli.py](../../scripts/gerar_referencia_cli.py) do `argparse` de `marketdata/cli.py`. Não edite à mão: mude o código ou as notas do script e gere de novo.

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata <comando> [argumentos]
```

## Ambiente

- **Reexecução automática:** {deterministic} rodam sempre com {environment}. Sem essas variáveis, o comando chama a si mesmo com elas, porque a semente de hash não muda com o processo aberto.
- **Demais comandos:** o pacote define `MKL_THREADING_LAYER=sequential` ao ser importado, salvo escolha explícita. As tarefas da interface rodam com o ambiente completo.
- **Saídas:** os comandos da pesquisa escrevem JSON em stdout, e o log vai para stderr e para o arquivo de log.
- **Rodadas pesadas:** [regras de memória](ORGANIZACAO.md) e [roteiro de uma versão](COMO_FAZER_UMA_VERSAO.md).
"""


def parser_from_source(source: str) -> argparse.ArgumentParser:
    """The parser of main(): runs its statements up to parser.parse_args(), in a namespace with only argparse and Path."""
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    body = []
    for node in main.body[1:]:  # the first statement is the docstring
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and getattr(node.value.func, "attr", None) == "parse_args":
            break
        body.append(node)
    else:
        raise SystemExit("main() de marketdata/cli.py sem parser.parse_args(): atualize este script")
    namespace = {"argparse": argparse, "Path": Path}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(CLI), "exec"), namespace)
    return namespace["parser"]


def constant(source: str, name: str):
    """A literal module-level constant of marketdata/cli.py."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == name:
            return ast.literal_eval(node.value)
    raise SystemExit(f"{name} não encontrada em marketdata/cli.py: atualize este script")


def cell(text) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def argument(action: argparse.Action) -> tuple[str, str, str, str]:
    """(argumento, obrigatório, padrão, descrição) of one argparse action."""
    name = f"`<{action.dest}>`" if not action.option_strings else f"`{', '.join(action.option_strings)}`"
    required = "sim" if not action.option_strings or action.required else "não"
    default = action.default
    if isinstance(default, Path):
        default = default.as_posix()
    default = "" if default in (None, False, [], argparse.SUPPRESS) else f"`{default}`"
    details = [action.help or ""]
    if action.choices:
        details.append("Opções: " + ", ".join(f"`{c}`" for c in action.choices) + ".")
    if isinstance(action, argparse._AppendAction):
        details.append("Pode repetir.")
    return name, required, default, cell(" ".join(d for d in details if d))


def command(name: str, parser: argparse.ArgumentParser, summary: str) -> list[str]:
    lines = [f"### `{name}`", "", cell(summary), ""]
    if name in NOTES:
        lines += [NOTES[name], ""]
    rows = [argument(a) for a in parser._actions if not isinstance(a, argparse._HelpAction)]
    if rows:
        lines += ["| Argumento | Obrigatório | Padrão | Descrição |", "|---|---|---|---|"]
        lines += ["| " + " | ".join(r) + " |" for r in rows]
        lines.append("")
    return lines


def render(source: str) -> str:
    parser = parser_from_source(source)
    subparsers = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    summaries = {c.dest: c.help or "" for c in subparsers._choices_actions}
    listed = [n for _, names in GROUPS for n in names]
    if set(listed) != set(subparsers.choices) or len(listed) != len(set(listed)) or set(NOTES) - set(listed):
        raise SystemExit(f"grupos de comandos desatualizados: {sorted(set(listed) ^ set(subparsers.choices))}")
    deterministic = ", ".join(f"`{c}`" for c in sorted(constant(source, "DETERMINISTIC_COMMANDS")))
    environment = ", ".join(f"`{k}={v}`" for k, v in constant(source, "RESEARCH_ENVIRONMENT").items())
    lines = [HEADER.format(deterministic=deterministic, environment=environment)]
    for title, names in GROUPS:
        lines += [f"## {title}", ""]
        for name in names:
            lines += command(name, subparsers.choices[name], summaries[name])
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Gera docs/operacao/CLI.md do argparse de marketdata/cli.py")
    parser.add_argument("--conferir", action="store_true", help="não grava; sai com erro se o arquivo estiver diferente")
    args = parser.parse_args(argv)
    text = render(CLI.read_text(encoding="utf8"))
    if args.conferir:
        current = TARGET.read_text(encoding="utf8") if TARGET.is_file() else ""
        if current != text:
            print("docs/operacao/CLI.md desatualizado: python scripts/gerar_referencia_cli.py")
            return 1
        return 0
    TARGET.write_text(text, encoding="utf8", newline="\n")
    print(f"{TARGET.relative_to(ROOT).as_posix()}: {text.count(chr(10) + '### ')} comandos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
