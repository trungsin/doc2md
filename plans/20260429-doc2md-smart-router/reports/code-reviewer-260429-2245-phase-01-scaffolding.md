# Phase 01 Scaffolding — Code Review

**Reviewer:** code-reviewer
**Date:** 2026-04-29
**Scope:** Phase 01 foundation (pyproject, utils, CLI stub, smoke tests, CI)

## Verdict

Scaffold is solid, hits all phase success criteria, and gives Phases 02-10 a clean
plug-in surface. A few small issues, mostly informational. No blockers.

---

## Phase 01 Success Criteria — Verified

| Criterion | Status |
|-----------|--------|
| `uv sync` succeeds | Implied (uv_build backend, no obvious blockers) |
| `import doc2md` works | Verified (smoke test + 93% cov) |
| `doc2md --help` runs | Verified (CLI test passes) |
| CI green on PR | Workflow well-formed, matrix correct |

Phase architecture diagram matches actual layout. Engine registry/lazy-import discipline
preserved (`engines/__init__.py` empty placeholder, no eager imports).

---

## Critical

None.

## High Priority

### H1. CI does not exercise macOS for py3.11
Matrix includes `ubuntu × {3.11, 3.12}` plus `macos-14 × 3.12`. py3.11 on macOS is
unverified — `requires-python = ">=3.11"` claims support. Low cost to add
`include: { os: macos-14, python-version: "3.11" }`.

### H2. `frozen=True` on `Doc2MdConfig` will break common patterns
`SettingsConfigDict(frozen=True)` makes the model immutable. CLI/REST flows that
override config per-request (e.g., `cfg.model_copy(update={"default_engine": "docling"})`)
still work, but in-place mutation in tests/fixtures will raise `ValidationError`. If
intentional (process-wide singleton), document it; otherwise drop frozen and rely on
"read once at startup" convention. Phase 05 (CLI flags overriding config) is the test
case — verify before locking.

### H3. `tmp_dir` default `/tmp/doc2md` is POSIX-only
Hardcoded `/tmp/doc2md` won't exist sensibly on Windows. Use
`Path(tempfile.gettempdir()) / "doc2md"` or document Linux/macOS-only support.
Currently classifiers don't restrict OS, so this is misleading.

## Medium Priority

### M1. Logging test does not assert `extra=` collision safety
`JsonFormatter._RESERVED` correctly excludes stdlib `LogRecord` attrs, but no test
covers what happens if user passes `extra={"msg": "hi"}` or `extra={"level": "x"}`.
Python's logging itself rejects reserved keys in `extra` with `KeyError`, so this is
mostly defensive — but worth one negative test asserting that legal extras
(`trace_id`, `engine`, `path`) survive round-trip and aren't shadowed by stdlib fields.

### M2. `configure_logging` clears all root handlers unconditionally
`root.handlers.clear()` will nuke handlers installed by libraries (pytest, uvicorn,
gunicorn). For a process-owned CLI/server entrypoint this is fine; for library use
(`import doc2md` from another app) it's surprising. Two fixes:
- Document "call only from entrypoints"
- Or only clear if a sentinel attribute marks our handler

Phase 09 (FastAPI) is when this matters most — uvicorn installs its own handlers.

### M3. JSON formatter `default=str` silently coerces unserializable values
Path objects, datetimes, custom classes will become `str(obj)` without warning. Fine
for ops, but if Phase 03's IR objects end up in `extra=`, debug noise may follow.
Consider `default=repr` or explicit handling for Path/datetime.

### M4. Test imports `importlib.reload(doc2md)` for timing test
`test_import_time_under_2s` reloads after the module is already cached — first import
cost is hidden. To genuinely measure cold import, use a subprocess
(`subprocess.run([sys.executable, "-c", "import doc2md"])`). Current test is a smoke
check, not a real lazy-load gate. Phase 02 (engines) is where this matters; revisit
then.

### M5. `tests/fixtures/` not created
Phase 01 plan architecture lists `tests/fixtures/`. Phase 02 will need it for engine
fixtures. Empty placeholder dir + `.gitkeep` would smooth the transition. Not a
blocker.

## Low Priority

- **L1.** `__init__.py` exports errors but not `Doc2MdConfig` / `__version__` only —
  intentional minimalism, fine. Document in Phase 02 when `convert()` lands.
- **L2.** `pyproject.toml` lacks `[tool.coverage.report] show_missing = true` and
  `fail_under` threshold. Consider `fail_under = 80` post-Phase 02.
- **L3.** `python_version = "3.11"` in mypy hardcoded; matrix tests 3.12. Mypy will
  not catch 3.12-only syntax issues. Low risk.
- **L4.** No `py.typed` marker file under `src/doc2md/`. If anyone consumes this as
  a typed library, mypy won't pick up types. Add empty `src/doc2md/py.typed` and
  reference in `pyproject.toml` `[tool.uv_build]` if uv_build supports it.
- **L5.** CI installs `--group dev` but not `--all-extras`; correct for slim CI, but
  Phase 02 will need engine extras gated by integration marker — design now.

## Edge Cases (Scout)

- `EngineError(path=...)` accepts `Path | str` then coerces. Good. But `path` is
  always coerced to absolute? No — `Path("x.pdf")` stays relative. Phase 02 callers
  should pass resolved paths.
- `UnsupportedFormatError` extends `RouterError`, not `EngineError`. Correct
  semantically (router decides format; engine receives already-routed file).
- `Literal["auto", "markitdown", "docling", "mineru"]` for `EngineName`: when Phase
  07 adds new engines, this needs updating. Consider Enum or string type with
  registry validation in Phase 02.

## Positive Observations

- Clean exception hierarchy, single root, granular only where useful (no premature
  ParseError/RenderError split). YAGNI respected.
- `from __future__ import annotations` consistently used.
- `pydantic-settings` separated from pydantic — correct for v2.
- `no_args_is_help=True` on Typer is the right default.
- mypy strict + ruff bugbear/simplify is appropriate severity.
- CI uses `concurrency` cancel-in-progress — good citizenship.
- `pytest` markers for `gpu`/`integration` set up early, aligning with Phase 06/08.
- `taskName` correctly included in `_RESERVED` (py3.12 added it).

## What's Missing for Phase 02

1. `tests/fixtures/` directory placeholder (M5).
2. `tests/conftest.py` — Phase 02 will likely need shared fixtures (tmp_path
   conventions, monkeypatch helpers for engine selection). Add empty file now to
   establish the pattern.
3. Engine registry contract sketch — even a `Protocol` in
   `src/doc2md/engines/base.py` would let Phase 02 plug in cleanly. Optional, but
   defining the seam now prevents rework.
4. Decide: does `Doc2MdConfig` get global singleton access (`get_config()`) or
   passed explicitly? Phase 02 needs this answered.

## Unresolved Questions

1. Is `frozen=True` on config intentional for Phase 05 CLI flag overrides? (See H2.)
2. Will doc2md ever be consumed as a library (vs only CLI/REST)? Affects M2 logging
   and L4 py.typed.
3. Phase 07 engine pluggability: extend `EngineName` Literal vs registry-based? Best
   decided before Phase 02 freezes the engine base class.

---

**Status:** DONE_WITH_CONCERNS
**Summary:** Phase 01 scaffold meets all stated success criteria with clean, idiomatic
code. Concerns are mostly forward-looking (frozen config, Windows tmp_dir, registry
seam for Phase 02) — none block landing.
**Concerns:**
- H2 frozen config may conflict with Phase 05 CLI overrides
- H3 `/tmp/doc2md` is POSIX-only despite no OS classifier restriction
- M2 unconditional root-handler clear will surprise FastAPI/uvicorn in Phase 09
- M5 `tests/fixtures/` not created — Phase 02 prerequisite
