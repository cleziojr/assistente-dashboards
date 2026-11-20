import shutil
import sys
from pathlib import Path

PROJETO_RAIZ = Path(__file__).resolve().parents[2]
DIRETORIO_DATA = str(PROJETO_RAIZ / "data")
DIRETORIO_SKILLS = str(PROJETO_RAIZ / "src" / "skills")


def localizar_npx() -> str | None:
    """Localiza o binário npx no virtualenv atual (nodejs-wheel) ou no PATH do sistema."""
    scripts_dir = Path(sys.executable).parent
    for nome in ("npx", "npx.cmd"):
        candidato = scripts_dir / nome
        if candidato.exists():
            return str(candidato)
    return shutil.which("npx") or shutil.which("npx.cmd")


npx_path = localizar_npx()

MCP_CONFIG = {
    "dashboard": {
        "command": sys.executable,
        "args": ["-m", "src.mcp.dashboard_server"],
        "transport": "stdio",
    },
}

if npx_path:
    MCP_CONFIG["filesystem"] = {
        "command": npx_path,
        "args": [
            "-y",
            "@modelcontextprotocol/server-filesystem",
            DIRETORIO_DATA,
            DIRETORIO_SKILLS,
        ],
        "transport": "stdio",
    }
