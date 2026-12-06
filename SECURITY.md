# Security Policy

Thank you for helping keep TaskPilot MCP and its users safe.

## Supported versions

TaskPilot MCP is in early development (`0.x`). Security fixes are made against the
latest released minor version and the `dev` branch.

| Version        | Supported          |
| -------------- | ------------------ |
| latest `0.x`   | :white_check_mark: |
| older `0.x`    | :x:                |

Once `1.0` is released this table will list every supported major/minor line and its
end-of-support date.

## Reporting a vulnerability

**Please do not report security vulnerabilities through public GitHub issues,
discussions or pull requests.**

Report privately using GitHub's built-in private vulnerability reporting:

1. Go to the repository's **[Security tab](https://github.com/RISHII7/taskpilot_mcp/security)**.
2. Choose **Report a vulnerability**
   (direct link: <https://github.com/RISHII7/taskpilot_mcp/security/advisories/new>).
3. Describe the issue.

Please include as much of the following as you can:

- The type of issue (for example injection, authentication bypass, secret exposure,
  unsafe tool execution, prompt-injection that crosses a trust boundary).
- The affected version, commit or configuration.
- Step-by-step instructions to reproduce, ideally with a minimal proof of concept.
- The impact: what an attacker can achieve and under what preconditions.
- Any suggested mitigation or patch.

## What to expect

| Step                          | Target                              |
| ----------------------------- | ----------------------------------- |
| Acknowledgement of your report | within **3 business days**         |
| Initial assessment and severity | within **7 days**                 |
| Fix or mitigation plan        | within **30 days** for high/critical |
| Public disclosure             | after a fix is released, coordinated with you |

We will keep you informed throughout. We follow
[coordinated disclosure](https://en.wikipedia.org/wiki/Coordinated_vulnerability_disclosure):
fixes are developed in a private advisory fork, released, and then published as a
[GitHub Security Advisory](https://docs.github.com/code-security/security-advisories)
with a CVE where applicable. Reporters are credited unless they prefer to remain
anonymous.

## Scope

In scope: the code in this repository, the published PyPI package, the published
container image, and the repository's CI/CD workflows.

Out of scope: vulnerabilities in third-party dependencies that are not exploitable
through TaskPilot MCP (report those upstream; Dependabot and `pip-audit` track them
here), social engineering, denial of service through unrealistic resource exhaustion,
and issues requiring physical access or an already-compromised host.

## Safe harbour

We will not pursue or support legal action against researchers who act in good faith,
avoid privacy violations and service disruption, give us reasonable time to respond
before disclosure, and do not access or modify data that is not their own.

## Handling secrets

TaskPilot MCP reads credentials such as `OPENAI_API_KEY` from the environment. **Never
commit real secrets.** `.env` is git-ignored, `.env.example` documents the variables,
and GitHub secret scanning with push protection plus `gitleaks` (pre-commit) guard
against accidents. If you believe a secret has been exposed, report it as above and
rotate it immediately.

## Supply-chain integrity

- Releases are built in GitHub Actions from tagged commits on `main`.
- Distributions and container images carry signed **build provenance** and **SBOM**
  attestations. Verify with `gh attestation verify <file> --repo RISHII7/taskpilot_mcp`.
- All third-party GitHub Actions are pinned to full commit SHAs and audited with
  `zizmor`; dependencies are scanned by Dependabot, `pip-audit`, dependency review and
  CodeQL.
