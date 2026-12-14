"""Lançador para o conferir: roda o script dado com python -I (os zips do RAD são dados baixados). Uso: e5a_isolado.py <script> [args...]"""
import subprocess, sys
sys.exit(subprocess.run([sys.executable, '-I', *sys.argv[1:]]).returncode)
