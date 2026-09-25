# MCA domain

This package contains the implemented Ministry of Corporate Affairs domain:

- `compliance/`: AOC-4, MGT-7/MGT-7A, ADT-1, AGM, MOA, and AOA deterministic modules
- `workflows/`: MCA pipeline entry points and case input/report adapters
- `evidence/`: MCA/AOC-4 document identity, intake, and extraction adapters
- `registry.py`: MCA module registrations against the shared registry contract
- `orchestration.py`: MCA document aliases and cross-module fact projections
- `legal/`: official MCA legal corpus and source manifests
- `rules/`: legacy MCA rule-store artifacts
- `sample_cases/`: MCA demonstration cases

The shared orchestrator invokes these registered pipelines but does not reproduce their legal rules. Future domains must supply their own registry entries, contexts, evidence roles, pipelines, sources, rule inventory, and tests.

