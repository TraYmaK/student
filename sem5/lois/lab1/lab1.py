#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Лабораторная работа: прямой нечёткий логический вывод.
Вариант 3: граничное произведение + нечёткая импликация Лукасевича.

T(a, b) = max(0, a + b - 1)
I(a, b) = min(1, 1 - a + b)
B'(y)    = max_x T(A'(x), I(A(x), B(y)))

Программа читает имя файла базы знаний из стандартного ввода,
выполняет прямой вывод до замыкания и выводит все полученные
нечёткие множества с указанием использованного факта и правила.
"""

from __future__ import annotations

import math
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Deque, Dict, FrozenSet, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Ошибки
# ---------------------------------------------------------------------------


class LabError(Exception):
    """Базовая ошибка программы."""


class ParseError(LabError):
    """Ошибка разбора входного файла."""

    def __init__(self, message: str, line_no: Optional[int] = None) -> None:
        self.line_no = line_no
        if line_no is not None:
            message = f"строка {line_no}: {message}"
        super().__init__(message)


class InferenceError(LabError):
    """Ошибка при выполнении вывода."""


class UserExit(LabError):
    """Пользователь отказался от ввода имени файла."""


# ---------------------------------------------------------------------------
# Представление элементов нечётких множеств
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Element:
    """
    Элемент нечёткого множества.

    kind = "name"  -> value: str
    kind = "set"   -> value: frozenset[Element]  (неориентированное множество)
    kind = "tuple" -> value: tuple[Element, ...] (ориентированное множество)
    """

    kind: str
    value: object


def format_element(element: Element) -> str:
    """Возвращает элемент в синтаксисе входного языка."""
    if element.kind == "name":
        return str(element.value)
    if element.kind == "set":
        items = sorted((format_element(item) for item in element.value), key=str)
        return "{" + ", ".join(items) + "}"
    if element.kind == "tuple":
        items = [format_element(item) for item in element.value]
        return "(" + ", ".join(items) + ")"
    raise ValueError(f"неизвестный вид элемента: {element.kind!r}")


# ---------------------------------------------------------------------------
# Нечёткое множество
# ---------------------------------------------------------------------------


def normalize_degree(value: float) -> float:
    """Убирает отрицательный ноль и округляет для устойчивого сравнения."""
    rounded = round(value, 10)
    if abs(rounded) < 1e-12:
        return 0.0
    if abs(rounded - 1.0) < 1e-12:
        return 1.0
    return rounded


def format_degree(value: float) -> str:
    """Форматирует степень принадлежности: 1.0, 0.5, 0.123456789."""
    value = normalize_degree(value)
    text = f"{value:.10f}".rstrip("0")
    if text.endswith("."):
        text += "0"
    return text


@dataclass
class FuzzySet:
    name: str
    members: Dict[Element, float]

    @property
    def carrier_key(self) -> FrozenSet[Element]:
        """Носитель множества без учёта порядка элементов."""
        return frozenset(self.members.keys())

    def signature(self) -> FrozenSet[Tuple[Element, float]]:
        """Сигнатура содержимого для проверки дубликатов."""
        return frozenset(
            (element, normalize_degree(degree))
            for element, degree in self.members.items()
        )

    def __str__(self) -> str:
        pairs = ", ".join(
            f"<{format_element(element)}, {format_degree(degree)}>"
            for element, degree in self.members.items()
        )
        return "{" + pairs + "}"


# ---------------------------------------------------------------------------
# Предикаты и правила
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Predicate:
    name: str
    variable: Optional[str] = None

    def __str__(self) -> str:
        if self.variable is None:
            return self.name
        return f"{self.name}({self.variable})"


@dataclass(frozen=True)
class Rule:
    antecedent: Predicate
    consequent: Predicate
    line_no: int

    def __str__(self) -> str:
        return f"{self.antecedent}~>{self.consequent}"


@dataclass
class Fact:
    predicate: Predicate
    fuzzy_set: FuzzySet
    line_no: int


@dataclass(frozen=True)
class Derivation:
    input_name: str
    rule: Rule
    result: FuzzySet


# ---------------------------------------------------------------------------
# Разбор входного файла (без регулярных выражений)
# ---------------------------------------------------------------------------


def _skip_ws(text: str, pos: int) -> int:
    while pos < len(text) and text[pos].isspace():
        pos += 1
    return pos


def _parse_name(text: str, pos: int, line_no: int) -> Tuple[str, int]:
    pos = _skip_ws(text, pos)
    if pos >= len(text) or not text[pos].isalpha():
        raise ParseError("ожидалось имя (буква, затем буквы/цифры)", line_no)

    start = pos
    pos += 1
    while pos < len(text) and (text[pos].isalnum() or text[pos] == "_"):
        pos += 1
    return text[start:pos], pos


def _parse_predicate_text(text: str, line_no: int) -> Predicate:
    source = text.strip()
    if not source:
        raise ParseError("пустое имя нечёткого предиката", line_no)

    pos = 0
    name, pos = _parse_name(source, pos, line_no)
    pos = _skip_ws(source, pos)

    variable: Optional[str] = None
    if pos < len(source) and source[pos] == "(":
        pos += 1
        variable, pos = _parse_name(source, pos, line_no)
        pos = _skip_ws(source, pos)
        if pos >= len(source) or source[pos] != ")":
            raise ParseError("ожидалась закрывающая скобка ')'", line_no)
        pos += 1
        pos = _skip_ws(source, pos)

    if pos != len(source):
        raise ParseError(
            f"неожиданные символы после предиката: {source[pos:]!r}", line_no
        )

    return Predicate(name=name, variable=variable)


def _find_matching(
    text: str, start: int, open_char: str, close_char: str, line_no: int
) -> int:
    """Возвращает позицию закрывающей скобки, парной к text[start]."""
    if start >= len(text) or text[start] != open_char:
        raise ParseError(f"ожидался символ {open_char!r}", line_no)

    depth = 0
    for pos in range(start, len(text)):
        char = text[pos]
        if char == open_char:
            depth += 1
        elif char == close_char:
            depth -= 1
            if depth == 0:
                return pos
            if depth < 0:
                raise ParseError(f"лишняя закрывающая скобка {close_char!r}", line_no)

    raise ParseError(
        f"не найдена закрывающая скобка {close_char!r} для {open_char!r}", line_no
    )


def _split_top_level(text: str, separator: str, line_no: int) -> List[str]:
    """Делит строку по разделителю, не заходя внутрь {} и ()."""
    parts: List[str] = []
    start = 0
    brace_depth = 0
    paren_depth = 0

    for pos, char in enumerate(text):
        if char == "{":
            brace_depth += 1
        elif char == "}":
            brace_depth -= 1
            if brace_depth < 0:
                raise ParseError("лишняя закрывающая фигурная скобка '}'", line_no)
        elif char == "(":
            paren_depth += 1
        elif char == ")":
            paren_depth -= 1
            if paren_depth < 0:
                raise ParseError("лишняя закрывающая круглая скобка ')'", line_no)
        elif char == separator and brace_depth == 0 and paren_depth == 0:
            parts.append(text[start:pos])
            start = pos + 1

    if brace_depth != 0:
        raise ParseError("не закрыта фигурная скобка '{'", line_no)
    if paren_depth != 0:
        raise ParseError("не закрыта круглая скобка '('", line_no)

    parts.append(text[start:])
    return parts


def _parse_element_text(text: str, line_no: int) -> Element:
    source = text.strip()
    if not source:
        raise ParseError("пустой элемент нечёткого множества", line_no)

    if source[0] == "{":
        end = _find_matching(source, 0, "{", "}", line_no)
        if end != len(source) - 1:
            raise ParseError("неожиданные символы после '}'", line_no)
        inner = source[1:end]
        if not inner.strip():
            raise ParseError("пустое вложенное множество", line_no)
        items = [
            _parse_element_text(part, line_no)
            for part in _split_top_level(inner, ",", line_no)
        ]
        return Element("set", frozenset(items))

    if source[0] == "(":
        end = _find_matching(source, 0, "(", ")", line_no)
        if end != len(source) - 1:
            raise ParseError("неожиданные символы после ')'", line_no)
        inner = source[1:end]
        if not inner.strip():
            raise ParseError("пустое вложенное множество", line_no)
        items = tuple(
            _parse_element_text(part, line_no)
            for part in _split_top_level(inner, ",", line_no)
        )
        return Element("tuple", items)

    pos = 0
    name, pos = _parse_name(source, pos, line_no)
    pos = _skip_ws(source, pos)
    if pos != len(source):
        raise ParseError(f"неожиданные символы в элементе: {source[pos:]!r}", line_no)
    return Element("name", name)


def _parse_degree_text(text: str, line_no: int) -> float:
    source = text.strip()
    if not source:
        raise ParseError("пустая степень принадлежности", line_no)

    # Допускаются только цифры и одна десятичная точка.
    if any(char not in "0123456789." for char in source):
        raise ParseError(
            f"степень принадлежности должна быть числом: {source!r}", line_no
        )
    if source.count(".") > 1:
        raise ParseError(f"некорректное число: {source!r}", line_no)

    try:
        value = float(source)
    except ValueError as exc:
        raise ParseError(f"некорректное число: {source!r}", line_no) from exc

    if not math.isfinite(value):
        raise ParseError(f"некорректное число: {source!r}", line_no)
    if value < 0.0 or value > 1.0:
        raise ParseError(
            f"степень принадлежности {source!r} вне диапазона [0, 1]", line_no
        )
    return value


def _parse_fuzzy_set_text(text: str, line_no: int) -> Dict[Element, float]:
    source = text.strip()
    if not source:
        raise ParseError("не задано нечёткое множество", line_no)
    if source[0] != "{":
        raise ParseError("нечёткое множество должно начинаться с '{'", line_no)

    end = _find_matching(source, 0, "{", "}", line_no)
    if end != len(source) - 1:
        raise ParseError("неожиданные символы после '}'", line_no)

    inner = source[1:end]
    if not inner.strip():
        raise ParseError("нечёткое множество не может быть пустым", line_no)

    members: Dict[Element, float] = {}
    pos = 0

    while True:
        pos = _skip_ws(inner, pos)
        if pos >= len(inner):
            break

        if inner[pos] != "<":
            raise ParseError(
                f"ожидалась открывающая угловая скобка '<', найдено {inner[pos]!r}",
                line_no,
            )
        pos += 1

        # Ищем запятую между элементом и степенью принадлежности.
        element_start = pos
        brace_depth = 0
        paren_depth = 0
        while pos < len(inner):
            char = inner[pos]
            if char == "{":
                brace_depth += 1
            elif char == "}":
                brace_depth -= 1
                if brace_depth < 0:
                    raise ParseError("лишняя закрывающая фигурная скобка '}'", line_no)
            elif char == "(":
                paren_depth += 1
            elif char == ")":
                paren_depth -= 1
                if paren_depth < 0:
                    raise ParseError("лишняя закрывающая круглая скобка ')'", line_no)
            elif char == "," and brace_depth == 0 and paren_depth == 0:
                break
            elif char == ">" and brace_depth == 0 and paren_depth == 0:
                raise ParseError(
                    "в паре отсутствует запятая между элементом и степенью", line_no
                )
            pos += 1

        if pos >= len(inner):
            raise ParseError("не закрыта угловая скобка '>'", line_no)
        if brace_depth != 0:
            raise ParseError("не закрыта фигурная скобка '{'", line_no)
        if paren_depth != 0:
            raise ParseError("не закрыта круглая скобка '('", line_no)

        element_text = inner[element_start:pos]
        pos += 1  # запятая

        # Степень принадлежности читается до закрывающей '>'.
        degree_start = pos
        while pos < len(inner) and inner[pos] != ">":
            if inner[pos] == ",":
                raise ParseError(
                    "в паре больше одной запятой между '<' и '>'", line_no
                )
            pos += 1
        if pos >= len(inner):
            raise ParseError("не закрыта угловая скобка '>'", line_no)

        degree_text = inner[degree_start:pos]
        pos += 1  # '>'

        element = _parse_element_text(element_text, line_no)
        degree = _parse_degree_text(degree_text, line_no)

        if element in members:
            print(
                "Предупреждение: элемент "
                f"{format_element(element)} повторяется в множестве; "
                "используется последнее значение.",
                file=sys.stderr,
            )
        members[element] = degree

        pos = _skip_ws(inner, pos)
        if pos >= len(inner):
            break
        if inner[pos] != ",":
            raise ParseError(
                f"ожидалась запятая между парами, найдено {inner[pos]!r}", line_no
            )
        pos += 1
        pos = _skip_ws(inner, pos)
        if pos >= len(inner):
            raise ParseError("запятая не может завершать список пар", line_no)

    return members


def _parse_fact_line(line: str, line_no: int) -> Fact:
    if line.count("=") != 1:
        raise ParseError("в строке факта должен быть ровно один символ '='", line_no)

    left, right = line.split("=", 1)
    predicate = _parse_predicate_text(left, line_no)

    members = _parse_fuzzy_set_text(right, line_no)
    fuzzy_set = FuzzySet(name=predicate.name, members=members)
    return Fact(predicate=predicate, fuzzy_set=fuzzy_set, line_no=line_no)


def _parse_rule_line(line: str, line_no: int) -> Rule:
    source = line.strip()
    if source.endswith("."):
        source = source[:-1].rstrip()

    if source.count("~>") != 1:
        raise ParseError("в правиле должна быть ровно одна связка '~>'", line_no)

    left, right = source.split("~>", 1)
    antecedent = _parse_predicate_text(left, line_no)
    consequent = _parse_predicate_text(right, line_no)
    return Rule(antecedent=antecedent, consequent=consequent, line_no=line_no)


def parse_knowledge_base(text: str) -> Tuple[List[Fact], List[Rule]]:
    facts: List[Fact] = []
    rules: List[Rule] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        if "~>" in line:
            rules.append(_parse_rule_line(line, line_no))
        elif "=" in line:
            facts.append(_parse_fact_line(line, line_no))
        else:
            raise ParseError(
                "строка не является ни фактом (нет '='), ни правилом (нет '~>')",
                line_no,
            )

    if not facts:
        raise ParseError("в базе знаний нет фактов")
    if not rules:
        raise ParseError("в базе знаний нет правил")

    fact_names: Dict[str, Fact] = {}
    for fact in facts:
        name = fact.predicate.name
        if name in fact_names:
            raise ParseError(
                f"факт {name!r} уже определён (см. строку "
                f"{fact_names[name].line_no})",
                fact.line_no,
            )
        fact_names[name] = fact

    for rule in rules:
        for predicate in (rule.antecedent, rule.consequent):
            if predicate.name not in fact_names:
                raise ParseError(
                    f"правило ссылается на неопределённый предикат "
                    f"{predicate.name!r}",
                    rule.line_no,
                )

    return facts, rules


# ---------------------------------------------------------------------------
# Прямой нечёткий вывод
# ---------------------------------------------------------------------------


MAX_DERIVED_SETS = 10_000
MAX_RULE_APPLICATIONS = 100_000


def _apply_rule(
    input_set: FuzzySet,
    antecedent_set: FuzzySet,
    consequent_set: FuzzySet,
) -> Dict[Element, float]:
    """
    Применяет правило A ~> B к входному множеству A'.

    B'(y) = max_x max(0, A'(x) + min(1, 1 - A(x) + B(y)) - 1)
    """
    result: Dict[Element, float] = {}

    for y, b_value in consequent_set.members.items():
        best = 0.0

        for x, a_value in antecedent_set.members.items():
            a_prime = input_set.members[x]

            implication = min(1.0, 1.0 - a_value + b_value)
            implication = max(0.0, implication)

            bounded_product = max(0.0, a_prime + implication - 1.0)
            bounded_product = min(1.0, bounded_product)

            if bounded_product > best:
                best = bounded_product

        result[y] = normalize_degree(best)

    return result


class KnowledgeBase:
    def __init__(self, facts: Sequence[Fact], rules: Sequence[Rule]) -> None:
        self.facts = list(facts)
        self.rules = list(rules)

        self.facts_by_name: Dict[str, FuzzySet] = {
            fact.predicate.name: fact.fuzzy_set for fact in facts
        }
        self.all_sets: List[FuzzySet] = [fact.fuzzy_set for fact in facts]
        self.derived: List[FuzzySet] = []
        self.derived_signatures: set[FrozenSet[Tuple[Element, float]]] = set()

    def derive(self) -> List[Derivation]:
        """
        Выполняет прямой вывод обходом в ширину.

        Каждое множество обрабатывается один раз. Новые множества
        добавляются в очередь и тоже обрабатываются. Это даёт полное
        замыкание базы знаний и исключает бесконечное зацикливание.
        """
        queue: Deque[FuzzySet] = deque(self.all_sets)
        derivations: List[Derivation] = []
        applications = 0

        while queue:
            current = queue.popleft()

            for rule in self.rules:
                antecedent_set = self.facts_by_name[rule.antecedent.name]
                if current.carrier_key != antecedent_set.carrier_key:
                    continue

                applications += 1
                if applications > MAX_RULE_APPLICATIONS:
                    raise InferenceError(
                        "превышен лимит применений правил; "
                        "проверьте базу знаний на зацикливание"
                    )

                consequent_set = self.facts_by_name[rule.consequent.name]
                result_members = _apply_rule(
                    input_set=current,
                    antecedent_set=antecedent_set,
                    consequent_set=consequent_set,
                )

                result_set = FuzzySet(name="", members=result_members)
                signature = result_set.signature()

                # Одинаковые результаты не добавляем повторно, иначе
                # вывод может никогда не закончиться.
                if signature in self.derived_signatures:
                    continue

                result_name = f"_{len(self.derived) + 1}"
                result_set.name = result_name

                self.derived_signatures.add(signature)
                self.derived.append(result_set)
                self.all_sets.append(result_set)
                queue.append(result_set)

                derivations.append(
                    Derivation(
                        input_name=current.name,
                        rule=rule,
                        result=result_set,
                    )
                )

                if len(self.derived) > MAX_DERIVED_SETS:
                    raise InferenceError(
                        "превышен лимит количества выведенных множеств; "
                        "проверьте базу знаний"
                    )

        return derivations


# ---------------------------------------------------------------------------
# Ввод-вывод
# ---------------------------------------------------------------------------


def _read_text_file(path: Path) -> str:
    data = path.read_bytes()
    last_error: Optional[Exception] = None

    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError as exc:
            last_error = exc

    raise LabError(
        f"не удалось прочитать файл {path} ни в UTF-8, ни в CP1251: {last_error}"
    )


def _prompt_and_read_file() -> Tuple[Optional[Path], Optional[str]]:
    prompt = "Введите имя файла базы знаний (q — выход): "

    while True:
        try:
            # Приглашение выводится в stderr, чтобы stdout содержал только
            # результаты работы программы.
            print(prompt, end="", file=sys.stderr, flush=True)
            line = sys.stdin.readline()
            if line == "":
                raise LabError("имя файла не введено")
            raw = line.strip()
        except EOFError as exc:
            raise LabError("имя файла не введено") from exc

        if not raw:
            print("Ошибка: имя файла не может быть пустым.", file=sys.stderr)
            continue

        if raw.lower() in {"q", "quit", "exit", "выход"}:
            raise UserExit()

        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {'"', "'"}:
            raw = raw[1:-1]

        path = Path(raw).expanduser()
        if not path.exists():
            print(
                f"Ошибка: файл {path} не найден. Попробуйте снова.",
                file=sys.stderr,
            )
            continue
        if path.is_dir():
            print(
                f"Ошибка: {path} — это каталог, а не файл. Попробуйте снова.",
                file=sys.stderr,
            )
            continue

        try:
            text = _read_text_file(path)
        except (OSError, LabError) as exc:
            print(f"Ошибка чтения файла: {exc}. Попробуйте снова.", file=sys.stderr)
            continue

        return path, text


def _format_derivation(derivation: Derivation) -> str:
    return (
        f"{{{derivation.input_name}, {derivation.rule}}} "
        f"|~ {derivation.result.name} = {derivation.result}"
    )


def _save_results(input_path: Path, lines: Sequence[str]) -> Optional[Path]:
    targets = [
        input_path.with_name(input_path.stem + "_result.txt"),
        Path.cwd() / "fuzzy_result.txt",
    ]
    content = "\n".join(lines) + "\n"
    last_error: Optional[OSError] = None

    for target in targets:
        try:
            target.write_text(content, encoding="utf-8")
            return target
        except OSError as exc:
            last_error = exc

    print(
        "Предупреждение: не удалось сохранить результаты в файл: "
        f"{last_error}",
        file=sys.stderr,
    )
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    del argv  # имя файла по ТЗ вводится через стандартный ввод

    try:
        input_path, text = _prompt_and_read_file()
    except UserExit:
        return 0
    except LabError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано пользователем.", file=sys.stderr)
        return 130

    if input_path is None or text is None:
        print("Ошибка: имя файла не введено.", file=sys.stderr)
        return 1

    try:
        facts, rules = parse_knowledge_base(text)
        knowledge_base = KnowledgeBase(facts, rules)
        derivations = knowledge_base.derive()

        if derivations:
            lines = [_format_derivation(item) for item in derivations]
        else:
            lines = ["Новых фактов не выведено."]

        for line in lines:
            print(line)

        output_path = _save_results(input_path, lines)
        if output_path is not None:
            print(
                f"Результаты сохранены в файл: {output_path}",
                file=sys.stderr,
            )

        return 0

    except ParseError as exc:
        print(f"Ошибка разбора: {exc}", file=sys.stderr)
        return 1
    except InferenceError as exc:
        print(f"Ошибка вывода: {exc}", file=sys.stderr)
        return 1
    except LabError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nПрервано пользователем.", file=sys.stderr)
        return 130
    except Exception as exc:  # страховка от неожиданных ошибок
        print(f"Непредвиденная ошибка: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
