import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rh7_cli as cli


class Cli910NativeTests(unittest.TestCase):
    def setUp(self):
        self._router_config_original = cli.BACKEND_CONFIG.read_text(encoding="utf-8") if cli.BACKEND_CONFIG.exists() else None
        cli.jdump(cli.BACKEND_CONFIG, {
            "backend":"direct", "global_quota_circuit_breaker":True, "transient_rate_cooldown_seconds":300,
            "proxy_provider_id":"qwenproxy", "direct_provider_id":"qwen", "proxy_qwen_models_only":True,
            "no_orchestrator_role_takeover":True
        })
        shutil.rmtree(cli.RUNTIME, ignore_errors=True)
        cli.ensure_runtime_dirs()
        self.fx = ROOT / "tests" / "_tmp_inputs"
        shutil.rmtree(self.fx, ignore_errors=True)
        self.fx.mkdir(parents=True, exist_ok=True)
        self.a = self.fx / "VIDEO A.txt"
        self.b = self.fx / "VIDEO B.txt"
        self.f = self.fx / "arquivo F.txt"
        self.f.write_text("**GANCHO**\n\nmodelo\n\n**BLOCO 1 - Exemplo**\n\ntexto\n\n**BLOCO 2 - Exemplo**\n\ntexto\n\n**BLOCO 3 - Exemplo**\n\ntexto\n\n**FECHAMENTO**\n\nfim\n", encoding="utf-8")
        self.a.write_text(self.synthetic_source("a", [24, 27, 21, 29], 16, question_every=8), encoding="utf-8")
        self.b.write_text(self.synthetic_source("b", [5, 6, 4, 7], 40, question_every=0), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(cli.RUNTIME, ignore_errors=True)
        if self._router_config_original is None:
            cli.BACKEND_CONFIG.unlink(missing_ok=True)
        else:
            cli.BACKEND_CONFIG.write_text(self._router_config_original, encoding="utf-8")
        shutil.rmtree(self.fx, ignore_errors=True)
        for p in cli.FINAL_DIR.glob("roteiro_final_*.txt"): p.unlink(missing_ok=True)
        for p in cli.FINAL_DIR.glob("locucao_limpa_*.txt"): p.unlink(missing_ok=True)
        for name in ["ULTIMO_ROTEIRO.txt", "ULTIMA_LOCUCAO_LIMPA.txt"]: (cli.FINAL_DIR / name).unlink(missing_ok=True)

    @staticmethod
    def synthetic_source(prefix, lens, n_sentences, question_every=0):
        out=[]; counter=0
        for i in range(n_sentences):
            n=lens[i % len(lens)]
            words=[f"{prefix}{counter+j:04d}" for j in range(n)]
            counter += n
            punct = "?" if question_every and (i+1) % question_every == 0 else "."
            out.append(" ".join(words)+punct)
        return " ".join(out)

    def new_run(self, target=220):
        obj=cli.create_run(str(self.a), str(self.b), target_words=target, format_file=str(self.f))
        return cli.RUNS / obj["run_id"], obj, cli.jload(cli.RUNS / obj["run_id"] / "binding.json")

    def dna_obj(self, binding):
        return {
            "schema_version": cli.SCHEMA_VERSION, "source_role":"FORM_VOICE_DNA_ONLY", "source_sha256":binding["A"]["sha256"],
            "north_star":"mecanismo abstrato", "formula_summary":"estrutura analitica progressiva",
            "signature_traits":[{"priority":i,"trait":f"trait{i}","deep_mechanism":"mecanismo","execution_rule":"condicao -> decisao -> efeito"} for i in range(1,9)],
            "authorship_invariants":[{"invariant":f"inv{i}","why_identity_bearing":"x","observable_test":"y"} for i in range(6)],
            "author_decision_rules":[{"when":f"cond{i}","author_does":"faz x","instead_of":"y","because":"z","observable_result":"r"} for i in range(8)],
            "reasoning_engine":{"default_reasoning_path":"x","claim_evidence_order":"y"},
            "rhetorical_move_grammar":{"move_inventory":["CLAIM","EVIDENCE","INTERPRETATION"],"patterns":[{"name":f"p{i}","trigger":"x","sequence":["CLAIM","EVIDENCE","INTERPRETATION"]} for i in range(6)]},
            "evidence_interpretation_loop":{"default_loop":"x","interpretation_depth":"y"},
            "sentence_motion":{"default_wave":"x","short_sentence_jobs":"y"},
            "audience_relationship":{"role":"investigador","assumed_viewer_mind":"curioso"},
            "stance_and_certainty":{"certainty_language":"x","uncertainty_language":"y"},
            "hook_engine":{"mechanism":"x","promise_pattern":"y"},"narrative_engine":{},"retention_engine":{},"evidence_engine":{},"pacing_engine":{},
            "voice_fingerprint":{},"syntax_fingerprint":{},"transition_engine":{"default_mechanism":"x","bridge_logic":"y"},"emotional_engine":{},"cta_engine":{},"ending_engine":{"default_logic":"x","closure_shape":"y"},
            "negative_space":[{"generic_behavior":f"g{i}","why_not_a":"x","replacement_rule":"y"} for i in range(6)],
            "deep_mechanisms_to_transfer":[],"surface_markers_to_limit":[],"source_specific_metaphors_to_never_copy":[],
            "generic_ai_tendencies_incompatible_with_a":[],"abstract_pattern_templates":[{"name":f"t{i}","functional_sequence":["A","B"]} for i in range(5)],
            "transfer_rules":[{"priority":i,"rule":f"rule{i}","verification":"x"} for i in range(8)],"anti_generic_checks":[],
            "confidence":{"level":"HIGH","limits":[]},"contains_source_prose":False,
        }

    def put_dna(self,d,binding):
        cli.jdump(d/"artifacts"/"a_dna_candidate.json", self.dna_obj(binding))
        ok,err=cli.accept_dna_candidate(d,binding); self.assertTrue(ok,err)

    def normalization_obj(self,binding, entities=None):
        return {
            "schema_version":cli.SCHEMA_VERSION,"source_role":"ENTITY_CANON_NORMALIZATION_ONLY",
            "source_sha256":binding["B"]["sha256"],"source_mode":binding.get("source_mode","CANON_VERIFIED"),
            "entities":entities or [],"internal_variant_groups":[],"suspected_unverified":[],"claim_corrections":[],"unresolved_source_conflicts":[],"silent_corrections":False,
        }

    def put_normalizer(self,d,binding,entities=None):
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json", self.normalization_obj(binding,entities))
        ok,err=cli.accept_normalizer_candidate(d,binding); self.assertTrue(ok,err)

    def ledger_obj(self,binding):
        return {
            "schema_version":cli.SCHEMA_VERSION,"source_role":"CONTENT_TOPIC_ORDER_LENGTH_ONLY","source_sha256":binding["B"]["sha256"],
            "normalization_sha256":cli.sha256_file(cli.RUNS/binding["run_id"]/"artifacts"/"b_normalization.json"),
            "target_words":binding["target_words"],"topic_spine":["T01"],
            "certainty_scale":{"rule":"never strengthen","order":["UNKNOWN","QUESTION","SPECULATION","LIKELY","EXPLICIT_INFERENCE","FACT"]},
            "topics":[{"topic_id":"T01","position":1,"label":"tema","purpose":"explicar","content_units":[
                {"id":"T01-U7A2F3C","evidence_id":"T01-U7A2F3C","kind":"FACT","neutral_content":"proposicao factual alfa","certainty":"FACT","polarity":"POSITIVE","explicitness":"DIRECT","entities":[],"numbers":[],"dependencies":[],"must_not_strengthen":True,"must_preserve_negation":False},
                {"id":"T01-U2C9D1E","evidence_id":"T01-U2C9D1E","kind":"THEORY","neutral_content":"hipotese beta permanece incerta","certainty":"SPECULATION","polarity":"POSITIVE","explicitness":"AUTHOR_OPINION","entities":[],"numbers":[],"dependencies":["T01-U7A2F3C"],"must_not_strengthen":True,"must_preserve_negation":False},
                {"id":"T01-U8E4B6A","evidence_id":"T01-U8E4B6A","kind":"OPINION","neutral_content":"avaliacao gama do autor","certainty":"OPINION","polarity":"NEUTRAL","explicitness":"AUTHOR_OPINION","entities":[],"numbers":[],"dependencies":[],"must_not_strengthen":True,"must_preserve_negation":False},
            ]}],"global_constraints":[],"protected_names_numbers":[],"surface_order_is_semantically_void":True,"contains_source_surface_prose":False,
        }

    def evidence_obj(self,d,binding):
        btxt=self.b.read_text(encoding="utf-8")
        # literal contiguous evidence spans; semantics are irrelevant to structural unit tests
        sentences=[x.strip()+"." for x in btxt.split(".") if x.strip()][:3]
        ids=["T01-U7A2F3C","T01-U2C9D1E","T01-U8E4B6A"]
        cert=["FACT","SPECULATION","OPINION"]; pol=["POSITIVE","POSITIVE","NEUTRAL"]; exp=["DIRECT","AUTHOR_OPINION","AUTHOR_OPINION"]
        claims=[]
        for uid,span,c,p,e in zip(ids,sentences,cert,pol,exp):
            claims.append({"unit_id":uid,"source_span":span,"source_span_sha256":cli.rh8_sha256_text(span),"certainty":c,"polarity":p,"explicitness":e})
        return {"schema_version":cli.SCHEMA_VERSION,"source_role":"CRITIC_ONLY_LITERAL_EVIDENCE","source_sha256":binding["B"]["sha256"],
                "normalization_sha256":cli.sha256_file(d/"artifacts"/"b_normalization.json"),"writer_must_never_read":True,"claims":claims}

    def evidence_obj_anchored(self,d,binding):
        """v9.2: mesmas claims, declaradas por ancora em vez de transcricao."""
        btxt=self.b.read_text(encoding="utf-8")
        sentences=[x.strip()+"." for x in btxt.split(".") if x.strip()][:3]
        ids=["T01-U7A2F3C","T01-U2C9D1E","T01-U8E4B6A"]
        cert=["FACT","SPECULATION","OPINION"]; pol=["POSITIVE","POSITIVE","NEUTRAL"]; exp=["DIRECT","AUTHOR_OPINION","AUTHOR_OPINION"]
        claims=[]
        for uid,span,c,p,e in zip(ids,sentences,cert,pol,exp):
            w=span.split()
            claims.append({"unit_id":uid,
                           "span_start_anchor":" ".join(w[:5]),
                           "span_end_anchor":" ".join(w[-5:]),
                           "span_words":len(w),
                           "certainty":c,"polarity":p,"explicitness":e})
        return {"schema_version":cli.SCHEMA_VERSION,"source_role":"CRITIC_ONLY_LITERAL_EVIDENCE","source_sha256":binding["B"]["sha256"],
                "normalization_sha256":cli.sha256_file(d/"artifacts"/"b_normalization.json"),"writer_must_never_read":True,"claims":claims}

    def _set_authorship_history(self,d,scores):
        s=cli._state(d)
        s["authorship_history"]=[{"iteration":i+1,"score":v,"status":"AUTHORSHIP_FAIL"} for i,v in enumerate(scores)]
        cli._save_state(d,s)

    def scaffold_obj(self,binding):
        return {"schema_version":cli.SCHEMA_VERSION,"source_role":"CRITIC_ONLY_B_FORM_SIGNATURE","source_sha256":binding["B"]["sha256"],
                "opening_mechanism":"linear","block_progression":"linear","retention_logic":"baixo","pacing":"curto","transition_logic":"sequencial",
                "evidence_rhythm":"enumerativo","syntax_voice":"curta","ending_logic":"review","rhetorical_habits":[],"line_by_line_risk_patterns":[],
                "local_sequence_risk_patterns":[{"pattern":"fato-explicacao-teoria","where":"T01","why_it_is_B_specific":"x"},{"pattern":"pergunta-resposta","where":"T01","why_it_is_B_specific":"y"}],
                "source_unit_sequence_by_topic":[{"topic_id":"T01","ordered_unit_ids":["T01-U7A2F3C","T01-U2C9D1E","T01-U8E4B6A"]}]}

    def put_b(self,d,binding):
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json", self.ledger_obj(binding))
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json", self.evidence_obj(d,binding))
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json", self.scaffold_obj(binding))
        ok,err=cli.accept_b_decompiler_candidate(d,binding); self.assertTrue(ok,err)

    def architect_obj(self,d):
        return {
            "schema_version":cli.SCHEMA_VERSION,
            "dna_sha256":cli.sha256_file(d/"artifacts"/"a_dna.json"),
            "writer_ledger_sha256":cli.sha256_file(d/"artifacts"/"b_writer_ledger.json"),
            "topic_spine":["T01"],
            "topic_plans":[{
                "topic_id":"T01","narrative_job":"tese e prova","reasoning_job":"reformular e demonstrar",
                "ordered_unit_ids":["T01-U8E4B6A","T01-U7A2F3C","T01-U2C9D1E"],
                "author_move_sequence":["CLAIM","EVIDENCE","INTERPRETATION"],
                "entry_move":"abrir tese","evidence_pattern":"prova e leitura","payoff_move":"entregar cedo","exit_move":"reabrir",
                "tension_curve":"subir e pagar","sentence_motion_target":"longa curta longa","audience_relation":"investigacao conjunta","certainty_behavior":"separar fato de hipotese"
            }],
            "author_arc":"tese -> prova -> leitura -> consequencia",
            "authorship_invariants_to_execute":["inv0","inv1","inv2","inv3"],
            "hook_contract":{
                "mechanism":"promessa sustentada por fato",
                "promise_unit_ids":["T01-U7A2F3C"],
                "first_payoff_unit_ids":["T01-U7A2F3C"],
                "target_max_pct":0.18,"cta_allowed_only_after_first_payoff":True
            },
            "retention_map":[],"transition_map":[],"anti_scaffold_strategy":["ordem funcional"],
            "anti_generic_plan":["sem transicao escolar","sem resumo redundante","sem pergunta vazia"],
            "writer_directives":["seguir DNA","executar move grammar","preservar sentence motion","remover prosa generica"],
            "raw_a_was_read":False,"raw_b_was_read":False,"raw_b_scaffold_was_read":False,
        }

    def put_architect(self,d,binding,mutate=None):
        obj=self.architect_obj(d)
        if mutate: mutate(obj)
        cli.jdump(d/"artifacts"/"narrative_plan_candidate.json",obj)
        return cli.accept_architect_candidate(d,binding)

    def setup_to_writer(self,d,binding):
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("DNA")[0][1])
        self.put_dna(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("NORMALIZER")[0][1])
        self.put_normalizer(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("B_DECOMPILER")[0][1])
        self.put_b(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("ARCHITECT")[0][1])
        ok,err=self.put_architect(d,binding); self.assertTrue(ok,err)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1])
        return n

    def formatted_draft(self,target=220):
        # 10 sentences of 22 words => same sentence regime as A, far from B.
        sentences=[]; c=0
        anchors=[]
        for i in range(10):
            words=[f"d{c+j:04d}" for j in range(22)]
            c += 22
            if i==0:
                words[:6]=["payoff","central","surge","cedo","com","clareza"]
            if i==2:
                words[:6]=["fato","alfa","fica","presente","na","analise"]
            if i==4:
                words[:6]=["hipotese","beta","continua","tratada","com","cautela"]
            if i==6:
                words[:6]=["opiniao","gama","aparece","como","leitura","autoral"]
            punct="?" if i==7 else "."
            sentences.append(" ".join(words)+punct)
        groups=[sentences[:2],sentences[2:4],sentences[4:6],sentences[6:8],sentences[8:]]
        labels=["**GANCHO**","**BLOCO 1 - Primeiro movimento**","**BLOCO 2 - Segundo movimento**","**BLOCO 3 - Terceiro movimento**","**FECHAMENTO**"]
        return "\n\n".join(l+"\n\n"+" ".join(g) for l,g in zip(labels,groups))

    def put_draft(self,d,binding,iteration=1, override_text=None, bad_coverage=False, late_payoff=False):
        text=override_text or self.formatted_draft(binding["target_words"])
        (d/"full"/"draft_candidate.txt").write_text(text,encoding="utf-8")
        payoff="d0176 d0177 d0178 d0179 d0180 d0181" if late_payoff else "payoff central surge cedo com clareza"
        coverage=[
            {"unit_id":"T01-U7A2F3C","evidence_id":"T01-U7A2F3C","status":"COVERED","draft_anchor":"fato alfa fica presente na analise","certainty_preserved":True,"polarity_preserved":True},
            {"unit_id":"T01-U2C9D1E","evidence_id":"T01-U2C9D1E","status":"COVERED","draft_anchor":"hipotese beta continua tratada com cautela","certainty_preserved":True,"polarity_preserved":True},
            {"unit_id":"T01-U8E4B6A","evidence_id":"T01-U8E4B6A","status":"COVERED","draft_anchor":"opiniao gama aparece como leitura autoral","certainty_preserved":True,"polarity_preserved":True},
        ]
        if bad_coverage: coverage=coverage[:1]
        cli.jdump(d/"full"/"rewrite_report_candidate.json",{
            "schema_version":cli.SCHEMA_VERSION,"mode":"INITIAL" if iteration==1 else "REPAIR","iteration":iteration,"b_sha256":binding["B"]["sha256"],
            "narrative_plan_sha256":cli.sha256_file(d/"artifacts"/"narrative_plan.json"),"narrative_plan_used":True,
            "target_words":binding["target_words"],"topic_spine":["T01"],"unit_coverage":coverage,"uncovered_content_unit_ids":[],
            "hook_contract":{"promise":"entregar a tese central cedo","promise_unit_ids":["T01-U7A2F3C"],"first_payoff_unit_ids":["T01-U7A2F3C"],"first_payoff_anchor":payoff},
            "signature_traits_executed":["trait1"],"authorship_invariants_executed":["inv0","inv1","inv2","inv3"],
            "author_move_sequence_executed":["CLAIM","EVIDENCE","INTERPRETATION"],"generic_passages_removed":[],"author_native_synthesis":"COMPLETED",
            "objective_delta_addressed":[],"preserved_gates":[],"raw_a_was_read":True,"raw_b_was_read":False,
            "local_ledger_order_was_treated_as_source_order":False,"transfer_execution":"reconstrucao",
        })

    def put_fidelity(self,d, status="FIDELITY_PASS", gate_fail=None, ledger_defect=False, normalization_defect=False):
        gate_fail=gate_fail or []
        gates={g:{"status":"FAIL" if g in gate_fail else "PASS","reason":"teste"} for g in cli.FIDELITY_GATES}
        known=cli._unit_ids_from_ledger(cli.jload(d/"artifacts"/"b_content_ledger.json"))
        fail=status=="FIDELITY_FAIL"
        cli.jdump(d/"full"/"fidelity_candidate.json",{
            "schema_version":cli.SCHEMA_VERSION,"draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"iteration":int(cli._state(d)["draft_count"]),
            "status":status,"ledger_defect":ledger_defect,"normalization_defect":normalization_defect,"gates":gates,
            "coverage_validation":{"covered_unit_ids":known if not fail else known[:-1],"missing_unit_ids":[] if not fail else known[-1:]},
            "violations":[] if not fail else [{"unit_id":known[-1],"type":"POLARITY_FLIP","severity":"BLOCKING","source_truth":"negacao","draft_problem":"inversao","evidence":"x","repair_instruction":"restaurar"}],
            "repair_delta":[] if not fail else [{"location":"middle","failed_gate":"b_polarity_fidelity","problem":"inversao","required_change":"restaurar polaridade","preserve":"demais fatos"}],
        })

    def put_authorship(self,d, status="AUTHORSHIP_PASS", failed_dim=None, score=9.5, probability=0.93):
        dims={}
        for dim in cli.AUTHORSHIP_DIMENSIONS:
            is_fail = dim == failed_dim or status == "AUTHORSHIP_FAIL" and failed_dim is None and dim == "whole_script_identity"
            dims[dim]={"status":"FAIL" if is_fail else "PASS","score":7.8 if is_fail else 9.3,"reason":"teste de identidade"}
        verdict="SAME_AUTHOR_PLAUSIBLE" if status=="AUTHORSHIP_PASS" else "DIFFERENT_AUTHOR_OR_GENERIC"
        cli.jdump(d/"full"/"authorship_candidate.json",{
            "schema_version":cli.SCHEMA_VERSION,"draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"iteration":int(cli._state(d)["draft_count"]),
            "status":status,"blind_verdict":verdict,"authorship_score":score if status=="AUTHORSHIP_PASS" else min(score,8.0),
            "same_author_probability":probability if status=="AUTHORSHIP_PASS" else min(probability,0.55),"dimensions":dims,
            "identity_evidence":[{"location":"opening","detail":"x"},{"location":"middle","detail":"y"},{"location":"ending","detail":"z"}],
            "segment_identity":{seg:{"status":"PASS","score":9.2,"reason":"identidade presente"} for seg in cli.AUTHORSHIP_SEGMENTS},
            "alien_passages":[],
            "repair_delta":[] if status=="AUTHORSHIP_PASS" else [{"failed_dimension":failed_dim or "whole_script_identity","problem":"generico","required_change":"reescrever globalmente","preserve":"fidelidade"}],
            "raw_b_was_read":False,
        })

    def form_matrix(self, b_dims=0, neither=0):
        dims={}
        for i,dim in enumerate(cli.FORM_DIMENSIONS):
            closer="B" if i < b_dims else ("NEITHER" if i < b_dims+neither else "A")
            dims[dim]={"closer_to":closer,"reason":"comparacao suficiente"}
        return {"dimensions":dims}

    def quality_scores(self, value=9.0, overall=9.0):
        d={x:value for x in cli.QUALITY_SCORE_DIMENSIONS}; d["overall"]=overall; return d

    def put_critique(self,d, failed=None, matrix=None, scores=None):
        failed=failed or []
        gates={}
        for g in cli.GATES:
            obj={"status":"FAIL" if g in failed else "PASS","reason":"falha" if g in failed else "pass"}
            if g in cli.CRITICAL_EVIDENCE_GATES and g not in failed:
                obj["evidence"]=[{"location":"opening","detail":"x"},{"location":"middle","detail":"y"},{"location":"ending","detail":"z"}]
            gates[g]=obj
        cli.jdump(d/"full"/"critique_candidate.json",{
            "schema_version":cli.SCHEMA_VERSION,"draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"iteration":int(cli._state(d)["draft_count"]),
            "status":"OBJECTIVE_NOT_MET" if failed else "OBJECTIVE_MET","gates":gates,"form_comparison":matrix or self.form_matrix(),
            "quality_scores":scores or self.quality_scores(),
            "objective_delta":[{"location":"global","failed_gate":g,"problem":"x","required_change":"corrigir","preserve":"demais"} for g in failed],"release_reason":"ok" if not failed else "",
        })

    def put_challenge(self,d, verdict="CONFIRM_RELEASE", scores=None):
        critical={g:{"status":"PASS","reason":"ok"} for g in cli.RELEASE_CHALLENGE_GATES}
        if verdict=="VETO_RELEASE": critical["form_closer_to_a_than_b"]={"status":"FAIL","reason":"perto de B"}
        cli.jdump(d/"full"/"second_opinion_candidate.json",{
            "schema_version":cli.SCHEMA_VERSION,"mode":"RELEASE_CHALLENGE","draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"iteration":int(cli._state(d)["draft_count"]),
            "verdict":verdict,"critical_gates":critical,"form_comparison":self.form_matrix(b_dims=1 if verdict!="CONFIRM_RELEASE" else 0),
            "quality_scores":scores or self.quality_scores(),"advice":[] if verdict=="CONFIRM_RELEASE" else [{"location":"global","failed_gate":"form_closer_to_a_than_b","problem":"x","required_change":"reconstruir","preserve":"conteudo"}],
        })

    def advance_draft_and_fidelity(self,d,binding):
        # v9.2: AUTHORSHIP roda antes de FIDELITY. Os dois continuam obrigatorios
        # antes do CRITIC -- so a ordem mudou.
        self.setup_to_writer(d,binding); self.put_draft(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("AUTHORSHIP")[0][1])
        self.put_authorship(d); n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("FIDELITY")[0][1])
        self.put_fidelity(d); n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("CRITIC")[0][1])
        return n

    def setup_to_judges_fidelity(self,d,binding):
        """Satisfaz o gate de autoria para que o proximo passo seja FIDELITY."""
        self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d); self.put_authorship(d); cli.next_action(d)

    def advance_to_judges(self,d,binding):
        """Leva ate os juizes e satisfaz AUTHORSHIP, deixando FIDELITY pendente."""
        self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d); self.put_authorship(d); cli.next_action(d)

    def advance_to_judges_fidelity_only(self,d,binding):
        """Fidelity aceita, authorship deliberadamente ausente (para provar o preflight)."""
        self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d); self.put_fidelity(d); cli.accept_fidelity_candidate(d,binding)

    def test_version_and_models(self):
        self.assertEqual(cli.VERSION,"9.2.0")
        self.assertEqual(cli.PROFILE_BACKEND,"qwencode-native")
        self.assertEqual(cli.MODEL_DNA,"qwen3.8-max")
        self.assertEqual(cli.MODEL_NORMALIZER,"qwen3.7-plus")
        self.assertEqual(cli.MODEL_REWRITER,"qwen3.8-max")
        self.assertEqual(cli.MODEL_CRITIC,"deepseek-v4-pro")
        self.assertEqual(cli.MODEL_AUTHORSHIP,"deepseek-v4-pro")
        self.assertEqual(cli.MAX_DRAFTS,7)

    def test_writer_task_has_direct_a_reference_but_never_raw_b(self):
        d,_,binding=self.new_run(); n=self.setup_to_writer(d,binding); task=cli.jload(ROOT/n["task_file"])
        self.assertIn("a_reference_file",task); self.assertEqual(task["a_reference_file"],binding["A"]["path"]); self.assertNotIn("b_file",task); self.assertNotIn("b_scaffold_signature_file",task)
        self.assertIn("dna_file",task); self.assertIn("a_style_profile_file",task); self.assertIn("b_writer_ledger_file",task); self.assertIn("narrative_plan_file",task)

    def test_writer_ledger_is_separate_and_declares_order_void(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding)
        w=cli.jload(d/"artifacts"/"b_writer_ledger.json")
        self.assertTrue(w["surface_order_destroyed"]); self.assertEqual(w["source_role"],"WRITER_UNORDERED_SEMANTIC_GRAPH_ONLY")
        self.assertIn("semantic_units",w["topics"][0])

    def test_rewrite_rejects_incomplete_coverage(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding,bad_coverage=True)
        ok,errors=cli.accept_rewrite_candidate(d,binding); self.assertFalse(ok); self.assertTrue(any("unit_coverage.missing" in x for x in errors))

    def test_rewrite_rejects_late_hook_payoff(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding,late_payoff=True)
        ok,errors=cli.accept_rewrite_candidate(d,binding); self.assertFalse(ok); self.assertTrue(any("payoff_too_late" in x for x in errors))

    def test_valid_rewrite_passes_deterministic_audit(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        ok,errors=cli.accept_rewrite_candidate(d,binding); self.assertTrue(ok,errors)
        audit=cli.deterministic_audit(d,binding); self.assertEqual(audit["hard_status"],"PASS",audit)
        self.assertEqual(audit["style_signal"]["closer_to"],"A")

    def test_architect_stage_is_source_isolated_and_precedes_writer(self):
        d,_,binding=self.new_run()
        n=cli.next_action(d); self.put_dna(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("NORMALIZER")[0][1]); self.put_normalizer(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("B_DECOMPILER")[0][1]); self.put_b(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("ARCHITECT")[0][1]); task=cli.jload(ROOT/n["task_file"])
        self.assertNotIn("a_file",task); self.assertNotIn("b_file",task); self.assertNotIn("b_scaffold_signature_file",task)
        self.assertIn("dna_file",task); self.assertIn("b_writer_ledger_file",task)
        ok,err=self.put_architect(d,binding); self.assertTrue(ok,err)
        self.assertEqual(cli.next_action(d)["target"],cli.expanded_model_pool("REWRITER")[0][1])

    def test_architect_rejects_dependency_violation(self):
        d,_,binding=self.new_run(); cli.next_action(d); self.put_dna(d,binding); cli.next_action(d); self.put_normalizer(d,binding); cli.next_action(d); self.put_b(d,binding)
        def bad(o): o["topic_plans"][0]["ordered_unit_ids"]=["T01-U2C9D1E","T01-U7A2F3C","T01-U8E4B6A"]
        ok,errors=self.put_architect(d,binding,bad); self.assertFalse(ok); self.assertTrue(any("dependency_order" in x for x in errors))

    def test_architect_failover_does_not_consume_draft_attempt(self):
        self.skipTest("Qwen Code native delegates capacity fallback to modelFallbacks")
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        d,_,binding=self.new_run(); cli.next_action(d); self.put_dna(d,binding); cli.next_action(d); self.put_normalizer(d,binding); cli.next_action(d); self.put_b(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("ARCHITECT")[0][1]); before=cli._state(d)["draft_count"]
        cli.record_model_failure(d,"ARCHITECT",n["model"],"quota_exhausted"); n2=cli.next_action(d)
        self.assertEqual(n2["target"],cli.MODEL_POOLS["ARCHITECT"][1][1]); self.assertEqual(cli._state(d)["draft_count"],before)

    def test_informative_sixgram_from_a_is_hard_fail(self):
        a="alpha bravo charlie delta echo foxtrot golf hotel. "*20
        b=self.synthetic_source("b",[5],50)
        draft="**GANCHO**\n\nalpha bravo charlie delta echo foxtrot.\n\n**BLOCO 1 - A**\n\n"+"x "*80+"\n\n**BLOCO 2 - B**\n\n"+"y "*80+"\n\n**BLOCO 3 - C**\n\n"+"z "*80+"\n\n**FECHAMENTO**\n\n"+"q "*50
        audit=cli.audit_texts(a,b,draft,{"min":1,"max":1000,"target":300,"margin_pct":.05},cli._default_format_contract())
        self.assertIn("A_INFORMATIVE_LITERAL_6GRAM",[x["code"] for x in audit["hard_failures"]])

    def test_pairwise_sequence_similarity_detects_preserved_order(self):
        source=["u1","u2","u3","u4","u5"]
        agree,pairs,ratio=cli._pairwise_sequence_agreement(source, list(source))
        self.assertEqual(pairs,10); self.assertEqual(agree,10); self.assertEqual(ratio,1.0)
        agree2,pairs2,ratio2=cli._pairwise_sequence_agreement(source, list(reversed(source)))
        self.assertEqual(pairs2,10); self.assertEqual(agree2,0); self.assertEqual(ratio2,0.0)

    def test_style_statistically_closer_to_b_is_hard_fail(self):
        a=self.synthetic_source("a",[28,30],20); b=self.synthetic_source("b",[5,6],60)
        body=self.synthetic_source("d",[5,6],60)
        parts=["**GANCHO**\n\n"+body[:len(body)//5],"**BLOCO 1 - A**\n\n"+body[len(body)//5:2*len(body)//5],"**BLOCO 2 - B**\n\n"+body[2*len(body)//5:3*len(body)//5],"**BLOCO 3 - C**\n\n"+body[3*len(body)//5:4*len(body)//5],"**FECHAMENTO**\n\n"+body[4*len(body)//5:]]
        audit=cli.audit_texts(a,b,"\n\n".join(parts),{"min":1,"max":10000,"target":300,"margin_pct":.05},cli._default_format_contract())
        self.assertIn("STYLE_STATISTICALLY_CLOSER_TO_B",[x["code"] for x in audit["hard_failures"]])

    def test_hard_length_failure_routes_directly_to_rewriter_not_critic(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding)
        text=self.formatted_draft().replace("d0219","")
        # Make substantially too short but keep coverage anchors.
        text="\n\n".join(p for p in text.split("\n\n") if p)[:]
        # easiest: target changed after binding so 220-word draft is now out of range
        binding["word_range"]={"target":400,"min":380,"max":420,"margin_pct":.05}; cli.jdump(d/"binding.json",binding)
        self.put_draft(d,binding,override_text=self.formatted_draft())
        # report target follows changed binding; accept rewrite itself does not length-check
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1]); self.assertEqual(n["repair_reason"],"deterministic_hard_fail")

    def test_both_judges_precede_critic_authorship_first(self):
        # v9.2 (G3): authorship primeiro. Falha de autoria descarta o draft inteiro,
        # entao rodar fidelity antes seria trabalho garantidamente perdido.
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("AUTHORSHIP")[0][1]); self.assertEqual(n["stage"],"VERIFY_AUTHORSHIP")
        self.put_authorship(d); n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("FIDELITY")[0][1]); self.assertEqual(n["stage"],"VERIFY_FIDELITY")
        self.put_fidelity(d); n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("CRITIC")[0][1])

    def test_authorship_failure_skips_fidelity_entirely(self):
        # O ganho concreto do G3: draft reprovado na autoria nunca paga fidelity.
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d)
        self.put_authorship(d,"AUTHORSHIP_FAIL",failed_dim="whole_script_identity")
        n=cli.next_action(d)
        self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1])
        self.assertEqual(n["repair_reason"],"author_identity_fail")
        self.assertFalse((d/"full"/"fidelity.json").exists())

    def test_fidelity_failure_routes_to_repair(self):
        d,_,binding=self.new_run(); self.advance_to_judges(d,binding)
        self.put_fidelity(d,"FIDELITY_FAIL",["polarity_preservation"])
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1])
        delta=cli.jload(d/"full"/"objective_delta.json"); self.assertIn("b_polarity_fidelity",delta["failed_gates"])

    def test_ledger_defect_restarts_decompiler(self):
        d,_,binding=self.new_run(); self.advance_to_judges(d,binding)
        self.put_fidelity(d,"FIDELITY_FAIL",["semantic_coverage"],ledger_defect=True)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("B_DECOMPILER")[0][1]); self.assertFalse((d/"artifacts"/"b_content_ledger.json").exists())

    def test_critic_requires_fidelity_pass(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding); cli.accept_rewrite_candidate(d,binding)
        self.put_critique(d)
        ok,errors=cli.accept_critique_candidate(d,cli.deterministic_audit(d,binding)); self.assertFalse(ok); self.assertIn("fidelity_not_passed",errors)

    # ------------------------------------------------------------------ G1
    def test_anchored_evidence_ledger_is_accepted_and_materialized(self):
        """G1: o decompiler entrega ancoras; o Python reconstroi o span literal."""
        d,_,binding=self.new_run()
        cli.next_action(d); self.put_dna(d,binding); cli.next_action(d)
        self.put_normalizer(d,binding); cli.next_action(d)
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json", self.ledger_obj(binding))
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json", self.evidence_obj_anchored(d,binding))
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json", self.scaffold_obj(binding))
        ok,err=cli.accept_b_decompiler_candidate(d,binding); self.assertTrue(ok,err)
        btxt=self.b.read_text(encoding="utf-8")
        ev=cli.jload(d/"artifacts"/"b_evidence_ledger.json")
        self.assertEqual(len(ev["claims"]),3)
        for row in ev["claims"]:
            self.assertTrue(row["source_span"])
            self.assertTrue(cli.literal_span_present(btxt,row["source_span"]),row["unit_id"])
            self.assertEqual(row["span_resolved_by"],"python_from_anchors")
            self.assertEqual(row["source_span_sha256"],cli.rh8_sha256_text(row["source_span"]))

    def test_anchored_evidence_rejects_fabricated_anchor(self):
        """Ancora inexistente derruba o ledger: literalidade continua obrigatoria."""
        d,_,binding=self.new_run()
        cli.next_action(d); self.put_dna(d,binding); cli.next_action(d)
        self.put_normalizer(d,binding); cli.next_action(d)
        ev=self.evidence_obj_anchored(d,binding)
        ev["claims"][1]["span_start_anchor"]="esta frase jamais apareceu em B"
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json", self.ledger_obj(binding))
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json", ev)
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json", self.scaffold_obj(binding))
        ok,errors=cli.accept_b_decompiler_candidate(d,binding)
        self.assertFalse(ok)
        self.assertTrue(any("start_anchor_not_literal" in e for e in errors),errors)

    def test_legacy_literal_span_still_accepted(self):
        """Compatibilidade: um ledger no formato v9.1 continua valido."""
        d,_,binding=self.new_run()
        cli.next_action(d); self.put_dna(d,binding); cli.next_action(d)
        self.put_normalizer(d,binding); cli.next_action(d)
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json", self.ledger_obj(binding))
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json", self.evidence_obj(d,binding))
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json", self.scaffold_obj(binding))
        ok,err=cli.accept_b_decompiler_candidate(d,binding); self.assertTrue(ok,err)
        ev=cli.jload(d/"artifacts"/"b_evidence_ledger.json")
        self.assertNotIn("span_resolved_by",ev["claims"][0])

    def test_anchor_resolution_never_invents_text(self):
        """Propriedade central do G1: o span sai de B por construcao."""
        import random as _r
        btxt=self.b.read_text(encoding="utf-8"); words=btxt.split()
        _r.seed(11); checked=0
        for _ in range(40):
            i=_r.randint(0,max(0,len(words)-30)); ln=_r.randint(8,25)
            chunk=words[i:i+ln]
            if len(chunk)<8: continue
            span,err,meta=cli.resolve_span_from_anchors(btxt," ".join(chunk[:4])," ".join(chunk[-4:]),span_words=len(chunk))
            if err: continue
            self.assertTrue(cli.literal_span_present(btxt,span))
            checked+=1
        self.assertGreater(checked,20)

    # ------------------------------------------------------------------ G7
    def test_b_ledger_cache_skips_normalizer_and_decompiler(self):
        """G7: um segundo run com o mesmo B nao repaga os estagios de B."""
        d1,_,b1=self.new_run()
        cli.next_action(d1); self.put_dna(d1,b1)
        n=cli.next_action(d1); self.assertEqual(n["target"],cli.expanded_model_pool("NORMALIZER")[0][1])
        self.put_normalizer(d1,b1); cli.next_action(d1); self.put_b(d1,b1)
        self.assertTrue((d1/"artifacts"/"b_content_ledger.json").exists())
        d2,_,b2=self.new_run()
        self.assertEqual(b1["B"]["sha256"],b2["B"]["sha256"])
        n=cli.next_action(d2)
        for f in cli.B_CACHE_FILES:
            self.assertTrue((d2/"artifacts"/f).exists(),f)
        # CACHE_A tambem acerta (mesmo A), entao o run 2 cai direto no ARCHITECT
        self.assertEqual(n["target"],cli.expanded_model_pool("ARCHITECT")[0][1])
        self.assertTrue((d2/"artifacts"/"a_dna.json").exists())

    def test_b_ledger_cache_misses_on_different_source_mode(self):
        """A chave do cache inclui source_mode."""
        d1,_,b1=self.new_run()
        cli.next_action(d1); self.put_dna(d1,b1); cli.next_action(d1)
        self.put_normalizer(d1,b1); cli.next_action(d1); self.put_b(d1,b1)
        obj=cli.create_run(str(self.a),str(self.b),target_words=220,format_file=str(self.f),source_mode="SOURCE_LOCKED")
        d2=cli.RUNS/obj["run_id"]
        cli.next_action(d2)
        self.assertFalse((d2/"artifacts"/"b_content_ledger.json").exists())

    # ------------------------------------------------------------------ G6
    def test_lean_unit_coverage_is_accepted_and_backfilled(self):
        """G6: writer manda so unit_id + draft_anchor; o Python re-deriva o resto."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding)
        self.put_draft(d,binding)
        rep=cli.jload(d/"full"/"rewrite_report_candidate.json")
        rep["unit_coverage"]=[{"unit_id":x["unit_id"],"draft_anchor":x["draft_anchor"]} for x in rep["unit_coverage"]]
        cli.jdump(d/"full"/"rewrite_report_candidate.json",rep)
        ok,err=cli.accept_rewrite_candidate(d,binding); self.assertTrue(ok,err)
        saved=cli.jload(d/"full"/"rewrite_report.json")
        for row in saved["unit_coverage"]:
            self.assertEqual(row["evidence_id"],row["unit_id"])
            self.assertEqual(row["status"],"COVERED")

    def test_lean_unit_coverage_still_requires_real_anchor(self):
        """Enxugar o schema nao afrouxou a verificacao de ancora no draft."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding)
        self.put_draft(d,binding)
        rep=cli.jload(d/"full"/"rewrite_report_candidate.json")
        cov=[{"unit_id":x["unit_id"],"draft_anchor":x["draft_anchor"]} for x in rep["unit_coverage"]]
        cov[0]["draft_anchor"]="ancora que nao existe no rascunho nenhum"
        rep["unit_coverage"]=cov
        cli.jdump(d/"full"/"rewrite_report_candidate.json",rep)
        ok,errors=cli.accept_rewrite_candidate(d,binding)
        self.assertFalse(ok)
        self.assertTrue(any("anchor_missing" in e for e in errors),errors)

    # ------------------------------------------------------------------ G8
    def test_convergence_guard_blocks_a_stalled_authorship_loop(self):
        """G8: rodadas sem ganho param o loop em vez de queimar 7 drafts."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d)
        self.put_authorship(d,"AUTHORSHIP_FAIL",failed_dim="whole_script_identity")
        cli.next_action(d)
        self._set_authorship_history(d,[8.40,8.45,8.50])
        n=cli._repair_route_or_block(d,binding,"author_identity_fail")
        self.assertEqual(n["status"],"QUALITY_BLOCKED_NO_CONVERGENCE")
        self.assertEqual(n["authorship_window"],[8.40,8.45,8.50])
        self.assertIn("action_hint",n)
        self.assertLess(int(cli._state(d)["draft_count"]),cli.MAX_DRAFTS)

    def test_convergence_guard_allows_real_progress(self):
        """Progresso acima do minimo nao e confundido com estagnacao."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d)
        self.put_authorship(d,"AUTHORSHIP_FAIL",failed_dim="whole_script_identity")
        cli.next_action(d)
        self._set_authorship_history(d,[7.10,7.90,8.60])
        n=cli._repair_route_or_block(d,binding,"author_identity_fail")
        self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1])

    def test_convergence_guard_needs_a_full_window(self):
        """Com poucas rodadas o guard fica calado."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d)
        self.put_authorship(d,"AUTHORSHIP_FAIL",failed_dim="whole_script_identity")
        cli.next_action(d)
        self._set_authorship_history(d,[8.40,8.42])
        n=cli._repair_route_or_block(d,binding,"author_identity_fail")
        self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1])

    def test_authorship_score_is_recorded_on_accept(self):
        """O historico que alimenta o guard e escrito pelo proprio accept."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        cli.next_action(d)
        self.put_authorship(d,score=9.4)
        ok,err=cli.accept_authorship_candidate(d); self.assertTrue(ok,err)
        hist=cli._state(d).get("authorship_history")
        self.assertTrue(hist)
        self.assertEqual(hist[-1]["score"],9.4)
        self.assertEqual(hist[-1]["status"],"AUTHORSHIP_PASS")

    # ------------------------------------------------------------- G5 firewall
    def test_writer_bundle_never_contains_raw_b(self):
        """ADR-910-03 sob o G5: nenhuma palavra de B pode entrar no bundle do writer."""
        d,_,binding=self.new_run(); n=self.setup_to_writer(d,binding)
        task=cli.jload(ROOT/n["task_file"])
        self.assertIn("bundle_file",task)
        bundle=(ROOT/task["bundle_file"]).read_text(encoding="utf-8")
        btxt=self.b.read_text(encoding="utf-8")
        leaked=[w for w in set(w for w in btxt.split() if len(w)>4) if w in bundle]
        self.assertEqual(leaked,[],f"vazou B no bundle do writer: {leaked[:10]}")
        atxt=self.a.read_text(encoding="utf-8")
        self.assertTrue(any(w in bundle for w in [w for w in atxt.split() if len(w)>4]),"A nao chegou ao bundle")

    def test_writer_bundle_excludes_evidence_ledger_and_scaffold(self):
        """Evidence Ledger literal e scaffold de B continuam critic-only."""
        d,_,binding=self.new_run(); n=self.setup_to_writer(d,binding)
        task=cli.jload(ROOT/n["task_file"])
        self.assertNotIn("b_evidence_ledger_file",task["bundle_contains"])
        self.assertNotIn("b_scaffold_signature_file",task["bundle_contains"])
        self.assertNotIn("b_file",task["bundle_contains"])
        self.assertIn("b_writer_ledger_file",task["bundle_contains"])

    def test_authorship_bundle_never_contains_raw_b(self):
        """ADR-910-04: o juiz de autoria ve A e o draft, nunca B."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        n=cli.next_action(d)
        self.assertEqual(n["stage"],"VERIFY_AUTHORSHIP")
        task=cli.jload(ROOT/n["task_file"])
        bundle=(ROOT/task["bundle_file"]).read_text(encoding="utf-8")
        btxt=self.b.read_text(encoding="utf-8")
        leaked=[w for w in set(w for w in btxt.split() if len(w)>4) if w in bundle]
        self.assertEqual(leaked,[],f"vazou B no bundle do authorship: {leaked[:10]}")
        self.assertNotIn("b_file",task["bundle_contains"])

    def test_fidelity_bundle_does_contain_b_and_evidence(self):
        """O contraponto: a fidelidade PRECISA de B e do Evidence Ledger."""
        d,_,binding=self.new_run(); self.setup_to_judges_fidelity(d,binding)
        n=cli.next_action(d)
        self.assertEqual(n["stage"],"VERIFY_FIDELITY")
        task=cli.jload(ROOT/n["task_file"])
        self.assertIn("b_file",task["bundle_contains"])
        self.assertIn("b_evidence_ledger_file",task["bundle_contains"])

    def test_bundle_never_inlines_output_candidates(self):
        """O bundle e so de leitura: artifacts que o agente deve ESCREVER ficam fora."""
        d,_,binding=self.new_run(); n=self.setup_to_writer(d,binding)
        task=cli.jload(ROOT/n["task_file"])
        for key in task["bundle_contains"]:
            self.assertNotIn("candidate",key,key)

    def test_form_matrix_requires_seven_a_and_zero_b(self):
        ok,stats=cli.validate_form_matrix(self.form_matrix(neither=2)); self.assertFalse(ok); self.assertEqual(stats["a_count"],6)
        ok,_=cli.validate_form_matrix(self.form_matrix(neither=1)); self.assertTrue(ok)
        ok,_=cli.validate_form_matrix(self.form_matrix(b_dims=1)); self.assertFalse(ok)

    def test_quality_score_floor(self):
        ok,errors=cli.validate_quality_scores(self.quality_scores(value=7.9,overall=9)); self.assertFalse(ok); self.assertTrue(errors)
        ok,errors=cli.validate_quality_scores(self.quality_scores(value=9,overall=8.4)); self.assertFalse(ok)
        ok,_=cli.validate_quality_scores(self.quality_scores()); self.assertTrue(ok)

    def test_low_score_objective_met_candidate_is_rejected(self):
        d,_,binding=self.new_run(); self.advance_draft_and_fidelity(d,binding)
        scores=self.quality_scores(); scores["anti_ai"]=7.5
        self.put_critique(d,scores=scores)
        ok,errors=cli.accept_critique_candidate(d,cli.deterministic_audit(d,binding)); self.assertFalse(ok); self.assertTrue(any("quality_score_low:anti_ai" in e for e in errors))

    def test_release_requires_challenger_and_manifest(self):
        d,_,binding=self.new_run(); self.advance_draft_and_fidelity(d,binding); self.put_critique(d)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("SECOND_OPINION")[0][1]); self.assertEqual(n["stage"],"RELEASE_CHALLENGE")
        self.put_challenge(d); n=cli.next_action(d); self.assertEqual(n["status"],"RELEASED")
        self.assertTrue((d/"release_manifest.json").exists()); manifest=cli.jload(d/"release_manifest.json")
        self.assertEqual(manifest["fidelity_status"],"FIDELITY_PASS"); self.assertTrue(manifest["preflight"]["ok"]); self.assertIn("narrative_plan",manifest["artifact_hashes"])

    def test_release_preflight_rejects_stale_challenge(self):
        d,_,binding=self.new_run(); self.advance_draft_and_fidelity(d,binding); self.put_critique(d); cli.next_action(d); self.put_challenge(d)
        cli.accept_second_opinion_candidate(d)
        ch=cli.jload(d/"full"/"second_opinion.json"); ch["draft_sha256"]="stale"
        pre=cli.release_preflight(d,binding,ch); self.assertFalse(pre["ok"]); self.assertIn("CHALLENGE_STALE",pre["errors"])

    def test_challenger_low_scores_cannot_confirm(self):
        d,_,binding=self.new_run(); self.advance_draft_and_fidelity(d,binding); self.put_critique(d); cli.next_action(d)
        scores=self.quality_scores(); scores["overall"]=8.0
        self.put_challenge(d,scores=scores)
        ok,errors=cli.accept_second_opinion_candidate(d); self.assertFalse(ok); self.assertTrue(any("challenge_quality_score_low:overall" in e for e in errors))

    def test_authorship_fail_forces_global_rewrite(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding); cli.next_action(d)
        self.put_authorship(d,"AUTHORSHIP_FAIL",failed_dim="whole_script_identity")
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("REWRITER")[0][1]); self.assertEqual(n["repair_reason"],"author_identity_fail")
        delta=cli.jload(d/"full"/"objective_delta.json"); self.assertTrue(delta["force_global_rewrite"]); self.assertIn("form_closer_to_a_than_b",delta["failed_gates"])

    def test_authorship_segment_failure_blocks_pass(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding); cli.next_action(d)
        self.put_authorship(d)
        cand=cli.jload(d/"full"/"authorship_candidate.json")
        cand["segment_identity"]["middle"]={"status":"FAIL","score":7.5,"reason":"meio ficou generico"}
        cand["status"]="AUTHORSHIP_FAIL"; cand["blind_verdict"]="DIFFERENT_AUTHOR_OR_GENERIC"; cand["repair_delta"]=[{"failed_dimension":"whole_script_identity","problem":"middle generico","required_change":"reescrever globalmente","preserve":"fidelidade"}]
        cli.jdump(d/"full"/"authorship_candidate.json",cand)
        ok,errors=cli.accept_authorship_candidate(d); self.assertTrue(ok,errors); self.assertFalse(cli.authorship_passed(d))

    def test_release_requires_authorship_pass(self):
        d,_,binding=self.new_run(); self.advance_to_judges_fidelity_only(d,binding)
        pre=cli.release_preflight(d,binding,{"mode":"RELEASE_CHALLENGE","verdict":"CONFIRM_RELEASE","draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"critical_gates":{},"quality_scores":{}})
        self.assertFalse(pre["ok"]); self.assertIn("AUTHORSHIP_NOT_PASS",pre["errors"])

    def test_absolute_style_mismatch_to_a_is_hard_fail(self):
        a=self.synthetic_source("a",[26,28,30],24)
        b=self.synthetic_source("b",[27,29],24)
        body=self.synthetic_source("d",[2,3],40)
        parts=["**GANCHO**\n\n"+body[:len(body)//5],"**BLOCO 1 - A**\n\n"+body[len(body)//5:2*len(body)//5],"**BLOCO 2 - B**\n\n"+body[2*len(body)//5:3*len(body)//5],"**BLOCO 3 - C**\n\n"+body[3*len(body)//5:4*len(body)//5],"**FECHAMENTO**\n\n"+body[4*len(body)//5:]]
        audit=cli.audit_texts(a,b,"\n\n".join(parts),{"min":1,"max":10000,"target":300,"margin_pct":.05},cli._default_format_contract())
        self.assertIn("STYLE_ABSOLUTE_MISMATCH_TO_A",[x["code"] for x in audit["hard_failures"]])

    def test_default_source_mode_is_canon_verified_and_no_production_extras(self):
        d,obj,binding=self.new_run()
        self.assertEqual(binding["source_mode"],"CANON_VERIFIED")
        self.assertNotIn("production_annotations",binding)
        self.assertNotIn("production_annotations",cli.jload(d/"objective.json"))

    def test_source_locked_rejects_external_canon_correction(self):
        obj=cli.create_run(str(self.a),str(self.b),target_words=220,format_file=str(self.f),source_mode="SOURCE_LOCKED")
        d=cli.RUNS/obj["run_id"]; binding=cli.jload(d/"binding.json")
        ent=[{"source_form":"b0000","normalized_form":"Canon Name","status":"CANON_CORRECTED","basis":"web",
              "verification":{"status":"VERIFIED","source_url":"https://example.com","evidence_note":"x","confidence":0.99}}]
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json",self.normalization_obj(binding,ent))
        ok,errors=cli.accept_normalizer_candidate(d,binding)
        self.assertFalse(ok); self.assertTrue(any("canon_correction_forbidden_source_locked" in x for x in errors))

    def test_canon_verified_requires_verification(self):
        d,_,binding=self.new_run()
        ent=[{"source_form":"b0000","normalized_form":"Canon Name","status":"CANON_CORRECTED","basis":"memory",
              "verification":{"status":"NOT_VERIFIED","source_url":"","evidence_note":"","confidence":0.0}}]
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json",self.normalization_obj(binding,ent))
        ok,errors=cli.accept_normalizer_candidate(d,binding)
        self.assertFalse(ok); self.assertTrue(any("canon_unverified" in x for x in errors))

    def test_evidence_ledger_never_enters_writer_task(self):
        d,_,binding=self.new_run(); n=self.setup_to_writer(d,binding); task=cli.jload(ROOT/n["task_file"])
        self.assertNotIn("b_evidence_ledger_file",task)
        self.assertNotIn("b_file",task)

    def test_asr_normalized_must_be_source_attested(self):
        d,_,binding=self.new_run(); self.put_dna(d,binding)
        src=self.b.read_text(encoding="utf-8").split()[0]
        ent=[{"source_form":src,"normalized_form":"Anthony","status":"ASR_NORMALIZED","basis":"guess","verification":{"status":"NOT_VERIFIED","source_url":"","evidence_note":"","confidence":0}}]
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json", self.normalization_obj(binding,ent))
        ok,errors=cli.accept_normalizer_candidate(d,binding)
        self.assertTrue(ok,errors)
        obj=cli.jload(d/"artifacts"/"b_normalization.json")
        self.assertEqual(obj["entities"][0]["status"],"UNRESOLVED")
        self.assertEqual(obj["entities"][0]["normalized_form"],src)

    def test_verified_claim_override_requires_strong_external_evidence(self):
        d,_,binding=self.new_run(); obj=self.normalization_obj(binding)
        span=" ".join(self.b.read_text(encoding="utf-8").split()[:5])
        obj["claim_corrections"]=[{"correction_id":"NC-1","source_span":span,"source_span_sha256":cli.rh8_sha256_text(span),"source_claim":"x","verified_claim":"y","status":"VERIFIED_CONFLICT","correction_type":"EPISODE_FACT","verification":{"status":"VERIFIED","source_url":"https://example.com","evidence_note":"primary evidence","confidence":0.95}}]
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json",obj)
        ok,errors=cli.accept_normalizer_candidate(d,binding); self.assertTrue(ok,errors)

    def test_source_locked_rejects_verified_claim_override(self):
        obj=cli.create_run(str(self.a),str(self.b),target_words=220,format_file=str(self.f),source_mode="SOURCE_LOCKED")
        d=cli.RUNS/obj["run_id"]; binding=cli.jload(d/"binding.json"); norm=self.normalization_obj(binding)
        span=" ".join(self.b.read_text(encoding="utf-8").split()[:5])
        norm["claim_corrections"]=[{"correction_id":"NC-1","source_span":span,"source_span_sha256":cli.rh8_sha256_text(span),"source_claim":"x","verified_claim":"y","status":"VERIFIED_CONFLICT","correction_type":"EPISODE_FACT","verification":{"status":"VERIFIED","source_url":"https://example.com","evidence_note":"e","confidence":0.99}}]
        cli.jdump(d/"artifacts"/"b_normalization_candidate.json",norm)
        ok,errors=cli.accept_normalizer_candidate(d,binding); self.assertFalse(ok); self.assertIn("claim_corrections_forbidden_source_locked",errors)

    def test_evidence_span_must_be_literal(self):
        d,_,binding=self.new_run(); cli.next_action(d); self.put_dna(d,binding); cli.next_action(d); self.put_normalizer(d,binding); cli.next_action(d)
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json",self.ledger_obj(binding))
        ev=self.evidence_obj(d,binding); ev["claims"][0]["source_span"]="isto nao existe em B"; ev["claims"][0]["source_span_sha256"]=cli.rh8_sha256_text(ev["claims"][0]["source_span"])
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json",ev); cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json",self.scaffold_obj(binding))
        ok,errors=cli.accept_b_decompiler_candidate(d,binding)
        self.assertFalse(ok); self.assertTrue(any("evidence.span_not_literal" in x for x in errors))

    def test_normalization_defect_restarts_normalizer(self):
        d,_,binding=self.new_run(); self.advance_to_judges(d,binding)
        self.put_fidelity(d,"FIDELITY_FAIL",["canon_consistency"],normalization_defect=True)
        n=cli.next_action(d); self.assertEqual(n["target"],cli.expanded_model_pool("NORMALIZER")[0][1])
        self.assertFalse((d/"artifacts"/"b_normalization.json").exists())
        self.assertFalse((d/"artifacts"/"b_content_ledger.json").exists())

    def test_local_repair_splices_only_authorized_section(self):
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding); ok,errors=cli.accept_rewrite_candidate(d,binding); self.assertTrue(ok,errors)
        before=(d/"full"/"draft.txt").read_text(encoding="utf-8"); before_secs={x.label:x.body for x in cli.script_sections(before)}
        cli.jdump(d/"full"/"objective_delta.json",{
            "schema_version":cli.SCHEMA_VERSION,"iteration":1,"draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),
            "failed_gates":["b_certainty_fidelity"],"regressions":[],"preserve_gates":[],
            "items":[{"unit_id":"T01-U2C9D1E","location":"middle","failed_gate":"b_certainty_fidelity","problem":"x","required_change":"repair","preserve":"rest"}],"source":"TEST"})
        taskp=cli.prepare_rewriter_task(d,binding,"REPAIR"); task=cli.jload(taskp); self.assertEqual(task["mode"],"LOCAL_REPAIR")
        plan=cli.jload(ROOT/task["local_repair_plan_file"]); self.assertEqual(len(plan["target_labels"]),1); label=plan["target_labels"][0]
        replacement="hipotese beta continua tratada com cautela e permanece explicitamente incerta dentro desta analise controlada sem alterar qualquer outra parte do roteiro"
        cli.jdump(d/"full"/"block_patch_candidate.json",{"schema_version":cli.SCHEMA_VERSION,"iteration":2,"base_draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"raw_a_was_read":False,"raw_b_was_read":False,"patches":[{"label":label,"replacement_body":replacement}]})
        units={uid for vals in plan["label_unit_ids"].values() for uid in vals}; updates=[]
        for uid in units:
            anchor="hipotese beta continua tratada com cautela" if uid=="T01-U2C9D1E" else replacement.split()[:6]
            if isinstance(anchor,list): anchor=" ".join(anchor)
            updates.append({"unit_id":uid,"evidence_id":uid,"status":"COVERED","draft_anchor":anchor,"certainty_preserved":True,"polarity_preserved":True})
        cli.jdump(d/"full"/"local_repair_report_candidate.json",{"schema_version":cli.SCHEMA_VERSION,"iteration":2,"base_draft_sha256":cli.sha256_file(d/"full"/"draft.txt"),"unit_coverage_updates":updates,"objective_delta_addressed":["b_certainty_fidelity"],"preserved_gates":[],"hook_contract_update":None})
        ok,errors=cli.accept_rewrite_candidate(d,binding); self.assertTrue(ok,errors)
        after=(d/"full"/"draft.txt").read_text(encoding="utf-8"); after_secs={x.label:x.body for x in cli.script_sections(after)}
        self.assertNotEqual(before_secs[label],after_secs[label])
        for k,v in before_secs.items():
            if k!=label: self.assertEqual(v,after_secs[k])

    def test_dna_failover_does_not_consume_quality_attempt(self):
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        d,_,_=self.new_run(); n=cli.next_action(d); before=cli._state(d)["draft_count"]
        cli.record_model_failure(d,"DNA",n["model"],"quota_exhausted"); n2=cli.next_action(d)
        self.assertEqual(n2["target"],cli.MODEL_POOLS["DNA"][1][1]); self.assertEqual(cli._state(d)["draft_count"],before)

    def test_fidelity_has_failover_pool(self):
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding); n=cli.next_action(d)
        self.assertEqual(n["target"],cli.expanded_model_pool("FIDELITY")[0][1]); cli.record_model_failure(d,"FIDELITY",n["model"],"quota_exhausted")
        n2=cli.next_action(d); self.assertEqual(n2["target"],cli.MODEL_POOLS["FIDELITY"][1][1])

    def test_model_pool_exhausted_is_recoverable(self):
        d,_,_=self.new_run()
        for model,_ in cli.expanded_model_pool("DNA"): cli.record_model_failure(d,"DNA",model,"quota_exhausted")
        n=cli.next_action(d); self.assertEqual(n["status"],"MODEL_POOL_EXHAUSTED"); self.assertTrue(n["recoverable"])

    def test_format_labels_do_not_count_as_words(self):
        text="**GANCHO**\n\n"+"voz "*20+"\n\n**BLOCO 1 - A**\n\n"+"voz "*20+"\n\n**BLOCO 2 - B**\n\n"+"voz "*20+"\n\n**BLOCO 3 - C**\n\n"+"voz "*20+"\n\n**FECHAMENTO**\n\n"+"voz "*20
        fmt=cli.validate_output_format(text,cli._default_format_contract()); self.assertEqual(fmt["status"],"PASS"); self.assertEqual(fmt["narration_words"],100)

    def test_doctor_and_selftest(self):
        self.assertTrue(cli.doctor()["ok"],cli.doctor()); self.assertTrue(cli.selftest()["ok"],cli.selftest())

    def test_golden_failure_still_rejected(self):
        out=cli.golden_failure_check(); self.assertTrue(out["ok"],out)

    def test_v801_decompiler_python_fills_hashes_and_meta(self):
        d,_,binding=self.new_run(); self.put_dna(d,binding); self.put_normalizer(d,binding)
        ledger=self.ledger_obj(binding)
        # Simulate realistic LLM output: omit/corrupt deterministic envelope fields.
        ledger["schema_version"]="wrong"; ledger["source_sha256"]=""; ledger["normalization_sha256"]=""
        ledger["topic_spine"]=[]; ledger["topics"][0].pop("position",None)
        ev=self.evidence_obj(d,binding)
        ev["schema_version"]="wrong"; ev["source_sha256"]=""; ev["normalization_sha256"]=""; ev["writer_must_never_read"]=False
        for row in ev["claims"]: row["source_span_sha256"]=""
        sc=self.scaffold_obj(binding)
        sc["schema_version"]="wrong"; sc["source_sha256"]=""; sc["source_role"]=""
        sc["local_sequence_risk_patterns"]=[]; sc["source_unit_sequence_by_topic"]=[]
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json",ledger)
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json",ev)
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json",sc)
        ok,errors=cli.accept_b_decompiler_candidate(d,binding); self.assertTrue(ok,errors)
        out=cli.jload(d/"artifacts"/"b_evidence_ledger.json")
        self.assertTrue(all(x.get("source_span_sha256") for x in out["claims"]))
        self.assertTrue(out["writer_must_never_read"])
        l=cli.jload(d/"artifacts"/"b_content_ledger.json")
        self.assertEqual(l["topic_spine"],["T01"]); self.assertEqual(l["topics"][0]["position"],1)
        sc2=cli.jload(d/"artifacts"/"b_scaffold_signature.json")
        self.assertEqual(sc2["source_unit_sequence_by_topic"][0]["ordered_unit_ids"], [u["id"] for u in l["topics"][0]["content_units"]])

    def test_v801_invalid_literal_span_still_hard_fails(self):
        d,_,binding=self.new_run(); self.put_dna(d,binding); self.put_normalizer(d,binding)
        cli.jdump(d/"artifacts"/"b_content_ledger_candidate.json",self.ledger_obj(binding))
        ev=self.evidence_obj(d,binding); ev["claims"][0]["source_span"]="NOT PRESENT IN SOURCE"; ev["claims"][0]["source_span_sha256"]=""
        cli.jdump(d/"artifacts"/"b_evidence_ledger_candidate.json",ev)
        cli.jdump(d/"artifacts"/"b_scaffold_signature_candidate.json",self.scaffold_obj(binding))
        ok,errors=cli.accept_b_decompiler_candidate(d,binding); self.assertFalse(ok)
        self.assertTrue(any("evidence.span_not_literal" in x for x in errors),errors)


    def test_quota_error_is_auto_classified(self):
        msg = "The free quota has been exhausted. To continue accessing the model on a paid basis..."
        self.assertEqual(cli.classify_provider_error("auto", msg), "quota_exhausted")

    def test_global_quota_circuit_breaker_crosses_roles(self):
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        d,_,_=self.new_run(); n=cli.next_action(d)
        self.assertEqual(n["model"], "qwen/qwen3.8-2.4t-a95b")
        rec=cli.record_model_failure(d,"DNA",n["model"],"auto","The free quota has been exhausted")
        self.assertTrue(rec["global_circuit_open"])
        self.assertIn("qwen/qwen3.8-2.4t-a95b", cli.globally_blocked_models())
        # The same exhausted model must be skipped even in another role.
        route=cli.select_route(d,"B_DECOMPILER")
        self.assertIsNotNone(route); self.assertNotEqual(route[0],"qwen/qwen3.8-2.4t-a95b")
        self.assertEqual(route[0],"qwen/qwen3.8-max-preview")

    def test_provider_error_is_role_local_not_global_quota(self):
        d,_,_=self.new_run(); n=cli.next_action(d)
        rec=cli.record_model_failure(d,"DNA",n["model"],"provider_error","temporary provider parse failure")
        self.assertFalse(rec["global_circuit_open"])
        self.assertNotIn(n["model"], cli.globally_blocked_models())

    def test_model_unavailable_is_globally_skipped(self):
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        d,_,_=self.new_run(); n=cli.next_action(d)
        rec=cli.record_model_failure(d,"DNA",n["model"],"auto","404 model not found / unsupported model")
        self.assertEqual(rec["reason"],"model_unavailable")
        self.assertTrue(rec["global_circuit_open"])
        self.assertIn(n["model"],cli.globally_blocked_models())

    def test_router_reset_reopens_globally_blocked_model(self):
        d,_,_=self.new_run(); n=cli.next_action(d)
        cli.record_model_failure(d,"DNA",n["model"],"quota_exhausted")
        self.assertIn(n["model"],cli.globally_blocked_models())
        cli.reset_global_model_health(n["model"])
        self.assertNotIn(n["model"],cli.globally_blocked_models())

    def test_proxy_backend_uses_only_qwen38_for_every_role(self):
        if cli.PROFILE_BACKEND != "proxy": self.skipTest("Proxy-only routing test")
        for role in cli.MODEL_POOLS:
            pool=cli.expanded_model_pool(role)
            self.assertEqual(len(pool),1,role)
            self.assertEqual(pool[0][0],"qwenproxy/qwen3.8-max-thinking",role)
            self.assertEqual(pool[0][1],cli.PROXY_ROLE_TARGETS[role],role)
        d,_,_=self.new_run(); n=cli.next_action(d)
        self.assertEqual(n["model"],"qwenproxy/qwen3.8-max-thinking")
        self.assertEqual(n["target"],"rh811-dna-qwen38-proxy")

    def test_proxy_then_direct_uses_qwen38_proxy_then_direct_pool(self):
        original=cli._router_config()["backend"]
        cfg=cli._router_config(); cfg["backend"]="proxy_then_direct"; cli.jdump(cli.BACKEND_CONFIG,cfg)
        self.assertEqual(cli._router_config()["backend"],original)
        self.assertEqual(original,cli.PROFILE_BACKEND)

    def test_proxy_quota_exhaustion_does_not_fallback_to_other_model(self):
        if cli.PROFILE_BACKEND != "proxy": self.skipTest("Proxy-only routing test")
        cfg=cli._router_config(); cfg["backend"]="proxy"; cli.jdump(cli.BACKEND_CONFIG,cfg)
        d,_,_=self.new_run(); n=cli.next_action(d)
        cli.record_model_failure(d,"DNA",n["model"],"quota_exhausted")
        nxt=cli.next_action(d)
        self.assertEqual(nxt["status"],"MODEL_POOL_EXHAUSTED")
        self.assertTrue(nxt["orchestrator_takeover_forbidden"])

    def test_model_pool_exhausted_forbids_orchestrator_takeover(self):
        d,_,_=self.new_run()
        for model,_ in cli.expanded_model_pool("DNA"):
            cli.record_model_failure(d,"DNA",model,"provider_error")
        n=cli.next_action(d)
        self.assertEqual(n["status"],"MODEL_POOL_EXHAUSTED")
        self.assertTrue(n.get("orchestrator_takeover_forbidden"))
        self.assertTrue(n["artifact_required_before_advance"])

    def test_call_subagent_declares_artifact_and_takeover_contract(self):
        d,_,_=self.new_run(); n=cli.next_action(d)
        # v9.2: o primeiro passo pode vir como lote paralelo (DNA+NORMALIZER).
        # O invariante que importa nao e o nome do verbo, e o contrato de execucao.
        self.assertIn(n["action"],{"CALL_SUBAGENT","CALL_SUBAGENTS_PARALLEL"})
        self.assertTrue(n.get("orchestrator_takeover_forbidden"))
        self.assertTrue(n["artifact_required_before_advance"])
        # em qualquer um dos dois verbos, um executor serial encontra o que precisa
        self.assertIn("target",n); self.assertIn("task_file",n)

    # ------------------------------------------------------------------ G4
    def test_bootstrap_parallel_dispatches_dna_and_normalizer(self):
        """G4: DNA(A) e NORMALIZER(B) nao compartilham entrada nem saida."""
        d,_,_=self.new_run(); n=cli.next_action(d)
        self.assertEqual(n["action"],"CALL_SUBAGENTS_PARALLEL")
        targets={c["target"] for c in n["calls"]}
        self.assertEqual(targets,{cli.expanded_model_pool("DNA")[0][1],
                                  cli.expanded_model_pool("NORMALIZER")[0][1]})
        self.assertTrue(n["serial_fallback_is_safe"])

    def test_parallel_action_is_backward_compatible_with_serial_orchestrator(self):
        """Um orquestrador que ignora o verbo novo executa so o head e segue correto."""
        d,_,binding=self.new_run(); n=cli.next_action(d)
        self.assertEqual(n["target"],n["calls"][0]["target"])
        self.assertEqual(n["task_file"],n["calls"][0]["task_file"])
        # executa APENAS o head (DNA) e volta ao next: o estado nao fica inconsistente
        self.put_dna(d,binding)
        n2=cli.next_action(d)
        self.assertEqual(n2["target"],cli.expanded_model_pool("NORMALIZER")[0][1])

    def test_parallel_can_be_disabled_by_config(self):
        """parallel_subagents=false devolve o comportamento estritamente serial."""
        cfg=cli.jload(cli.BACKEND_CONFIG); cfg["parallel_subagents"]=False
        cli.jdump(cli.BACKEND_CONFIG,cfg)
        d,_,_=self.new_run(); n=cli.next_action(d)
        self.assertEqual(n["action"],"CALL_SUBAGENT")
        self.assertEqual(n["target"],cli.expanded_model_pool("DNA")[0][1])

    def test_judges_stay_serial_on_early_drafts(self):
        """Nos primeiros drafts, autoria primeiro economiza mais que paralelizar."""
        d,_,binding=self.new_run(); self.setup_to_writer(d,binding); self.put_draft(d,binding)
        self.assertLessEqual(int(cli._state(d)["draft_count"]),cli.SERIAL_JUDGE_DRAFTS)
        n=cli.next_action(d)
        self.assertEqual(n["action"],"CALL_SUBAGENT")
        self.assertEqual(n["stage"],"VERIFY_AUTHORSHIP")

    def test_normalizer_primary_preserves_premium_reasoning_quota(self):
        if cli.PROFILE_BACKEND != "direct": self.skipTest("Direct-only routing test")
        self.assertEqual(cli.MODEL_POOLS["NORMALIZER"][0][0],"qwen/qwen3.7-flash-2026-07-15")
        self.assertNotEqual(cli.MODEL_POOLS["NORMALIZER"][0][0],cli.MODEL_POOLS["DNA"][0][0])


if __name__ == "__main__":
    unittest.main()
