"""Run the Django tests for the files you changed. The full suite runs in GitHub Actions.

    uv run python scripts/test_changed.py              # changes since origin/development, committed or not
    uv run python scripts/test_changed.py --list       # only show what would run
    uv run python scripts/test_changed.py --base HEAD  # only the uncommitted changes
    uv run python scripts/test_changed.py -- --failfast  # anything after -- goes to `manage.py test`

A changed test module runs itself. Any other changed file runs the tests of its app, plus the test modules of
other apps that import the changed module. The capacity tests run only when the
capacity check itself changed. GitHub Actions runs everything.
"""
import argparse
import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ("api", "calc", "engine", "i18n", "mawareeth", "metrics", "presentation", "presets", "public_api", "reports",
        "support", "user_auth")
# Packages whose behaviour other apps' tests check without importing the changed module itself.
ALSO = {"engine": ("presets", "presentation", "public_api"), "presentation": ("reports", "public_api"),
        "presets": ("presentation", "public_api"), "i18n": ("presentation", "public_api")}
CAPACITY = "api.test_capacity"
# Files outside the apps that the project tests read: workflows, deploy scripts, settings and dependencies.
PROJECT_FILES = (".github/", "deploy/", "scripts/", "Dockerfile", "pyproject.toml", "uv.lock", "manage.py",
                 ".python-version")


def git(*args):
    # -z output, so a path such as web/src/app/[locale]/... or a non-ASCII name is never quoted.
    return subprocess.run(("git", *args), cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout


def changed_files(base):
    start = git("merge-base", base, "HEAD").strip()
    names = git("diff", "--name-only", "--no-renames", "-z", start) + git("ls-files", "--others", "--exclude-standard", "-z")
    return sorted({name for name in names.split("\0") if name})


def is_test(path):
    return path.name == "tests.py" or (path.name.startswith("test") and path.suffix == ".py")


def module(path):
    parts = path.relative_to(ROOT).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def test_modules(app):
    return {module(path): path for path in sorted((ROOT / app).rglob("test*.py")) if is_test(path)}


def imported(path):
    """Every dotted name a file imports, wherever the import is: `from api import preview` gives api.preview."""
    package, names = module(path).split(".")[:-1], set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            parts = package[:len(package) - node.level + 1] if node.level else []
            source = ".".join(parts + ([node.module] if node.module else []))
            names.add(source)
            names.update(f"{source}.{alias.name}" for alias in node.names)
    return names


def select(files):
    """(test modules to run, {file: why nothing was selected for it})."""
    everything = {name: path for app in APPS for name, path in test_modules(app).items()}
    imports = {name: imported(path) for name, path in everything.items()}
    chosen, unmatched = set(), {}
    for name in files:
        path, app = ROOT / name, name.split("/")[0]
        if app in APPS and is_test(path):
            if path.exists():
                chosen.add(module(path))
        elif app == "presets" and name.count("/") >= 2:
            # presets/<country>/...: the registry tests, the test modules that name the country, the public parity and
            # the public document, which lists the live versions.
            country = name.split("/")[1]
            named = {test for test, source in test_modules("presets").items()
                     if any(f"{quote}{country}{end}" in source.read_text(encoding="utf-8")
                            for quote in "'\"" for end in ("'", '"', "@"))}
            chosen.update(named | {"presets.tests", "public_api.tests.test_parity", "public_api.tests.test_openapi"})
        elif app in APPS:
            if name.endswith(".md"):
                unmatched[name] = "documentation"
                continue
            for related in (app, *ALSO.get(app, ())):
                chosen.update(test_modules(related))
            if path.suffix == ".py":
                chosen.update(test for test, names in imports.items() if module(path) in names)
        elif app == "locale":
            chosen.update({**test_modules("i18n"), **test_modules("presentation"), **test_modules("calc")})
        elif name.startswith(PROJECT_FILES):
            chosen.update(test_modules("mawareeth"))
        else:
            unmatched[name] = "web app: run `npm test` in web/" if app == "web" else "no Django tests"
    # Minutes of timed workloads, and only about the capacity check.
    if CAPACITY in chosen and not any("capacity" in name for name in files):
        chosen.remove(CAPACITY)
        unmatched[CAPACITY] = "left to GitHub Actions: the capacity check did not change"
    return sorted(chosen), unmatched


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="origin/development", help="compare with this commit (default: %(default)s)")
    parser.add_argument("--list", action="store_true", help="show the selected test modules and stop")
    parser.add_argument("extra", nargs="*", help="arguments for `manage.py test`, after --")
    options = parser.parse_args()

    try:
        files = changed_files(options.base)
    except subprocess.CalledProcessError as error:
        sys.exit(f"git failed: {error.stderr.strip()}")
    chosen, unmatched = select(files)
    print(f"{len(files)} changed files since {options.base}")
    for name, reason in unmatched.items():
        print(f"  not run here: {name} ({reason})")
    if not chosen:
        print("No Django tests to run.")
        return 0
    print("Test modules:")
    for name in chosen:
        print(f"  {name}")
    if options.list:
        return 0
    # Two workers: more have run a local PostgreSQL out of memory.
    workers = "2"
    # A kept database's worker copies are not migrated again, so a changed migration needs a new one.
    keep = [] if any("/migrations/" in name for name in files) else ["--keepdb"]
    command = [sys.executable, "manage.py", "test", "--noinput", *keep, "--parallel", workers, *options.extra, *chosen]
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
