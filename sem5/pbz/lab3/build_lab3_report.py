#!/usr/bin/env python3
"""Build a LaTeX report from the Lab 3 Cypher sources and saved results."""

from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CREATE_PATH = ROOT / "variant24_create.cypher"
QUERIES_PATH = ROOT / "variant24_queries.cypher"
RESULTS_PATH = ROOT / "query_results.json"
OUTPUT_PATH = ROOT / "lab3_report.tex"

QUERY_COMMENTS = {
    1: (
        "На дату 1 декабря зарегистрированы два документа: внутренний ВН-033 "
        "и исходящий ИСХ-212. Оба созданы 30 ноября, то есть дата регистрации "
        "может отличаться от даты создания."
    ),
    2: (
        "На 2 декабря просрочены два незавершённых поручения: T-001 по ВХ-101 "
        "со сроком 30 ноября и T-004 по ВХ-118 со сроком 1 декабря. Результат "
        "отсортирован по сроку исполнения."
    ),
    3: (
        "В интервал с 3 по 9 декабря попало одно поручение — T-002 по ИСХ-205 "
        "со сроком 5 декабря. Его исполнитель — Анна Петрова, главный "
        "специалист общего отдела."
    ),
    4: (
        "Для исходящего документа ИСХ-205 найдено поручение T-002. Оно имеет "
        "статус «В работе», срок 5 декабря и назначено Анне Петровой Игоревне."
    ),
    5: (
        "От ООО «Вектор» зарегистрированы два входящих документа: ВХ-101 "
        "(2 октября) и ВХ-118 (20 ноября). Запрос учитывает одновременно "
        "корреспондента и тип документа."
    ),
    6: (
        "Условию соответствует один внутренний документ Общего отдела — "
        "ВН-033. Его автором указана Мария Кузнецова."
    ),
    7: (
        "Все шесть документов базы находятся на контроле у Марии Кузнецовой. "
        "Порядок вывода задаётся датой регистрации, а при совпадении дат — "
        "номером документа."
    ),
    8: (
        "Карточка ВХ-118 содержит резолюцию «Представить замечания к проекту». "
        "Её автор — Мария Кузнецова Викторовна, начальник общего отдела."
    ),
    9: (
        "Для T-004 зафиксирован перенос срока с 28 ноября на 1 декабря. "
        "Изменение внесено 25 ноября из-за ожидания дополнительных материалов."
    ),
    10: (
        "Исполнитель поручения T-003 заменён: Елена Орлова — на Анну Петрову. "
        "Связь PREVIOUSLY_ASSIGNED_TO сохраняет прежнего исполнителя в истории."
    ),
}


def statements_from(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    without_comments = "\n".join(
        line for line in source.splitlines()
        if not line.lstrip().startswith("//")
    )
    return [part.strip() for part in without_comments.split(";") if part.strip()]


def escape_tex(value: object) -> str:
    text = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def screenshot_for(number: int) -> str:
    images = sorted((ROOT / "screenshots").glob("*.png"))
    if len(images) < 12:
        raise RuntimeError(f"Ожидалось не менее 12 скриншотов, найдено {len(images)}.")
    if number == 10:
        updated_screenshot = ROOT / "screenshots/Screenshot 2026-12-07 at 05.52.09.png"
        if updated_screenshot.exists():
            return updated_screenshot.name
    return images[number - 1].name


def query_section(item: dict, query: str, index: int) -> str:
    number = item["number"]
    title = item["title"].rstrip(".")
    columns = item["columns"]
    rows = item["rows"]
    colspec = "|" + "|".join("X" for _ in columns) + "|"

    table_lines = [
        r"\begin{center}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{2pt}",
        rf"\begin{{tabularx}}{{\linewidth}}{{{colspec}}}",
        r"\hline",
        " & ".join(
            r"\textbf{" + escape_tex(column).replace(r"\_", r"\_\allowbreak{}") + "}"
            for column in columns
        )
        + r" \\ \hline",
    ]
    for row in rows:
        table_lines.append(
            " & ".join(escape_tex(value) for value in row) + r" \\ \hline"
        )
    table_lines.extend([r"\end{tabularx}", r"\end{center}"])

    screenshot = screenshot_for(number)
    return rf"""
\clearpage
\subsection*{{Запрос {number}}}
\addcontentsline{{toc}}{{subsection}}{{Запрос {number}}}
\noindent\textbf{{Формулировка.}} {escape_tex(title)}.\par
\smallskip
\noindent\textbf{{Шаблон запроса на языке Cypher}}\par
\begin{{Verbatim}}[fontsize=\small,breaklines=true,breakanywhere=true,frame=single]
{query};
\end{{Verbatim}}
\smallskip
\noindent\textbf{{Скриншот запроса и его выполнения}}\par
\begin{{center}}
\includegraphics[width=0.98\linewidth,height=5.2cm,keepaspectratio]{{\detokenize{{screenshots/{screenshot}}}}}
\end{{center}}
\begin{{center}}
\refstepcounter{{figure}}\textbf{{Рис. \thefigure: Запрос {number} и результат его выполнения в Neo4j}}
\end{{center}}
\noindent\textbf{{Полученная выборка}} ({len(rows)} строк):\par
{chr(10).join(table_lines)}
\noindent\textit{{Комментарий.}} {escape_tex(QUERY_COMMENTS[number])}
"""


def main() -> None:
    statements = statements_from(QUERIES_PATH)
    raw_queries = QUERIES_PATH.read_text(encoding="utf-8")
    titles = re.findall(r"^//\s*\d+\.\s*(.+)$", raw_queries, re.MULTILINE)
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    if len(statements) != 10 or len(titles) != 10 or len(results) != 10:
        raise RuntimeError("В отчёте должны быть представлены все 10 запросов.")

    query_parts = [
        query_section(item, statement, index)
        for index, (item, statement) in enumerate(zip(results, statements), 1)
    ]
    query_list = "\n".join(
        r"\item " + escape_tex(item["title"]).rstrip(".") + "."
        for item in results
    )
    creation_script = CREATE_PATH.read_text(encoding="utf-8").strip()
    preamble = r"""\documentclass[a4paper,14pt,oneside]{extarticle}
\usepackage[utf8]{inputenc}
\usepackage[T2A]{fontenc}
\usepackage[english,russian]{babel}
\usepackage[left=3cm,right=1.5cm,top=2cm,bottom=2cm]{geometry}
\usepackage{setspace}
\usepackage{graphicx}
\usepackage{tabularx}
\usepackage{array}
\usepackage{fvextra}
\usepackage[hidelinks]{hyperref}
\setstretch{1.25}
\setlength{\parindent}{1.25cm}
\setlength{\parskip}{0pt}
\setlength{\emergencystretch}{3em}
\addto\captionsrussian{\renewcommand{\contentsname}{Содержание}}
\begin{document}
\selectlanguage{russian}
\pagenumbering{gobble}
\begin{titlepage}
\begin{center}
\textbf{Министерство образования Республики Беларусь}\\
\vspace{0.4cm}
\textbf{Учреждение образования}\\
\textbf{«Белорусский государственный университет}\\
\textbf{информатики и радиоэлектроники»}\\
\vspace{0.4cm}
\textbf{Факультет информационных технологий и управления}\\
\textbf{Кафедра интеллектуальных информационных технологий}\\
\vspace{0.3cm}
\textbf{Дисциплина: Проектирование баз знаний}
\vfill
\textbf{\Large ОТЧЁТ}\\
\vspace{0.4cm}
\textbf{\large по лабораторной работе № 3}\\
\vspace{0.4cm}
\textbf{\large «Графовые СУБД»}\\
\vspace{0.4cm}
\textbf{\large Вариант 24}
\vfill
\begin{flushright}
\begin{minipage}{0.48\textwidth}
Выполнил: Сечейко Н.В.\\
\vspace{0.3cm}
Проверил(а): \underline{\hspace{4cm}}
\end{minipage}
\end{flushright}
\vfill
\textbf{Минск}\\
\textbf{2026}
\end{center}
\end{titlepage}
\clearpage
\pagenumbering{arabic}
\tableofcontents
\newpage
\section{Словесное описание предметной области}
Цель лабораторной работы --- получить практические навыки создания графовой
базы данных и выполнения запросов на языке Cypher с использованием Neo4j.
В качестве предметной области выбрано делопроизводство организации.

База данных моделирует регистрацию документов, их происхождение, резолюции,
поручения, исполнителей, контроль и перенос сроков. Идентификаторы сущностей
хранятся как свойства-ключи вершин. Предметные атрибуты представлены
отдельными вершинами \texttt{Attribute}, соединёнными с сущностями дугами
\texttt{HAS\_ATTRIBUTE}; это соответствует рекомендации методических указаний
явно представлять атрибуты графическими отношениями.

\clearpage
\section{Ход работы}
\subsection{Инициализация}
Работа выполнена в Neo4j 5.26.0 Community Edition, запущенной в Docker.
Neo4j Browser доступен по адресу \texttt{http://localhost:7474}, Bolt ---
\texttt{bolt://localhost:7687}. Сценарий \texttt{run\_lab.py} подключается к
локальному HTTP transactional endpoint, выполняет 64 оператора начального
наполнения, затем десять запросов и сохраняет выборки в
\texttt{query\_results.json}. Запуск из корня репозитория:
\begin{Verbatim}[fontsize=\small]
cd sem5/pbz/lab3
python3 run_lab.py
\end{Verbatim}
Пароль вводится интерактивно и в отчёт не включён.

\subsection{Наполнение базы данных}
После загрузки начальных данных и выполнения запросов граф содержит 108
вершин и 118 ориентированных отношений. Из них 28 — предметные вершины,
80 — вершины атрибутов; 80 связей \texttt{HAS\_ATTRIBUTE} присоединяют значения
к предметным сущностям, остальные 38 связей описывают отношения предметной
области. Запрос 10 сохраняет прежнего исполнителя и меняет назначение, поэтому
в итоговом состоянии присутствует дополнительная связь истории.

\begin{center}
\small
\begin{tabularx}{\linewidth}{|>{\raggedright\arraybackslash}X|>{\raggedright\arraybackslash}X|c|>{\raggedright\arraybackslash}X|}
\hline
\textbf{Метка} & \textbf{Назначение} & \textbf{Количество} & \textbf{Ключ}\\ \hline
\texttt{Department} & Подразделения организации & 3 & \texttt{code}\\ \hline
\texttt{Employee} & Сотрудники и участники делопроизводства & 5 & \texttt{id}\\ \hline
\texttt{ExternalOrg} & Внешние организации-корреспонденты & 2 & \texttt{code}\\ \hline
\texttt{DocumentType} & Входящие, исходящие и внутренние документы & 3 & \texttt{code}\\ \hline
\texttt{Document} & Зарегистрированные документы & 6 & \texttt{number}\\ \hline
\texttt{Task} & Поручения по документам & 6 & \texttt{code}\\ \hline
\texttt{Resolution} & Резолюции руководителя & 2 & \texttt{id}\\ \hline
\texttt{DeadlineChange} & История изменения срока & 1 & \texttt{id}\\ \hline
\texttt{Attribute} & Значения предметных атрибутов & 80 & \texttt{key, value}\\ \hline
\end{tabularx}
\end{center}

\subsection{Состав данных}
Подразделения: Общий отдел, Отдел кадров и Юридический отдел. Сотрудники:
Сергей Иванов, Анна Петрова, Павел Сидоров, Мария Кузнецова и Елена Орлова.
Внешние корреспонденты: ООО «Вектор» и АО «Техносервис». Типы документов:
входящий, исходящий и внутренний.

\begin{center}
\small
\begin{tabularx}{\linewidth}{|l|X|l|l|X|}
\hline
\textbf{Номер} & \textbf{Название документа} & \textbf{Тип} & \textbf{Создан / зарегистрирован} & \textbf{Основные связи}\\ \hline
ВХ-101 & О предоставлении сведений & Входящий & 01.10 / 02.10.2026 & ООО «Вектор», поручение T-001\\ \hline
ИСХ-205 & Ответ на запрос о поставках & Исходящий & 25.11 / 26.11.2026 & АО «Техносервис», поручение T-002\\ \hline
ВН-033 & О проведении инвентаризации & Внутренний & 30.11 / 01.12.2026 & Общий отдел, поручение T-003\\ \hline
ВХ-118 & О согласовании проекта договора & Входящий & 18.11 / 20.11.2026 & ООО «Вектор», T-004, резолюция R-002\\ \hline
ИСХ-212 & Приглашение к переговорам & Исходящий & 30.11 / 01.12.2026 & ООО «Вектор», поручение T-005\\ \hline
ВН-034 & О графике отпусков & Внутренний & 01.12 / 02.12.2026 & Отдел кадров, поручение T-006\\ \hline
\end{tabularx}
\end{center}

\subsection{Сотрудники и поручения}
\begin{center}
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabularx}{\linewidth}{|l|l|X|l|l|}
\hline
\textbf{ID} & \textbf{Сотрудник} & \textbf{Должность} & \textbf{Телефон} & \textbf{Электронная почта}\\ \hline
E01 & Сергей Иванов Петрович & Специалист общего отдела & +7-900-100-01-01 & ivanov@example.org\\ \hline
E02 & Анна Петрова Игоревна & Главный специалист общего отдела & +7-900-100-01-02 & petrova@example.org\\ \hline
E03 & Павел Сидоров Олегович & Юрисконсульт & +7-900-100-01-03 & sidorov@example.org\\ \hline
E04 & Мария Кузнецова Викторовна & Начальник общего отдела & +7-900-100-01-04 & kuznetsova@example.org\\ \hline
E05 & Елена Орлова Сергеевна & Специалист отдела кадров & +7-900-100-01-05 & orlova@example.org\\ \hline
\end{tabularx}
\end{center}

\begin{center}
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabularx}{\linewidth}{|l|X|l|l|X|}
\hline
\textbf{Код} & \textbf{Поручение} & \textbf{Срок} & \textbf{Статус} & \textbf{Исполнитель (исходный)}\\ \hline
T-001 & Подготовить и направить запрошенные сведения & 2026-11-30 & В работе & Сергей Иванов\\ \hline
T-002 & Подготовить ответ о сроках поставки & 2026-12-05 & В работе & Анна Петрова\\ \hline
T-003 & Собрать сведения от подразделений & 2026-12-15 & В работе & Елена Орлова\\ \hline
T-004 & Подготовить замечания к проекту договора & 2026-12-01 & В работе & Павел Сидоров\\ \hline
T-005 & Согласовать дату переговоров & 2026-12-10 & В работе & Сергей Иванов\\ \hline
T-006 & Подготовить проект графика отпусков & 2026-12-20 & В работе & Елена Орлова\\ \hline
\end{tabularx}
\end{center}

Все документы находятся на контроле у Марии Кузнецовой. Резолюция R-001:
«Подготовить сведения и направить ответ»; R-002: «Представить замечания к
проекту». Автор обеих резолюций — Мария Кузнецова. Для T-003 запрос 10
назначает Анну Петрову, сохраняя прежнего исполнителя в истории. Для T-004
срок перенесён с 2026-11-28 на 2026-12-01 из-за ожидания дополнительных
материалов.

\subsection{Типы отношений}
\begin{center}
\small
\begin{tabularx}{\linewidth}{|l|c|X|}
\hline
\textbf{Отношение} & \textbf{Кол-во} & \textbf{Смысл направления дуги}\\ \hline
\texttt{HAS\_ATTRIBUTE} & 80 & Сущность $\rightarrow$ значение атрибута\\ \hline
\texttt{HAS\_TYPE} & 6 & Документ $\rightarrow$ тип документа\\ \hline
\texttt{FROM\_EXTERNAL} & 2 & Документ $\rightarrow$ внешняя организация-отправитель\\ \hline
\texttt{TO\_EXTERNAL} & 2 & Документ $\rightarrow$ внешняя организация-получатель\\ \hline
\texttt{FROM\_DEPARTMENT} & 2 & Документ $\rightarrow$ подразделение-источник\\ \hline
\texttt{CREATED\_BY} & 2 & Документ $\rightarrow$ создавший сотрудник\\ \hline
\texttt{HAS\_TASK} & 6 & Документ $\rightarrow$ поручение\\ \hline
\texttt{ASSIGNED\_TO} & 6 & Поручение $\rightarrow$ назначенный исполнитель\\ \hline
\texttt{CONTROLLED\_BY} & 6 & Документ $\rightarrow$ контролирующий сотрудник\\ \hline
\texttt{HAS\_RESOLUTION} & 2 & Документ $\rightarrow$ резолюция\\ \hline
\texttt{WRITTEN\_BY} & 2 & Резолюция $\rightarrow$ автор\\ \hline
\texttt{HAS\_DEADLINE\_CHANGE} & 1 & Поручение $\rightarrow$ запись изменения срока\\ \hline
\texttt{PREVIOUSLY\_ASSIGNED\_TO} & 1 & Поручение $\rightarrow$ сохранённый прежний исполнитель\\ \hline
\end{tabularx}
\end{center}

\subsection{Графовая визуализация}
На рисунке 1 показан граф предметных сущностей и их связей. Узлы
\texttt{Attribute} намеренно исключены из этой визуализации, чтобы схема
документооборота оставалась читаемой; полный состав БД и свойства видны на
рисунке 2 и в таблицах выше.
\begin{center}
\includegraphics[width=0.98\linewidth,height=8cm,keepaspectratio]{\detokenize{screenshots/Screenshot 2026-12-07 at 06.02.46.png}}
\refstepcounter{figure}\par\smallskip
\textbf{Рис. \thefigure: Основные сущности и связи графа делопроизводства}
\end{center}
\begin{center}
\includegraphics[height=11cm,keepaspectratio]{\detokenize{screenshots/Screenshot 2026-12-07 at 06.04.12.png}}
\refstepcounter{figure}\par\smallskip
\textbf{Рис. \thefigure: Database Information в Neo4j Browser}
\end{center}

Database Information показывает полный граф: 108 вершин и 118 отношений.
Вершины: 28 предметных сущностей и 80 вершин \texttt{Attribute}. В таблице
ключей свойств отображены \texttt{changedOn}, \texttt{code}, \texttt{created},
\texttt{dueDate}, \texttt{email}, \texttt{id}, \texttt{key}, \texttt{name},
\texttt{newDate}, \texttt{number}, \texttt{oldDate}, \texttt{patronymic},
\texttt{phone}, \texttt{position}, \texttt{reason}, \texttt{registered},
\texttt{status}, \texttt{surname}, \texttt{text}, \texttt{title} и
\texttt{value}.

\subsection{Сценарий наполнения базы}
Ниже приведён использованный Cypher-сценарий создания вершин, атрибутов и
отношений. Вершины атрибутов создаются для связей с конкретными сущностями,
поэтому при совпадении значений атрибут может иметь отдельную вершину для
каждой сущности.
\begin{Verbatim}[fontsize=\scriptsize,breaklines=true,breakanywhere=true,frame=single]
@@CREATION_SCRIPT@@
\end{Verbatim}
Даты хранятся строками в ISO-формате \texttt{YYYY-MM-DD}; для этого формата
лексикографическое сравнение соответствует хронологическому.

\subsection{Текст запросов}
Составлен список из десяти запросов возрастающей сложности:
\begin{enumerate}
@@QUERY_LIST@@
\end{enumerate}

\subsection{Результаты выполнения запросов}
"""
    preamble = preamble.replace("@@CREATION_SCRIPT@@", creation_script)
    preamble = preamble.replace("@@QUERY_LIST@@", query_list)
    conclusion = r"""
\clearpage
\section{Вывод}
Выполнена лабораторная работа по изучению графовой СУБД Neo4j. Создана модель
делопроизводства из 108 вершин и 118 ориентированных отношений, в том числе
28 предметных вершин и 80 вершин атрибутов. Выполнены десять Cypher-запросов:
поиск документов по датам и корреспондентам, контроль сроков поручений,
определение исполнителей и контролёров, получение резолюций и истории
переноса срока, а также смена исполнителя с сохранением истории.

Результаты запросов согласуются с сохранённой выборкой
\texttt{query\_results.json}. Операция изменения исполнителя является
изменяющей состояние: при повторном прямом запуске запроса без сброса графа
пара «прежний/новый исполнитель» может отличаться от результата первого
выполнения. Скрипт \texttt{run\_lab.py} перед запуском набора запросов
восстанавливает начальное назначение, после чего выполняет десять запросов
по порядку и сохраняет результаты.
\end{document}
"""

    OUTPUT_PATH.write_text(
        preamble + "\n".join(query_parts) + conclusion,
        encoding="utf-8",
    )
    print(f"Создан исходный файл отчёта: {OUTPUT_PATH.name}")


if __name__ == "__main__":
    main()
