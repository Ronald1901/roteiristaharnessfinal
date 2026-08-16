# Migration Guide — v9.1.0 → v9.2.0

Esta é uma versão de **latência**. Nenhum critério de release mudou.
Se você só quer rodar, a migração é: copiar a pasta e usar normalmente.

---

## 1. Só uma coisa é obrigatória: o Orquestrador precisa entender o verbo paralelo

A v9.2 introduz `action: CALL_SUBAGENTS_PARALLEL`. O `QWEN.md` já traz a instrução, mas se
você tiver algum wrapper/automação própria em cima do `next`, ele precisa tratar isto:

```json
{
  "action": "CALL_SUBAGENTS_PARALLEL",
  "stage": "BOOTSTRAP_PARALLEL",
  "calls": [
    {"target": "rh-dna",        "task_file": "...", "model": "qwen3.8-max"},
    {"target": "rh-normalizer", "task_file": "...", "model": "qwen3.7-plus"}
  ]
}
```

Dispare **todas** as entradas de `calls` no mesmo bloco de ferramentas e só rode `next`
quando todas voltarem.

**Se você não quiser paralelismo agora**, desligue em `router_config.json`:

```json
{ "parallel_subagents": false }
```

O CLI volta ao fluxo serial da v9.1.0 e todos os outros ganhos continuam valendo.
Coberto por `test_parallel_can_be_disabled_by_config`.

---

## 2. Compatibilidade de artifacts

| Artifact | v9.1.0 continua funcionando? |
|---|---|
| Evidence Ledger com `source_span` literal | **Sim** — aceito sem mudança (`test_legacy_literal_span_still_accepted`) |
| `rewrite_report` com `evidence_id` e `status` | **Sim** — validado como antes |
| `rewrite_report` sem eles (formato v9.2 enxuto) | Sim — o Python preenche |
| Runs em andamento na v9.1.0 | Recomendado terminar na v9.1.0; o `SCHEMA_VERSION` mudou para `9.2.0` |
| Cache de DNA da v9.1.0 | Invalidado (DNA_SCHEMA_REV mudou). Custa uma recompilação de DNA, uma vez. |

---

## 3. Ordem dos gates mudou (mas não os gates)

`... → DETERMINISTIC AUDIT → AUTHORSHIP → FIDELITY → CRITIC → ...`

Antes era FIDELITY → AUTHORSHIP. Se você tem dashboards, logs ou scripts que assumem a
ordem antiga, ajuste. Os dois gates continuam **obrigatórios** antes do CRITIC.

---

## 4. Novo estado terminal

`QUALITY_BLOCKED_NO_CONVERGENCE` — o loop de reparo parou porque a autoria estagnou
(melhora < 0.25 em 2 rodadas), em vez de queimar os drafts restantes. O payload traz
`authorship_trend` para diagnóstico. Se seu wrapper trata `QUALITY_BLOCKED`, trate este também.

---

## 5. `.qwen/settings.json` — mudança importante

`deepseek-v4-pro` foi **removido** da cadeia global de `modelFallbacks` e agora existe
`roleModelFallbacks` por papel.

**Motivo:** com a cadeia global antiga, um failover de quota no `rh-writer` poderia colocar
o writer em `deepseek-v4-pro` — o mesmo modelo do `rh-authorship`. Autor e juiz viravam o
mesmo modelo, e a independência exigida pela ADR-910-04 morria **silenciosamente**.

Se o seu Qwen Code não suportar `roleModelFallbacks`, ele simplesmente ignora a chave e usa
`modelFallbacks` — que agora já não tem `deepseek-v4-pro`. Nos dois casos você fica seguro.

---

## 6. Rollback

Cada otimização é independente. Para reverter só a de maior risco (G2, tri-síntese):
restaure a seção `# PROCESSO INTERNO OBRIGATÓRIO` de `.qwen/agents/rh-writer.md` a partir
da v9.1.0. Nada mais depende dela.

Para reverter o paralelismo: `"parallel_subagents": false` em `router_config.json`.
