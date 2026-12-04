from datetime import date

from cerebro import dia
from cerebro.cli import main

HOJE = date(2026, 10, 9)  # sexta

TAREFAS = """# Tarefas

## Pessoal
- [ ] Pagar a conta 📅 2026-10-07
- [ ] Ligar para o banco 📅 2026-10-09
- [ ] Mandar follow-up da entrevista 📅 2026-10-13
- [ ] Coisa para daqui a um mês 📅 2026-11-09
- [ ] Ler um livro
- [x] Renovar domínio 📅 2026-10-01 ✅ 2026-10-01
"""

FILA = """# Para o Claude
- [ ] Procurar 5 vagas novas de IA júnior
- [x] Rascunhar agradecimento da entrevista ✅ 2026-10-08 → [[Agradecimento]]
- [x] Coisa antiga ✅ 2026-09-01
"""


def _cofre(tmp_path):
    (tmp_path / "Tarefas.md").write_text(TAREFAS, encoding="utf-8")
    (tmp_path / "Para o Claude.md").write_text(FILA, encoding="utf-8")
    (tmp_path / "Rascunhos").mkdir()
    (tmp_path / "Rascunhos" / "Agradecimento.md").write_text("---\nstatus: revisar\n---\nOi", encoding="utf-8")
    (tmp_path / "Rascunhos" / "Velho.md").write_text("---\nstatus: enviado\n---\nOi", encoding="utf-8")
    (tmp_path / "Rascunhos" / "Rascunhos.md").write_text("# Rascunhos\nCada um tem `status: revisar` até ser usado.",
                                                          encoding="utf-8")
    return tmp_path


def test_le_tarefas_com_prazo_e_conclusao(tmp_path):
    tarefas = dia.ler_tarefas(_cofre(tmp_path) / "Tarefas.md")
    assert len(tarefas) == 6
    assert tarefas[0].titulo == "Pagar a conta" and tarefas[0].prazo == date(2026, 10, 7)
    assert tarefas[-1].feito and tarefas[-1].feito_em == date(2026, 10, 1)


def test_hoje_separa_atrasado_hoje_semana_e_mostra_o_que_o_claude_fez(tmp_path):
    texto = dia.gerar_hoje(_cofre(tmp_path), HOJE).read_text(encoding="utf-8")
    assert "# Hoje · sexta 09/10" in texto
    atrasado = texto.split("## ⚠️ Atrasado")[1].split("##")[0]
    assert "Pagar a conta · quarta 07/10" in atrasado
    assert "Ligar para o banco" in texto.split("## Hoje\n")[1].split("##")[0]
    semana = texto.split("## Próximos 7 dias")[1].split("##")[0]
    assert "Mandar follow-up da entrevista · terça 13/10" in semana and "daqui a um mês" not in semana
    assert "Renovar domínio" not in texto  # feita
    revisar = texto.split("## Para você revisar")[1].split("##")[0]
    assert "[[Agradecimento]]" in revisar and "Velho" not in revisar  # só rascunho com status: revisar
    assert "[[Rascunhos]]" not in revisar  # nota-índice que só menciona o status no texto
    feito = texto.split("## O Claude fez")[1].split("##")[0]
    assert "Rascunhar agradecimento" in feito and "Coisa antiga" not in feito
    assert "## Na fila do Claude (1)" in texto


def test_rotina_usa_o_executor_regera_hoje_e_registra_no_diario(tmp_path):
    raiz = _cofre(tmp_path)
    recebido = {}

    def executor(texto, raiz_):
        recebido["texto"] = texto
        fila = raiz_ / "Para o Claude.md"
        fila.write_text(fila.read_text(encoding="utf-8").replace(
            "- [ ] Procurar 5 vagas", "- [x] Procurar 5 vagas") .replace("júnior\n", "júnior ✅ 2026-10-09\n"),
            encoding="utf-8")
        return "Achei 5 vagas."

    saida = dia.rodar_rotina(raiz, executor, hoje=HOJE)
    assert saida == "Achei 5 vagas."
    assert "NÃO faça" in recebido["texto"] and "Regras.md" in recebido["texto"]
    assert "## Na fila do Claude (0)" in (raiz / "Hoje.md").read_text(encoding="utf-8")
    assert "Achei 5 vagas." in (raiz / "Diario" / "2026-10-09.md").read_text(encoding="utf-8")


def test_rotina_nao_libera_ferramentas_de_acao_externa():
    proibidas = ("Bash", "PowerShell", "mcp__")
    for f in dia.FERRAMENTAS_ROTINA:
        assert not f.startswith(proibidas) or "(cerebro:*)" in f


def test_cli_hoje(tmp_path, capsys):
    raiz = _cofre(tmp_path)
    assert main(["--cofre", str(raiz), "hoje"]) == 0
    assert (raiz / "Hoje.md").exists()


def test_criacao_libera_testes_e_commit_local_mas_nunca_publicar():
    assert "Bash(git commit:*)" in dia.FERRAMENTAS_CRIACAO and "PowerShell(pytest:*)" in dia.FERRAMENTAS_CRIACAO
    assert "Bash(pip install:*)" in dia.FERRAMENTAS_CRIACAO and "Bash(npm:*)" in dia.FERRAMENTAS_CRIACAO
    for f in dia.FERRAMENTAS_CRIACAO + dia.FERRAMENTAS_ROTINA:
        assert "push" not in f and "gh" not in f.split("(")[-1]


def test_instrucao_muda_com_pasta_de_projetos(tmp_path):
    from pathlib import Path

    com = dia.instrucao_rotina(HOJE, Path("C:/projetos"))
    sem = dia.instrucao_rotina(HOJE)
    assert "Como criar.md" in com and "NUNCA faz push" in com and dia.NOVO_REPO in com
    assert "não há pasta de projetos" in sem


def test_projeto_pronto_aparece_para_revisar(tmp_path):
    raiz = _cofre(tmp_path)
    (raiz / "Projetos").mkdir()
    (raiz / "Projetos" / "meu-projeto.md").write_text("---\nstatus: pronto para revisar\n---\n# x", encoding="utf-8")
    (raiz / "Projetos" / "outro.md").write_text("---\nstatus: construindo\n---\n# y", encoding="utf-8")
    revisar = dia.gerar_hoje(raiz, HOJE).read_text(encoding="utf-8").split("## Para você revisar")[1].split("##")[0]
    assert "[[meu-projeto]]" in revisar and "outro" not in revisar


def test_calendario_um_por_dia_e_aparece_no_hoje(tmp_path):
    raiz = _cofre(tmp_path)
    assert dia.agendar(raiz, "a", HOJE) == HOJE
    assert dia.agendar(raiz, "b", HOJE) == date(2026, 10, 10)  # padrão: todo dia
    assert dia.agendar(raiz, "c", HOJE, so_dias_uteis=True) == date(2026, 10, 13)  # sexta → terça (fim de semana + feriado)
    assert dia.agendar(raiz, "a", HOJE) == HOJE  # já agendado: não duplica
    texto = dia.gerar_hoje(raiz, HOJE).read_text(encoding="utf-8")
    publicar = texto.split("Publicar hoje")[1].split("##")[0]
    assert "[[a]]" in publicar and "[[b]]" not in publicar


def test_so_dias_uteis_e_reorganizar(tmp_path):
    raiz = _cofre(tmp_path)
    assert dia.agendar(raiz, "a", HOJE) == HOJE  # sexta
    assert dia.agendar(raiz, "b", HOJE, so_dias_uteis=True) == date(2026, 10, 13)  # pula fim de semana e o feriado de 12/10
    novo = dict(dia.reorganizar(raiz, date(2026, 10, 10), so_dias_uteis=True))
    assert novo == {"a": date(2026, 10, 13), "b": date(2026, 10, 14)}


def _repo_com_origem(tmp_path, nome):
    import subprocess

    origem = tmp_path / "remotos" / f"{nome}.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origem)], check=True)
    pasta = tmp_path / "projetos" / nome
    pasta.mkdir(parents=True)

    def git(*a):
        return subprocess.run(["git", "-C", str(pasta), *a], capture_output=True, text=True, check=True).stdout

    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    git("remote", "add", "origin", str(origem))
    (pasta / "a.txt").write_text("1", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "inicio")
    git("push", "-q", "-u", "origin", "main")
    return pasta, git


def test_publicar_faz_push_com_a_mensagem_do_agente(tmp_path):
    pasta, git = _repo_com_origem(tmp_path, "proj")
    (pasta / "a.txt").write_text("2", encoding="utf-8")
    (pasta / dia.MSG_COMMIT).write_text("Adiciona teste do parser\n", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True)
    assert rel == ["proj: publicado · Adiciona teste do parser"]
    assert not (pasta / dia.MSG_COMMIT).exists()
    assert git("status", "-sb").splitlines()[0] == "## main...origin/main"  # nada pendente de push
    assert "Adiciona teste do parser" in git("log", "-1", "--format=%s")


def test_publicar_nao_diz_publicado_quando_o_commit_falha(tmp_path):
    pasta, git = _repo_com_origem(tmp_path, "proj")
    (pasta / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\necho sem identidade >&2\nexit 1\n", encoding="utf-8")
    (pasta / "a.txt").write_text("2", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True,
                                lint=lambda p, corrigir=False: True)
    assert rel == ["proj: NÃO commitado, o commit falhou (sem identidade)"]
    assert git("log", "-1", "--format=%s") == "inicio\n" and "a.txt" in git("status", "--porcelain")


def test_publicar_da_push_em_todos_os_commits_do_agente(tmp_path):
    pasta, git = _repo_com_origem(tmp_path, "proj")
    for i, m in enumerate(["Teste do parser", "Caso de borda no CSV", "README com exemplo"], 2):
        (pasta / "a.txt").write_text(str(i), encoding="utf-8")
        git("commit", "-q", "-am", m)
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True,
                                lint=lambda p, corrigir=False: True)
    assert rel == ["proj: publicado · 3 commits: Teste do parser; Caso de borda no CSV; README com exemplo"]
    assert git("status", "-sb").splitlines()[0] == "## main...origin/main"


def test_publicar_cria_repositorio_de_projeto_novo(tmp_path):
    import subprocess

    pasta = tmp_path / "projetos" / "novo"
    pasta.mkdir(parents=True)

    def git(*a):
        return subprocess.run(["git", "-C", str(pasta), *a], capture_output=True, text=True, check=True).stdout

    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    (pasta / "README.md").write_text("# novo", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "inicio")
    criados = []

    def criar(p, descricao):
        criados.append((p.name, descricao))
        return ""

    ok = dict(remoto="remotos", testes=lambda p: True, lint=lambda p, corrigir=False: True, criar_repo=criar)
    assert dia.publicar_projetos(tmp_path / "projetos", HOJE, **ok) == []  # sem o aviso, não cria
    (pasta / dia.NOVO_REPO).write_text("Pipeline de dados do consumidor\n", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, **ok)
    assert rel == ["novo: repositório NOVO criado e publicado · 1 commits · Pipeline de dados do consumidor"]
    assert criados == [("novo", "Pipeline de dados do consumidor")] and not (pasta / dia.NOVO_REPO).exists()


def test_publicar_sem_mudanca_nao_commita(tmp_path):
    _repo_com_origem(tmp_path, "proj")
    assert dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True) == []


def test_publicar_barra_teste_falhando_remoto_alheio_e_segredo(tmp_path):
    pasta, git = _repo_com_origem(tmp_path, "falha")
    (pasta / "a.txt").write_text("2", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: False)
    assert rel == ["falha: commit só local, sem push (testes falharam)"]
    assert "ahead 1" in git("status", "-sb")

    (pasta / "a.txt").write_text("3", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, testes=lambda p: True)  # remoto padrão: github arthurpenedo
    assert rel == ["falha: commit só local (o remoto não é do Arthur)"]

    (pasta / "chave.txt").write_text("sk-ant-" + "x" * 30, encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True)
    assert rel == ["falha: NÃO commitado, o diff parece ter uma chave ou segredo"]
    assert "chave.txt" in git("status", "--porcelain")


def test_publicar_corrige_e_barra_lint_do_ci(tmp_path):
    pasta, git = _repo_com_origem(tmp_path, "lint")
    chamadas = []

    def lint(p, corrigir=False):
        chamadas.append(corrigir)
        return False

    (pasta / "a.txt").write_text("2", encoding="utf-8")
    rel = dia.publicar_projetos(tmp_path / "projetos", HOJE, remoto="remotos", testes=lambda p: True, lint=lint)
    assert rel == ["lint: commit só local, sem push (o lint do CI falharia)"]
    assert chamadas == [True, False]  # corrige antes do commit, confere antes do push
    assert "ahead 1" in git("status", "-sb")


def test_comandos_lint_lidos_do_workflow(tmp_path):
    wf = tmp_path / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "ci.yml").write_text("steps:\n  - run: pip install ruff\n  - run: ruff check . --select E,F,I --ignore E501\n",
                               encoding="utf-8")
    assert dia._comandos_lint(tmp_path) == [["python", "-m", "ruff", "check", ".", "--select", "E,F,I", "--ignore", "E501"]]
    assert dia._comandos_lint(tmp_path / "nada") == []
    assert dia._lint_passa(tmp_path / "nada")


def test_publicar_respeita_ignorar(tmp_path):
    pasta, _ = _repo_com_origem(tmp_path, "site")
    (pasta / "a.txt").write_text("2", encoding="utf-8")
    assert dia.publicar_projetos(tmp_path / "projetos", HOJE, ignorar={"site"}, remoto="remotos",
                                 testes=lambda p: True) == []


def test_instrucao_pede_melhorias_reais_com_mensagem():
    from pathlib import Path

    texto = dia.instrucao_rotina(HOJE, Path("C:/projetos"))
    assert dia.MELHORIAS in texto and "REAIS" in texto and "12 a 15 commits" in texto
    assert "Projeto GRANDE" in texto and "ECONOMIA DE TOKENS" in texto


def test_instrucao_inclui_estudo_do_mercado_e_curriculo():
    texto = dia.instrucao_rotina(HOJE)
    assert dia.MERCADO in texto and dia.PARA_APLICAR in texto and dia.CURRICULO in texto
    assert "radar-skills-br" in texto and "sem inventar" in texto


def test_instrucao_inclui_uma_aula_por_dia():
    texto = dia.instrucao_rotina(HOJE)
    assert dia.TRILHA in texto and dia.COMO_ESTUDAR in texto and "UMA aula por dia" in texto


def test_vagas_exige_o_passo_a_passo_do_cofre(tmp_path):
    import pytest

    raiz = _cofre(tmp_path)
    with pytest.raises(FileNotFoundError):
        dia.rodar_vagas(raiz, lambda t, r: "", hoje=HOJE)


def _cofre_vagas(tmp_path):
    raiz = _cofre(tmp_path)
    (raiz / "Vagas").mkdir(exist_ok=True)
    (raiz / dia.VAGAS_ROTINA).write_text("# passo a passo", encoding="utf-8")
    return raiz


def _limite(semana, cinco="allowed"):
    return {"type": "rate_limit_event", "rate_limit_info": {"unifiedWindows": {
        "five_hour": {"utilization": 0.1, "status": cinco}, "seven_day": {"utilization": semana, "status": "allowed"}}}}


def _rodada(custo, subtype="success", texto="3 enviadas.", semanas=(0.10, 0.12)):
    def executor(t, r, teto):
        yield {"type": "system", "session_id": "abc"}
        for s in semanas:
            yield _limite(s)
        yield {"type": "result", "subtype": subtype, "result": texto, "total_cost_usd": custo, "num_turns": 40,
               "session_id": "abc"}
    return executor


def test_vagas_usa_o_executor_e_registra_no_diario(tmp_path):
    raiz = _cofre_vagas(tmp_path)
    recebido = {}

    def executor(texto, raiz_, teto):
        recebido.update(texto=texto, teto=teto)
        return _rodada(4.0)(texto, raiz_, teto)

    saida = dia.rodar_vagas(raiz, executor, hoje=HOJE, levas=4)
    assert saida.startswith("3 enviadas.") and "14% do uso de um dia" in saida
    texto = recebido["texto"]
    assert "até 4 levas" in texto and "list_connected_browsers" in texto and "CAPTCHA" in texto and "PARE" in texto
    assert recebido["teto"] == dia.TETO_CALIBRACAO
    diario = (raiz / "Diario" / "2026-10-09.md").read_text(encoding="utf-8")
    assert "Rotina de candidaturas" in diario and "3 enviadas." in diario
    assert dia.historico_vagas(raiz)[0]["status"] == "ok"


def test_limite_de_30_por_cento_do_dia_em_degraus_de_1_por_cento():
    assert dia.limite_semana(0.30) == 0.04 and dia.limite_semana(0.70) == 0.10 and dia.limite_semana(1) == 0.14


def test_vagas_para_no_limite_do_dia_contando_a_rotina(tmp_path):
    raiz = _cofre_vagas(tmp_path)
    dia.marcar_uso_do_dia(raiz, HOJE, leitor=lambda: {"semana": 0.20, "cinco_horas": 0.0})
    vistos = []

    def executor(t, r, teto):
        for s in (0.22, 0.25, 0.27, 0.30):
            vistos.append(s)
            yield _limite(s)
        yield {"type": "result", "subtype": "success", "result": "não devia chegar aqui"}

    saida = dia.rodar_vagas(raiz, executor, hoje=HOJE)
    assert saida.startswith("Rodada encerrada no limite de 50%") and vistos == [0.22, 0.25, 0.27]
    assert dia.historico_vagas(raiz)[-1]["status"] == "limite"


def test_vagas_para_se_a_janela_de_5_horas_acabar(tmp_path):
    raiz = _cofre_vagas(tmp_path)

    def executor(t, r, teto):
        yield _limite(0.10)
        yield _limite(0.11, cinco="rejected")

    assert "janela de 5 horas" in dia.rodar_vagas(raiz, executor, hoje=HOJE)


def test_base_do_dia_so_grava_uma_vez(tmp_path):
    raiz = _cofre_vagas(tmp_path)
    dia.marcar_uso_do_dia(raiz, HOJE, leitor=lambda: {"semana": 0.20, "cinco_horas": 0.0})
    assert dia.marcar_uso_do_dia(raiz, HOJE, leitor=lambda: {"semana": 0.50, "cinco_horas": 0.0})["semana"] == 0.20


def test_uso_atual_le_o_evento_de_limite():
    assert dia.uso_atual(lambda: iter([{"type": "system"}, _limite(0.18)])) == {"semana": 0.18, "cinco_horas": 0.1}


def test_teto_sai_do_historico_e_ignora_anomalias():
    assert dia.teto_vagas([{"custo": 4, "status": "ok"}] * 2) == dia.TETO_CALIBRACAO
    hist = [{"custo": c, "status": "ok"} for c in (3, 4, 5)] + [{"custo": 50, "status": "anomalia"}]
    assert dia.teto_vagas(hist) == 10.0


def test_anomalia_pausa_a_rotina_e_pede_investigacao(tmp_path):
    raiz = _cofre_vagas(tmp_path)
    for c in (3, 4, 5):
        dia.rodar_vagas(raiz, _rodada(c), hoje=HOJE)
    saida = dia.rodar_vagas(raiz, _rodada(10.3, "error_max_budget_usd"), hoje=HOJE)
    assert saida.startswith("ANOMALIA") and (raiz / dia.PAUSA_VAGAS).exists()
    assert "Investigar por que a rotina de vagas" in (raiz / "Para o Claude.md").read_text(encoding="utf-8")
    assert "Investigar por que a rotina de vagas" in (raiz / "Tarefas.md").read_text(encoding="utf-8")
    chamou = []
    assert "pausada" in dia.rodar_vagas(raiz, lambda *a: chamou.append(1), hoje=HOJE)
    assert not chamou and dia.teto_vagas(dia.historico_vagas(raiz)) == 10.0


def test_diagnostico_conta_as_ferramentas(tmp_path):
    import json

    arq = tmp_path / "s.jsonl"
    uso = {"type": "tool_use", "name": "mcp__claude-in-chrome__computer"}
    arq.write_text("\n".join(json.dumps({"message": {"content": [uso]}}) for _ in range(3)) + "\nlixo\n", encoding="utf-8")
    assert dia.diagnostico_sessao(arq) == "chrome.computer x3"
    assert "não encontrada" in dia.diagnostico_sessao(tmp_path / "nada.jsonl")


def test_vagas_nunca_libera_git_nem_shell_livre():
    for f in dia.FERRAMENTAS_VAGAS:
        assert "git" not in f and "gh" not in f.split("(")[-1]
        assert not f.startswith(("Bash", "PowerShell")) or f.endswith(("(cerebro:*)", "(python:*)"))


def test_uso_atual_tenta_de_novo_se_a_internet_ainda_nao_subiu():
    respostas = iter([[{"type": "result", "subtype": "error"}], [_limite(0.23)]])
    assert dia.uso_atual(lambda: iter(next(respostas)), espera=0)["semana"] == 0.23


def _crm(tmp_path):
    import sqlite3
    banco = tmp_path / "leads.db"
    con = sqlite3.connect(banco)
    con.execute("create table leads(id integer primary key, nome text, status text, alvo text, nota integer,"
                " telefone text, proximo_retorno text)")
    con.executemany("insert into leads values (?,?,?,?,?,?,?)", [
        (1, "Bia", "conversando", "B", 60, None, "2026-10-09"),
        (2, "Caio", "novo", "A", 90, "(11) 98888-7777", "2026-10-07"),
        (3, "Duda", "perdido", "A", 95, None, "2026-10-01"),
        (4, "Edu", "visita", "A", 80, None, "2026-10-12"),
    ])
    con.commit()
    con.close()
    return banco


def test_retornos_do_crm_alvo_a_primeiro_sem_perdidos_nem_futuros(tmp_path):
    linhas = dia.retornos_crm(_crm(tmp_path), HOJE)
    assert linhas == ["- [ ] #2 Caio (novo, alvo A) · desde quarta 07/10 · wa.me/5511988887777",
                      "- [ ] #1 Bia (conversando, alvo B)"]


def test_hoje_mostra_retornos_so_quando_ha_crm(tmp_path):
    raiz = _cofre(tmp_path)
    assert "Retornos de clientes" not in dia.gerar_hoje(raiz, HOJE).read_text(encoding="utf-8")
    texto = dia.gerar_hoje(raiz, HOJE, crm=_crm(tmp_path)).read_text(encoding="utf-8")
    assert "## 📞 Retornos de clientes (2)" in texto and "#2 Caio" in texto


def test_crm_ausente_ou_quebrado_nao_derruba(tmp_path):
    assert dia.retornos_crm(tmp_path / "nada.db", HOJE) == []
    (tmp_path / "ruim.db").write_text("não é sqlite", encoding="utf-8")
    assert dia.retornos_crm(tmp_path / "ruim.db", HOJE) == []


def test_retornos_mostram_total_da_fila(tmp_path):
    import sqlite3
    banco = _crm(tmp_path)
    con = sqlite3.connect(banco)
    con.execute("create table fila(dia text, lead_id integer, tipo text, mensagem text, resultado text)")
    con.executemany("insert into fila values (?,?,?,?,?)", [("2026-10-09", 1, "1º contato", "x", None),
                    ("2026-10-09", 2, "1º contato", "x", None), ("2026-10-09", 4, "retomada", "x", None),
                    ("2026-10-09", 3, "1º contato", "x", "enviei"), ("2026-10-08", 5, "1º contato", "x", None)])
    con.commit()
    con.close()
    linhas = dia.retornos_crm(banco, HOJE)
    assert linhas[0] == "- [ ] Fila de abordagem: 2 1º contato, 1 retomada (abra a planilha do CRM, aba Fila de hoje)"
