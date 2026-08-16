# Architecture Decisions — v9.2.0 Author Transfer / Qwen Code Native

As decisões ADR-910-* continuam válidas e inalteradas. As ADR-920-* abaixo tratam exclusivamente de latência e não alteram nenhum critério de release.

## ADR-910-01 — A é autoria; B é conteúdo
O objetivo deixou de ser “ficar mais próximo de A do que de B”. A hipótese de release é “mesmo autor de A, novo conteúdo de B”.

## ADR-910-02 — Writer pode ler A diretamente
A v8.3 perdia detalhes ao comprimir A antes da escrita. O Writer agora recebe A bruto como referência de autoria/forma, mais DNA/métricas. A não pode fornecer fatos ao novo roteiro.

## ADR-910-03 — B bruto continua oculto do Writer
B é decompilado em Writer Ledger neutralizado e de-ordered. Evidence Ledger literal e scaffold permanecem critic-only. Isso reduz paráfrase estrutural de B.

## ADR-910-04 — Authorship é um gate independente
`rh-authorship` vê A + draft e nunca B. Ele mede identidade em 12 dimensões e não concede crédito por bordões/cópia.

## ADR-910-05 — Similaridade relativa não basta
O deterministic audit preserva A-vs-B distance e adiciona uma banda absoluta calibrada pela variabilidade interna de A.

## ADR-910-06 — Falha de autoria é global
Voz profunda/raciocínio não se corrige com cosmética local. Qualquer falha de autoria/style identity força global rewrite; reparo local é reservado a problemas semanticamente localizados.

## ADR-910-07 — Runtime continua nativo
`.qwen/agents`, `.qwen/commands`, `QWEN.md`, `CALL_SUBAGENT` e `modelFallbacks` permanecem nativos do Qwen Code. Python continua como autoridade de estado/release.


---

## ADR-920-01 — Evidência é delimitada pelo modelo e construída pelo Python
O modelo entrega âncoras literais curtas; o Python fatia B e produz o `source_span`.
Isso elimina ~11k tokens de transcrição por run **e fortalece a garantia**: um span
construído por fatiamento não pode ser paráfrase, tradução, resumo ou fusão de trechos
desconexos. Âncora ambígua é resolvida por `span_words` e marcada com `anchor_ambiguous`
para o `rh-fidelity`. Ledger no formato v9.1 continua aceito.

## ADR-920-02 — Fallback de capacidade não pode colapsar autor e juiz
`modelFallbacks` era global e incluía `deepseek-v4-pro`. Um failover de quota no
`rh-writer` faria o writer e o `rh-authorship` virarem o mesmo modelo, destruindo
silenciosamente a independência exigida pela ADR-910-04. Agora há `roleModelFallbacks`
por papel, e `deepseek-v4-pro` foi removido da cadeia dos papéis geradores.

## ADR-920-03 — Ordem dos juízes segue o custo do descarte
Falha de autoria força reescrita global (ADR-910-06), o que descarta o draft inteiro e,
com ele, qualquer veredito de fidelidade sobre aquele draft. Portanto AUTHORSHIP roda
antes de FIDELITY. Ambos continuam obrigatórios antes do CRITIC; só a ordem mudou.

## ADR-920-04 — Paralelismo apenas entre estágios de entrada disjunta
`CALL_SUBAGENTS_PARALLEL` é emitido só quando as entradas são comprovadamente
independentes: DNA(A) ‖ NORMALIZER(B), que só se encontram no ARCHITECT; e
AUTHORSHIP(A+dna+draft) ‖ FIDELITY(B+ledgers+draft), que nunca leem o artifact um do
outro. Se a rota paralela não estiver disponível, o CLI cai no caminho serial original.

## ADR-920-05 — Contexto é entregue em bundle, não navegado
Cada `prepare_*_task` inlina no `bundle_file` todo o conteúdo autorizado daquele papel.
O bundle é derivado das próprias chaves `*_file` da task, então por construção ele só
pode conter o que o estágio já tinha permissão de ler — um estágio que nunca recebe o
caminho de B nunca terá B no bundle. Além de cortar prefill, isso **reforça o firewall**:
o agente deixa de ter qualquer motivo para navegar no filesystem.

## ADR-920-06 — Compilação de B é cacheável; identidade autoral não é
`CACHE_B` guarda normalization + ledgers + scaffold + writer ledger sob a chave
`(B_LEDGER_SCHEMA_REV, sha de B, source_mode)`. Só artifact já validado entra no cache,
então um hit nunca pode injetar um ledger que não passaria pelo validador hoje.

## ADR-920-07 — Loop de reparo precisa saber a diferença entre "melhorando" e "travado"
`MAX_DRAFTS = 7` sozinho não distingue progresso de estagnação. O guard de convergência
para com `QUALITY_BLOCKED_NO_CONVERGENCE` quando o score de autoria não melhora
`MIN_AUTHORSHIP_IMPROVEMENT` em `AUTHORSHIP_STALL_WINDOW` rodadas. Nenhum threshold foi
alterado: o que muda é trocar uma falha cara e silenciosa por um diagnóstico acionável.
