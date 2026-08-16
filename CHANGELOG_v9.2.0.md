# CHANGELOG v9.2.0 — Latency Pass

Objetivo desta versão: **reduzir latência sem tocar em nenhum critério de release.**
Todos os thresholds de autoria, os 18 gates do critic, os 8 gates de fidelidade,
o preflight e o release challenge permanecem exatamente como estavam na v9.1.0.

Baseline de testes: v9.1.0 tinha 55 testes passando. A v9.2.0 tem **77**.

---

## O diagnóstico que motivou a versão

O `deterministic_audit` completo roda em **0,148 s** sobre a fixture
`golden_failure_001`. O Python nunca foi o gargalo. A latência era quase toda
geração de token de LLM — e boa parte dela era trabalho que o Python já sabia
fazer, ou que nenhum consumidor lia.

---

## G1 — Evidence Ledger por âncoras

**Antes:** o `rh-b-decompiler` transcrevia um `source_span` literal de B para cada
unidade. Com ~140 unidades, isso é um LLM copiando ~11.000 tokens de texto que já
estava no disco — e o Python já revalidava a literalidade e recalculava o SHA.

**Agora:** o decompiler emite `span_start_anchor`, `span_end_anchor` (4-6 palavras
cada) e `span_words`. O Python reconstrói o span a partir de B.

**A garantia ficou mais forte, não mais fraca:** antes o modelo *prometia* um span
literal; agora o Python *constrói* o span fatiando B, então literalidade e
contiguidade valem por construção.

- Âncora ambígua (que casa em mais de um ponto de B) é resolvida pelo hint
  `span_words` e **sinalizada** com `anchor_ambiguous: true`, para o
  `rh-fidelity` olhar com atenção redobrada.
- Ledger no formato v9.1 (`source_span` explícito) continua sendo aceito.
- Validado com 300 amostras aleatórias do B real: 300/300 resolvidos, 300/300
  literais em B, 300/300 idênticos ao span pretendido.

## G2 — Tri-síntese localizada  *(única mudança que toca qualidade)*

**Antes:** o `rh-writer` era instruído a fazer "três sínteses completas do
roteiro" e descartar duas. Com 3 drafts, isso são 9 roteiros gerados para
entregar 1.

**Agora:** 3 variantes só da **abertura** (≤200 palavras), 3 do **fechamento**
(≤200 palavras), corpo em passada única com `rhetorical_move_grammar` nomeado por
bloco, e uma varredura anti-genérico usando `negative_space`.

**Racional:** identidade autoral se decide em abertura, transições e fechamento.
O gate `rh-authorship` (12 dimensões, 8.8 por dimensão, 9.2 global, 0.88 de
probabilidade, opening/middle/ending separados) continua sendo a autoridade final
e **não foi afrouxado**.

> ⚠️ Esta é a única mudança da v9.2 com risco de qualidade. Ver
> `VALIDATION_REPORT_v9.2.0.md` para o protocolo A/B e o critério de reversão.

## G3 — AUTHORSHIP roda antes de FIDELITY

Uma falha de autoria dispara `force_global_rewrite`, e `_local_repair_labels()`
se recusa a remendar falha global de estilo. O draft inteiro é descartado — o que
tornava qualquer veredito de fidelidade sobre aquele mesmo draft **trabalho
garantidamente perdido**.

Authorship também é o juiz mais barato em contexto (16.7k vs 38k tokens) e o que
mais reprova. Agora ele vem primeiro.

Coberto por `test_authorship_failure_skips_fidelity_entirely`, que verifica que
`fidelity.json` sequer é criado quando a autoria reprova.

## G4 — `CALL_SUBAGENTS_PARALLEL`

Pares comprovadamente independentes passam a ser despachados juntos:

- `DNA(A)` + `NORMALIZER(B)` — ramos disjuntos até o ARCHITECT
- `AUTHORSHIP` + `FIDELITY` — nenhum lê o artifact do outro

**Política híbrida nos juízes:** serial (autoria primeiro) nos drafts 1-2, onde a
reprovação é frequente e pular a fidelity economiza mais; paralelo a partir do
draft 3, quando a autoria já estabilizou e o custo dominante vira tempo de parede.

**Retrocompatível por construção:** a ação paralela também promove a primeira
chamada para o nível superior, com as chaves `target` e `task_file`. Um
orquestrador que não conheça o verbo novo executa uma etapa, chama `next` de novo
e recebe a outra em série. Nenhum estado parcial é inseguro.

Desligável com `"parallel_subagents": false` no `router_config.json`.

## G5 — Bundle de contexto

**Antes:** cada `prepare_*_task` gravava caminhos, e o subagente fazia 5-8
`read_file` sequenciais. Como cada turno reenvia o contexto acumulado, o prefill
efetivo do writer era ~4× o conteúdo único.

**Agora:** `build_task_bundle()` inlina tudo num único arquivo. Medido no writer:
**7 leituras → 1**, prefill acumulado **4× menor**.

**O bundle é derivado das próprias chaves `*_file` do task**, então por construção
ele só pode conter o que aquele estágio já tinha autorização de ler. Um estágio
que nunca recebe caminho para B não tem como receber B inlinado.

**Efeito colateral positivo no firewall:** o writer deixa de ter qualquer motivo
para navegar no filesystem. `maxTurns` do writer caiu de 40 para 12.

Coberto por 5 testes de firewall, validados por teste de mutação: injetar B no
task do writer derruba 4 testes.

## G6 — `unit_coverage` enxuto

O writer declarava `unit_id` + `evidence_id` + `status` + `draft_anchor` +
`certainty_preserved` + `polarity_preserved`. Destes, `evidence_id == unit_id` é
invariante já validado no decompiler, `status` diferente de `COVERED` já era erro,
e os dois `*_preserved` são auto-declaração que o `rh-fidelity` reverifica do zero
contra o Evidence Ledger.

Ficaram `unit_id` + `draft_anchor`. O Python re-deriva o resto.

A verificação de que a âncora existe de fato no draft **não** foi afrouxada
(`test_lean_unit_coverage_still_requires_real_anchor`).

## G7 — `CACHE_B`

Existia `CACHE_A` para o DNA desde a v9.1, mas nada equivalente para B. Qualquer
re-run com o mesmo B (mudança de `target_words`, troca de A, run abortado)
repagava o NORMALIZER e o B_DECOMPILER.

Chave: `sha256(B_LEDGER_SCHEMA_REV | b_sha | source_mode)`.
Só artifacts já validados entram no cache, então um hit não tem como
reintroduzir algo que os validadores teriam rejeitado.

## G8 — Guard de convergência

`MAX_DRAFTS = 7` sem detector de progresso permitia queimar 7 reescritas globais
com o score de autoria parado.

Agora, se o `authorship_score` não melhorar pelo menos **0,25** em duas rodadas
consecutivas, o run para como `QUALITY_BLOCKED_NO_CONVERGENCE`, com o histórico
de scores e um `action_hint` acionável.

**Nenhum threshold foi alterado.** Um run estagnado continua não chegando ao
release; ele só para mais cedo e com diagnóstico melhor.

## G9 — `modelFallbacks` por papel

`"modelFallbacks": "qwen3.7-max,qwen3.7-plus,deepseek-v4-pro"` valia para todos
os papéis. Se o WRITER caísse nesse fallback, ele passaria a ser o mesmo modelo do
`rh-authorship` — e o gate de autoria perderia a independência exigida pelo
ADR-910-04, **silenciosamente**.

`deepseek-v4-pro` foi removido da cadeia dos papéis geradores. Adicionado
`roleModelFallbacks` por papel e um check novo no `selftest`:
`authorship_judge_isolated_from_writer`.

---

## Correções de bug encontradas durante a implementação

1. **`accept_rewrite_candidate` descartava metadados do Python.** A função movia o
   arquivo candidato bruto com `shutil.move`, sobrescrevendo o backfill feito em
   memória. Corrigido com `jdump` antes do move — o mesmo padrão que
   `accept_b_decompiler_candidate` já usava. *(Encontrado pelo teste do G6.)*

2. **`_router_config()` é uma whitelist.** Chaves ausentes do dicionário `default`
   eram descartadas em silêncio, o que tornava `parallel_subagents: false` um
   kill switch inerte. `parallel_subagents` foi declarado no default.
   *(Encontrado pelo teste do G4.)*

---

## Migração de v9.1.0

`SCHEMA_VERSION` subiu para `9.2.0` porque G1 e G6 mudam o contrato dos artifacts.
Isso é **intencional**: impede que um artifact v9.1 em cache passe pelos
validadores v9.2.

Runs v9.1 em andamento não são retomáveis. Runs novos funcionam sem nenhuma
intervenção. Ver `MIGRATION_GUIDE_v9.1_to_v9.2.md`.
