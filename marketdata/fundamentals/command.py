"""The `consulta` command: the read layer from the terminal, in the same words as the Python API.

    python -m marketdata consulta valor PETR4 roe_total_ttm --as-of 2024-06-30
    python -m marketdata consulta serie VALE3 revenue_ttm ebitda_margin --inicio 2020-01-01
    python -m marketdata consulta corte roe_total_ttm "ebit_ttm / assets" --as-of 2024-06-30 --max-idade 200 --saida corte.csv
    python -m marketdata consulta ficha WEGE3
    python -m marketdata consulta origem PETR4 2023-12-31 revenue_ttm
    python -m marketdata consulta dicionario divida liquida ebitda
    python -m marketdata consulta multiplos 2024-06-30 --saida multiplos.csv
    python -m marketdata consulta planilha WEGE3 --saida wege.xlsx

A flag that does not apply to the kind of query is an error: ignoring it would answer another question.
"""
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.fundamentals.reader import Fundamentals, text_lists
from marketdata.fundamentals.release import QueryError

KINDS = ("valor", "serie", "corte", "ficha", "origem", "dicionario", "multiplos", "planilha")
ALLOWED = {"valor": {"as_of", "referencia"}, "serie": {"as_of", "inicio", "fim", "saida"}, "corte": {"as_of", "referencia", "max_idade", "saida"}, "ficha": {"as_of", "saida"}, "origem": {"saida"}, "dicionario": {"saida", "limite"}, "multiplos": {"saida"}, "planilha": {"as_of", "saida"}}
TERMS = {"valor": (2, 2, "empresa e variável"), "serie": (2, None, "empresa e variáveis"), "corte": (1, None, "variáveis"), "ficha": (1, 1, "empresa"), "origem": (3, 3, "empresa, referência e variável"), "dicionario": (1, None, "palavras"), "multiplos": (1, 1, "data de formação"), "planilha": (1, 1, "empresa")}
FLAGS = {"as_of": "--as-of", "referencia": "--referencia", "inicio": "--inicio", "fim": "--fim", "max_idade": "--max-idade", "saida": "--saida", "limite": "--limite"}


def add_arguments(parser):
    parser.add_argument("tipo", choices=KINDS)
    parser.add_argument("termos", nargs="+", help="empresa e variáveis, conforme o tipo")
    parser.add_argument("--release", default="v17", help="v17 (âncora) ou latest")
    parser.add_argument("--as-of", dest="as_of", help="só o que era conhecido nesta data")
    parser.add_argument("--referencia", help="data de referência do demonstrativo")
    parser.add_argument("--inicio")
    parser.add_argument("--fim")
    parser.add_argument("--max-idade", dest="max_idade", type=int, help="no corte, descarta demonstrativos mais velhos que isso, em dias")
    parser.add_argument("--limite", type=int, help="no dicionário, quantas linhas mostrar; o padrão é 30")
    parser.add_argument("--saida", type=Path, help="grava CSV em vez de imprimir")


def study_arguments(parser):
    parser.add_argument("acao", choices=("novo", "preparar", "estimar", "ler", "comparar"))
    parser.add_argument("alvo", nargs="+", help="nome do estudo, em novo; pasta do estudo, nas outras; em comparar, duas ou três pastas de resultado, da mais antiga à mais nova")
    parser.add_argument("--amostra", help="em comparar, a amostra lida nas pastas; o padrão é desde_2012")


def update_arguments(parser):
    parser.add_argument("acao", choices=("preparar", "rodar", "comparar", "reescrita", "atribuir", "publicar", "mercado", "base", "capitalizacao", "fre-capital", "ebitda-divulgado", "versao"))
    parser.add_argument("rotulo", help="nome da rodada, como 20261116")
    parser.add_argument("--a-partir", dest="a_partir", help="rodada anterior: reaproveita as companhias sem mudança, e em reescrita e atribuir é a rodada de referência")
    parser.add_argument("--ate", help="em preparar, tira os documentos entregues depois desta data")
    parser.add_argument("--regra", type=Path, action="append", help="em publicar, um arquivo de mudança de regra (marketdata/live/rules.py): aceita as mudanças que a regra cobre em todas as companhias; repita para mais de uma; em atribuir, cada regra nova desde a rodada anterior")
    parser.add_argument("--textos", type=Path, help="em publicar, o arquivo dos textos novos do dicionário (versionado/live/dicionario_base/<arquivo>.json, bloco painel): troca o texto de variáveis que o dicionário já tem")
    parser.add_argument("--dicionario", type=Path, help="em preparar, o dicionário da etapa current no lugar do v10d da v17; a rodada é inteira")
    parser.add_argument("--quebras-receita", dest="quebras_receita", action="store_true", help="em preparar, põe nos contratos a trava das quebras de apresentação da receita (5a): o TTM somado que cruza uma quebra usa a rota do acumulado, marcada, ou fica vazio")
    parser.add_argument("--contratos-v17", dest="contratos_v17", action="store_true", help="em preparar sem --quebras-receita, confirma os contratos da v17: as regras de contrato registradas em versionado/live (companhia-veículo, identidade do lucro, conflito de rotas) ficam desligadas; sem esta opção nem --quebras-receita, o preparo para")
    parser.add_argument("--versoes-fora", dest="versoes_fora", action="store_true", help="em preparar, tira das entradas as versões de versionado/live/versoes_fora.json (primeira versão com erro provado, trocada pela reapresentação)")
    parser.add_argument("--juiz-ebitda", dest="juiz_ebitda", type=Path, help="em preparar, o catálogo do EBITDA divulgado (atualizar ebitda-divulgado) que o juiz entre a D&A da DVA "
                        "e a da DFC e o último recurso leem; pede --dicionario com disclosed_ebitda_judge ou disclosed_ebitda_last_resort ligado, e a rodada é inteira")
    parser.add_argument("--versao1", action="store_true", help="em preparar com --a-partir, soma às entradas da rodada anterior a versão 1 e as intermediárias do RAD dos documentos reapresentados (A2, marketdata/live/versao1.py)")
    parser.add_argument("--safra-guardada", dest="safra_guardada", action="append", help="em preparar --versao1, pasta de safra cujos arquivos trazem versões guardadas entregues depois da v17; repita para mais de uma")
    parser.add_argument("--safra", help="em preparar, pasta de uma safra datada: soma os documentos novos às entradas da rodada de --a-partir")
    parser.add_argument("--piloto", action="store_true", help="em rodar e comparar, só as companhias do piloto")
    parser.add_argument("--destacado", action="store_true", help="em rodar, entrega a rodada a uma tarefa que sobrevive ao fim da sessão")
    parser.add_argument("--anterior", default="latest", help="em publicar, o release sobre o qual a rodada é publicada: v17 ou um release vivo; em mercado e base, o release vivo copiado; padrão, o mais recente; "
                        "em capitalizacao, o parquet da tabela vigente: liga o mês novo (os meses até o último mês completo ficam congelados e só entram os posteriores da "
                        "linha-base nova, --base-capitalizacao); sem ele, a reprodução de 03/12/2026")
    parser.add_argument("--so-montar", dest="so_montar", action="store_true", help="em publicar, mercado e base, monta e confere na pasta da rodada, sem copiar para data/live nem registrar")
    parser.add_argument("--mercado", help="em mercado, a pasta com mercado.json: o release novo tem os arquivos do release --anterior e os símbolos da leitura desta pasta")
    parser.add_argument("--base", help="em base, a pasta da base viva (saída do prepare-estimation, dentro do projeto): o release novo tem os arquivos do release --anterior e as linhas "
                        "auditadas da base como linhas de formação (múltiplos)")
    parser.add_argument("--cadeia", type=Path, help="em base, a configuração da cadeia que montou a base (config/cadeia_base/<rótulo>.json): entra no método da versão; sem ela, "
                        "o método da base é desconhecido e a versão sobe o X")
    parser.add_argument("--reclassificar", action="store_true", help="em versao (rótulo todas), dá às releases do catálogo as versões do registro curado versionado/live/versoes_base.json")
    parser.add_argument("--marcar", action="store_true", help="em versao, cria a tag git base-X.Y (ou base-X.Y-painel) no commit registrado da release; recusa checkout com mudança local")
    cap = "em capitalizacao, "
    parser.add_argument("--base-capitalizacao", dest="base_capitalizacao", type=Path, help=cap + "o parquet da capitalização sobre o qual A, B e C são aplicados (obrigatório)")
    parser.add_argument("--regras", type=Path, help=cap + "a pasta com regras.json e conferidos.json, como versionado/live/capitalizacao (obrigatório)")
    parser.add_argument("--esperado", type=Path, help=cap + "as contagens esperadas, como versionado/live/capitalizacao/esperado/<safra>.json; contagem diferente para (obrigatório na reprodução; "
                        "não se aplica com --anterior)")
    parser.add_argument("--saida", type=Path, help=cap + "a pasta das saídas; existente, só é aceita com saídas iguais (obrigatório); em fre-capital, a pasta nova "
                        "dos pacotes do FRE (fora do projeto; existente, é recusada); em atribuir, a pasta das tabelas (padrão, atribuicao_<anterior> na pasta da rodada)")
    parser.add_argument("--revisao", type=Path, help=cap + "a revisão com os vereditos erro_provado da parte A; padrão, a de 03/12/2026 (revisao_36.csv)")
    parser.add_argument("--fre", type=Path, action="append", help=cap + "uma pasta com fre_capital_lido.csv e fre_capital_documentos.csv, na ordem da união; padrão, o lote do 7d e o complemento de 03/12/2026")
    parser.add_argument("--eventos", type=Path, help=cap + "a pasta com eventos_acoes.parquet e emissores.parquet da B3; padrão, a de 26/11/2026")
    parser.add_argument("--extremos", type=Path, help=cap + "casos_extremos.csv da parte C (capital e patrimônio das linhas com razão acima de 100); padrão, o de 03/12/2026")
    parser.add_argument("--log-auditoria", dest="log_auditoria", type=Path, help=cap + "o log da auditoria de 28/11/2026, que entra no log da marca; padrão, o da auditoria")
    parser.add_argument("--log-anterior", dest="log_anterior", type=Path, action="append", help=cap + "um log já lido pela marca, listado em logs_marca.json antes do novo; padrão, Bloco 8, auditoria e capitalização única")
    parser.add_argument("--mes-cobertura", dest="mes_cobertura", action="append", help=cap + "o mês da formação (AAAA-MM) da trava de cobertura (obrigatório; repetível)")
    parser.add_argument("--ultimo-mes-congelado", dest="ultimo_mes_congelado", help=cap + "com --anterior, o último mês (AAAA-MM) que fica igual à tabela vigente; tem de ser completo; "
                        "padrão, o último mês completo da vigente (o preço é do último pregão do mês)")
    parser.add_argument("--fre-capital", dest="fre_capital", type=Path, help=cap + "com --anterior, a pasta do FRE baixada por atualizar fre-capital (com fre_baixados.json, "
                        "de 2010 ao ano da última data, baixada depois dela): o capital social da parte C nas linhas novas")
    parser.add_argument("--patrimonio", help=cap + "com --anterior, o release (nome ou pasta com release.json) do patrimônio líquido da parte C nas linhas novas, "
                        "com a data de conhecimento até a data da linha")
    parser.add_argument("--sem-teste-c", dest="sem_teste_c", action="store_true", default=None, help=cap + "com --anterior, roda sem a parte C nas linhas novas; "
                        "o manifest registra")
    parser.add_argument("--base-inteira", dest="base_inteira", action="store_true", default=None, help=cap + "sem --anterior, aplica o erro provado, a "
                        "estrutura, B e C a todos os meses da linha-base nova do FF3 (--base-capitalizacao), sem congelar nada (decisão de 07/12/2026); "
                        "C pede --fre-capital e --patrimonio, ou --sem-teste-c")
    parser.add_argument("--comparar", type=Path, help=cap + "com --base-inteira, a tabela vigente: diferencas_vigente.csv lista o que a base inteira muda")
    parser.add_argument("--cotahist", type=Path, nargs="+", help=cap + "com --base-inteira, o parquet (ou os parquets) das cotações diárias do mercado à "
                        "vista da B3 (COTAHIST) que cobrem todos os meses da tabela e os onze anteriores à primeira linha (a de 2010-01 olha 2009; "
                        "decisão de 10/12/2026): a liquidez da classe (versionado/live/capitalizacao/liquidez_classe.json, decisão de 08/12/2026)")
    parser.add_argument("--sem-liquidez-classe", dest="sem_liquidez_classe", action="store_true", default=None, help=cap + "com --base-inteira, roda sem a "
                        "regra da liquidez da classe; o manifest registra")


    ebitda = "em ebitda-divulgado, "
    parser.add_argument("--coleta", type=Path, help=ebitda + "a coleta no contrato de FORMATO_COLETA.md da 6a, como coleta_final/coleta.csv (obrigatório)")
    parser.add_argument("--documentos", type=Path, help=ebitda + "documentos_candidatos.csv, com a data de entrega de cada documento no RAD (obrigatório)")
    parser.add_argument("--pdfs", type=Path, help=ebitda + "a pasta dos PDFs baixados, procurados pelo sha256 da coleta (obrigatório; dados não confiáveis, só lidos como bytes)")
    parser.add_argument("--revisado-em", dest="revisado_em", help=ebitda + "a data (AAAA-MM-DD) em que a coleta foi fechada (obrigatório)")
    parser.add_argument("--exercicio-nao-civil", dest="exercicio_nao_civil", type=Path, help=ebitda + "um CSV com company_id das companhias cujo exercício não é civil: "
                        "as linhas delas ficam fora, com a causa")


def source_arguments(parser):
    parser.add_argument("fonte", choices=("nefin", "cdi", "cvm", "cotahist", "b3", "yahoo", "rad"), help="rad: os documentos de uma lista, do RAD da CVM (--lista e --saida); cotahist: a safra do COTAHIST a partir dos ZIPs baixados no navegador (--zips); cvm: os ZIPs de DFP e ITR deste ano e dos seis anteriores, o cadastro e o FCA, numa safra datada em data/raw/safras; "
                        "b3: o COTAHIST do ano e os eventos B3 dos emissores das séries da formação v17; yahoo: o gráfico diário dos símbolos do Yahoo da formação v17")
    parser.add_argument("--fim", type=date.fromisoformat, help="em yahoo, o último pregão pedido (AAAA-MM-DD); padrão, o último pregão da safra mais recente do COTAHIST")
    parser.add_argument("--zips", type=Path, help="em cotahist, a pasta com os COTAHIST_A<ano>.ZIP baixados no navegador")
    parser.add_argument("--lista", type=Path, help="em rad, o CSV com o número sequencial de cada documento (coluna id_rad, doc_id, document_id, documento, sequencia ou sequence; ou só os números, sem cabeçalho)")
    parser.add_argument("--saida", type=Path, help="em rad, a pasta que recebe os pacotes e o registro.csv; a mesma pasta retoma de onde parou")
    parser.add_argument("--mais", action="append", metavar="SIMBOLO", help="em yahoo, um símbolo além dos da formação v17, como o código novo de uma companhia (RAIZ55.SA); só fica guardado na safra. Pode repetir")
    parser.add_argument("--aceitar-faltas", action="store_true", help="em yahoo, publica a safra mesmo com pedidos que falharam ou sem o último pregão, com a lista no manifesto")


def _check(args) -> None:
    extra = [flag for name, flag in FLAGS.items() if getattr(args, name) is not None and name not in ALLOWED[args.tipo]]
    if extra:
        raise QueryError(f"{', '.join(extra)} não se aplica a consulta {args.tipo}")
    low, high, what = TERMS[args.tipo]
    if len(args.termos) < low or (high and len(args.termos) > high):
        raise QueryError(f"consulta {args.tipo} pede {what}")


def _table(frame: pl.DataFrame, output) -> None:
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        text_lists(frame).write_csv(output)
        print(json.dumps({"linhas": frame.height, "saida": str(output)}, ensure_ascii=False))
        return
    with pl.Config(tbl_rows=60, tbl_cols=14, tbl_width_chars=170, fmt_str_lengths=44, tbl_formatting="ASCII_MARKDOWN", fmt_float="full"):
        print(frame)


def run(args) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _check(args)
    f = Fundamentals(args.release)
    terms = args.termos
    if args.tipo == "valor":
        print(json.dumps(asdict(f.value(terms[0], terms[1], reference=args.referencia, as_of=args.as_of)), ensure_ascii=False, indent=1, default=str))
    elif args.tipo == "serie":
        _table(f.series(terms[0], terms[1:], start=args.inicio, end=args.fim, as_of=args.as_of).data, args.saida)
    elif args.tipo == "corte":
        _table(f.cross_section(terms, reference=args.referencia, as_of=args.as_of, max_age_days=args.max_idade).data, args.saida)
    elif args.tipo == "ficha":
        sheet = f.company_sheet(terms[0], as_of=args.as_of)
        print(json.dumps({"identidade": sheet.identity, "cobertura": sheet.coverage, "release": sheet.release, "as_of": sheet.as_of}, ensure_ascii=False, indent=1))
        _table(sheet.indicators, args.saida)
    elif args.tipo == "planilha":
        from marketdata.fundamentals.workbook import company_workbook

        if args.saida is None:
            raise QueryError("consulta planilha pede --saida")
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_bytes(company_workbook(f, terms[0], args.as_of))
        print(json.dumps({"saida": str(args.saida)}, ensure_ascii=False))
    elif args.tipo == "multiplos":
        _table(f.multiples(terms[0]).data, args.saida)
    elif args.tipo == "origem":
        _table(f.provenance(terms[0], terms[1], terms[2]).data, args.saida)
    else:
        found = f.search_dictionary(" ".join(terms), 30 if args.limite is None else args.limite)
        _table(found.data, args.saida)
        if found.total > found.data.height:
            print(f"{found.data.height} de {found.total} variáveis; use --limite para ver mais", file=sys.stderr)
