#!/bin/bash
b() { "C:/Users/hcarr/anaconda3/envs/P314/python.exe" -I e4_baixar.py "$@" 2>&1 | grep -v "Syntax\|xref"; }
b ativo_zero 146004 147918 148369 147824
