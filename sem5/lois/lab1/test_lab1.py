#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты для лабораторной работы lab1.py."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import lab1

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "lab1.py"


def run_kb(text: str):
    facts, rules = lab1.parse_knowledge_base(text)
    return lab1.KnowledgeBase(facts, rules).derive()


def degrees(d) -> list:
    return [value for value in d.result.members.values()]


class InferenceTests(unittest.TestCase):
    def test_report_example_1(self):
        text = """A={<x1, 0.7>, <x2, 1>}
B={<y1, 1>, <y3, 0.5>, <y2, 0.4>}
C={<x1, 0.9>, <x2, 0.5>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual([item.result.name for item in result], ["_1", "_2"])
        self.assertEqual(
            str(result[0].result), "{<y1, 1.0>, <y3, 0.5>, <y2, 0.4>}"
        )
        self.assertEqual(
            str(result[1].result), "{<y1, 0.9>, <y3, 0.7>, <y2, 0.6>}"
        )

    def test_report_example_2_chain(self):
        text = """A={<x1, 0.7>, <x2, 0.8>, <x3, 0.2>}
B={<y1, 1>, <y3, 0.5>, <y2, 0.4>}
C={<x1, 0.4>, <x2, 0.1>, <x3, 1>}

A(x)~>B(y)
B(x)~>C(y)
"""
        result = run_kb(text)
        contents = {str(item.result) for item in result}
        expected = {
            "{<y1, 0.8>, <y3, 0.5>, <y2, 0.4>}",
            "{<x1, 0.4>, <x2, 0.1>, <x3, 1.0>}",
            "{<y1, 1.0>, <y3, 1.0>, <y2, 1.0>}",
            "{<x1, 0.4>, <x2, 0.1>, <x3, 0.8>}",
            "{<x1, 1.0>, <x2, 0.7>, <x3, 1.0>}",
            "{<y1, 0.8>, <y3, 0.8>, <y2, 0.8>}",
            "{<x1, 0.8>, <x2, 0.5>, <x3, 0.8>}",
        }
        self.assertEqual(contents, expected)

    def test_control_question_1_normal_both_subnormal_result(self):
        text = """A={<x1, 0.5>, <x2, 1>}
B={<y1, 0.4>, <y2, 1>}
C={<x1, 0.3>, <x2, 0.2>}

A(x)~>B(y)
"""
        result = run_kb(text)
        # result[0] — вывод из A (совпадает с B), result[1] — вывод из C.
        self.assertEqual(max(degrees(result[0])), 1.0)
        # A и B нормальные, A' = C субнормальное.
        self.assertLess(max(degrees(result[1])), 1.0)
        self.assertEqual(
            str(result[1].result), "{<y1, 0.2>, <y2, 0.3>}"
        )

        # Если A' нормальное, то и B' нормальное.
        text2 = """A={<x1, 0.5>, <x2, 1>}
B={<y1, 0.4>, <y2, 1>}
C={<x1, 1>, <x2, 0.2>}

A(x)~>B(y)
"""
        result2 = run_kb(text2)
        self.assertEqual(max(degrees(result2[1])), 1.0)
        self.assertEqual(
            str(result2[1].result), "{<y1, 0.9>, <y2, 1.0>}"
        )

    def test_report_example_subnormal_to_normal(self):
        text = """A={<x1, 0.4>, <x2, 0.2>, <x3, 0.1>}
B={<x1, 0.3>, <x2, 0.4>, <x3, 0.7>}
C={<x1, 0.1>, <x2, 0.9>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(
            str(result[0].result), "{<x1, 0.3>, <x2, 0.4>, <x3, 0.4>}"
        )
        self.assertEqual(
            str(result[1].result), "{<x1, 0.7>, <x2, 0.7>, <x3, 0.7>}"
        )
        self.assertEqual(
            str(result[2].result), "{<x1, 1.0>, <x2, 1.0>, <x3, 1.0>}"
        )
        self.assertLess(max(degrees(result[0])), 1.0)
        self.assertEqual(max(degrees(result[2])), 1.0)

    def test_control_question_2_subnormal_antecedent_normal_result(self):
        text = """A={<x1, 0.4>, <x2, 0.2>, <x3, 0.1>}
B={<y1, 0.5>, <y2, 0.4>, <y3, 0.3>}
C={<x1, 1>, <x2, 0>, <x3, 0>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(
            str(result[0].result), "{<y1, 0.4>, <y2, 0.4>, <y3, 0.3>}"
        )
        self.assertEqual(
            str(result[1].result), "{<y1, 1.0>, <y2, 1.0>, <y3, 0.9>}"
        )
        self.assertEqual(max(degrees(result[1])), 1.0)

    def test_control_question_3_cycle_terminates(self):
        text = """A={<x1, 0.4>, <x2, 0.1>, <x3, 0.4>}
B={<x1, 0>, <x2, 0>, <x3, 0>}
C={<x1, 1>, <x2, 1>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(len(result), 10)
        self.assertEqual(degrees(result[0]), [0.0, 0.0, 0.0])
        self.assertEqual(degrees(result[1]), [0.9, 0.9, 0.9])
        self.assertEqual(degrees(result[-1]), [0.1, 0.1, 0.1])
        self.assertEqual(
            [item.result.members[next(iter(item.result.members))] for item in result],
            [0.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1],
        )

    def test_control_question_4_normal_both(self):
        text = """A={<x1, 1>, <x2, 1>, <x3, 1>}
B={<x1, 1>, <x2, 1>, <x3, 1>}
C={<x1, 1>, <x2, 1>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(
            str(result[0].result), "{<x1, 1.0>, <x2, 1.0>, <x3, 1.0>}"
        )

    def test_control_question_5_normal_antecedent_subnormal_consequent(self):
        text = """A={<x1, 1>, <x2, 1>, <x3, 1>}
B={<x1, 0>, <x2, 0>, <x3, 0>}
C={<x1, 0>, <x2, 0>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(
            str(result[0].result), "{<x1, 0.0>, <x2, 0.0>, <x3, 0.0>}"
        )

    def test_control_question_6_subnormal_antecedent_normal_consequent(self):
        text = """A={<x1, 0>, <x2, 0>, <x3, 0>}
B={<x1, 1>, <x2, 1>, <x3, 1>}
C={<x1, 0>, <x2, 0>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].input_name, "A")
        self.assertEqual(
            str(result[0].result), "{<x1, 0.0>, <x2, 0.0>, <x3, 0.0>}"
        )
        self.assertEqual(result[1].input_name, "B")
        self.assertEqual(
            str(result[1].result), "{<x1, 1.0>, <x2, 1.0>, <x3, 1.0>}"
        )

    def test_rule_applies_to_all_sets_with_same_carrier(self):
        text = """A={<x1, 0.5>}
B={<y1, 0.5>}
C={<x1, 0.9>}
D={<x1, 0.1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        inputs = [item.input_name for item in result]
        self.assertEqual(inputs, ["A", "C", "D"])
        self.assertEqual(len({str(item.result) for item in result}), 3)

    def test_rule_does_not_apply_to_other_carrier(self):
        text = """A={<x1, 0.5>}
B={<y1, 0.5>}
C={<z1, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].input_name, "A")

    def test_self_rule_terminates(self):
        text = """A={<x1, 0.5>, <x2, 0.8>}
A(x)~>A(y)
"""
        result = run_kb(text)
        self.assertEqual(len(result), 1)
        self.assertEqual(str(result[0].result), "{<x1, 0.5>, <x2, 0.8>}")

    def test_mutual_rules_terminate(self):
        text = """A={<x1, 1>}
B={<y1, 1>}
A(x)~>B(y)
B(x)~>A(y)
"""
        result = run_kb(text)
        self.assertEqual(len(result), 2)

    def test_zero_result_is_output(self):
        text = """A={<x1, 1>}
B={<y1, 0>}
A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 0.0>}")

    def test_nested_elements(self):
        text = """A(x)={ <{x1, x2}, 0.5>, <(a, b), 0.7> }
B(y)={ <y1, 0.5>, <y2, 0.8> }
A(x)~>B(y).
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 0.5>, <y2, 0.7>}")

    def test_facts_with_explicit_and_bare_variables(self):
        text = """B(y) = {<y1, 0.3>, <y2, 0.8>}
A(x) = {<x1, 0.5>, <x2, 1>}
A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 0.3>, <y2, 0.8>}")

    def test_rule_before_facts(self):
        text = """A(x)~>B(y).

A={<x1, 0.5>}
B={<y1, 0.5>}
"""
        result = run_kb(text)
        self.assertEqual(len(result), 1)

    def test_duplicate_element_last_value_wins(self):
        text = """A={<x1, 1>, <x1, 0.2>}
B={<y1, 1>}
A(x)~>B(y)
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dup.txt"
            path.write_text(text, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT)],
                input=str(path) + "\n",
                text=True,
                capture_output=True,
                cwd=tmp,
            )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("повторяется", proc.stderr)
        self.assertIn("{<y1, 0.2>}", proc.stdout)

    def test_derived_set_equal_to_fact_is_output(self):
        text = """A={<x1, 0>, <x2, 0>, <x3, 0>}
B={<x1, 1>, <x2, 1>, <x3, 1>}
C={<x1, 0>, <x2, 0>, <x3, 1>}

A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(result[1].input_name, "B")
        self.assertEqual(
            str(result[1].result), "{<x1, 1.0>, <x2, 1.0>, <x3, 1.0>}"
        )

    def test_report_example_3_duplicate_element(self):
        text = """A={<x1, 1>, <x1, 0.2>, <x3, 1>}
B={<y1, 0.3>, <y2, 0.4>, <y3, 1>}
C={<x1, 0.1>, <x3, 0.9>, <x2, 0>}

A(x)~>B(y)
C(x)~>A(y)
"""
        with contextlib.redirect_stderr(io.StringIO()):
            result = run_kb(text)
        self.assertEqual(len(result), 3)
        self.assertEqual(
            str(result[0].result), "{<y1, 0.3>, <y2, 0.4>, <y3, 1.0>}"
        )
        self.assertEqual(
            str(result[1].result), "{<x1, 0.2>, <x3, 0.9>}"
        )
        self.assertEqual(
            str(result[2].result), "{<y1, 0.2>, <y2, 0.3>, <y3, 0.9>}"
        )

    def test_no_spaces_in_input(self):
        text = """A={<x1,0.5>}
B={<y1,0.5>}
A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 0.5>}")

    def test_degree_one_without_fraction(self):
        text = """A={<x1, 1>}
B={<y1, 1>}
A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 1.0>}")

    def test_degree_zero_without_fraction(self):
        text = """A={<x1, 0>}
B={<y1, 0>}
A(x)~>B(y)
"""
        result = run_kb(text)
        self.assertEqual(str(result[0].result), "{<y1, 0.0>}")

    def test_inference_set_limit(self):
        text = """A={<x1, 0.5>}
B={<y1, 0.5>}
A(x)~>B(y)
B(x)~>A(y)
"""
        old = lab1.MAX_DERIVED_SETS
        try:
            lab1.MAX_DERIVED_SETS = 1
            with self.assertRaises(lab1.InferenceError):
                run_kb(text)
        finally:
            lab1.MAX_DERIVED_SETS = old

    def test_inference_application_limit(self):
        text = """A={<x1, 0.5>}
B={<y1, 0.5>}
A(x)~>B(y)
"""
        old = lab1.MAX_RULE_APPLICATIONS
        try:
            lab1.MAX_RULE_APPLICATIONS = 0
            with self.assertRaises(lab1.InferenceError):
                run_kb(text)
        finally:
            lab1.MAX_RULE_APPLICATIONS = old


class ParserErrorTests(unittest.TestCase):
    def assert_parse_error(self, text: str, needle: str):
        with self.assertRaises(lab1.ParseError) as ctx:
            run_kb(text)
        self.assertIn(needle, str(ctx.exception))

    def test_empty_file(self):
        self.assert_parse_error("", "нет фактов")

    def test_only_facts(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nB={<y1, 0.5>}\n", "нет правил"
        )

    def test_junk_line(self):
        self.assert_parse_error("hello\n", "не является")

    def test_degree_above_one(self):
        self.assert_parse_error(
            "A={<x1, 1.2>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "вне диапазона",
        )

    def test_negative_degree(self):
        self.assert_parse_error(
            "A={<x1, -0.1>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "должна быть числом",
        )

    def test_non_numeric_degree(self):
        self.assert_parse_error(
            "A={<x1, abc>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "должна быть числом",
        )

    def test_two_dots_in_degree(self):
        self.assert_parse_error(
            "A={<x1, 0.5.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "некорректное число",
        )

    def test_unclosed_fuzzy_set(self):
        self.assert_parse_error(
            "A={<x1, 0.5>\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "не найдена закрывающая",
        )

    def test_missing_comma_in_pair(self):
        self.assert_parse_error(
            "A={<x1 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "отсутствует запятая",
        )

    def test_trailing_comma_in_pairs(self):
        self.assert_parse_error(
            "A={<x1, 0.5>,}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "запятая не может завершать",
        )

    def test_missing_comma_between_pairs(self):
        self.assert_parse_error(
            "A={<x1, 0.5> <x2, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "ожидалась запятая",
        )

    def test_empty_fuzzy_set(self):
        self.assert_parse_error(
            "A={}\nB={<y1, 0.5>}\nA(x)~>B(y)\n", "не может быть пустым"
        )

    def test_empty_nested_set(self):
        self.assert_parse_error(
            "A={<{}, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "пустое вложенное множество",
        )

    def test_undefined_predicate(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nB={<y1, 0.5>}\nC(x)~>B(y)\n",
            "неопределённый предикат",
        )

    def test_duplicate_fact(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nA={<x2, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "уже определён",
        )

    def test_name_starts_with_underscore(self):
        self.assert_parse_error(
            "_A={<x1, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "ожидалось имя",
        )

    def test_name_starts_with_digit(self):
        self.assert_parse_error(
            "1A={<x1, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "ожидалось имя",
        )

    def test_predicate_with_two_arguments(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nB={<y1, 0.5>}\nA(x,y)~>B(y)\n",
            "закрывающая скобка",
        )

    def test_two_arrows(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y)~>B(y)\n",
            "ровно одна связка",
        )

    def test_extra_after_rule(self):
        self.assert_parse_error(
            "A={<x1, 0.5>}\nB={<y1, 0.5>}\nA(x)~>B(y) extra\n",
            "неожиданные символы",
        )

    def test_extra_after_set(self):
        self.assert_parse_error(
            "A={<x1, 0.5>} extra\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "неожиданные символы после '}'",
        )

    def test_two_equals(self):
        self.assert_parse_error(
            "A={<x1, 0.5>} = extra\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
            "ровно один символ '='",
        )


class CliTests(unittest.TestCase):
    def run_cli(self, cwd: Path, stdin_text: str):
        return subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=stdin_text,
            text=True,
            capture_output=True,
            cwd=str(cwd),
        )

    def make_input(self, directory: Path, name: str = "fuzzy_input.txt") -> Path:
        path = directory / name
        path.write_text(
            "A={<x1, 0.7>, <x2, 1>}\n"
            "B={<y1, 1>, <y3, 0.5>, <y2, 0.4>}\n"
            "C={<x1, 0.9>, <x2, 0.5>}\n\n"
            "A(x)~>B(y)\n",
            encoding="utf-8",
        )
        return path

    def test_success_stdout_and_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            proc = self.run_cli(tmp_path, "fuzzy_input.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("{A, A(x)~>B(y)} |~ _1", proc.stdout)
            self.assertIn("{C, A(x)~>B(y)} |~ _2", proc.stdout)
            result_file = tmp_path / "fuzzy_input_result.txt"
            self.assertTrue(result_file.exists())
            self.assertEqual(result_file.read_text(encoding="utf-8"), proc.stdout)

    def test_missing_file_then_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            proc = self.run_cli(tmp_path, "nope.txt\nfuzzy_input.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("не найден", proc.stderr)
            self.assertIn("_1", proc.stdout)

    def test_empty_line_then_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            proc = self.run_cli(tmp_path, "\nfuzzy_input.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("не может быть пустым", proc.stderr)
            self.assertIn("_1", proc.stdout)

    def test_directory_then_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            proc = self.run_cli(tmp_path, ".\nfuzzy_input.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("каталог", proc.stderr)
            self.assertIn("_1", proc.stdout)

    def test_quit(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(Path(tmp), "q\n")
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")

    def test_eof(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = self.run_cli(Path(tmp), "")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("имя файла не введено", proc.stderr)

    def test_quoted_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            proc = self.run_cli(tmp_path, '"fuzzy_input.txt"\n')
            self.assertEqual(proc.returncode, 0)
            self.assertIn("_1", proc.stdout)

    def test_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            text = (
                "A={<x1, 0.5>}\n"
                "B={<y1, 0.5>}\n"
                "A(x)~>B(y)\n"
            )
            (tmp_path / "bom.txt").write_bytes(
                ("\ufeff" + text).encode("utf-8")
            )
            proc = self.run_cli(tmp_path, "bom.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("_1", proc.stdout)

    def test_cp1251(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            text = (
                "A={<x1, 0.5>}\n"
                "B={<y1, 0.5>}\n"
                "A(x)~>B(y)\n"
            )
            (tmp_path / "cp1251.txt").write_bytes(text.encode("cp1251"))
            proc = self.run_cli(tmp_path, "cp1251.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("_1", proc.stdout)

    def test_crlf(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            text = (
                "A={<x1, 0.5>}\r\n"
                "B={<y1, 0.5>}\r\n"
                "A(x)~>B(y)\r\n"
            )
            (tmp_path / "crlf.txt").write_bytes(text.encode("utf-8"))
            proc = self.run_cli(tmp_path, "crlf.txt\n")
            self.assertEqual(proc.returncode, 0)
            self.assertIn("_1", proc.stdout)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root")
    def test_unreadable_file_then_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            self.make_input(tmp_path)
            bad = tmp_path / "unreadable.txt"
            bad.write_text("A={<x1, 0.5>}\n", encoding="utf-8")
            mode = bad.stat().st_mode
            try:
                os.chmod(bad, 0)
                proc = self.run_cli(tmp_path, "unreadable.txt\nfuzzy_input.txt\n")
            finally:
                os.chmod(bad, mode)
            self.assertEqual(proc.returncode, 0)
            self.assertIn("Ошибка чтения файла", proc.stderr)
            self.assertIn("_1", proc.stdout)

    def test_parse_error_no_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "bad.txt").write_text(
                "A={<x1, 2>}\nB={<y1, 0.5>}\nA(x)~>B(y)\n",
                encoding="utf-8",
            )
            proc = self.run_cli(tmp_path, "bad.txt\n")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("Ошибка разбора", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertEqual(proc.stdout, "")

    def test_output_fallback_when_input_dir_readonly(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as cwd:
            tmp_path = Path(tmp)
            cwd_path = Path(cwd)
            input_path = self.make_input(tmp_path)
            mode = input_path.parent.stat().st_mode
            try:
                os.chmod(input_path.parent, 0o555)
                proc = self.run_cli(cwd_path, str(input_path) + "\n")
            finally:
                os.chmod(input_path.parent, mode)
            self.assertEqual(proc.returncode, 0)
            self.assertTrue((cwd_path / "fuzzy_result.txt").exists())
            self.assertIn("_1", proc.stdout)


class SourceTests(unittest.TestCase):
    def test_no_regex_module(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("import re", source)
        self.assertNotIn("re.compile", source)
        self.assertNotIn("re.search", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
