# Security Policy

## Supported versions

NepulaServer is developed on the `main` branch. Security fixes are applied to
the latest release and `main`.

## Reporting a vulnerability

Please **do not** open a public issue for security vulnerabilities.

Report them privately using GitHub's
[private vulnerability reporting](https://github.com/mo7amed789/NepulaServer/security/advisories/new)
or by contacting the maintainer through [GitHub](https://github.com/mo7amed789).

Include as much of the following as you can:

- A short description of the issue and its impact
- Steps to reproduce or a proof of concept
- Affected version, commit, or platform
- Any suggested fix or mitigation

You can expect an acknowledgement within a few days. Please give the maintainer
a reasonable opportunity to release a fix before disclosing the issue publicly.

## Scope and hardening notes

NepulaServer is designed for local and trusted-LAN use. Before exposing it to
untrusted networks:

- Put it behind HTTPS and a properly configured reverse proxy.
- Review pairing and access behavior — authentication is intentionally minimal
  for local loopback deployments.
- Validate and limit outbound media URLs and downloaded content.
- Never commit `Keys/private.pem`, JWT secrets, cookies, credentials, or API
  tokens. The repository's `.gitignore` and project files exclude common
  sensitive paths, but double-check your commits.
- Keep downloaded media, logs, and runtime state outside the source tree in
  production.

## Out of scope

- Issues that require an already-compromised host or physical access.
- Reports about third-party sites or media sources (YouTube, TikTok, Instagram,
  etc.) and their terms of service.
- Missing hardening headers without a demonstrated impact.
