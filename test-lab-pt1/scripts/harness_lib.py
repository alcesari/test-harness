"""harness_lib.py — utilità condivise dagli script dell'harness.

Fonte di verità: skills-manifest.json (mode, path, eval_set, sha per skill).
Tutti gli script prendono <skill> come primo argomento e leggono da qui, così
lo stesso impianto gira per qualunque skill senza path hardcoded.
"""
import hashlib
import json
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent.parent
MANIFEST = HARNESS_DIR / "skills-manifest.json"


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def get_skill(skill: str) -> dict:
    m = load_manifest()
    if skill not in m["skills"]:
        raise SystemExit(f"Skill '{skill}' assente da {MANIFEST.name}. "
                         f"Note: {list(m['skills'])}")
    return m["skills"][skill]


def skill_mode(skill: str) -> str:
    return get_skill(skill).get("mode", "text")


def eval_set_path(skill: str) -> Path:
    return HARNESS_DIR / get_skill(skill)["eval_set"]


def load_eval_set(skill: str) -> dict:
    return json.loads(eval_set_path(skill).read_text())


def load_eval(skill: str, eval_id: int) -> dict:
    for e in load_eval_set(skill)["evals"]:
        if e["id"] == eval_id:
            return e
    raise SystemExit(f"Eval id {eval_id} non trovato per skill '{skill}'")


def runs_root(skill: str) -> Path:
    return HARNESS_DIR / "runs" / skill


def run_dir(skill: str, eval_name: str, suffix: str = "") -> Path:
    return runs_root(skill) / f"{eval_name}{suffix}"


def skill_md_sha(skill: str) -> str:
    p = HARNESS_DIR / get_skill(skill)["skill_path"] / "SKILL.md"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
