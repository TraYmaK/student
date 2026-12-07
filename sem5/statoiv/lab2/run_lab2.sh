#!/bin/bash
# Запуск лабораторной №2 в Jupyter.
set -e
cd "$(dirname "$0")"
source "$HOME/venvs/statoiv-lab2/bin/activate"
exec jupyter lab lab2.ipynb
