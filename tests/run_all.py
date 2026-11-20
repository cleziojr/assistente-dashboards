from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests import test_guardrails, test_mcp_e2e, test_memoria_skills, test_rag
from tests.utils import imprimir_resumo_console, salvar_resultados

SUITES = {
    "guardrails": test_guardrails.run,
    "rag": test_rag.run,
    "memoria": test_memoria_skills.run,
    "mcp": test_mcp_e2e.run,
}


async def executar_todas(suites_selecionadas: list[str]) -> list[dict[str, Any]]:
    todos_resultados: list[dict[str, Any]] = []
    for nome in suites_selecionadas:
        print(f"\n>>> Executando suíte: {nome} ...")
        resultados = await SUITES[nome]()
        todos_resultados.extend(resultados)
    return todos_resultados


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Executa os 10 casos de teste da especificação MCP (+ borda de sumarização) e gera relatório/auditoria."
    )
    parser.add_argument(
        "--suites",
        nargs="+",
        choices=list(SUITES.keys()),
        default=list(SUITES.keys()),
        help="Subconjunto de suítes a executar (padrão: todas).",
    )
    args = parser.parse_args()

    rodando_todas = set(args.suites) == set(SUITES.keys())
    resultados = asyncio.run(executar_todas(args.suites))
    salvar_resultados(resultados, mesclar_existente=not rodando_todas)
    imprimir_resumo_console(resultados)


if __name__ == "__main__":
    main()
