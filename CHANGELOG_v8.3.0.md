# Changelog v8.3.0 — Qwen Code Native

## Novo
- Build independente nativo para Qwen Code.
- `QWEN.md` como contrato do Orquestrador.
- Oito named subagents em `.qwen/agents/`.
- Comandos `/roteiro:novo`, `/roteiro:continuar`, `/roteiro:status`, `/roteiro:doctor` e `/roteiro:final`.
- `.qwen/settings.json` sem credenciais, com Qwen3.8-Max principal e fallbacks de capacidade.
- Runtime isolado `.harness_v830_qwencode`.
- Scripts Windows para instalar Qwen Code, testar Harness, abrir CLI e abrir VS Code.

## Preservado da linha v8
- Canon/ASR Normalizer.
- SOURCE_LOCKED / CANON_VERIFIED.
- Dual Evidence Ledger.
- Narrative Architect.
- Writer sem A/B brutos.
- Local Block Repair.
- Deterministic Audit + Fidelity + Critic + Challenger + Preflight.
- Gates de qualidade estritos e roteiro-only.

## Removido neste build
- `.kilo/`, `kilo.jsonc` e aliases Kilo.
- backend Direct/Proxy switching.
- targets específicos de provider do Kilo.
- takeover do Orquestrador como fallback.
