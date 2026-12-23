"""Replay the app-boot tests on Linux with an existing Node 24 toolchain. Never install packages."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PACKAGE = Path("packages/boot/app-boot")
FOCUS = ["profile-resolution.spec.ts", "profile-resolution-service.spec.ts", "profile-resolution-worker-bootstrap.spec.ts"]
MATRIX = "linked-resolution-matrix.spec.ts"
RED_GREEN = "compile-resolution.spec.ts"
SOURCE = "b461efd3acd35ff7d19e1b488535fbd59f166f5fd4a4f6979c175ccc29c7756a"
PATCHES = {
    "reuse-real-dir.patch": "3b24cbc85e3947216823abc594a133e46f446d569802916d92c2a6327ecc810e",
    "compile-resolution-test.patch": "c497c20ffffd5be31d63b8f67d1de416eb11fabdf6923352b4dc25365493063c",
}
TYPES = {"target": "es2024", "module": "esnext", "moduleResolution": "bundler", "skipLibCheck": True,
         "esModuleInterop": True, "allowImportingTsExtensions": True, "strict": True, "noUncheckedIndexedAccess": True,
         "exactOptionalPropertyTypes": True, "noImplicitOverride": True, "noFallthroughCasesInSwitch": True,
         "noUnusedLocals": True, "noUnusedParameters": True, "types": ["node"], "noEmit": True}
VITEST = """export default {
  cacheDir: './.cache',
  test: { environment: 'node', fileParallelism: false, maxWorkers: 1, pool: 'forks', isolate: true,
          globals: false, testTimeout: 30000, hookTimeout: 30000 }
}
"""


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def snapshot(source):
    names = sorted(file.relative_to(source) for file in (source / PACKAGE / "src").rglob("*.ts"))
    names += [PACKAGE / "package.json", *[PACKAGE / "tests" / s for s in [*FOCUS, MATRIX, "hooks-thread-stack.ts"]]]
    files = {name: (source / name).read_bytes() for name in sorted(names)}
    h = sha256()
    for name, content in files.items():
        h.update(name.as_posix().encode() + b"\0" + sha256(content).digest())
    require(len(files) == 30 and h.hexdigest() == SOURCE, "Expected pristine app-boot files with LF endings")
    return files


def environment(run, node):
    env = dict(PATH=f"{node.parent}:/usr/bin:/bin", DSH_TELEMETRY_DISABLED="1", DSH_TELEMETRY="0",
               LANG="C.UTF-8", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_TERMINAL_PROMPT="0",
               GIT_CEILING_DIRECTORIES=str(run), DO_NOT_TRACK="1", OTEL_SDK_DISABLED="true", NO_COLOR="1", CI="1",
               RAYON_NUM_THREADS="2", UV_THREADPOOL_SIZE="2", NODE_OPTIONS="--max-old-space-size=768",
               npm_config_offline="true", npm_config_userconfig="/dev/null", npm_config_globalconfig="/dev/null")
    for key in "HOME XDG_CACHE_HOME DSH_HOME DSH_AGENTS_HOME npm_config_cache TMPDIR".split():
        (run / key).mkdir()
        env[key] = str(run / key)
    env.update(TMP=env["TMPDIR"], TEMP=env["TMPDIR"], TMUX_TMPDIR=env["TMPDIR"], CACHE=env["XDG_CACHE_HOME"])
    return env


def prepare(run, files, runtime, tools, candidate, node):
    root = run / "src"
    for relative, content in files.items():
        target = root / relative
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(content)
    env = environment(run, node)
    for name, expected in PATCHES.items():
        patch = HERE.parent / "resolver" / name
        require(digest(patch) == expected, "patch changed")
        args = ["git", "apply", "--whitespace=error-all"]
        subprocess.run([*args, "--check", patch], cwd=root, env=env, check=True)
        if candidate or name == "compile-resolution-test.patch":
            subprocess.run([*args, patch], cwd=root, env=env, check=True)
            subprocess.run([*args, "--reverse", "--check", patch], cwd=root, env=env, check=True)
    cfg = dict(compilerOptions=TYPES, include=[str(PACKAGE / "src"), str(PACKAGE / "tests" / RED_GREEN)])
    (root / "tsconfig.json").write_text(json.dumps(cfg), encoding="utf-8")
    (root / "package.json").write_text('{"private":true,"type":"module"}\n', encoding="utf-8")
    (root / "vitest.config.mjs").write_text(VITEST, encoding="utf-8")
    versions = HERE / "versions.json"
    require(digest(versions) == "6998a8b896fee134468fdd78905ffaf317fed069eae76d094510645cc5a07228", "version list")
    for key, version in json.loads(versions.read_bytes()).items():
        dev = key in ("vitest", "vite", "typescript", "@types/semver", "@types/node", "undici-types")
        target = (tools if dev else runtime) / key
        require(json.loads((target / "package.json").read_bytes())["version"] == version, "version mismatch " + key)
        link = root / "node_modules" / key
        link.parent.mkdir(exist_ok=True, parents=True)
        link.symlink_to(target, target_is_directory=True)
    return root, env


def execute(run, root, env, name, args):
    start = time.monotonic()
    print(run.name, name, "started", flush=True)
    with (run / (name + ".out")).open("xb") as out, (run / (name + ".err")).open("xb") as err:
        status = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                timeout=1150 if name == "matrix" else 140).returncode
    step = dict(step=name, exit=status, seconds=round(time.monotonic() - start, 3))
    with (run / "steps.jsonl").open("a", encoding="utf-8") as output:
        print(json.dumps(step), file=output)
    print(run.name, step, flush=True)
    return status


def main(source, runtime, tools, output):
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Linux x64 only")
    node = Path(shutil.which("node") or "").resolve(strict=True)
    files = snapshot(source)
    output.mkdir()
    matched = True
    for label in ("before", "after"):
        run = output / label
        run.mkdir()
        root, env = prepare(run, files, runtime, tools, label == "after", node)
        version = subprocess.check_output([node, "--version"], env=env, cwd=root, text=True).strip()
        require(version == "v24.22.3", "Node version")
        (run / "node.txt").write_text(version + "\n", encoding="utf-8")
        matched &= execute(run, root, env, "tsc", [node, tools / "typescript/bin/tsc", "--noEmit", "--pretty", "false"]) == 0
        for name, tests in [("focus", FOCUS), ("regression", [RED_GREEN]), ("matrix", [MATRIX])]:
            cmd = [node, tools / "vitest/vitest.mjs", "run", "--config", "vitest.config.mjs", "--reporter=json",
                   "--outputFile", run / (name + ".json"), *[PACKAGE / "tests" / test for test in tests]]
            expected = int(label == "before" and name == "regression")
            matched &= execute(run, root, env, name, cmd) == expected
    return 0 if matched else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("run.py UPSTREAM RUNTIME_NODE_MODULES TEST_NODE_MODULES NEW_OUTPUT")
    os.umask(0o077)
    raise SystemExit(main(*(Path(arg).resolve() for arg in sys.argv[1:])))
