"""Seed demo data for local MVP demonstration."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from app.core.paths import get_data_dir, get_project_root

DEMO_FLAG_FILE = get_project_root() / "data" / ".demo_seeded"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def seed_demo_data(*, force: bool = False) -> None:
    data_dir = get_data_dir()
    if DEMO_FLAG_FILE.exists() and not force:
        print("Demo data already seeded. Use --force to overwrite demo files.")
        return

    questions = [
        {
            "id": "q_demo_1",
            "user_id": "emp-001",
            "question": "Какой срок выплаты по ОСАГО?",
            "created_at": _now(),
            "insurance_type": "osago",
            "topic": "сроки",
            "quality_decision": "deliver_answer",
            "final_answer": "Срок выплаты по ОСАГО составляет до 20 рабочих дней.",
            "final_answer_type": "automated",
        },
        {
            "id": "q_demo_2",
            "user_id": "emp-001",
            "question": "Франшиза по КАСКО при угоне",
            "created_at": _now(),
            "insurance_type": "kasko",
            "topic": "франшиза",
            "quality_decision": "escalate_methodologist",
        },
    ]
    tasks = [
        {
            "id": "task_demo_1",
            "question_id": "q_demo_2",
            "created_at": _now(),
            "updated_at": _now(),
            "created_by": "system",
            "insurance_type": "kasko",
            "topic": "франшиза",
            "methodologist_group": "kasko_team",
            "status": "new",
            "employee_id": "emp-001",
            "due_at": _now(),
            "assigned_to": None,
            "audit_log": [],
            "comments": [],
            "metadata": {},
        }
    ]
    feedback = [
        {"id": "fb_demo_1", "question_id": "q_demo_1", "user_id": "emp-001", "rating": "positive", "created_at": _now()},
    ]

    for name, payload in (("questions.json", questions), ("tasks.json", tasks), ("feedback.json", feedback)):
        path = data_dir / name
        if path.exists() and not force:
            backup = path.with_suffix(".pre_demo.bak.json")
            shutil.copy(path, backup)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    DEMO_FLAG_FILE.write_text(_now(), encoding="utf-8")
    print("Demo data seeded successfully.")


def reset_demo_data(*, confirm: bool = False) -> None:
    if not confirm:
        print("Refusing to reset without --confirm flag.")
        return
    data_dir = get_data_dir()
    for name in ("questions.json", "tasks.json", "feedback.json"):
        path = data_dir / name
        pre = path.with_suffix(".pre_demo.bak.json")
        if pre.exists():
            shutil.copy(pre, path)
            pre.unlink()
    if DEMO_FLAG_FILE.exists():
        DEMO_FLAG_FILE.unlink()
    print("Demo data reset from backups where available.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.reset:
        reset_demo_data(confirm=args.confirm)
    else:
        seed_demo_data(force=args.force)
