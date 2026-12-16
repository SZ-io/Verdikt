"""Rules that keep the package structure as docs/architecture.md describes it.

The source is read with ast, never imported, so no module runs and no setting is read. Imports
anywhere in a file count, including those under "if TYPE_CHECKING:" and inside functions: the
checks are stricter than Python itself.
"""

import ast
from pathlib import Path

SRC = Path(__file__).parents[1] / "src" / "verdikt"


def our_sources() -> dict[str, str]:
    """Every module of the app, keyed by its path under src/verdikt, e.g. "llm/fake.py"."""
    return {path.relative_to(SRC).as_posix(): path.read_text() for path in SRC.rglob("*.py")}


def package_of(path: str) -> str:
    """The top-level part of the app a file belongs to: "llm/fake.py" -> "llm",
    "runner.py" -> "runner"."""
    first = path.split("/")[0]
    return first.removesuffix(".py")


def imported_modules(path: str, source: str) -> set[str]:
    """Every module a file imports, as dotted names, with relative imports resolved."""
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative: start from the file's own package
                here = ["verdikt", *path.split("/")[:-1]]
                base = here[: len(here) - (node.level - 1)]
                name = ".".join(base + ([node.module] if node.module else []))
            else:
                name = node.module or ""
            modules.add(name)
            if name == "verdikt":  # "from verdikt import llm" imports the llm package
                modules |= {f"verdikt.{alias.name}" for alias in node.names}
    return modules


def package_imports(sources: dict[str, str]) -> dict[str, set[str]]:
    """Which parts of the app each part imports from, ignoring imports inside itself."""
    graph: dict[str, set[str]] = {}
    for path, source in sources.items():
        if path == "__init__.py":
            continue
        package = package_of(path)
        targets = graph.setdefault(package, set())
        for module in imported_modules(path, source):
            parts = module.split(".")
            if parts[0] == "verdikt" and len(parts) > 1 and parts[1] != package:
                targets.add(parts[1])
    return graph


def find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    """One import cycle as a list of parts that starts and ends with the same part, or None."""
    done: set[str] = set()

    def visit(node: str, path: list[str]) -> list[str] | None:
        if node in path:
            return path[path.index(node) :] + [node]
        if node in done:
            return None
        for target in sorted(graph.get(node, ())):
            cycle = visit(target, path + [node])
            if cycle:
                return cycle
        done.add(node)
        return None

    for node in sorted(graph):
        cycle = visit(node, [])
        if cycle:
            return cycle
    return None


def httpx_outside_llm(sources: dict[str, str]) -> list[str]:
    """The files outside llm/ that import httpx."""
    return sorted(
        path
        for path, source in sources.items()
        if package_of(path) != "llm"
        and any(m == "httpx" or m.startswith("httpx.") for m in imported_modules(path, source))
    )


DATABASE_LIBRARIES = ("sqlmodel", "sqlalchemy")


def database_imports_outside_storage(sources: dict[str, str]) -> list[str]:
    """The files outside storage/ that import sqlmodel or sqlalchemy."""
    return sorted(
        path
        for path, source in sources.items()
        if package_of(path) != "storage"
        and any(
            m == library or m.startswith(f"{library}.")
            for m in imported_modules(path, source)
            for library in DATABASE_LIBRARIES
        )
    )


# --- The rules, on the real source ---------------------------------------------------------


def test_the_import_graph_is_read_from_the_real_source():
    graph = package_imports(our_sources())

    # A few edges that must exist, so an empty or broken graph cannot pass the cycle check.
    assert {"answers", "llm", "prompts", "lineup"} <= graph["hearing"]
    assert "outputs" in graph["llm"]  # under "if TYPE_CHECKING:" only, still counted
    assert graph["case"] == set()
    # The hearing page's package (#68) is in the graph, so the cycle check covers it.
    assert {"case", "outputs", "answers", "labels"} <= graph["page"]
    assert "page" in graph["main"]


def test_no_import_cycles_between_packages():
    cycle = find_cycle(package_imports(our_sources()))

    assert cycle is None, f"import cycle: {' -> '.join(cycle)}"


def test_only_llm_imports_httpx():
    sources = our_sources()

    assert httpx_outside_llm(sources) == []
    assert "import httpx" in sources["llm/openrouter.py"]  # the check sees real imports


def test_only_storage_imports_the_database_libraries():
    sources = our_sources()

    assert database_imports_outside_storage(sources) == []
    assert "from sqlmodel import" in sources["storage/models.py"]  # the check sees real imports


def test_storage_sits_between_main_and_the_runner():
    graph = package_imports(our_sources())

    assert "storage" in graph["main"]  # the lifespan opens the store
    assert "runner" in graph["storage"]
    assert "storage" not in graph["runner"]  # the runner hands over EndedHearing, unaware


def test_reopen_joins_the_runner_and_the_store_and_the_runner_knows_neither():
    graph = package_imports(our_sources())

    assert {"runner", "storage"} <= graph["reopen"]  # memory first, then the store
    assert "reopen" in graph["main"]  # the page, the stream (and the export) use it
    assert "reopen" not in graph["runner"]
    assert "reopen" not in graph["storage"]


def test_real_joins_the_credit_and_the_runner_and_neither_knows_it():
    graph = package_imports(our_sources())

    assert {"llm", "runner"} <= graph["real"]
    assert "real" in graph["main"]
    assert not [part for part, uses in graph.items() if "real" in uses and part != "main"]


def test_the_page_package_never_imports_the_store():
    """The past hearings page (#85) takes the store's summaries through a protocol: the page
    package builds data from what it is given and never reads the database itself."""
    graph = package_imports(our_sources())

    assert "storage" not in graph["page"]
    assert "runner" not in graph["page"]


# --- The checks fail on bad examples, so a broken check cannot pass silently ---------------


def test_the_cycle_check_finds_a_fake_cycle():
    sources = {
        "alpha/one.py": "from verdikt.beta import thing\n",
        "beta/two.py": "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from verdikt.alpha.one import other\n",
        "gamma.py": "import verdikt.alpha\n",
    }

    assert find_cycle(package_imports(sources)) == ["alpha", "beta", "alpha"]


def test_the_cycle_check_resolves_relative_imports_and_package_imports():
    sources = {
        "alpha/one.py": "from ..beta import thing\n",
        "beta/two.py": "from verdikt import alpha\n",
    }

    assert package_imports(sources) == {"alpha": {"beta"}, "beta": {"alpha"}}
    assert find_cycle(package_imports(sources)) is not None


def test_the_cycle_check_ignores_imports_inside_one_package():
    sources = {
        "alpha/one.py": "from verdikt.alpha.two import thing\n",
        "alpha/two.py": "from verdikt.alpha.one import other\n",
    }

    assert find_cycle(package_imports(sources)) is None


def test_the_httpx_check_finds_a_fake_import_outside_llm():
    sources = {
        "llm/client.py": "import httpx\n",
        "hearing/engine.py": "def call():\n    import httpx\n",
        "runner.py": "from httpx import AsyncClient\n",
        "main.py": "import httpxlike\n",  # a different module, not httpx
    }

    assert httpx_outside_llm(sources) == ["hearing/engine.py", "runner.py"]


def test_the_database_check_finds_a_fake_import_outside_storage():
    sources = {
        "storage/db.py": "from sqlalchemy import create_engine\n",
        "runner.py": "def save():\n    import sqlmodel\n",
        "main.py": "from sqlalchemy.orm import Session\n",
        "page/data.py": "import sqlalchemylike\n",  # a different module
    }

    assert database_imports_outside_storage(sources) == ["main.py", "runner.py"]
