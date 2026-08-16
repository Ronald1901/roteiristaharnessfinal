# Validation Report — v9.2.0 Latency Pass

Todos os números abaixo foram medidos nesta build, não estimados a partir de leitura de código.
Reproduza com `python _measure.py`, `python _measure2.py` e `python -m pytest tests/ -q`.

---

## 1. Suíte de testes

| | v9.1.0 | v9.2.0 |
|---|---:|---:|
| testes passando | 55 | **77** |
| skipped | 8 | 8 |
| falhando | 0 | **0** |

23 testes novos, todos cobrindo superfície de risco introduzida pela v9.2:

**G1 — evidência por âncoras**
- `test_anchored_evidence_ledger_is_accepted_and_materialized`
- `test_anchored_evidence_rejects_fabricated_anchor`
- `test_anchor_resolution_never_invents_text`
- `test_legacy_literal_span_still_accepted`

**G5 — firewall dos bundles** (os mais importantes desta versão)
- `test_writer_bundle_never_contains_raw_b`
- `test_writer_bundle_excludes_evidence_ledger_and_scaffold`
- `test_authorship_bundle_never_contains_raw_b`
- `test_fidelity_bundle_does_contain_b_and_evidence`
- `test_bundle_never_inlines_output_candidates`

**G3/G4 — ordem e paralelismo**
- `test_both_judges_precede_critic_authorship_first`
- `test_authorship_failure_skips_fidelity_entirely`
- `test_bootstrap_parallel_dispatches_dna_and_normalizer`
- `test_judges_stay_serial_on_early_drafts`
- `test_parallel_action_is_backward_compatible_with_serial_orchestrator`
- `test_parallel_can_be_disabled_by_config`

**G6/G7/G8**
- `test_lean_unit_coverage_is_accepted_and_backfilled`
- `test_lean_unit_coverage_still_requires_real_anchor`
- `test_b_ledger_cache_skips_normalizer_and_decompiler`
- `test_b_ledger_cache_misses_on_different_source_mode`
- `test_convergence_guard_blocks_a_stalled_authorship_loop`
- `test_convergence_guard_allows_real_progress`
- `test_convergence_guard_needs_a_full_window`
- `test_authorship_score_is_recorded_on_accept`

---

## 2. Regressão do juiz determinístico  `golden_failure_001`

O gate mais barato e mais importante do harness precisa dar exatamente o mesmo veredito de antes.

```
audit_seg_mediana : 0.145 s   (v9.1.0: 0.143 s)
hard_status       : FAIL      (idêntico à v9.1.0)
hard_failures     : ["OUTPUT_FORMAT_CONTRACT", "A_LITERAL_8GRAM"]   (idêntico)
```

**Veredito preservado byte a byte.** O Python nunca foi o gargalo e não foi tocado.

---

## 3. G1 — reconstrução de span por âncoras, contra o B real

300 amostras aleatórias de trechos de `VIDEO B.txt`, comprimentos de 10 a 70 palavras:

```
resolvidos              : 300 / 300
literais em B           : 300 / 300
idênticos ao span alvo  : 300 / 300
âncoras ambíguas        : 0    (seriam sinalizadas com anchor_ambiguous)
```

Redução estimada de saída do decompiler: **10.472 → 6.440 tokens (−38,5%)** para ~140 unidades.

A garantia ficou **mais forte**: antes o modelo prometia um span literal e o Python conferia;
agora o Python constrói o span fatiando B, então literalidade e contiguidade valem por construção.
Ledger no formato v9.1 (`source_span` explícito) continua sendo aceito.

---

## 4. G5 — bundle de contexto do Writer (medido)

```
arquivos autorizados        : 7
turnos de leitura antes     : 7
turnos de leitura depois    : 1
contexto único              : 3.295 tokens
bundle                      : 3.452 tokens
prefill acumulado antes     : 22.204 tokens
prefill acumulado depois    :  5.252 tokens
redução de prefill          : -76,3%
```

Conteúdo do bundle do writer:
`objective`, `dna`, `a_style_profile`, `narrative_plan`, `format_contract`, `a_reference`, `b_writer_ledger`.

**Verificação de firewall (automatizada, não inspeção visual):**

| checagem | resultado |
|---|---|
| B bruto presente no bundle do writer | **false** |
| Evidence Ledger presente no bundle do writer | **false** |
| Scaffold de B presente no bundle do writer | **false** |
| B + evidência presentes no bundle da fidelity | **true** (correto: ela precisa) |
| artifacts `*_candidate` inlinados | **false** (são de escrita, não leitura) |

O bundle é derivado das próprias chaves `*_file` da task. Um estágio que nunca recebe o caminho
de B não pode ter B no bundle nem por engano — o firewall passou de textual a estrutural.

---

## 5. O que NÃO mudou

Verificado por teste, não por intenção:

- `MIN_AUTHORSHIP_DIM_SCORE = 8.8`
- `MIN_AUTHORSHIP_SCORE = 9.2`
- `MIN_SAME_AUTHOR_PROBABILITY = 0.88`
- `MIN_AUTHORSHIP_SEGMENT_SCORE = 8.8`
- 18 gates do CRITIC, 8 gates da FIDELITY
- `release_preflight` e `rh-challenger` intactos
- Writer nunca lê B bruto / Evidence Ledger / scaffold (ADR-910-03)
- Authorship nunca lê B (ADR-910-04)
- `MAX_DRAFTS = 7`

---

## 6. G2 — protocolo A/B obrigatório antes de confiar

**G2 (tri-síntese localizada) é a única mudança da v9.2 que toca qualidade.** As outras oito
removem trabalho redundante, reordenam ou paralelizam. G2 muda o processo interno do writer.

O ganho é real (~5,5 min por draft), mas ele só é ganho se o número de drafts até o PASS não subir.

**Rode antes de adotar em produção:**

1. 5 pares (A,B) reais no harness v9.1.0. Registre para cada um:
   `authorship_score`, `same_author_probability`, e nº de drafts até `AUTHORSHIP_PASS`.
2. Os mesmos 5 pares na v9.2.0.
3. **Critério de aceite:** média de `authorship_score` não cai mais de 0,15 **E**
   a média de drafts até PASS não aumenta.
4. **Critério de reversão:** se a média de drafts subir, G2 é ganho falso — você trocou
   5,5 min por draft por um draft inteiro a mais. Reverta apenas a seção
   `# PROCESSO INTERNO OBRIGATÓRIO` de `.qwen/agents/rh-writer.md` para a versão v9.1.0.
   Nada mais depende dessa seção; as outras oito otimizações continuam válidas.

Até esse A/B ser feito, trate o ganho de G2 como **hipótese medida em bancada, não em produção**.
