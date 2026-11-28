# CLAUDE.md

## Proteção permanente de credenciais

Aplica-se a Claude, Codex e a toda pessoa que altera este repositório. Use as credenciais pelo mecanismo seguro do ambiente, por exemplo, o gerenciador de segredos do GitHub ou do deploy, o chaveiro do sistema ou um arquivo de ambiente ignorado. Configuração versionada de exemplo tem valores vazios ou marcadores fictícios.

Instale o scanner com `scripts/seguranca/instalar-gitleaks.sh`, deixe o binário no `PATH` e ative as barreiras locais com `scripts/seguranca/instalar-hooks.sh`. Preserve hooks existentes. Confira a execução de **Verificação de credenciais** no GitHub antes de integrar. Uma verificação indisponível ou um achado impede o envio até ser resolvido.

Mantenha valores reais fora de código, commits, chat, prompts, testes, logs, relatórios, documentação, HANDOFF e Google Drive. Revise o índice e os caminhos rastreados, porque o ignore só vale para arquivos ainda fora do Git. Nunca imprima diffs ou relatórios brutos de detecção. Comunique apenas serviço, localização e procedimento de rotação. Use credenciais fictícias para provar o bloqueio. Rotação, revogação, reescrita de histórico e mudanças em produção exigem autorização específica.
