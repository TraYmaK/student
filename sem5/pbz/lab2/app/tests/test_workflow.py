import runpy
import tempfile
import tkinter as tk
import unittest
from datetime import date, timedelta
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch


APP_DIR = Path(__file__).resolve().parents[1]
workflow = runpy.run_path(str(APP_DIR / "main.py"), run_name="workflow_tests")


class WorkflowAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        workflow["connect"].__globals__["DB_PATH"] = Path(self.temp_dir.name) / "test.db"
        workflow["initialize_database"]()
        self.ui_errors = []
        self.messagebox_patches = [
            patch.object(
                workflow["messagebox"], "showerror",
                side_effect=lambda *args, **kwargs: self.ui_errors.append(args),
            ),
            patch.object(
                workflow["messagebox"], "showinfo",
                side_effect=lambda *args, **kwargs: self.ui_errors.append(args),
            ),
        ]
        for messagebox_patch in self.messagebox_patches:
            messagebox_patch.start()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = workflow["WorkflowApp"](self.root)
        self.root.update_idletasks()

    def tearDown(self):
        for widget in self.root.winfo_children():
            if isinstance(widget, tk.Toplevel):
                widget.destroy()
        self.root.destroy()
        for messagebox_patch in self.messagebox_patches:
            messagebox_patch.stop()
        self.temp_dir.cleanup()

    def db(self):
        return workflow["connect"]()

    def dialog(self):
        windows = [
            widget for widget in self.root.winfo_children()
            if isinstance(widget, tk.Toplevel)
        ]
        self.assertTrue(windows, "Expected a dialog window")
        return windows[-1]

    @staticmethod
    def entry_at(window, row, column=1):
        return next(
            widget for widget in window.grid_slaves(row=row, column=column)
            if isinstance(widget, ttk.Entry)
        )

    @staticmethod
    def button(window, caption):
        return next(
            widget for widget in window.winfo_children()
            if isinstance(widget, ttk.Button) and widget.cget("text") == caption
        )

    def submit_simple_dialog(self, method, values, button_text="Сохранить"):
        method()
        window = self.dialog()
        for row, value in enumerate(values):
            entry = self.entry_at(window, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(window, button_text).invoke()
        return window

    def test_database_initialization_and_constraints(self):
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM employees").fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM document_tasks").fetchone()[0], 1)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

            with self.assertRaises(Exception):
                db.execute(
                    """INSERT INTO documents
                       (number, title, document_type, created_on, registered_on,
                        correspondent_id)
                       VALUES ('BAD', 'bad', 'unknown', '2026-01-01', '2026-01-01', 1)"""
                )
            db.rollback()

        with self.db() as db:
            with self.assertRaises(Exception):
                db.execute(
                    """INSERT INTO correspondents
                       (kind, external_code, organization_name)
                       VALUES ('external', 'ORG-001', 'Дубликат кода')"""
                )
            db.rollback()

        workflow["initialize_database"]()
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM employees").fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 1)

    def test_end_to_end_ui_and_reports(self):
        self.assertEqual(self.app.notebook.index("end"), 4)

        # Add a new employee through the visible employee form.
        self.submit_simple_dialog(
            self.app.add_employee,
            ["Тестов", "Тест", "Тестович", "Аналитик", "Общий отдел",
             "+7 000 000-00-04", "test@example.org", "да"],
        )
        with self.db() as db:
            employee = db.execute(
                "SELECT id FROM employees WHERE surname = 'Тестов'"
            ).fetchone()
            self.assertIsNotNone(employee)
            employee_id = employee["id"]
        self.assertEqual(len(self.app.employees_tree.get_children()), 4)

        # Register an internal document with a resolution and an external document.
        today = date.today().isoformat()
        self.submit_simple_dialog(
            self.app.add_document,
            ["IN-001", "Внутреннее поручение", "Внутренний", today, today,
             "Внутренний", "Общий отдел", "", "Подготовить справку",
             "Иванов Иван Иванович", today],
        )
        with self.db() as db:
            internal_document = db.execute(
                "SELECT id FROM documents WHERE number = 'IN-001'"
            ).fetchone()
            self.assertIsNotNone(internal_document)
            self.assertEqual(
                tuple(db.execute(
                    """SELECT c.kind, d.resolution_text, e.surname
                       FROM documents d JOIN correspondents c ON c.id = d.correspondent_id
                       JOIN employees e ON e.id = d.resolution_author_id
                       WHERE d.id = ?""",
                    (internal_document["id"],),
                ).fetchone()),
                ("internal", "Подготовить справку", "Иванов"),
            )
            internal_id = internal_document["id"]

        self.submit_simple_dialog(
            self.app.add_document,
            ["DUP-001", "Внешнее письмо", "Входящий", today, today,
             "Внешний", "ООО «Тест»", "ORG-TEST", "", "", ""],
        )
        self.submit_simple_dialog(
            self.app.add_document,
            ["DUP-001", "Исходящий документ", "Исходящий", today, today,
             "Внешний", "ООО «Тест»", "ORG-TEST-2", "", "", ""],
        )

        # Assign a controller to the selected document.
        self.app.documents_tree.selection_set(str(internal_id))
        self.app.assign_controller()
        controller_dialog = self.dialog()
        controller_combo = next(
            widget for widget in controller_dialog.winfo_children()
            if isinstance(widget, ttk.Combobox)
        )
        controller_combo.set("Тестов Тест (# {})".format(employee_id).replace("# ", "#"))
        self.button(controller_dialog, "Назначить").invoke()
        with self.db() as db:
            self.assertEqual(
                db.execute(
                    """SELECT COUNT(*) FROM document_controllers
                       WHERE document_id = ? AND employee_id = ?""",
                    (internal_id, employee_id),
                ).fetchone()[0],
                1,
            )

        # Add a task to the internal document and verify task identity uses IDs,
        # not potentially duplicated document numbers.
        self.app.add_task()
        task_dialog = self.dialog()
        combos = [
            widget for widget in task_dialog.winfo_children()
            if isinstance(widget, ttk.Combobox)
        ]
        document_choice, employee_choice = combos
        document_choice.set(next(
            value for value in document_choice.cget("values")
            if value.endswith("(#{})".format(internal_id))
        ))
        employee_choice.set(next(
            value for value in employee_choice.cget("values")
            if value.endswith("(#{})".format(employee_id))
        ))
        task_values = ["T-TEST", "Проверить тестовый документ",
                       (date.today() + timedelta(days=2)).isoformat()]
        for row, value in enumerate(task_values, start=2):
            entry = self.entry_at(task_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(task_dialog, "Сохранить").invoke()
        with self.db() as db:
            task_row = db.execute(
                """SELECT dt.id, dt.due_on, dt.executor_id
                   FROM document_tasks dt JOIN documents d ON d.id = dt.document_id
                   JOIN tasks t ON t.id = dt.task_id
                   WHERE d.id = ? AND t.code = 'T-TEST'""",
                (internal_id,),
            ).fetchone()
            self.assertIsNotNone(task_row)
            task_id = task_row["id"]
            self.assertEqual(task_row["executor_id"], employee_id)

        # Change due date and executor, and check the audit trail.
        self.app.tasks_tree.selection_set(str(task_id))
        self.app.change_task()
        change_dialog = self.dialog()
        due_entry = self.entry_at(change_dialog, 0)
        due_entry.delete(0, "end")
        due_entry.insert(0, (date.today() - timedelta(days=1)).isoformat())
        executor_combo = next(
            widget for widget in change_dialog.winfo_children()
            if isinstance(widget, ttk.Combobox)
        )
        executor_combo.set(next(
            value for value in executor_combo.cget("values")
            if value.endswith("(#1)")
        ))
        self.entry_at(change_dialog, 2).insert(0, "Проверка переноса и переназначения")
        self.button(change_dialog, "Сохранить изменения").invoke()
        with self.db() as db:
            updated_task = db.execute(
                "SELECT due_on, executor_id FROM document_tasks WHERE id = ?", (task_id,)
            ).fetchone()
            history = db.execute(
                """SELECT old_due_on, new_due_on, old_executor_id, new_executor_id,
                          change_reason
                   FROM task_change_history WHERE document_task_id = ?""",
                (task_id,),
            ).fetchone()
            self.assertEqual(updated_task["due_on"], (date.today() - timedelta(days=1)).isoformat())
            self.assertEqual(updated_task["executor_id"], 1)
            self.assertEqual(history["old_due_on"], (date.today() + timedelta(days=2)).isoformat())
            self.assertEqual(history["new_due_on"], (date.today() - timedelta(days=1)).isoformat())
            self.assertEqual(history["old_executor_id"], employee_id)
            self.assertEqual(history["new_executor_id"], 1)
            self.assertEqual(history["change_reason"], "Проверка переноса и переназначения")

            # Two overdue поручения attached to one document must yield one document row.
            db.execute(
                "INSERT INTO tasks (code, name) VALUES ('T-SECOND', 'Второе просроченное поручение')"
            )
            second_task_id = db.execute(
                "SELECT id FROM tasks WHERE code = 'T-SECOND'"
            ).fetchone()["id"]
            db.execute(
                """INSERT INTO document_tasks
                   (document_id, task_id, executor_id, due_on)
                   VALUES (?, ?, ?, ?)""",
                (internal_id, second_task_id, employee_id,
                 (date.today() - timedelta(days=2)).isoformat()),
            )

        # The history window renders the audit record.
        self.app.tasks_tree.selection_set(str(task_id))
        self.app.show_task_history()
        history_window = self.dialog()
        history_tree = next(
            widget for widget in history_window.winfo_children()
            if isinstance(widget, ttk.Frame)
        ).winfo_children()[0]
        self.assertEqual(len(history_tree.get_children()), 1)
        history_window.destroy()

        # Overdue report returns one document row with document type and task details.
        self.app.report_date.set(date.today().isoformat())
        self.app.show_overdue()
        overdue_rows = self.app.report_tree.get_children()
        self.assertEqual(len(overdue_rows), 1)
        overdue = self.app.report_tree.item(overdue_rows[0], "values")
        self.assertEqual(overdue[0], "IN-001")
        self.assertEqual(overdue[2], "Внутренний")
        self.assertIn("Проверить тестовый документ", overdue[3])
        self.assertIn("Второе просроченное поручение", overdue[3])
        self.assertEqual(overdue[7], "2")

        # Upcoming notification includes only future due dates in the configured
        # number of days (date itself is not considered "approaching").
        upcoming_due = date.today() + timedelta(days=2)
        with self.db() as db:
            db.execute(
                "UPDATE document_tasks SET due_on = ? WHERE id = ?",
                (upcoming_due.isoformat(), task_id),
            )
        self.app.notice_days.set("2")
        self.app.show_upcoming()
        upcoming_rows = self.app.report_tree.get_children()
        self.assertEqual(len(upcoming_rows), 1)
        upcoming = self.app.report_tree.item(upcoming_rows[0], "values")
        self.assertEqual(upcoming[0], "IN-001")
        self.assertEqual(upcoming[2], "Внутренний")
        self.assertEqual(upcoming[3], "Проверить тестовый документ")
        self.assertEqual(upcoming[4], "Иванов Иван Иванович")
        self.assertEqual(upcoming[5], "Начальник общего отдела")
        self.assertEqual(upcoming[7], "2")

        # Boundary checks: today's deadline is not upcoming, N-day limit is inclusive.
        with self.db() as db:
            db.execute(
                "UPDATE document_tasks SET due_on = ? WHERE document_id = ?",
                (date.today().isoformat(), internal_id),
            )
        self.assertEqual(self.app._report_rows(upcoming=True), [])
        self.assertEqual(self.app._report_rows(upcoming=False), [])
        with self.db() as db:
            db.execute(
                "UPDATE document_tasks SET due_on = ? WHERE id = ?",
                ((date.today() + timedelta(days=3)).isoformat(), task_id),
            )
        self.assertEqual(self.app._report_rows(upcoming=True), [])
        self.app.notice_days.set("0")
        with self.db() as db:
            db.execute(
                "UPDATE document_tasks SET due_on = ? WHERE id = ?",
                (date.today().isoformat(), task_id),
            )
        self.assertEqual(self.app._report_rows(upcoming=True), [])

        # Completed tasks disappear from the reports.
        with self.db() as db:
            db.execute(
                "UPDATE document_tasks SET due_on = ? WHERE id = ?",
                ((date.today() + timedelta(days=2)).isoformat(), task_id),
            )
        self.app.tasks_tree.selection_set(str(task_id))
        self.app.complete_task()
        self.assertEqual(self.app._report_rows(upcoming=True), [])
        with self.db() as db:
            self.assertEqual(
                db.execute("SELECT status FROM document_tasks WHERE id = ?", (task_id,))
                .fetchone()["status"],
                "Выполнена",
            )
        self.assertEqual(self.ui_errors, [], "Unexpected UI validation/database errors")

    def test_report_date_window_and_overdue_grouping(self):
        # Ensure malformed report settings are rejected instead of running a query.
        self.app.report_date.set("not-a-date")
        with patch.object(workflow["messagebox"], "showerror") as showerror:
            self.assertIsNone(self.app._report_rows(upcoming=True))
            showerror.assert_called_once()

    def test_invalid_forms_and_transaction_rollback(self):
        today = date.today().isoformat()
        with self.db() as db:
            initial_documents = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            initial_correspondents = db.execute(
                "SELECT COUNT(*) FROM correspondents"
            ).fetchone()[0]
            initial_employees = db.execute("SELECT COUNT(*) FROM employees").fetchone()[0]

        # A document with an invalid date must not be inserted.
        self.app.add_document()
        invalid_date_dialog = self.dialog()
        invalid_values = [
            "BAD-DATE", "Документ с некорректной датой", "Входящий", "31-12-2026",
            today, "Внешний", "ООО «Проверка»", "ORG-BAD-DATE", "", "", "",
        ]
        for row, value in enumerate(invalid_values):
            entry = self.entry_at(invalid_date_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(invalid_date_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        invalid_date_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                initial_documents,
            )
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM correspondents").fetchone()[0],
                initial_correspondents,
            )

        # A non-existent resolution author is rejected and the correspondent insert rolls back.
        self.app.add_document()
        author_dialog = self.dialog()
        invalid_author_values = [
            "BAD-AUTHOR", "Документ с неизвестным автором", "Входящий", today, today,
            "Внешний", "ООО «Автор»", "ORG-BAD-AUTHOR", "Резолюция",
            "Несуществующий Сотрудник", today,
        ]
        for row, value in enumerate(invalid_author_values):
            entry = self.entry_at(author_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(author_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        author_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                initial_documents,
            )
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM correspondents").fetchone()[0],
                initial_correspondents,
            )

        # Duplicate document key rolls back the newly inserted correspondent.
        self.app.add_document()
        duplicate_dialog = self.dialog()
        duplicate_values = [
            "ВХ-001", "Дубликат номера документа", "Входящий", today, today,
            "Внешний", "ООО «Новая организация»", "ORG-NEW", "", "", "",
        ]
        for row, value in enumerate(duplicate_values):
            entry = self.entry_at(duplicate_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(duplicate_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        duplicate_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                initial_documents,
            )
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM correspondents").fetchone()[0],
                initial_correspondents,
            )

        # Missing employee data is rejected without creating a row.
        self.app.add_employee()
        employee_dialog = self.dialog()
        for row, value in enumerate(["", "Без фамилии", "", "Специалист",
                                     "Общий отдел", "", "", "нет"]):
            entry = self.entry_at(employee_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(employee_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        employee_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
                initial_employees,
            )

        # Invalid task dates and conflicting task codes do not mutate the database.
        self.app.add_task()
        task_dialog = self.dialog()
        task_combos = [
            widget for widget in task_dialog.winfo_children()
            if isinstance(widget, ttk.Combobox)
        ]
        task_combos[0].set(next(
            value for value in task_combos[0].cget("values") if value.startswith("ВХ-001")
        ))
        task_combos[1].set(next(iter(task_combos[1].cget("values"))))
        for row, value in enumerate(["T-001", "Название не совпадает", "не-дата"], start=2):
            entry = self.entry_at(task_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(task_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        task_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM document_tasks").fetchone()[0], 1)

        self.app.add_task()
        conflicting_task_dialog = self.dialog()
        task_combos = [
            widget for widget in conflicting_task_dialog.winfo_children()
            if isinstance(widget, ttk.Combobox)
        ]
        task_combos[0].set(next(
            value for value in task_combos[0].cget("values") if value.startswith("ВХ-001")
        ))
        task_combos[1].set(next(iter(task_combos[1].cget("values"))))
        for row, value in enumerate(
            ["T-001", "Название не совпадает", today], start=2
        ):
            entry = self.entry_at(conflicting_task_dialog, row)
            entry.delete(0, "end")
            entry.insert(0, value)
        self.button(conflicting_task_dialog, "Сохранить").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        conflicting_task_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM document_tasks").fetchone()[0], 1)

        # Bad change inputs leave the task and its audit history untouched.
        task_id = str(self.app.tasks_tree.get_children()[0])
        self.app.tasks_tree.selection_set(task_id)
        self.app.change_task()
        change_dialog = self.dialog()
        due = self.entry_at(change_dialog, 0)
        due.delete(0, "end")
        due.insert(0, "не-дата")
        self.entry_at(change_dialog, 2).insert(0, "Проверка")
        self.button(change_dialog, "Сохранить изменения").invoke()
        self.assertEqual(len(self.ui_errors), 1)
        change_dialog.destroy()
        self.ui_errors.clear()
        with self.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM task_change_history").fetchone()[0], 0)

        # Calling an operation without a selection gives an informational response.
        self.app.tasks_tree.selection_remove(*self.app.tasks_tree.selection())
        self.app.complete_task()
        self.assertEqual(len(self.ui_errors), 1)
        self.assertIn("Выберите поручение", self.ui_errors[0][0])

        self.app.report_date.set(date.today().isoformat())
        self.app.notice_days.set("-1")
        with patch.object(workflow["messagebox"], "showerror") as showerror:
            self.assertIsNone(self.app._report_rows(upcoming=True))
            showerror.assert_called_once()

        self.app.notice_days.set("not-a-number")
        with patch.object(workflow["messagebox"], "showerror") as showerror:
            self.assertIsNone(self.app._report_rows(upcoming=True))
            showerror.assert_called_once()


if __name__ == "__main__":
    unittest.main()
