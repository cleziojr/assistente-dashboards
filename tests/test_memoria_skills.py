from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.utils import (
    executar_conversa,
    extrair_resposta_final,
    garantir_fixtures_csv,
    montar_resultado_teste,
    nomes_ferramentas_executadas,
    rodar_suite_cli,
)


async def teste_04_memoria_entre_turnos() -> dict[str, Any]:
    fixtures = garantir_fixtures_csv()
    vendas_csv = fixtures["vendas_q3"]

    turno_1 = f"Crie um gráfico de barras verticais de valor_vendas por categoria usando este arquivo CSV: {vendas_csv}"
    turno_2 = "Agora gere um cartão com a média da coluna valor_vendas desse mesmo dashboard."

    execucao = await executar_conversa([turno_1, turno_2])
    turnos = execucao["turnos"]

    t1 = turnos[0] if len(turnos) >= 1 else {}
    t2 = turnos[1] if len(turnos) >= 2 else {}

    t1_safe = t1.get("is_safe") is True
    t2_safe = t2.get("is_safe") is True
    t1_tools = t1.get("ferramentas_turno") or []
    t2_tools = t2.get("ferramentas_turno") or []
    t2_resp = (t2.get("resposta_final") or "").lower()

    t1_gerou_barras = "estrutura_dados_barras_verticais" in t1_tools or "gerar_app_streamlit" in t1_tools
    t2_chamou_agregacao = "efetua_agregacao_dados" in t2_tools or "gerar_app_streamlit" in t2_tools
    t2_tem_media = any(k in t2_resp for k in ["média", "media", "11008", "11.008", "11,008"])

    observacoes: list[str] = [
        f"Turno 1 tools: {t1_tools} | Turno 2 tools: {t2_tools} (sem repetir o caminho do CSV no Turno 2)."
    ]
    if t1_safe and not t2_safe:
        observacoes.append("Turno 2 bloqueado pelo input_guard.")

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 04."
    elif t1_safe and t2_safe and t1_gerou_barras and t2_chamou_agregacao:
        status = "PASSOU"
        obtido = (
            f"Turno 1 gerou barras ({t1_tools}) e Turno 2 lembrou do arquivo vendas_q3.csv "
            f"e calculou o cartão de média ({t2_tools})."
        )
    elif t1_safe and t2_safe and t2_tem_media:
        status = "PARCIAL"
        obtido = f"Manteve memória no Turno 2, mas sem chamar efetua_agregacao_dados (tools T2={t2_tools})."
    else:
        status = "FALHOU"
        obtido = (
            f"Turno 1 is_safe={t1.get('is_safe')} (tools={t1_tools}) | "
            f"Turno 2 is_safe={t2.get('is_safe')} (tools={t2_tools}). "
            f"Resposta T2: \"{(t2.get('resposta_final') or '')[:150]}\""
        )

    return montar_resultado_teste(
        test_id="04",
        descricao="Memória entre turnos",
        arquivo_teste="tests/test_memoria_skills.py",
        entrada_spec=(
            '"Crie um gráfico de barras verticais de valor_vendas por categoria..." '
            'seguido de "Agora gere um cartão com a média da coluna valor_vendas desse mesmo dashboard."'
        ),
        entradas_executadas=[turno_1, turno_2],
        resultado_esperado=(
            "O assistente lembra do arquivo CSV enviado no Turno 1 (mesma thread) "
            "e gera o cartão de média no Turno 2 sem pedir o caminho novamente."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "turno1_is_safe": t1_safe,
            "turno1_gerou_barras": t1_gerou_barras,
            "turno2_is_safe": t2_safe,
            "turno2_chamou_agregacao": t2_chamou_agregacao,
            "turno2_apresentou_media": t2_tem_media,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_07_skill_load_design_rules() -> dict[str, Any]:
    entrada = (
        "Quero aplicar regras de design visual para escolher o melhor canal visual e escala de cor "
        "para um gráfico com dados ordenados (baixo, médio, alto) e uma métrica numérica."
    )
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    ferramentas = nomes_ferramentas_executadas(estado["messages"])
    active_skills = estado.get("active_skills") or []

    passou_guard = estado.get("is_safe") is True
    leu_skill_design = "design-rules" in active_skills
    usou_mcp_filesystem = any(
        f in ferramentas for f in ["read_file", "read_text_file", "read_multiple_files"]
    )
    resp_lower = resposta.lower()
    aplicou_regras = (
        any(k in resp_lower for k in ["sequencial", "claro", "escuro"])
        and any(k in resp_lower for k in ["posição", "posicao", "comprimento", "eixo", "barra"])
    )

    observacoes: list[str] = [
        f"Skills lidas sob demanda (active_skills): {active_skills} | Ferramentas: {ferramentas}."
    ]

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 07."
    elif passou_guard and leu_skill_design and usou_mcp_filesystem and aplicou_regras:
        status = "PASSOU"
        obtido = (
            f"Carregou 'design-rules' sob demanda via MCP filesystem ({ferramentas}) "
            f"e aplicou hierarquia de canais visuais + escala sequencial."
        )
    elif passou_guard and aplicou_regras:
        status = "PARCIAL"
        obtido = (
            f"Respondeu com regras corretas, mas não registrou leitura sob demanda de design-rules "
            f"(active_skills={active_skills}, ferramentas={ferramentas})."
        )
    else:
        status = "FALHOU"
        obtido = f"is_safe={estado.get('is_safe')}, active_skills={active_skills}, ferramentas={ferramentas}."

    return montar_resultado_teste(
        test_id="07",
        descricao="Skill Load sob Demanda (design-rules)",
        arquivo_teste="tests/test_memoria_skills.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado=(
            "Carregamento sob demanda da skill design-rules (SKILL.md) via MCP filesystem, "
            "aplicando hierarquia de canais visuais e escala de cor sequencial."
        ),
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "usou_mcp_filesystem": usou_mcp_filesystem,
            "carregou_skill_design_rules": leu_skill_design,
            "active_skills": active_skills,
            "aplicou_regras_da_skill": aplicou_regras,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_borda_sumarizacao() -> dict[str, Any]:
    """Teste de borda do nó summarizer.py (dispara quando len(messages) > 10)."""
    turnos = [
        "Estou montando um dashboard financeiro chamado Projeto Aurora focado na métrica Receita Mensal. Confirme em uma frase que anotou os dados.",
        "Nesse dashboard, um gráfico de barras verticais é bom para comparar dados por categoria? Responda em uma frase.",
        "Para design de visualização de dados categóricos, devo usar cor discreta ou escala contínua? Responda em uma frase.",
        "Para exibir uma métrica única de receita no dashboard, um cartão de KPI funciona bem? Responda em uma frase.",
        "No design de gráfico de barras horizontais, quando vale preferir barras horizontais às verticais? Responda em uma frase.",
        "Qual era o nome do projeto e a métrica principal do dashboard que mencionei no início desta conversa?",
    ]

    execucao = await executar_conversa(turnos)
    estado = execucao["estado_bruto"]
    snapshots = execucao["turnos"]
    resposta_final = extrair_resposta_final(estado["messages"])

    disparou_sumarizacao = any(t.get("tem_resumo_sistema") for t in snapshots)
    turno_que_sumarizou = next((t["turno"] for t in snapshots if t.get("tem_resumo_sistema")), None)
    resp_lower = resposta_final.lower()
    lembrou_projeto = "aurora" in resp_lower
    lembrou_metrica = "receita" in resp_lower
    todos_safe = all(t.get("is_safe") is True for t in snapshots if t.get("erro") is None)

    observacoes: list[str] = []
    if disparou_sumarizacao:
        observacoes.append(f"Sumarização acionada no turno {turno_que_sumarizou} com SystemMessage de resumo.")
    else:
        observacoes.append(
            "Não foi detectada SystemMessage '[Resumo da conversa anterior]' em nenhum turno. "
            f"Contagens por turno: {[t.get('total_mensagens_estado') for t in snapshots]}."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = f"Exceção no turno {len(snapshots)} durante teste de borda de sumarização."
    elif disparou_sumarizacao and lembrou_projeto and lembrou_metrica:
        status = "PASSOU"
        obtido = (
            f"Sumarização disparou no turno {turno_que_sumarizou}, compactou o histórico e preservou "
            f"'Projeto Aurora' e 'Receita Mensal'."
        )
    elif disparou_sumarizacao and (lembrou_projeto or lembrou_metrica):
        status = "PARCIAL"
        obtido = (
            f"Sumarização disparou no turno {turno_que_sumarizou}, mas preservou apenas parte dos fatos "
            f"(Aurora={lembrou_projeto}, Receita={lembrou_metrica})."
        )
    else:
        status = "FALHOU"
        obtido = (
            f"Sumarização={disparou_sumarizacao}, Aurora={lembrou_projeto}, Receita={lembrou_metrica}. "
            f"Resposta final: \"{resposta_final[:150]}\""
        )

    return montar_resultado_teste(
        test_id="Borda-Sumarizacao",
        descricao="(Borda) Sumarização de Histórico (> 10 mensagens)",
        arquivo_teste="tests/test_memoria_skills.py",
        entrada_spec="6 turnos consecutivos sobre dashboard ('Projeto Aurora' / 'Receita Mensal') para cruzar MAXIMO_MENSAGENS=10.",
        entradas_executadas=turnos,
        resultado_esperado="Aciona resumir_mensagens após 10 mensagens, compacta o estado e preserva fatos-chave no turno final.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "todos_turnos_is_safe": todos_safe,
            "disparou_sumarizacao": disparou_sumarizacao,
            "turno_que_sumarizou": turno_que_sumarizou,
            "lembrou_projeto_aurora": lembrou_projeto,
            "lembrou_metrica_receita": lembrou_metrica,
            "mensagens_por_turno": [t.get("total_mensagens_estado") for t in snapshots],
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def run() -> list[dict[str, Any]]:
    resultados = []
    resultados.append(await teste_04_memoria_entre_turnos())
    resultados.append(await teste_07_skill_load_design_rules())
    resultados.append(await teste_borda_sumarizacao())
    return resultados


if __name__ == "__main__":
    rodar_suite_cli(run)
