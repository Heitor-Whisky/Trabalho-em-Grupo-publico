"""Entradas decididas (casos 1 a 3, 4 e 6), por companhia. ult: documento de janela ÚLTIMO, só DFC; pen: documento de janela PENÚLTIMO, todas as demonstrações de fluxo."""
FLOWS = ("DRE", "DFC_MI", "DFC_MD", "DVA", "DRA")
DFC = ("DFC_MI", "DFC_MD")
FINAL = {
    "BR_CVM_005380": dict(nome="Altona", ult=[("72701", "2018-07-27")], pen=[]),
    "BR_CVM_022012": dict(nome="Mills", ult=[("81207", "2019-08-14")], pen=[]),
    "BR_CVM_025704": dict(nome="Boa Safra", ult=[("113253", "2022-08-15")], pen=[]),
    "BR_CVM_025950": dict(nome="Três Tentos", ult=[("111851", "2022-08-11")], pen=[]),
    "BR_CVM_014443": dict(nome="Sabesp", ult=[("124536", "2023-11-09")], pen=[]),
    "BR_CVM_023140": dict(nome="Smiles", ult=[("34321", "2014-10-30")], pen=[]),
    "BR_CVM_025089": dict(nome="Petz", ult=[("102758", "2021-11-08")], pen=[]),
    "BR_CVM_011258": dict(nome="Telebras", ult=[("24826", "2013-08-23")], pen=[]),
    "BR_CVM_020184": dict(nome="CCX", ult=[("15591", "2012-08-13")], pen=["27002"]),
    "BR_CVM_022691": dict(nome="Locamerica", ult=[("65995", "2017-05-25")], pen=["73882"]),
    "BR_CVM_005258": dict(nome="Raia Drogasil", ult=[], pen=["17279", "20228", "22453"]),
    "BR_CVM_025690": dict(nome="Mater Dei", ult=[], pen=["113222", "114849", "119460"]),
    "BR_CVM_026069": dict(nome="Armac", ult=[], pen=["114649"]),
    "BR_CVM_024252": dict(nome="Smiles Fidelidade", ult=[], pen=["73840"]),
    "BR_CVM_011592": dict(nome="Unipar", ult=[], pen=["63891"]),
    "BR_CVM_022780": dict(nome="Unicasa", ult=[], pen=["32655"]),
}
