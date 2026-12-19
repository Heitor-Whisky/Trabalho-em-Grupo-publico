"""``python -m marketdata cadeia-base <configuração> <etapa>``: uma etapa da cadeia da base, com a vigia dos insumos declarados.

Cada etapa roda num processo próprio, na ordem de ``ORDEM`` (``plano`` imprime os comandos): as etapas pesadas do motor (formação e preparo) são os
comandos de sempre, ``formation`` e ``prepare-estimation``, sobre as configurações que a cadeia gravou. Uma etapa reprovada para com código
diferente de zero; a seguinte confere o recibo da anterior e não anda sem ele.
"""
import argparse
from pathlib import Path

from marketdata.cadeia_base.config import load
from marketdata.cadeia_base.insumos import ETAPAS, vigiar


def _etapas():
    from marketdata.cadeia_base import base, camadas, celulas_painel, copiar, decisoes, formacao, preflight, recalcular_marcas, recontar_cenarios, trava
    return {"preflight": preflight.main, "celulas-painel": celulas_painel.main, "configurar-formacao": formacao.configurar,
            "comparar-formacao": formacao.comparar, "controle-marcas": camadas.controle, "camadas": camadas.main, "configurar-base": base.main,
            "recontar-cenarios": recontar_cenarios.main, "recalcular-marcas": recalcular_marcas.main, "trava": trava.main, "configurar-decisoes": decisoes.configurar,
            "conferir-decisoes": decisoes.conferir, "copiar": copiar.main}


def ordem(c, config: Path) -> list:
    """Os comandos da cadeia, na ordem (as etapas da cadeia e os comandos do motor entre elas). Com ``decisoes_da_base``, entre a trava e a cópia vêm as
    etapas das decisões (marketdata/cadeia_base/decisoes.py) e o preparo da base com elas."""
    from marketdata.cadeia_base import decisoes
    step = lambda e: f"python -m marketdata cadeia-base {config.as_posix()} {e}"
    return [step("preflight"), step("celulas-painel"), step("configurar-formacao"),
            f"python -m marketdata formation {(c.FORMATION / 'A/formacao.json').as_posix()}",
            f"python -m marketdata formation {(c.FORMATION / 'B/formacao.json').as_posix()}",
            step("comparar-formacao"), step("controle-marcas"), step("camadas"), step("configurar-base"),
            f"python -m marketdata prepare-estimation {(c.RUN_BASE / 'base.json').as_posix()}",
            step("recontar-cenarios") + " --lado a", step("recontar-cenarios") + " --lado b", step("recalcular-marcas"), step("trava"),
            *([step("configurar-decisoes"), f"python -m marketdata prepare-estimation {(decisoes.folder(c) / 'base.json').as_posix()}", step("conferir-decisoes")]
              if decisoes.ligadas(c) else []),
            step("copiar")]


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("config", type=Path, help="a configuração da cadeia (config/cadeia_base/<rótulo>.json)")
    parser.add_argument("etapa", choices=[*ETAPAS, "plano"], help="a etapa a rodar; 'plano' imprime a ordem dos comandos")
    parser.add_argument("--retomar", action="store_true", help="preflight: o staging pode existir (retomada)")
    parser.add_argument("--so-registrar", action="store_true", help="a vigia registra as aberturas fora da declaração sem parar a etapa")
    parser.add_argument("--lado", choices=["a", "b"], help="recontar-cenarios: o lado (a = base anterior, b = base nova)")
    parser.add_argument("--variante", choices=["aceitar", "recusar"], help="trava: variante de controle da linha que só muda de elegibilidade")
    parser.add_argument("--sem-motivos-proprios", action="store_true", help="trava: variante de controle sem os motivos próprios dos cenários")
    parser.add_argument("--sem-trilha", action="store_true", help="trava: variante de controle sem o nome de regra pela trilha")
    parser.add_argument("--so-conferir-trava", nargs="?", const="", help="copiar: só o portão da trava (opcional: outro resumo, para controle)")


def executar(args) -> int:
    c = load(args.config)
    if args.etapa == "plano":
        print("\n".join(ordem(c, args.config)))
        return 0
    fn = _etapas()[args.etapa]
    registro = None
    if args.etapa == "recontar-cenarios":
        if not args.lado:
            raise SystemExit("recontar-cenarios pede --lado a ou --lado b")
        registro = f"recontar-cenarios-{args.lado}"  # um registro da vigia por lado: a cópia exige os dois
    with vigiar(c, args.etapa, exigir=not args.so_registrar, registro=registro) as vigia:
        if args.etapa == "preflight":
            fn(c, retomar=args.retomar)
        elif args.etapa == "recontar-cenarios":
            fn(c, args.lado)
        elif args.etapa == "trava":
            fn(c, variante=args.variante, motivos_proprios=False if args.sem_motivos_proprios else None, nome_pela_trilha=False if args.sem_trilha else None)
        elif args.etapa == "copiar":
            fn(c, so_conferir_trava=args.so_conferir_trava)
        else:
            fn(c)
    if vigia.fora:
        print(f"aberturas fora da declaração ({len(vigia.fora)}): {sorted(set(vigia.fora))[:10]}")
        if vigia.exigir:  # a parada foi engolida no caminho: a etapa não aprova
            return 1
    return 0
