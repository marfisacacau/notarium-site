#!/usr/bin/env python3
"""Usa somente repositórios descartáveis e um token gerado para o teste."""
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path


MODELO = Path(__file__).resolve().parents[2]
MATERIAL = "credencial exclusivamente fictícia para teste de hooks"
TOKEN = "gh" + "p_" + hashlib.sha256(MATERIAL.encode()).hexdigest()[:36]


def checar_git(raiz, *argumentos, sucesso=True):
    r = subprocess.run(["git", *argumentos], cwd=raiz, capture_output=True, text=True)
    if TOKEN in r.stdout or TOKEN in r.stderr:
        raise AssertionError("Um hook revelou o conteúdo da amostra no terminal.")
    if bool(not r.returncode) != sucesso:
        # Sem saída bruta dos processos. Argumentos podem conter a amostra.
        raise AssertionError(f"Git retornou {r.returncode}; sucesso esperado: {sucesso}.")
    return r.stdout.strip()


with tempfile.TemporaryDirectory(prefix="castelo-teste-credenciais-") as temp:
    raiz = Path(temp) / "teste"
    remoto = Path(temp) / "remoto.git"
    raiz.mkdir()
    checar_git(raiz, "init", "-q", "-b", "main")
    checar_git(raiz, "init", "-q", "--bare", str(remoto))
    checar_git(raiz, "config", "user.email", "teste@example.invalid")
    checar_git(raiz, "config", "user.name", "Teste isolado")
    checar_git(raiz, "remote", "add", "origin", str(remoto))
    shutil.copytree(MODELO / ".githooks", raiz / ".githooks")
    shutil.copytree(MODELO / "scripts/seguranca", raiz / "scripts/seguranca",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(MODELO / ".gitleaks.toml", raiz)
    (raiz / ".env.example").write_text("GEMINI_API_KEY=\n")
    instalado = subprocess.run(["sh", "scripts/seguranca/instalar-hooks.sh"], cwd=raiz, capture_output=True, text=True)
    if instalado.returncode:
        raise AssertionError("Não foi possível instalar os hooks no clone descartável.")
    checar_git(raiz, "add", ".")
    checar_git(raiz, "commit", "-qm", "Exemplo com valor vazio")
    checar_git(raiz, "push", "-qu", "origin", "main")
    print("OK: commit limpo, exemplo vazio e push inicial.")

    (raiz / ".env.save").write_text("PORT=8080\n")
    checar_git(raiz, "add", "-f", ".env.save")
    checar_git(raiz, "commit", "-qm", "Backup de configuração", sucesso=False)
    checar_git(raiz, "reset", "-q", "HEAD", "--", ".env.save")
    print("OK: .env.save bloqueado mesmo quando forçado no índice.")

    (raiz / "relatorio.txt").write_text("token " + TOKEN + " # gitleaks:allow\n")
    checar_git(raiz, "add", "relatorio.txt")
    checar_git(raiz, "commit", "-qm", "Relatório de teste", sucesso=False)
    checar_git(raiz, "reset", "-q", "HEAD", "--", "relatorio.txt")
    checar_git(raiz, "commit", "--allow-empty", "-qm", TOKEN, sucesso=False)
    print("OK: conteúdo de relatório e mensagem bloqueados com saída sem valor.")

    # Cria commits inofensivos no repositório descartável para testar
    # separadamente o push e o intervalo que será verificado no GitHub.
    base = checar_git(raiz, "rev-parse", "HEAD")
    checar_git(raiz, "add", "relatorio.txt")
    checar_git(raiz, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Entrada fictícia")
    checar_git(raiz, "rm", "-q", "relatorio.txt")
    checar_git(raiz, "commit", "-qm", "Remoção da entrada fictícia")
    checar_git(raiz, "push", "-q", "origin", "main", sucesso=False)
    head = checar_git(raiz, "rev-parse", "HEAD")
    ver = subprocess.run(["python3", "scripts/seguranca/verificar.py", "range", base, head],
                         cwd=raiz, capture_output=True, text=True)
    if ver.returncode != 1 or TOKEN in (ver.stdout + ver.stderr):
        raise AssertionError("O intervalo inteiro deve ser bloqueado sem revelar a amostra.")
    print("OK: push e comando do CI bloqueiam segredo em commit intermediário.")

    checar_git(raiz, "reset", "-q", "--hard", base)
    checar_git(raiz, "tag", "-a", "teste-anotacao", "-m", TOKEN)
    checar_git(raiz, "push", "-q", "origin", "teste-anotacao", sucesso=False)
    print("OK: push bloqueia segredo na anotação de tag.")

    (raiz / "comum.txt").write_text("inicial\n")
    checar_git(raiz, "add", "comum.txt")
    checar_git(raiz, "commit", "-qm", "Arquivo comum")
    checar_git(raiz, "push", "-q", "origin", "main")
    checar_git(raiz, "checkout", "-qb", "alternativa")
    (raiz / "comum.txt").write_text("alternativa\n")
    checar_git(raiz, "commit", "-qam", "Alternativa")
    checar_git(raiz, "checkout", "-q", "main")
    (raiz / "comum.txt").write_text("principal\n")
    checar_git(raiz, "commit", "-qam", "Principal")
    checar_git(raiz, "merge", "alternativa", sucesso=False)
    (raiz / "comum.txt").write_text(TOKEN + "\n")
    checar_git(raiz, "add", "comum.txt")
    checar_git(raiz, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "Resolução fictícia")
    checar_git(raiz, "push", "-q", "origin", "main", sucesso=False)
    print("OK: push bloqueia segredo introduzido só na resolução de merge.")
