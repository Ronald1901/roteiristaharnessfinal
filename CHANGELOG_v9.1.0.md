# Changelog v9.1.0 — Author Transfer / Qwen Code Native

- Port do Author Transfer para a base correta v8.3 QWENCODE_NATIVE.
- Preservado `CALL_SUBAGENT`, `.qwen/agents`, `.qwen/commands` e `modelFallbacks`.
- Adicionado `rh-authorship` como 9º named subagent.
- Writer agora recebe A bruto como referência direta de autoria/forma; B bruto continua proibido.
- DNA ampliado para decision rules, reasoning engine, rhetorical move grammar, evidence→interpretation loop, sentence motion, audience relationship, stance/certainty, negative space e authorship invariants.
- Architect passou a construir `author_move_sequence`/decision trace.
- Writer exige synthesis reasoning-first + cadence-first + retention-first e anti-generic pass.
- Adicionado `AUTHORSHIP_PASS` obrigatório: 12 dimensões >=8.8, overall >=9.2, same-author probability >=0.88.
- Adicionada banda estatística absoluta de A, além da distância relativa A vs B.
- Falha de identidade autoral força global rewrite.
- MAX_DRAFTS aumentado de 5 para 7.
- Release manifest/preflight agora registra e exige Authorship.
- Testes ampliados para stage order, release lock, global authorship repair e absolute A-style mismatch.
