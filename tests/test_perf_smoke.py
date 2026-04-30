"""Performance smoke tests — guard the import-time SLO.

Runs in the default unit suite. Subprocess gives a clean Python so caches
from earlier imports don't mask regressions.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap


def test_import_doc2md_under_2_seconds() -> None:
    code = textwrap.dedent(
        """
        import time
        t0 = time.perf_counter()
        import doc2md  # noqa: F401
        elapsed = time.perf_counter() - t0
        print(f"{elapsed:.3f}")
        """
    ).strip()
    completed = subprocess.run(
        [sys.executable, "-c", code], check=True, capture_output=True, text=True
    )
    elapsed = float(completed.stdout.strip())
    assert elapsed < 2.0, f"doc2md import took {elapsed:.2f}s — over 2s SLO"


def test_lazy_attribute_does_not_trigger_engine_imports() -> None:
    """`from doc2md import EngineError` must not pull api_lib (and engines)."""
    code = textwrap.dedent(
        """
        import sys
        from doc2md import EngineError  # noqa: F401
        assert "doc2md.api_lib" not in sys.modules
        assert "doc2md.engines.markitdown_adapter" not in sys.modules
        assert "doc2md.engines.docling_adapter" not in sys.modules
        """
    ).strip()
    subprocess.run([sys.executable, "-c", code], check=True)
