PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS employees (
    id              INTEGER PRIMARY KEY,
    surname         TEXT NOT NULL,
    first_name      TEXT NOT NULL,
    patronymic      TEXT NOT NULL DEFAULT '',
    position        TEXT NOT NULL,
    department      TEXT NOT NULL DEFAULT '',
    phone           TEXT NOT NULL DEFAULT '',
    email           TEXT NOT NULL DEFAULT '',
    is_controller   INTEGER NOT NULL DEFAULT 0 CHECK (is_controller IN (0, 1))
);

CREATE TABLE IF NOT EXISTS correspondents (
    id                  INTEGER PRIMARY KEY,
    kind                TEXT NOT NULL CHECK (kind IN ('internal', 'external')),
    internal_name       TEXT,
    external_code       TEXT UNIQUE,
    organization_name   TEXT,
    CHECK (
        (kind = 'internal' AND internal_name IS NOT NULL
            AND external_code IS NULL AND organization_name IS NULL)
        OR
        (kind = 'external' AND internal_name IS NULL
            AND external_code IS NOT NULL AND organization_name IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS documents (
    id                  INTEGER PRIMARY KEY,
    number              TEXT NOT NULL,
    title               TEXT NOT NULL,
    document_type       TEXT NOT NULL CHECK (
                            document_type IN ('Входящий', 'Исходящий', 'Внутренний')
                        ),
    created_on          TEXT NOT NULL,
    registered_on       TEXT NOT NULL,
    correspondent_id   INTEGER NOT NULL REFERENCES correspondents(id),
    resolution_text     TEXT NOT NULL DEFAULT '',
    resolution_author_id INTEGER REFERENCES employees(id),
    resolution_on       TEXT,
    UNIQUE (number, document_type)
);

CREATE TABLE IF NOT EXISTS tasks (
    id      INTEGER PRIMARY KEY,
    code    TEXT NOT NULL UNIQUE,
    name    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_tasks (
    id              INTEGER PRIMARY KEY,
    document_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    task_id         INTEGER NOT NULL REFERENCES tasks(id),
    executor_id     INTEGER NOT NULL REFERENCES employees(id),
    due_on          TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'В работе' CHECK (
                        status IN ('В работе', 'Выполнена', 'Отменена')
                    ),
    UNIQUE (document_id, task_id)
);

CREATE TABLE IF NOT EXISTS document_controllers (
    document_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    employee_id     INTEGER NOT NULL REFERENCES employees(id),
    PRIMARY KEY (document_id, employee_id)
);

-- Аудит изменений поручения: перенос срока и/или смена исполнителя.
CREATE TABLE IF NOT EXISTS task_change_history (
    id              INTEGER PRIMARY KEY,
    document_task_id INTEGER NOT NULL REFERENCES document_tasks(id) ON DELETE CASCADE,
    changed_on      TEXT NOT NULL DEFAULT (datetime('now')),
    change_reason   TEXT NOT NULL,
    old_due_on      TEXT NOT NULL,
    new_due_on      TEXT NOT NULL,
    old_executor_id INTEGER NOT NULL REFERENCES employees(id),
    new_executor_id INTEGER NOT NULL REFERENCES employees(id)
);

CREATE INDEX IF NOT EXISTS idx_document_tasks_due_status
    ON document_tasks(due_on, status);
CREATE INDEX IF NOT EXISTS idx_document_tasks_executor
    ON document_tasks(executor_id);
CREATE INDEX IF NOT EXISTS idx_documents_registered
    ON documents(registered_on);
