# Proteger a branch main

Em repositório público, quem é de fora só consegue abrir PR. O risco real é uma conta com permissão de escrita ser invadida, ou um PR malicioso ser aprovado sem leitura atenta.

1. Envie o primeiro commit para `main` (o repositório precisa ter a branch).
2. Em **Settings > Rules > Rulesets > New ruleset > Import a ruleset**, importe `docs/ruleset-main.json` e depois `docs/ruleset-tags.json`.
3. Em **Settings > Collaborators**, deixe só quem precisa de escrita.
4. Em **Settings > Actions > General**, exija aprovação para workflows de colaboradores externos e deixe o token só leitura.
5. Em **Settings > Advanced Security**, ligue secret scanning, push protection e private vulnerability reporting.
6. Ative chave de acesso ou 2FA por app na sua conta do GitHub.
7. Mantenha `.github/CODEOWNERS` com quem revisa os PRs.

Agentes de IA que agem em nome de um administrador têm as mesmas permissões dele: abrem PR, mas o merge é sempre feito por uma pessoa.

Com isso, push direto, force push e exclusão da `main` são recusados, inclusive para administradores. Como o GitHub não deixa você aprovar o próprio PR, a regra permite que o administrador faça o merge sem aprovação, sempre por PR. Quando houver um segundo mantenedor, remova `bypass_actors`.

Confira: `git push origin main` com um commit de teste deve ser recusado.

A verificação automática pega truques comuns, mas não entende intenção. Leia cada linha de PR em `skills/`.
