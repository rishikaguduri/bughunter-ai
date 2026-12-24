# Security and responsible testing

BugHunter AI is designed for authorised, non-destructive quality checks. Only test sites and repositories you own or have explicit permission to inspect.

## Default safety posture

- The hosted public configuration accepts only an isolated synthetic demo fixture. No third-party traffic is needed to run it.
- Non-demo requests require a server-configured operator token and exact host or repository allowlist. Confirmation in the UI alone is insufficient.
- URL validation rejects credentials, non-HTTP(S) schemes, non-default ports and non-public DNS results. The browser uses a restricted host resolver, same-host routing, GET/HEAD methods only, blocked service workers and WebSockets. These controls are defense in depth, not a substitute for network isolation.
- No form submissions, authentication attempts, arbitrary shell execution, package installation or untrusted repository execution.
- Repository reads are bounded to a small selection of permitted source paths, with secret/config paths excluded. Only Python syntax/reliability checks are implemented.
- Findings, screenshots and proposals from non-demo runs require operator authorization. Demo data is public to users of the same deployment. Model inputs exclude screenshots and source files.
- GitHub write endpoints require explicit operator approval; pull requests are draft only and source SHA is checked against the reviewed version. A failed multi-step publication might leave a branch; inspect GitHub before retrying.
- API keys are environment variables. Never commit .env files or tokens.

## Production hardening

Do not expose real-target scanning to anonymous users. Deploy an isolated browser worker with unprivileged execution, restrictive egress firewall rules that deny internal destinations and metadata endpoints, resource quotas, timeouts, non-root containers, ingress authentication, TLS, audit logs, and a gateway-level rate limiter. The example Compose stack is for development, not a hardened multi-tenant service. Per-process queue/rate controls are not distributed admission control. Add authenticated ownership and persistence/retention controls before onboarding multiple real users.

Report vulnerabilities privately to the repository owner; do not publish exploit details or secrets in issues.
