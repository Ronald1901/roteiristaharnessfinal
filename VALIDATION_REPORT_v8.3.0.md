# Validation Report — v8.3.0 Qwen Code Native

## Status geral
**PASS** para validação estática, CLI, regressão e binding inicial.

## Validações executadas
- `python -m py_compile rh7_cli.py rh8_quality.py` → PASS
- `python rh7_cli.py doctor` → PASS
- `python rh7_cli.py selftest` → PASS
- `python rh7_cli.py golden-failure-check` → PASS (fixture ruim corretamente REJECT)
- `python -m unittest discover -s tests -v` → 58 descobertos, 50 PASS, 8 SKIP não aplicáveis a este build nativo, 0 FAIL
- parse de `.qwen/settings.json` → PASS
- parse de YAML frontmatter dos 8 subagentes → PASS
- presença de 5 comandos `/roteiro:*` → PASS
- ausência de `.kilo/` e `kilo.jsonc` → PASS
- ausência de credenciais/env refs em `.qwen/settings.json` → PASS

## Teste de binding real com VIDEO A/B
Uma run de smoke test foi iniciada com os arquivos de regressão históricos.

Resultado inicial:
- profile: `QWENCODE_NATIVE`
- backend: `qwencode-native`
- source mode: `CANON_VERIFIED`
- target words: 3928
- primeiro `next`: `CALL_SUBAGENT`
- role: `DNA`
- target: `rh-dna`
- requested model: `qwen3.8-max`
- `orchestrator_takeover_forbidden`: true
- `artifact_required_before_advance`: true

## Skips
Os 8 SKIPs correspondem a testes de roteamento específicos das builds antigas Kilo Direct/Proxy (por exemplo pools por provider/circuit breaker externo). Eles não são executáveis neste build porque Qwen Code usa named subagents e `modelFallbacks` nativo. Os testes de qualidade, Evidence Ledger, Canon, Architect, Writer isolation, Fidelity, Critic, Challenger, Local Repair e Release continuam ativos.

## Limite desta validação
A validação local confirma estrutura e contratos, mas não executa chamadas reais à sua conta Alibaba/Qwen Code. A primeira run real depende de `/auth`, disponibilidade dos modelos no seu plano e conectividade do Qwen Code.
