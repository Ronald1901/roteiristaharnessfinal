# Agents v9.2.0 — Qwen Code Native / Author Transfer

Este build é exclusivo para **Qwen Code** e preserva named subagents nativos em `.qwen/agents/`.

## Orquestrador
`QWEN.md` define o Orquestrador. `rh7_cli.py` controla estado, artifacts, retries, gates e release. O Orquestrador nunca substitui um especialista.

## Nove especialistas
- `rh-dna` — operational author model de A;
- `rh-normalizer` — normalização/canon de B;
- `rh-b-decompiler` — ledger semântico + evidência/scaffold critic-only;
- `rh-architect` — decision trace autoral;
- `rh-writer` — same-author reconstruction;
- `rh-fidelity` — fidelidade semântica;
- `rh-authorship` — identidade autoral A↔draft, sem B;
- `rh-critic` — gates objetivos e scorecard;
- `rh-challenger` — falsificação adversarial do release.

## Invariantes
1. A domina autoria; B domina conteúdo.
2. Writer pode consultar A bruto somente para autoria/forma e nunca como fonte factual.
3. Writer/Architect nunca veem B bruto, Evidence Ledger literal ou scaffold de B.
4. `rh-authorship` vê A + draft e nunca B.
5. Falha de autoria exige global rewrite.
6. Release exige deterministic PASS + Fidelity PASS + Authorship PASS + Critic PASS + Challenger CONFIRM + Preflight PASS.
7. Qwen Code resolve fallbacks de capacidade; o Orquestrador não assume roles.
