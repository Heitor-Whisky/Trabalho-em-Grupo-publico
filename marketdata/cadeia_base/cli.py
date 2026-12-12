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
    from marketdata.cadeia_base import base, camadas, celulas_painel, copiar, formacao, preflight, trava
    return {"preflight": preflight.main, "celulas-painel": celulas_painel.main, "configurar-formacao": formacao.configurar,
            "comparar-formacao": formacao.comparar, "controle-marcas": camadas.controle, "camadas": camadas.main, "configurar-base": base.main,
            "trava": trava.main, "copiar": copiar.main}


def ordem(c, config: Path) -> list:
    """Os comandos da cadeia, na ordem (as etapas da cadeia e os dois comandos do motor entre elas)."""
    step = lambda e: f"python -m marketdata cadeia-base {config.as_posix()} {e}"
    return [step("preflight"), step("celulas-painel"), step("configurar-formacao"),
            f"python -m marketdata formation {(c.FORMATION / 'A/formacao.json').as_posix()}",
            f"python -m marketdata formation {(c.FORMATION / 'B/formacao.json').as_posix()}",
            step("comparar-formacao"), step("controle-marcas"), step("camadas"), step("configurar-base"),
            f"python -m marketdata prepare-estimation {(c.RUN_BASE / 'base.json').as_posix()}",
            step("trava"), step("copiar")]


def adicionar_argumentos(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("config", type=Path, help="a configuração da cadeia (config/cadeia_base/<rótulo>.json)")
    parser.add_argument("etapa", choices=[*ETAPAS, "plano"], help="a etapa a rodar; 'plano' imprime a ordem dos comandos")
    parser.add_argument("--retomar", action="store_true", help="preflight: o staging pode existir (retomada)")
    parser.add_argument("--so-registrar", action="store_true", help="a vigia registra as aberturas fora da declaração sem parar a etapa")


def executar(args) -> int:
    c = load(args.config)
    if args.etapa == "plano":
        print("\n".join(ordem(c, args.config)))
        return 0
    fn = _etapas()[args.etapa]
    with vigiar(c, args.etapa, exigir=not args.so_registrar) as vigia:
        if args.etapa == "preflight":
            fn(c, retomar=args.retomar)
        else:
            fn(c)
    if vigia.fora:
        print(f"aberturas fora da declaração ({len(vigia.fora)}): {sorted(set(vigia.fora))[:10]}")
        if vigia.exigir:  # a parada foi engolida no caminho: a etapa não aprova
            return 1
    return 0
