# Security Policy

`amux` runs local terminal commands, controls tmux panes, and can send text into agent CLI sessions. Treat its configuration as executable local workflow state.

## Supported versions

Security fixes are handled on the current `main` branch until formal releases are introduced.

## Reporting a vulnerability

Please open a private security advisory on GitHub if available for this repository. If private advisories are not enabled, open a minimal public issue that avoids exploit details and asks for a private contact path.

Include:

- affected commit or version
- operating system
- tmux version
- relevant agent CLI
- a concise description of the issue
- reproduction steps, if safe to share privately

## Security-sensitive features

Review these features carefully before enabling them:

- privileged mode, which can disable agent approval prompts for supported CLIs
- auto retry, which can send text into a running pane
- hooks, which execute shell commands
- history import, which may copy sensitive session content
- local metadata, which may contain paths, tags, notes, and session names

Do not use configuration files from untrusted sources.
