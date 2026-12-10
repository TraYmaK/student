#!/bin/bash
# Запуск лабораторной №4 в Jupyter.
set -e
cd "$(dirname "$0")"
source "$HOME/venvs/statoiv-lab4/bin/activate"
exec jupyter lab lab4.ipynb
