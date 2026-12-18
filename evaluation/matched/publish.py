"""Compute the published study from the trial archives in data/."""

import json
from pathlib import Path

from . import correctness, robustness, score, startup, volume
from .analysis import FAMILIES, fold
from .ports import CATALOGUE
from .report import latest, positions, require, rounded
from .run import BLOCKS, EDITION, TASKS, schedule
from .tokens import ENCODINGS, extend
from .toolchains import LANGS

DATA = Path("data")
RUNS = DATA / "runs"
COMPANIONS = (("startup", startup), ("correctness", correctness), ("volume", volume))
FOLDERS = {"startup": DATA / "startup", "correctness": DATA / "checks", "volume": DATA / "volume"}


def study():
    """Validate every archive, then fold the current edition into one table."""
    data, history = latest(sorted(RUNS.glob("*.json.gz")))
    require(data["protocol"].get("edition") == EDITION, "missing current field")
    table = fold(data["rows"], compare_all=True)
    table.pop("pairs")
    extend(table)
    name = next(iter(history))
    payload = dict(
        **rounded(table),
        encodings=ENCODINGS,
        programs=FAMILIES,
        history=history,
        measured=2 * BLOCKS * len(TASKS) * len(LANGS),
        batch=len(next(schedule())[4]) - 1,
        launches=len(data["rows"]),
        cpu=data["cpu"],
        model=data["model"],
        versions={n: info["version"] for n, info in data["entries"].items()},
        host=data["host"],
        notes={n: module.NOTE for n, module in CATALOGUE.items()},
        excluded=json.loads((Path(__file__).parent / "catalogue/excluded.json").read_text()),
    )
    payload["index"] = score.index(table["tasks"])
    payload["ranks"] = score.positions(payload["index"]["overall"])
    payload["elapsedRanks"] = positions(payload["overall"])
    payload["robustness"] = robustness.ranks(data["rows"], table["tasks"])
    for key, module in COMPANIONS:
        path = FOLDERS[key] / name
        payload[key] = (
            module.validate(path.read_bytes(), data, history[name]["sha256"])
            if path.is_file()
            else None
        )
    return payload


if __name__ == "__main__":
    result = study()
    print("valid edition", EDITION, len(result["overall"]), "languages", result["launches"], "launches")
