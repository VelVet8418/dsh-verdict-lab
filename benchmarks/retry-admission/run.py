"""Use the archived retry runner in a fresh Linux scratch directory, with distinct pins and pair count."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "retry-pairs"
PLAN = "23d1aa33614c3bedfb5d81da6cc95e85c48ddb645c121e880c761cfb0b2777fd"
PATCH = "1677243a9f4bb9337b9e025a7ac501ebd233ede0bb6a42ef486c309eca40583f"
CANDIDATE = "80dccc5010aaf2b8ac3b1e70e3b5a328ba0d85a12892f3c60f5ebf74e3f866bb"
OLD = "650b0bad1b60b881d4bbf24a2f230603a2ec4880ae70233af143f8a7be67b7f1"
ORDER = ["AB"] + ["AB", "BA"] * 5


def pinned(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(path.name)
    return raw.decode("utf8")


def replace_one(source, old, new):
    if source.count(old) != 1:
        raise ValueError("unexpected runner version")
    return source.replace(old, new)


def sources():
    runner = pinned(BASE / "run.py", "142ccb8f159395a18965eb9385f15691d206731d50400de8e9fbbb6a2a8881c6")
    hook = pinned(BASE / "hook.mjs", "d9ffbf5339d1d9b0ab1166e983b56b6c9abe9c8ff9a0e9223b3c5d299aa4bdf8")
    plan = pinned(HERE / "plan.md", PLAN)
    pinned(HERE / "runtime.patch", PATCH)
    for old, new in [
        (OLD, CANDIDATE),
        ("193648832d494107e0efe1017955adedba144be52bbcff66713b77a52c35c9e4", PLAN),
        ("4a1ade0e924091189baa09212d482b44918d5e65dab05b05784c5fea088ccfac", PATCH),
        ('ORDER = ["AB", "AB", "BA", "AB", "BA", "AB", "BA"]', "ORDER = " + repr(ORDER)),
    ]:
        runner = replace_one(runner, old, new)
    return {"filtered.py": runner, "hook.mjs": replace_one(hook, OLD, CANDIDATE), "plan.md": plan}


def main():
    os.umask(0o077)
    if not Path("run-host.mjs").is_file() or Path.cwd() in (HERE, BASE):
        raise SystemExit("Start in a fresh scratch directory prepared per benchmarks/linux/README.md")
    for name, source in sources().items():
        with open(name, "xb") as f:
            f.write(source.encode("utf8"))
    subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "filtered.py", HERE / "runtime.patch"],
                   check=True)


if __name__ == "__main__":
    main()
