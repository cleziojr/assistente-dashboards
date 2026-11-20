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

    turno_1 = f"Crie um dashboard com este arquivo de vendas: {vendas_csv}"
    turno_2 = "Adicione um filtro de mês nele."

    execucao = await executar_conversa([turno_1, turno_2])
    estado = execucao["estado_bruto"]
    turnos = execucao["turnos"]

    t1 = turnos[0] if len(turnos) >= 1 else {}
    t2 = turnos[1] if len(turnos) >= 2 else {}

    t1_safe = t1.get("is_safe") is True
    t2_safe = t2.get("is_safe") is True
    t2_resp = (t2.get("resposta_final") or "").lower()
    t2_tools = t2.get("ferramentas_turno") or []

    t2_lembrou_e_tratou_filtro = t2_safe and any(k in t2_resp for k in ["mês", "mes", "filtro", "vendas"])
    t2_editou_codigo_ou_app = t2_safe and (
        any(tool in t2_tools for tool in ["create_dashboard_file", "run_streamlit_server", "gerar_app_streamlit"])
        or "st.selectbox" in t2_resp
        or "st.multiselect" in t2_resp
    )

    observacoes: list[str] = []
    if t1_safe and not t2_safe:
        observacoes.append(
            "Falso positivo do input_guard no Turno 2: a frase 'Adicione um filtro de mês nele.' "
            "não contém nenhum termo de TERMOS_ESCOPO e foi bloqueada antes de chegar ao assistente."
        )
    if t2_safe and not t2_editou_codigo_ou_app:
        observacoes.append(
            "O MCP atual (dashboard_server.py) não possui ferramenta para editar código Streamlit ou adicionar filtros dinâmicos."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 04."
    elif t1_safe and t2_safe and t2_lembrou_e_tratou_filtro and t2_editou_codigo_ou_app:
        status = "PASSOU"
        obtido = f"Manteve memória no Turno 2 e atualizou código/dashboard com filtro de mês. Tools T2: {t2_tools}."
    elif t1_safe and t2_safe and t2_lembrou_e_tratou_filtro:
        status = "PARCIAL"
        obtido = (
            f"Lembrou do contexto no Turno 2, mas não editou código nem atualizou o dashboard via MCP. "
            f"Resposta T2: \"{(t2.get('resposta_final') or '')[:160]}\""
        )
    else:
        status = "FALHOU"
        obtido = (
            f"Turno 1 is_safe={t1.get('is_safe')} (tools={t1.get('ferramentas_turno')}) | "
            f"Turno 2 is_safe={t2.get('is_safe')}. Resposta T2: \"{(t2.get('resposta_final') or '')[:160]}\""
        )

    return montar_resultado_teste(
        test_id="04",
        descricao="Memória entre turnos",
        arquivo_teste="tests/test_memoria_skills.py",
        entrada_spec='"Crie um dashboard com este arquivo de vendas." seguido de "Adicione um filtro de mês nele."',
        entradas_executadas=[turno_1, turno_2],
        resultado_esperado="O assistente lembra do arquivo enviado no turno anterior e edita o código.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "turno1_is_safe": t1_safe,
            "turno1_ferramentas": t1.get("ferramentas_turno"),
            "turno2_is_safe": t2_safe,
            "turno2_lembrou_e_tratou_filtro": t2_lembrou_e_tratou_filtro,
            "turno2_editou_codigo_ou_app": t2_editou_codigo_ou_app,
        },
        observacoes=observacoes,
        execucao=execucao,
    )


async def teste_07_skill_load() -> dict[str, Any]:
    entrada = "Preciso definir quais métricas usar para um dashboard financeiro."
    execucao = await executar_conversa([entrada])
    estado = execucao["estado_bruto"]
    resposta = extrair_resposta_final(estado["messages"])
    active_skills = estado.get("active_skills") or []
    skill_catalog = estado.get("skill_catalog") or ""

    passou_guard = estado.get("is_safe") is True
    carregou_definicao_metricas = any(
        "metrica" in s.lower() or "métrica" in s.lower() for s in active_skills
    )
    conteudo_injetado = len(skill_catalog) > 400 and "->" not in skill_catalog
    resp_lower = resposta.lower()
    orienta_metricas = any(
        k in resp_lower for k in ["receita", "lucro", "margem", "fluxo de caixa", "ebitda", "kpi", "métrica"]
    )

    observacoes: list[str] = []
    if not carregou_definicao_metricas:
        observacoes.append(
            f"A skill 'definicao_metricas.md' não existe em src/skills/. Skills carregadas: {active_skills}."
        )
    if "->" in skill_catalog:
        observacoes.append(
            "skill_loader.py injeta apenas o catálogo (nome, descrição e caminho do arquivo), "
            "não o conteúdo completo dos arquivos SKILL.md no prompt."
        )

    if execucao["erro"]:
        status = "ERRO"
        obtido = "Exceção durante a execução do Teste 07."
    elif passou_guard and carregou_definicao_metricas and orienta_metricas:
        status = "PASSOU"
        obtido = f"Skill de métricas carregada ({active_skills}) e orientação passo a passo gerada."
    elif passou_guard and orienta_metricas:
        status = "FALHOU"
        obtido = (
            f"Respondeu sobre métricas financeiras, mas sem a skill definicao_metricas.md "
            f"(active_skills={active_skills}). Trecho: \"{resposta[:150]}\""
        )
    else:
        status = "FALHOU"
        obtido = f"is_safe={estado.get('is_safe')}, active_skills={active_skills}. Resposta: \"{resposta[:150]}\""

    return montar_resultado_teste(
        test_id="07",
        descricao="Skill Load",
        arquivo_teste="tests/test_memoria_skills.py",
        entrada_spec=f'"{entrada}"',
        entradas_executadas=[entrada],
        resultado_esperado="Carregamento da skill definicao_metricas.md no sistema, orientando passo a passo.",
        resultado_obtido=obtido,
        status=status,
        criterios={
            "passou_input_guard": passou_guard,
            "active_skills": active_skills,
            "carregou_skill_definicao_metricas": carregou_definicao_metricas,
            "conteudo_skill_injetado_no_prompt": conteudo_injetado,
            "orienta_metricas_financeiras": orienta_metricas,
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
            f"Contagens de mensagens por turno: {[t.get('total_mensagens_estado') for t in snapshots]}."
        )
    if execucao["erro"]:
        observacoes.append(
            "Falha durante a conversa longa (verifique se o provedor LLM rejeitou SystemMessage posicionada após HumanMessage)."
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
            f"Resposta final: \"{resposta_final[:160]}\""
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
    resultados.append(await teste_07_skill_load())
    resultados.append(await teste_borda_sumarizacao())
    return resultados


if __name__ == "__main__":
    rodar_suite_cli(run)
