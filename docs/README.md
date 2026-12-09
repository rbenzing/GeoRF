# Documentation map

Each topic has one authoritative document. If two documents disagree, the one listed here wins and the other should be fixed.

## Start here

| If you want to | Read |
|---|---|
| Change the code, as a person or an agent | [AGENTS.md](../AGENTS.md), then [development/WORKFLOW.md](development/WORKFLOW.md) |
| Understand how the pieces fit | [architecture/OVERVIEW.md](architecture/OVERVIEW.md) |
| Know what is and is not established | [assurance/STATUS.md](assurance/STATUS.md) |
| Use the tools | [../README.md](../README.md) |

## Architecture

- [OVERVIEW.md](architecture/OVERVIEW.md): packages, dependency rules, transmit and receive paths.
- [WIRE-PROFILES.md](architecture/WIRE-PROFILES.md): the specification of profiles v1 to v6.
- [decisions/](architecture/decisions/README.md): architecture decision records. Why things are the way they are.

## Development

- [WORKFLOW.md](development/WORKFLOW.md): how a change is made and what "done" means.
- [EXPERIMENTS.md](development/EXPERIMENTS.md): rules for experiments, evidence and performance claims.
- [GLOSSARY.md](development/GLOSSARY.md): binding terminology.
- [RELEASE.md](development/RELEASE.md): versioning, changelog, tagging and signing.

## Theory

- [RHEC-CONSTRUCTION.md](theory/RHEC-CONSTRUCTION.md): the resolved-cone evaluation family, with proofs.
- [GLUED-CODE.md](theory/GLUED-CODE.md): the [15, 5, 6] code over GF(5) behind profiles v2 to v6, with its bounds.
- [OUTER-CODE.md](theory/OUTER-CODE.md): the soft-decision LDPC outer code of profile v6 and how the receiver feeds it.
- [PRIOR-ART.md](theory/PRIOR-ART.md): what is known and what is not claimed.
- [REFERENCES.md](theory/REFERENCES.md) and [references.bib](theory/references.bib): the bibliography.
- [papers/](theory/papers/): working manuscripts. None is peer reviewed.

## Assurance

- [STATUS.md](assurance/STATUS.md): current gates and open work. The only place gate status is recorded.
- [SECURITY-ASSURANCE.md](assurance/SECURITY-ASSURANCE.md): what the security labs show and what they do not.
- [CNSA2-ALIGNMENT.md](assurance/CNSA2-ALIGNMENT.md): algorithm-policy alignment against CNSA 2.0.
- [AUDIT-2026-12.md](assurance/AUDIT-2026-12.md): the electrical-engineering and standards audit, with the resolution of each finding.

## History

[history/](history/README.md) holds the validation reports, gate records and README of releases up to 3.2.0rc1. They are dated records. They are not maintained and may use superseded terminology; each carries a banner saying so.
