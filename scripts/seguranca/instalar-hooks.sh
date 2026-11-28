#!/bin/sh
set -eu

cd "$(git rev-parse --show-toplevel)"
command -v python3 >/dev/null
command -v gitleaks >/dev/null || {
  printf '%s\n' 'Instale o Gitleaks com scripts/seguranca/instalar-gitleaks.sh.'
  exit 1
}
comum=$(git rev-parse --path-format=absolute --git-common-dir)
guarda="$comum/castelo-credenciais"
alvo="$guarda/.githooks"
atual=$(git config --get core.hooksPath || :)
case "$atual" in
  ""|.githooks|"$alvo") ;;
  *) printf '%s\n' 'Já existe um diretório de hooks. Integre nele os hooks de credenciais, preservando o atual.'; exit 1 ;;
esac
for nome in pre-commit commit-msg pre-push; do
  if [ -f "$comum/hooks/$nome" ] && [ -z "$atual" ]; then
    printf '%s\n' "Já existe um hook $nome. Integre nele o hook de credenciais."
    exit 1
  fi
done
mkdir -p "$alvo" "$guarda/scripts/seguranca"
for nome in pre-commit commit-msg pre-push; do
  install -m 755 ".githooks/$nome" "$alvo/$nome"
done
install -m 644 scripts/seguranca/verificar.py "$guarda/scripts/seguranca/verificar.py"
install -m 644 .gitleaks.toml "$guarda/.gitleaks.toml"
git config --local core.hooksPath "$alvo"
printf '%s\n' 'Verificação instalada neste clone, inclusive ao trocar de branch.'
