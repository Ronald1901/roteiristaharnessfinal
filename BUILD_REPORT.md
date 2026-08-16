# Build Report — Roteirista Harness v9.2.0 Latency Pass / Qwen Code Native

## Resultado
Build de **latência** sobre a v9.1.0 AUTHOR_TRANSFER QWENCODE_NATIVE. Nenhum critério de
release foi alterado. Nove otimizações (G1–G9), todas com teste automatizado.

## O diagnóstico
`deterministic_audit` completo roda em **0,145 s** sobre `golden_failure_001`. O Python nunca
foi o gargalo. A latência era quase toda geração de token de LLM — e boa parte dela era
trabalho que o Python já sabia fazer ou que nenhum consumidor lia.

## Mudanças

| ID | Mudança | Natureza |
|---|---|---|
| G1 | Evidence Ledger por âncoras; Python reconstrói o span de B | menos saída de LLM |
| G2 | Tri-síntese localizada (abertura/fechamento) no writer | menos saída de LLM |
| G3 | AUTHORSHIP roda antes de FIDELITY | menos trabalho descartado |
| G4 | `CALL_SUBAGENTS_PARALLEL` para estágios de entrada disjunta | paralelismo |
| G5 | `bundle_file`: 1 leitura por papel em vez de 5–7 | menos prefill |
| G6 | `unit_coverage` enxuto no rewrite_report | menos saída de LLM |
| G7 | `CACHE_B` para normalization + ledgers | reuso |
| G8 | Guard de convergência no loop de reparo | corta cauda longa |
| G9 | `roleModelFallbacks` por papel | integridade arquitetural |

## Modelos
- Core/Writer: qwen3.8-max
- Normalizer: qwen3.7-plus
- Authorship: deepseek-v4-pro
- Critic: deepseek-v4-pro
- Fallbacks: `roleModelFallbacks` por papel; `deepseek-v4-pro` removido da cadeia dos
  papéis geradores para que failover de capacidade nunca colapse autor e juiz (ADR-920-02).

## maxTurns (efeito do G5)

| agente | v9.1.0 | v9.2.0 |
|---|---:|---:|
| rh-writer | 40 | 12 |
| rh-b-decompiler | 24 | 12 |
| rh-dna / rh-architect / rh-critic / rh-fidelity | 24/24/24/22 | 10 |
| rh-authorship / rh-challenger / rh-normalizer | 24/20/18 | 8 |

## Validação
- `py_compile`: PASS
- unit tests: **85 executados, 77 PASS, 8 SKIP, 0 FAIL** (v9.1.0: 55 PASS)
- `golden-failure-check`: REJECT esperado / REJECT obtido — **veredito idêntico à v9.1.0**
- G1 contra o B real: 300/300 spans resolvidos, literais e exatos
- Firewall dos bundles: verificado por teste, não por inspeção

Detalhes em `VALIDATION_REPORT_v9.2.0.md`. Os 8 SKIPs continuam sendo os testes legados
condicionais de backends Direct/Proxy, que não se aplicam ao perfil `qwencode-native`.

## Ressalva honesta
**G2 é a única mudança que toca qualidade.** O ganho é real em bancada, mas só se confirma se
o número de drafts até o `AUTHORSHIP_PASS` não subir. O protocolo A/B obrigatório e o critério
de reversão estão na seção 6 do `VALIDATION_REPORT_v9.2.0.md`.
