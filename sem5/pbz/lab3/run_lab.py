#!/usr/bin/env python3
"""Seed the local Neo4j database and run the ten lab queries.

Uses Neo4j's HTTP transactional endpoint and the Python standard library only.
Set NEO4J_PASSWORD in the environment or enter it when prompted.
"""

from __future__ import annotations

import base64
import getpass
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BASE_URL = os.environ.get("NEO4J_URL", "http://localhost:7474").rstrip("/")
DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")
USERNAME = os.environ.get("NEO4J_USER", "neo4j")


def statements_from(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    without_comments = "\n".join(
        line for line in source.splitlines()
        if not line.lstrip().startswith("//")
    )
    return [part.strip() for part in without_comments.split(";") if part.strip()]


def main() -> int:
    password = os.environ.get("NEO4J_PASSWORD") or getpass.getpass(
        f"Пароль Neo4j для пользователя {USERNAME}: "
    )
    token = base64.b64encode(f"{USERNAME}:{password}".encode()).decode()
    endpoint = f"{BASE_URL}/db/{DATABASE}/tx/commit"

    def execute(statement: str) -> dict:
        body = json.dumps({
            "statements": [{
                "statement": statement,
                "resultDataContents": ["row"],
            }]
        }).encode("utf-8")
        request = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Authorization": f"Basic {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            response = urllib.request.urlopen(request, timeout=30)
            payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Neo4j HTTP {error.code}: {detail}") from error
        if payload.get("errors"):
            raise RuntimeError(json.dumps(payload["errors"], ensure_ascii=False))
        return payload["results"][0]

    # Initial state first, then execute the queries in order.
    seed_statements = statements_from(ROOT / "variant24_create.cypher")
    for statement in seed_statements:
        execute(statement)
    print(f"Создание данных: выполнено операторов {len(seed_statements)}.")

    query_path = ROOT / "variant24_queries.cypher"
    raw_query_file = query_path.read_text(encoding="utf-8")
    titles = re.findall(r"^//\s*\d+\.\s*(.+)$", raw_query_file, re.MULTILINE)
    query_statements = statements_from(query_path)
    if len(query_statements) != 10 or len(titles) != 10:
        raise RuntimeError(
            f"Ожидалось 10 запросов, найдено {len(query_statements)}."
        )

    all_results = []
    for index, (title, statement) in enumerate(
        zip(titles, query_statements), start=1
    ):
        result = execute(statement)
        item = {
            "number": index,
            "title": title,
            "columns": result["columns"],
            "rows": [record["row"] for record in result["data"]],
        }
        all_results.append(item)
        print(f"\n{index}. {title} — {len(item['rows'])} строк")
        if item["columns"]:
            print(" | ".join(item["columns"]))
            for row in item["rows"]:
                print(" | ".join("" if value is None else str(value) for value in row))
        else:
            print("(запрос не вернул строки)")

    output = ROOT / "query_results.json"
    output.write_text(
        json.dumps(all_results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nРезультаты сохранены: {output.name}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        raise SystemExit(1)
