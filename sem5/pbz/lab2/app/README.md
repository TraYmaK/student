# Лабораторная работа № 2 — вариант 24

Локальное приложение делопроизводства на Python, Tkinter и SQLite.

## Запуск на macOS

Системный `/usr/bin/python3` на некоторых версиях macOS поставляется с Tk 8.5.
Эта старая версия может открыть пустое окно приложения. Используйте Homebrew Python
с поддержкой Tk:

```bash
brew install python-tk@3.12
cd /Users/jamesmaxwell/student/sem5/pbz/lab2/app
/opt/homebrew/bin/python3.12 main.py
```

Для проверки версии Tk:

```bash
/opt/homebrew/bin/python3.12 -c 'import tkinter; print(tkinter.TkVersion)'
```

Требуется Tk 8.6 или новее. Приложение выдаёт понятную ошибку вместо пустого окна,
если запущено на более старой версии.

При первом запуске создаётся `document_workflow.db` с демонстрационными данными.

## Автоматические тесты

```bash
/opt/homebrew/bin/python3.12 -m unittest discover -s tests -v
```
