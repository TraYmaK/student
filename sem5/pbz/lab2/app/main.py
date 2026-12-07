"""Локальное приложение общего отдела для лабораторной работы № 2 (вариант 24)."""

import sqlite3
import sys
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk


APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "document_workflow.db"
SCHEMA_PATH = APP_DIR / "schema.sql"
DATE_FORMAT = "%Y-%m-%d"


def connect():
    """Открывает соединение с включённой проверкой внешних ключей."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    """Создаёт схему и небольшой демонстрационный набор данных при первом запуске."""
    with connect() as db:
        db.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        employee_count = db.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        if employee_count:
            return

        db.executemany(
            """INSERT INTO employees
               (surname, first_name, patronymic, position, department, phone, email,
                is_controller)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                ("Иванов", "Иван", "Иванович", "Начальник общего отдела",
                 "Общий отдел", "+7 900 000-00-01", "ivanov@example.org", 1),
                ("Петрова", "Анна", "Сергеевна", "Специалист",
                 "Общий отдел", "+7 900 000-00-02", "petrova@example.org", 0),
                ("Сидоров", "Павел", "Олегович", "Юрист",
                 "Юридический отдел", "+7 900 000-00-03", "sidorov@example.org", 0),
            ],
        )
        author_id = db.execute(
            "SELECT id FROM employees WHERE surname = 'Иванов'"
        ).fetchone()["id"]
        executor_id = db.execute(
            "SELECT id FROM employees WHERE surname = 'Петрова'"
        ).fetchone()["id"]
        db.execute(
            """INSERT INTO correspondents
               (kind, external_code, organization_name)
               VALUES ('external', 'ORG-001', 'ООО «Ромашка»')"""
        )
        correspondent_id = db.execute(
            "SELECT id FROM correspondents WHERE external_code = 'ORG-001'"
        ).fetchone()["id"]
        db.execute(
            """INSERT INTO documents
               (number, title, document_type, created_on, registered_on,
                correspondent_id, resolution_text, resolution_author_id, resolution_on)
               VALUES ('ВХ-001', 'О предоставлении сведений', 'Входящий',
                       date('now'), date('now'), ?, 'Подготовить ответ', ?, date('now'))""",
            (correspondent_id, author_id),
        )
        document_id = db.execute(
            "SELECT id FROM documents WHERE number = 'ВХ-001'"
        ).fetchone()["id"]
        db.execute(
            "INSERT INTO document_controllers (document_id, employee_id) VALUES (?, ?)",
            (document_id, author_id),
        )
        db.execute(
            "INSERT INTO tasks (code, name) VALUES ('T-001', 'Подготовить ответ')"
        )
        task_id = db.execute(
            "SELECT id FROM tasks WHERE code = 'T-001'"
        ).fetchone()["id"]
        due_date = (date.today() + timedelta(days=5)).strftime(DATE_FORMAT)
        db.execute(
            """INSERT INTO document_tasks
               (document_id, task_id, executor_id, due_on)
               VALUES (?, ?, ?, ?)""",
            (document_id, task_id, executor_id, due_date),
        )


def employee_label(row):
    return "{} {} {}".format(
        row["surname"], row["first_name"], row["patronymic"]
    ).strip()


class WorkflowApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Делопроизводство — вариант 24")
        self.root.geometry("1120x700")
        self.root.configure(background="#f4f6fa")
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TFrame", background="#f4f6fa")
        style.configure("TLabel", background="#f4f6fa", foreground="#1f2937")
        style.configure(
            "TButton", padding=(10, 6), background="#e5eaf2", foreground="#1f2937"
        )
        style.map("TButton", background=[("active", "#d4ddea")])
        style.configure("TNotebook", background="#e8edf5", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(12, 7), background="#e8edf5")
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#ffffff"), ("active", "#dce4ef")],
        )
        style.configure(
            "Treeview",
            background="#ffffff",
            fieldbackground="#ffffff",
            foreground="#1f2937",
            rowheight=27,
        )
        style.configure(
            "Treeview.Heading",
            background="#e8edf5",
            foreground="#1f2937",
            font=("", 10, "bold"),
        )
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.documents_tab = ttk.Frame(self.notebook, padding=10)
        self.tasks_tab = ttk.Frame(self.notebook, padding=10)
        self.employees_tab = ttk.Frame(self.notebook, padding=10)
        self.reports_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(self.documents_tab, text="Документы")
        self.notebook.add(self.tasks_tab, text="Поручения")
        self.notebook.add(self.employees_tab, text="Сотрудники")
        self.notebook.add(self.reports_tab, text="Отчёты")

        self._build_documents_tab()
        self._build_tasks_tab()
        self._build_employees_tab()
        self._build_reports_tab()
        self.refresh_all()

    def _tree(self, parent, columns, headings, widths=None):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(8, 0))
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=14)
        for index, (column, heading) in enumerate(zip(columns, headings)):
            tree.heading(column, text=heading)
            tree.column(column, width=(widths[index] if widths else 130), anchor="w")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    def _build_documents_tab(self):
        toolbar = ttk.Frame(self.documents_tab)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Зарегистрировать документ",
                   command=self.add_document).pack(side="left")
        ttk.Button(toolbar, text="Назначить контролёра",
                   command=self.assign_controller).pack(side="left", padx=8)
        self.documents_tree = self._tree(
            self.documents_tab,
            ("number", "title", "kind", "created", "registered", "correspondent"),
            ("Номер", "Название", "Тип", "Создан", "Зарегистрирован", "Корреспондент"),
            (105, 290, 115, 100, 120, 230),
        )

    def _build_tasks_tab(self):
        toolbar = ttk.Frame(self.tasks_tab)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Добавить поручение",
                   command=self.add_task).pack(side="left")
        ttk.Button(toolbar, text="Перенести срок",
                   command=self.change_task).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Изменить исполнителя",
                   command=self.change_task).pack(side="left")
        ttk.Button(toolbar, text="Отметить выполненным",
                   command=self.complete_task).pack(side="left", padx=8)
        ttk.Button(toolbar, text="История изменений",
                   command=self.show_task_history).pack(side="left")
        self.tasks_tree = self._tree(
            self.tasks_tab,
            ("document", "document_title", "task", "executor", "due", "status"),
            ("Документ", "Название документа", "Поручение", "Исполнитель", "Срок", "Статус"),
            (100, 250, 210, 170, 105, 115),
        )
        ttk.Label(
            self.tasks_tab,
            text="Перенос срока и смена исполнителя сохраняются в истории изменений.",
        ).pack(anchor="w", pady=6)

    def _build_employees_tab(self):
        toolbar = ttk.Frame(self.employees_tab)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Добавить сотрудника",
                   command=self.add_employee).pack(side="left")
        self.employees_tree = self._tree(
            self.employees_tab,
            ("name", "position", "department", "phone", "email", "controller"),
            ("ФИО", "Должность", "Подразделение", "Телефон", "Электронная почта",
             "Контролёр"),
            (200, 190, 160, 140, 230, 90),
        )

    def _build_reports_tab(self):
        controls = ttk.Frame(self.reports_tab)
        controls.pack(fill="x")
        ttk.Label(controls, text="Дата отчёта (ГГГГ-ММ-ДД):").pack(side="left")
        self.report_date = tk.StringVar(value=date.today().strftime(DATE_FORMAT))
        ttk.Entry(controls, textvariable=self.report_date, width=14).pack(
            side="left", padx=6
        )
        ttk.Button(controls, text="Просроченные",
                   command=self.show_overdue).pack(side="left", padx=4)
        ttk.Label(controls, text="Окно уведомления, дней:").pack(side="left", padx=(18, 4))
        self.notice_days = tk.StringVar(value="7")
        ttk.Entry(controls, textvariable=self.notice_days, width=5).pack(side="left")
        ttk.Button(controls, text="Приближающиеся сроки",
                   command=self.show_upcoming).pack(side="left", padx=8)
        self.report_tree = self._tree(
            self.reports_tab,
            ("document", "title", "type", "task", "executor", "position", "due", "days"),
            ("Номер", "Название документа", "Тип", "Задача", "Исполнитель",
             "Должность", "Срок", "Дней до/после срока"),
            (100, 210, 105, 170, 150, 150, 100, 125),
        )
        ttk.Label(
            self.reports_tab,
            text=("Просрочено: срок раньше даты отчёта. Уведомления: срок от даты "
                  "отчёта до конца заданного числа дней, включая границы."),
            wraplength=950,
        ).pack(anchor="w", pady=8)

    def refresh_all(self):
        self.refresh_documents()
        self.refresh_tasks()
        self.refresh_employees()

    @staticmethod
    def clear_tree(tree):
        tree.delete(*tree.get_children())

    def refresh_documents(self):
        self.clear_tree(self.documents_tree)
        with connect() as db:
            rows = db.execute(
                """SELECT d.id, d.number, d.title, d.document_type, d.created_on,
                          d.registered_on,
                          CASE c.kind WHEN 'internal' THEN c.internal_name
                              ELSE c.organization_name END AS correspondent
                   FROM documents d JOIN correspondents c ON c.id = d.correspondent_id
                   ORDER BY d.registered_on DESC, d.number"""
            ).fetchall()
        for row in rows:
            self.documents_tree.insert(
                "", "end", iid=str(row["id"]), values=tuple(row)[1:]
            )

    def refresh_tasks(self):
        self.clear_tree(self.tasks_tree)
        with connect() as db:
            rows = db.execute(
                """SELECT dt.id, d.number, d.title, t.name,
                          e.surname || ' ' || e.first_name || ' ' || e.patronymic,
                          dt.due_on, dt.status
                   FROM document_tasks dt
                   JOIN documents d ON d.id = dt.document_id
                   JOIN tasks t ON t.id = dt.task_id
                   JOIN employees e ON e.id = dt.executor_id
                   ORDER BY dt.due_on, d.number"""
            ).fetchall()
        for row in rows:
            self.tasks_tree.insert("", "end", iid=str(row["id"]), values=tuple(row)[1:])

    def refresh_employees(self):
        self.clear_tree(self.employees_tree)
        with connect() as db:
            rows = db.execute("SELECT * FROM employees ORDER BY surname, first_name").fetchall()
        for row in rows:
            self.employees_tree.insert(
                "", "end",
                values=(employee_label(row), row["position"], row["department"],
                        row["phone"], row["email"],
                        "Да" if row["is_controller"] else "Нет"),
            )

    def _dialog(self, title, fields, on_save):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.transient(self.root)
        window.grab_set()
        variables = {}
        for row, (key, label, initial) in enumerate(fields):
            ttk.Label(window, text=label).grid(
                row=row, column=0, sticky="w", padx=10, pady=5
            )
            variable = tk.StringVar(value=initial)
            variables[key] = variable
            ttk.Entry(window, textvariable=variable, width=48).grid(
                row=row, column=1, padx=10, pady=5
            )

        def save():
            values = {key: value.get().strip() for key, value in variables.items()}
            try:
                on_save(values)
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Не удалось сохранить", str(error), parent=window)
                return
            window.destroy()
            self.refresh_all()

        ttk.Button(window, text="Сохранить", command=save).grid(
            row=len(fields), column=1, sticky="e", padx=10, pady=12
        )
        window.bind("<Return>", lambda _event: save())

    def add_employee(self):
        fields = [
            ("surname", "Фамилия", ""),
            ("first_name", "Имя", ""),
            ("patronymic", "Отчество", ""),
            ("position", "Должность", ""),
            ("department", "Подразделение", "Общий отдел"),
            ("phone", "Телефон", ""),
            ("email", "Электронная почта", ""),
            ("controller", "Контролёр (да/нет)", "нет"),
        ]

        def save(data):
            if not all(data[key] for key in ("surname", "first_name", "position")):
                raise ValueError("Укажите фамилию, имя и должность.")
            is_controller = int(data["controller"].lower() in ("да", "yes", "1"))
            with connect() as db:
                db.execute(
                    """INSERT INTO employees
                       (surname, first_name, patronymic, position, department,
                        phone, email, is_controller)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (data["surname"], data["first_name"], data["patronymic"],
                     data["position"], data["department"], data["phone"],
                     data["email"], is_controller),
                )

        self._dialog("Новый сотрудник", fields, save)

    def add_document(self):
        fields = [
            ("number", "Номер документа", ""),
            ("title", "Название документа", ""),
            ("kind", "Тип (Входящий/Исходящий/Внутренний)", "Входящий"),
            ("created", "Дата создания (ГГГГ-ММ-ДД)", date.today().isoformat()),
            ("registered", "Дата регистрации (ГГГГ-ММ-ДД)", date.today().isoformat()),
            ("correspondent_kind", "Корреспондент (Внутренний/Внешний)", "Внешний"),
            ("correspondent", "Название отдела / организации", ""),
            ("external_code", "Код внешней организации (если внешняя)", ""),
            ("resolution", "Текст резолюции (необязательно)", ""),
            ("author_name", "ФИО автора резолюции (необязательно)", ""),
            ("resolution_date", "Дата резолюции (ГГГГ-ММ-ДД, необязательно)", ""),
        ]

        def save(data):
            if not data["number"] or not data["title"] or not data["correspondent"]:
                raise ValueError("Номер, название и корреспондент обязательны.")
            if data["kind"] not in ("Входящий", "Исходящий", "Внутренний"):
                raise ValueError("Тип документа должен быть Входящий, Исходящий или Внутренний.")
            for key in ("created", "registered"):
                datetime.strptime(data[key], DATE_FORMAT)
            correspondent_kind = data["correspondent_kind"].lower()
            if correspondent_kind not in ("внутренний", "внешний"):
                raise ValueError("Тип корреспондента должен быть Внутренний или Внешний.")
            with connect() as db:
                if correspondent_kind == "внутренний":
                    db.execute(
                        """INSERT INTO correspondents (kind, internal_name)
                           VALUES ('internal', ?)""",
                        (data["correspondent"],),
                    )
                else:
                    if not data["external_code"]:
                        raise ValueError("Для внешней организации укажите её код.")
                    db.execute(
                        """INSERT INTO correspondents
                           (kind, external_code, organization_name)
                           VALUES ('external', ?, ?)""",
                        (data["external_code"], data["correspondent"]),
                    )
                correspondent_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
                author_id = None
                if data["author_name"]:
                    author = db.execute(
                        """SELECT id FROM employees
                           WHERE trim(surname || ' ' || first_name || ' ' || patronymic) = ?
                           ORDER BY id""",
                        (data["author_name"],),
                    ).fetchall()
                    if not author:
                        raise ValueError("Сотрудник-автор резолюции с таким ФИО не найден.")
                    if len(author) > 1:
                        raise ValueError(
                            "Найдено несколько сотрудников с таким ФИО; уточните данные."
                        )
                    author_id = author[0]["id"]
                resolution_date = data["resolution_date"] or None
                if resolution_date:
                    datetime.strptime(resolution_date, DATE_FORMAT)
                db.execute(
                    """INSERT INTO documents
                       (number, title, document_type, created_on, registered_on,
                        correspondent_id, resolution_text, resolution_author_id,
                        resolution_on)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (data["number"], data["title"], data["kind"], data["created"],
                     data["registered"], correspondent_id, data["resolution"],
                     author_id, resolution_date),
                )

        self._dialog("Регистрация документа", fields, save)

    def _selected_task_id(self):
        selected = self.tasks_tree.selection()
        if not selected:
            messagebox.showinfo("Выберите поручение", "Сначала выберите строку поручения.")
            return None
        return int(selected[0])

    def show_task_history(self):
        task_id = self._selected_task_id()
        if task_id is None:
            return
        with connect() as db:
            rows = db.execute(
                """SELECT h.changed_on, h.change_reason, h.old_due_on, h.new_due_on,
                          old_e.surname || ' ' || old_e.first_name AS old_executor,
                          new_e.surname || ' ' || new_e.first_name AS new_executor
                   FROM task_change_history h
                   JOIN employees old_e ON old_e.id = h.old_executor_id
                   JOIN employees new_e ON new_e.id = h.new_executor_id
                   WHERE h.document_task_id = ?
                   ORDER BY h.changed_on DESC, h.id DESC""",
                (task_id,),
            ).fetchall()
        window = tk.Toplevel(self.root)
        window.title("История изменений поручения")
        window.geometry("900x320")
        tree = self._tree(
            window,
            ("changed", "reason", "old_due", "new_due", "old_executor", "new_executor"),
            ("Дата изменения", "Причина", "Старый срок", "Новый срок",
             "Был исполнитель", "Новый исполнитель"),
            (155, 210, 115, 115, 145, 145),
        )
        for row in rows:
            tree.insert("", "end", values=tuple(row))
        if not rows:
            ttk.Label(window, text="Для этого поручения история пока пуста.").pack(
                anchor="w", padx=10, pady=5
            )

    def add_task(self):
        with connect() as db:
            documents = db.execute(
                """SELECT id, number, document_type FROM documents
                   ORDER BY registered_on DESC"""
            ).fetchall()
            employees = db.execute(
                "SELECT id, surname, first_name FROM employees ORDER BY surname"
            ).fetchall()
        if not documents or not employees:
            messagebox.showinfo("Нет данных", "Сначала добавьте документ и сотрудника.")
            return

        window = tk.Toplevel(self.root)
        window.title("Новое поручение")
        window.transient(self.root)
        window.grab_set()
        document_map = {
            "{} — {} (#{})".format(row["number"], row["document_type"], row["id"]):
                row["id"]
            for row in documents
        }
        employee_map = {
            "{} {} (#{})".format(row["surname"], row["first_name"], row["id"]):
                row["id"]
            for row in employees
        }
        inputs = {}
        choices = [
            ("document", "Документ", list(document_map)),
            ("executor", "Исполнитель", list(employee_map)),
        ]
        for index, (key, label, values) in enumerate(choices):
            ttk.Label(window, text=label).grid(row=index, column=0, padx=10, pady=5)
            variable = tk.StringVar(value=values[0])
            inputs[key] = variable
            ttk.Combobox(window, textvariable=variable, values=values,
                         state="readonly", width=42).grid(
                row=index, column=1, padx=10, pady=5
            )
        for index, (key, label, initial) in enumerate(
            [("code", "Код задачи", ""), ("name", "Название задачи", ""),
             ("due", "Срок (ГГГГ-ММ-ДД)", date.today().isoformat())],
            start=len(choices),
        ):
            ttk.Label(window, text=label).grid(row=index, column=0, padx=10, pady=5)
            variable = tk.StringVar(value=initial)
            inputs[key] = variable
            ttk.Entry(window, textvariable=variable, width=45).grid(
                row=index, column=1, padx=10, pady=5
            )

        def save():
            try:
                data = {key: value.get().strip() for key, value in inputs.items()}
                if not data["code"] or not data["name"]:
                    raise ValueError("Укажите код и название поручения.")
                datetime.strptime(data["due"], DATE_FORMAT)
                with connect() as db:
                    task = db.execute(
                        "SELECT id, name FROM tasks WHERE code = ?", (data["code"],)
                    ).fetchone()
                    if task and task["name"] != data["name"]:
                        raise ValueError(
                            "Этот код уже зарегистрирован с другим названием задачи."
                        )
                    if not task:
                        db.execute(
                            "INSERT INTO tasks (code, name) VALUES (?, ?)",
                            (data["code"], data["name"]),
                        )
                        task = db.execute(
                            "SELECT id, name FROM tasks WHERE code = ?", (data["code"],)
                        ).fetchone()
                    db.execute(
                        """INSERT INTO document_tasks
                           (document_id, task_id, executor_id, due_on)
                           VALUES (?, ?, ?, ?)""",
                        (document_map[data["document"]], task["id"],
                         employee_map[data["executor"]], data["due"]),
                    )
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Не удалось сохранить", str(error), parent=window)
                return
            window.destroy()
            self.refresh_all()

        ttk.Button(window, text="Сохранить", command=save).grid(
            row=5, column=1, sticky="e", padx=10, pady=12
        )

    def change_task(self):
        task_id = self._selected_task_id()
        if task_id is None:
            return
        with connect() as db:
            row = db.execute(
                """SELECT dt.due_on, dt.executor_id, e.surname
                   FROM document_tasks dt JOIN employees e ON e.id = dt.executor_id
                   WHERE dt.id = ?""",
                (task_id,),
            ).fetchone()
            employees = db.execute(
                "SELECT id, surname, first_name FROM employees ORDER BY surname"
            ).fetchall()
        window = tk.Toplevel(self.root)
        window.title("Изменить поручение")
        window.transient(self.root)
        window.grab_set()
        ttk.Label(window, text="Новый срок (ГГГГ-ММ-ДД):").grid(
            row=0, column=0, padx=10, pady=5, sticky="w"
        )
        due = tk.StringVar(value=row["due_on"])
        ttk.Entry(window, textvariable=due, width=20).grid(row=0, column=1, padx=10, pady=5)
        ttk.Label(window, text="Новый исполнитель:").grid(
            row=1, column=0, padx=10, pady=5, sticky="w"
        )
        employee_map = {
            "{} {} (#{})".format(e["surname"], e["first_name"], e["id"]): e["id"]
            for e in employees
        }
        selected_employee = next(
            (label for label, employee_id in employee_map.items()
             if employee_id == row["executor_id"]),
            next(iter(employee_map)),
        )
        executor = tk.StringVar(value=selected_employee)
        ttk.Combobox(window, textvariable=executor, values=list(employee_map),
                     state="readonly", width=35).grid(row=1, column=1, padx=10, pady=5)
        ttk.Label(window, text="Причина изменения:").grid(
            row=2, column=0, padx=10, pady=5, sticky="w"
        )
        reason = tk.StringVar()
        ttk.Entry(window, textvariable=reason, width=38).grid(
            row=2, column=1, padx=10, pady=5
        )

        def save():
            try:
                new_due = due.get().strip()
                datetime.strptime(new_due, DATE_FORMAT)
                if not reason.get().strip():
                    raise ValueError("Укажите причину изменения.")
                new_executor_id = employee_map[executor.get()]
                with connect() as db:
                    current = db.execute(
                        "SELECT due_on, executor_id FROM document_tasks WHERE id = ?",
                        (task_id,),
                    ).fetchone()
                    db.execute(
                        """INSERT INTO task_change_history
                           (document_task_id, change_reason, old_due_on, new_due_on,
                            old_executor_id, new_executor_id)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (task_id, reason.get().strip(), current["due_on"], new_due,
                         current["executor_id"], new_executor_id),
                    )
                    db.execute(
                        """UPDATE document_tasks SET due_on = ?, executor_id = ?
                           WHERE id = ?""",
                        (new_due, new_executor_id, task_id),
                    )
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Не удалось изменить", str(error), parent=window)
                return
            window.destroy()
            self.refresh_all()

        ttk.Button(window, text="Сохранить изменения", command=save).grid(
            row=3, column=1, sticky="e", padx=10, pady=12
        )

    def complete_task(self):
        task_id = self._selected_task_id()
        if task_id is None:
            return
        with connect() as db:
            db.execute(
                "UPDATE document_tasks SET status = 'Выполнена' WHERE id = ?", (task_id,)
            )
        self.refresh_tasks()

    def assign_controller(self):
        selected = self.documents_tree.selection()
        if not selected:
            messagebox.showinfo("Выберите документ", "Сначала выберите документ.")
            return
        document_id = int(selected[0])
        with connect() as db:
            document = db.execute(
                "SELECT id FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
            employees = db.execute(
                "SELECT id, surname, first_name FROM employees ORDER BY surname"
            ).fetchall()
        if not employees:
            messagebox.showinfo("Нет сотрудников", "Сначала добавьте сотрудника.")
            return
        options = {
            "{} {} (#{})".format(e["surname"], e["first_name"], e["id"]): e["id"]
            for e in employees
        }
        window = tk.Toplevel(self.root)
        window.title("Назначить контролёра")
        window.transient(self.root)
        window.grab_set()
        choice = tk.StringVar(value=next(iter(options)))
        ttk.Label(window, text="Контролёр исполнения:").pack(padx=10, pady=(10, 4))
        ttk.Combobox(window, textvariable=choice, values=list(options),
                     state="readonly", width=35).pack(padx=10, pady=4)

        def save():
            with connect() as db:
                db.execute(
                    """INSERT OR IGNORE INTO document_controllers
                       (document_id, employee_id) VALUES (?, ?)""",
                    (document["id"], options[choice.get()]),
                )
                db.execute(
                    "UPDATE employees SET is_controller = 1 WHERE id = ?",
                    (options[choice.get()],),
                )
            window.destroy()
            self.refresh_employees()

        ttk.Button(window, text="Назначить", command=save).pack(
            anchor="e", padx=10, pady=10
        )

    def _report_rows(self, upcoming=False):
        try:
            report_date = datetime.strptime(
                self.report_date.get().strip(), DATE_FORMAT
            ).date()
            days = int(self.notice_days.get()) if upcoming else None
            if upcoming and days < 0:
                raise ValueError("Число дней не может быть отрицательным.")
        except ValueError as error:
            messagebox.showerror("Проверьте параметры отчёта", str(error))
            return None

        if upcoming:
            sql = """SELECT d.number, d.title, d.document_type, t.name,
                            e.surname || ' ' || e.first_name || ' ' || e.patronymic,
                            e.position, dt.due_on
                     FROM document_tasks dt
                     JOIN documents d ON d.id = dt.document_id
                     JOIN tasks t ON t.id = dt.task_id
                     JOIN employees e ON e.id = dt.executor_id
                     WHERE dt.status = 'В работе'
                       AND dt.due_on > ? AND dt.due_on <= ?
                     ORDER BY dt.due_on, d.number"""
            params = [
                report_date.isoformat(),
                (report_date + timedelta(days=days)).isoformat(),
            ]
        else:
            sql = """SELECT d.number, d.title, d.document_type,
                            GROUP_CONCAT(t.name, '; ') AS task_names,
                            GROUP_CONCAT(
                                e.surname || ' ' || e.first_name || ' ' || e.patronymic,
                                '; '
                            ) AS executors,
                            GROUP_CONCAT(e.position, '; ') AS positions,
                            MIN(dt.due_on) AS earliest_due
                     FROM document_tasks dt
                     JOIN documents d ON d.id = dt.document_id
                     JOIN tasks t ON t.id = dt.task_id
                     JOIN employees e ON e.id = dt.executor_id
                     WHERE dt.status = 'В работе' AND dt.due_on < ?
                     GROUP BY d.id, d.number, d.title, d.document_type
                     ORDER BY earliest_due, d.number"""
            params = [report_date.isoformat()]
        with connect() as db:
            rows = db.execute(sql, params).fetchall()
        result = []
        for row in rows:
            due_date = datetime.strptime(row["earliest_due" if not upcoming else "due_on"],
                                          DATE_FORMAT).date()
            if upcoming:
                result.append(tuple(row) + ((due_date - report_date).days,))
            else:
                result.append(tuple(row) + ((report_date - due_date).days,))
        return result

    def _show_report(self, upcoming):
        rows = self._report_rows(upcoming)
        if rows is None:
            return
        self.clear_tree(self.report_tree)
        for row in rows:
            self.report_tree.insert("", "end", values=row)
        self.notebook.select(self.reports_tab)

    def show_overdue(self):
        self._show_report(upcoming=False)

    def show_upcoming(self):
        self._show_report(upcoming=True)


if __name__ == "__main__":
    if tk.TkVersion < 8.6:
        sys.stderr.write(
            "Эта версия приложения требует Tcl/Tk 8.6 или новее. "
            "В системном Python обнаружен устаревший Tk {}. "
            "Установите поддержку Tk для Homebrew Python:\n"
            "  brew install python-tk@3.12\n"
            "  /opt/homebrew/bin/python3.12 main.py\n".format(tk.TkVersion)
        )
        raise SystemExit(2)
    initialize_database()
    root = tk.Tk()
    WorkflowApp(root)
    root.mainloop()
