"""Package entrypoint shim for pip/pipx/uvx installation of unslop-text (zero external dependencies)."""
from __future__ import annotations

import pathlib
import sys

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SCRIPTS = _ROOT / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


def cli_main() -> int:
    import unslop_cli  # noqa: PLC0415

    return unslop_cli.main()


def mcp_main() -> int:
    import unslop_mcp  # noqa: PLC0415

    return unslop_mcp.serve_stdio()


__version__ = "7.0.0"
__all__ = ["cli_main", "mcp_main", "__version__"]
