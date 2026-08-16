import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import rh7_cli as cli

class StructureTests(unittest.TestCase):
    def test_native_profile(self):
        self.assertEqual(cli.VERSION,"9.2.0")
        self.assertEqual(cli.PROFILE_BACKEND,"qwencode-native")
        self.assertEqual(cli._router_config()["backend"],"qwencode-native")

    def test_no_kilo_layer(self):
        self.assertFalse((ROOT/".kilo").exists())
        self.assertFalse((ROOT/"kilo.jsonc").exists())

    def test_qwen_native_layout(self):
        self.assertTrue((ROOT/"QWEN.md").exists())
        self.assertTrue((ROOT/".qwen"/"settings.json").exists())
        expected={t+".md" for routes in cli.MODEL_POOLS.values() for _,t in routes}
        got={p.name for p in (ROOT/".qwen"/"agents").glob("*.md")}
        self.assertTrue(expected.issubset(got))
        self.assertEqual(len(expected),9)
        self.assertIn("rh-authorship.md",got)

    def test_settings(self):
        s=json.loads((ROOT/".qwen"/"settings.json").read_text("utf-8"))
        self.assertEqual(s["model"]["name"],"qwen3.8-max")
        self.assertEqual(s["modelFallbacks"],"qwen3.7-max,qwen3.7-plus")
        # v9.2: o modelo do juiz de autoria nao pode estar na cadeia de fallback
        # global, senao um failover de capacidade colapsa writer e juiz.
        self.assertNotIn(cli.MODEL_POOLS["AUTHORSHIP"][0][0],s["modelFallbacks"].split(","))
        self.assertIn("roleModelFallbacks",s)
        self.assertEqual(s["model"]["maxSubagentDepth"],1)

    def test_role_agents_have_qwen_frontmatter(self):
        for p in (ROOT/".qwen"/"agents").glob("*.md"):
            text=p.read_text("utf-8")
            self.assertTrue(text.startswith("---\nname:"),p.name)
            self.assertIn("approvalMode:",text,p.name)
            self.assertIn("maxTurns:",text,p.name)
            self.assertNotIn("mode: subagent",text,p.name)

    def test_authorship_model_is_independent_from_writer(self):
        self.assertNotEqual(cli.MODEL_POOLS["AUTHORSHIP"][0][0],cli.MODEL_POOLS["REWRITER"][0][0])
        self.assertEqual(cli.MODEL_POOLS["AUTHORSHIP"][0][0],"deepseek-v4-pro")

    def test_commands_present(self):
        names={p.name for p in (ROOT/".qwen"/"commands"/"roteiro").glob("*.md")}
        self.assertEqual(names,{"novo.md","continuar.md","status.md","doctor.md","final.md"})

if __name__=="__main__": unittest.main()
