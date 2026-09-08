"""Puntúa el JSON de la evaluación web de 5 personas."""

from __future__ import annotations

import json
from pathlib import Path

from prototipo.evaluation.answer_logic import evaluate_compare_turn

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "five_personas_web.json"
OUT = ROOT / "five_personas_scores.json"


def main() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    rows = []
    for person in data["personas"]:
        for i, turn in enumerate(person["turns"], 1):
            result = evaluate_compare_turn(
                turn["q"],
                turn["answers"],
                history=turn.get("history") or [],
            )
            rows.append(
                {
                    "persona": person["id"],
                    "name": person["name"],
                    "engine": person["engine"],
                    "turn": i,
                    "kind": turn["kind"],
                    "q": turn["q"],
                    "choice": turn["choice"],
                    "best": result["best_label"],
                    "n_ok": result["n_considerable"],
                    "n_grave": result["n_grave"],
                    "turn_ok": result["turn_ok"],
                    "by": {
                        label: {
                            "quality": row["quality"],
                            "considerable_logic": row["considerable_logic"],
                            "graves": row["graves"],
                        }
                        for label, row in result["by_label"].items()
                    },
                }
            )
            print(
                f"{person['id']} T{i} {turn['kind']:8} "
                f"ok={result['n_considerable']}/3 grave={result['n_grave']} "
                f"best={result['best_label']} pick={turn['choice']}"
            )
            for label, row in result["by_label"].items():
                print(
                    f"  {label} q={row['quality']} "
                    f"logic={row['considerable_logic']} graves={row['graves']}"
                )
    claude = [row for row in rows if row["engine"] == "claude"]
    print("TURNS", len(rows), "turn_ok", sum(1 for row in rows if row["turn_ok"]))
    print(
        "CLAUDE_TURNS",
        len(claude),
        "turn_ok",
        sum(1 for row in claude if row["turn_ok"]),
    )
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
