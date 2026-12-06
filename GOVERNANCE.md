# Governance

TaskPilot MCP is an open-source project governed by a simple, transparent model that
can grow as the community does.

## Roles

| Role            | Who                                                         | Responsibilities                                                                 |
| --------------- | ----------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **Maintainer**  | [@RISHII7](https://github.com/RISHII7) (founder, lead)      | Roadmap, reviews and merges, releases, security response, enforcing the Code of Conduct |
| **Contributor** | Anyone who opens an issue, discussion, PR or review         | Follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) |

Maintainers are listed in [`.github/CODEOWNERS`](.github/CODEOWNERS), which also drives
automatic review requests.

## Becoming a maintainer

Sustained, high-quality contributions (code, reviews, triage, docs) over several months, together
with demonstrated good judgment and adherence to the Code of Conduct, can lead to an invitation
from the existing maintainers. Maintainers may step down at any time; inactive maintainers
(12+ months) may be moved to emeritus status.

## Decision making

- **Everyday changes** are decided through pull-request review. A maintainer's approval plus
  green required checks is sufficient.
- **Significant changes** (public API or tool surface, breaking changes, new runtime
  dependencies, licensing, governance) are discussed first in an issue or discussion. We seek
  **lazy consensus**: a proposal stands if no maintainer objects within 7 days.
- If consensus cannot be reached, the lead maintainer makes the final decision and records the
  reasoning on the issue.

## Releases

Maintainers cut releases as described in [CONTRIBUTING.md](CONTRIBUTING.md#releasing). Versions
follow [Semantic Versioning](https://semver.org/); every release is tagged, has changelog notes,
and ships with an SBOM and signed provenance.

## Security and conduct

- Vulnerabilities are handled privately per [SECURITY.md](SECURITY.md).
- Conduct concerns are handled per [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Changing this document

Governance changes are proposed by pull request and require approval from all current
maintainers.
