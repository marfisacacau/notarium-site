#!/usr/bin/env python3
"""Guarda os commits novos e o índice. Emite somente diagnósticos sem conteúdo."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[2]
ZERO = re.compile(r"^0{40,64}$")
OID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
EXEMPLO = re.compile(r"^(?:\.env(?:[._-][a-z0-9_-]+)?|[a-z0-9_-]+\.env)\.(?:example|sample|template)$")
RESTRITO = re.compile(
    r"^\.env(?:$|[._-])|^\.envrc$|^\.netrc$|^\.npmrc\.local$|^\.pypirc$|"
    r"^\.gemini_api_key$|^id_(?:rsa|dsa|ecdsa|ed25519)(?:$|\.(?!pub$))|"
    r"^(?:credentials?|credenciais?|secrets?|tokens?|auth|service[-_]?account|firebase[-_]adminsdk)(?:[._-].*)?\.(?:json|ya?ml|toml|ini|txt|env|bak|save)$|"
    r"^(?:config|settings|configuration|configuracao)(?:\.[^.]+)*\.(?:save|bak|backup|old|orig)$|"
    r"(?:\.env(?:\.|$)|\.(?:pem|key|pfx|p12|pkcs12|jks|keystore|kdbx|ovpn|tfstate)(?:\.(?:bak|old|backup))?$)"
)
PASTAS = {".ssh", ".aws", ".gnupg", ".gemini_keys", ".secrets", ".credentials",
          "credentials", "credenciais", "secrets"}


class VerificacaoIndisponivel(Exception):
    pass


def git(*args):
    result = subprocess.run(["git", *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode:
        raise VerificacaoIndisponivel("Git não conseguiu ler as referências necessárias.")
    return result.stdout


def protegido(caminho):
    partes = caminho.casefold().replace("\\", "/").split("/")
    nome = partes[-1]
    if set(partes[:-1]) & PASTAS:
        return True
    return bool(RESTRITO.search(nome) and not EXEMPLO.fullmatch(nome))


def listar_nomes(argumentos, staged):
    if staged:
        dados = git("diff", "--cached", "--name-only", "-z", "--no-renames", "--diff-filter=ACMRT")
    else:
        dados = git("log", "--format=", "--name-only", "-z", "--no-renames", "--diff-merges=first-parent",
                    "--diff-filter=ACMRT", *argumentos, "--")
    return {os.fsdecode(c.strip(b"\n")) for c in dados.split(b"\0") if c.strip(b"\n")}


def verificar_gitleaks(modo, argumentos=(), entrada=None):
    cmd = ["gitleaks", modo, "--config", str(RAIZ / ".gitleaks.toml"),
           "--gitleaks-ignore-path", os.devnull, "--ignore-gitleaks-allow", "--redact=100",
           "--no-banner", "--log-level=error", "--report-format=json", "--report-path=/dev/stdout",
           "--exit-code=23"]
    cmd.extend(argumentos)
    try:
        r = subprocess.run(cmd, input=entrada, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        raise VerificacaoIndisponivel("Gitleaks ausente. Instale com scripts/seguranca/instalar-gitleaks.sh.")
    if r.returncode not in (0, 23):
        raise VerificacaoIndisponivel("Gitleaks não concluiu a verificação.")
    if r.returncode == 23:
        # O relatório fica no pipe. Nem a linha, nem o valor, nem o nome do arquivo são exibidos.
        try:
            dados = json.loads(r.stdout)
        except ValueError:
            dados = []
        regras = {f.get("RuleID") for f in dados if isinstance(f, dict)}
        seguras = sorted(s for s in regras if isinstance(s, str) and re.fullmatch(r"[a-z0-9_-]+", s))
        print("Proteção de credenciais: Gitleaks encontrou conteúdo suspeito."
              + (f" Regras: {', '.join(seguras)}." if seguras else ""))
    return r.returncode == 23


def verificar(argumentos=(), staged=False):
    arquivos = sum(protegido(p) for p in listar_nomes(argumentos, staged))
    if arquivos:
        print(f"Proteção de credenciais: {arquivos} caminho(s) reservado(s) à configuração local.")
    if staged:
        achou = verificar_gitleaks("git", ["--staged", "--pre-commit"])
    else:
        achou = verificar_gitleaks("git", ["--log-opts=--diff-merges=first-parent " + " ".join(argumentos)])
        mensagens = git("log", "--format=%B", *argumentos, "--")
        if mensagens:
            achou = verificar_gitleaks("stdin", entrada=mensagens) or achou
        if git("cat-file", "-t", argumentos[0]).strip() == b"tag":
            achou = verificar_gitleaks("stdin", entrada=git("cat-file", "tag", argumentos[0])) or achou
    return bool(arquivos or achou)


def oid(texto):
    if not OID.fullmatch(texto):
        raise VerificacaoIndisponivel("Identificador Git inválido.")
    return texto


def intervalo(head, bases):
    return [oid(head), *("^" + oid(base) for base in bases if not ZERO.fullmatch(base))]


def pre_push(remoto, linhas):
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", remoto) or remoto.startswith("-") or ".." in remoto:
        raise VerificacaoIndisponivel("Informe um remoto Git configurado por nome.")
    git("remote", "get-url", remoto)
    conhecidos = git("for-each-ref", "--format=%(objectname)", f"refs/remotes/{remoto}/").decode().splitlines()
    bloqueado = False
    for linha in linhas:
        if not linha.strip():
            continue
        campos = linha.split()
        if len(campos) != 4:
            raise VerificacaoIndisponivel("Atualização de push inválida.")
        _, local, _, anterior = campos
        if ZERO.fullmatch(local):
            continue
        # Em branch ou tag nova, exclui somente commits que já pertencem a referências conhecidas do remoto.
        bases = conhecidos if ZERO.fullmatch(anterior) else [anterior]
        bloqueado = verificar(intervalo(local, bases)) or bloqueado
    return bloqueado


def main(argumentos):
    if argumentos == ["staged"]:
        return verificar(staged=True)
    if len(argumentos) == 2 and argumentos[0] == "mensagem":
        try:
            msg = Path(argumentos[1]).read_bytes()
        except OSError:
            raise VerificacaoIndisponivel("Git não conseguiu ler a mensagem do commit.")
        return verificar_gitleaks("stdin", entrada=msg)
    if len(argumentos) == 2 and argumentos[0] == "push":
        return pre_push(argumentos[1], sys.stdin)
    if len(argumentos) == 3 and argumentos[0] == "range":
        return verificar(intervalo(argumentos[2], [argumentos[1]]))
    raise VerificacaoIndisponivel("Parâmetros de verificação inválidos.")


if __name__ == "__main__":
    try:
        sys.exit(int(main(sys.argv[1:])))
    except VerificacaoIndisponivel as exc:
        print(f"Proteção de credenciais: {exc}", file=sys.stderr)
        sys.exit(2)
