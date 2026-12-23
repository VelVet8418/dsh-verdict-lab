"""Build the serial Linux launch comparison from the verified Linux runner. No installation."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PLAN = "61270447c8a103885598351f7dd1f2a92af7173679438ae1b34af52a3fbb3029"
VERSIONS = {"A": "97f6fdd5beb6eaa9765ed113c090ce3385f23e0891748ea167237cd9799efbfe",
            "B": "c8a0d24301b1419137d81fe60677355f2b6476d4feed2fc591f171c6712a8283"}
STORAGE = "062bedf05da1c2963f1549e2dcdff875cee774e92aeef1493078df1309a3ff05"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def pinned(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, path.name)
    return data.decode("utf8")


def main(resolver, modules):
    pinned(HERE / "plan.md", PLAN)
    source = pinned(Path("run-host.mjs"), "1c2e5a936315ff31cf6a3b7fbfbd3d4e2c1ab6db5f7312ecf6b44b8fda48cdc4")
    source = source[:source.index("function lines(path)")]
    for old, new in [
        ("link(cli, join(root, 'apps/cli'))", "makeCli()"),
        ("  const { build }", """  const first = join(bench, 'first-request/first-request.worker.ts')
  replaceOne(first, '    await harness.start()', '    const bootStart = performance.now()\\n    await harness.start()\\n    const bootMs = performance.now() - bootStart')
  replaceOne(first, 'return { promptToRequestMs }', 'return { bootMs, promptToRequestMs }')
  const { build }"""),
    ]:
        require(source.count(old) == 1, "runner mutation")
        source = source.replace(old, new)
    fragments = []
    for name, digest in [("published", "920d5fa4ff2f6daede177a9df9cc49094f604c9fb0b894e7cf5b85d4fba58496"),
                         ("candidate", "5eb97b6b34fa6de429c055a81dfa693b721c1f77d12bd586db593753675850e7")]:
        code = pinned(resolver / (name + "-count.mjs"), digest)
        fragments.append(code[code.index("function prefixes("):code.index("\nexport { compileResolution }")])
    import json
    source += "\nconst fragments = " + json.dumps(fragments) + "\n"
    source += "const expected = " + json.dumps(dict(versions=VERSIONS, plan=PLAN, storage=STORAGE)) + "\n"
    source += (HERE / "launch.mjs").read_text(encoding="utf8")
    with Path("boot.mjs").open("xb") as out:
        out.write(source.encode())
    return subprocess.run(["node", "boot.mjs", "upstream", modules, "first-request", "agent-continuation"]).returncode


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("run.py RESOLVER_DIRECTORY RUNTIME_NODE_MODULES")
    os.umask(0o077)
    raise SystemExit(main(Path(sys.argv[1]), sys.argv[2]))
