"""Predefine one-vs-six checklist calls on the fixed 96 receipts. No network."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def jobs(root):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    folder = Path(root) / "first-use/model-check"
    design = runpy.run_path(str(folder / "checklist/design.py"))
    suite = runpy.run_path(str(folder / "analyze.py"))
    cases, _, _ = suite["design"](Path(root))
    groups = [job for job in design["jobs"](root) if job["arm"] == "K"]
    output = []
    prefix = design["CHECKLIST"]
    single = prefix.replace("6-character", "1-character")
    assert single != prefix
    for i, group in enumerate(groups):
        ids = group["ids"]
        assert len(ids) == 6 and group["block"] == i + 1
        # One batch and six adjacent singles. Turn block order around in half
        # of each parity. Alternate the starting position of the singles.
        order = ("BS", "SB", "SB", "BS")[i % 4]
        start = (i * 5) % 6
        for arm in order:
            slices = [ids] if arm == "B" else [[ids[(start + j) % 6]] for j in range(6)]
            for part in slices:
                prompt = (prefix if arm == "B" else single) + "\n".join(
                    suite["fx"]["compact"](cases[k]["fixture"]) for k in part)
                sign = suite["digest"]([group["system"], prompt, group["model"], group["limit"]])
                if arm == "B":
                    assert sign == group["prompt_sha256"] and prompt == group["prompt"]
                output.append(dict(index=len(output), block=i+1, arm=arm, ids=part,
                                   prompt=prompt, prompt_sha256=sign, system=group["system"],
                                   model=group["model"], limit=group["limit"],
                                   expected="".join(cases[k]["expected"] for k in part)))
    assert len(output) == len({j["prompt_sha256"] for j in output}) == 112
    for arm in ("B", "S"):
        assert Counter(k for j in output if j["arm"] == arm for k in j["ids"]) == Counter(cases.keys())
    return output


def signature(plan):
    return sha256("".join(j["prompt_sha256"] for j in plan).encode("ascii")).hexdigest()


if __name__ == "__main__":
    plan = jobs(HERE.parents[2])
    print(len(plan), signature(plan))
