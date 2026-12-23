"""run-pesquisa.sh com um `claude` falso no PATH: o que ele pede ao Claude e o que faz com a resposta."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "plugins" / "rh" / "scripts" / "run-pesquisa.sh"

FALSO = """#!/usr/bin/env python3
import json, os, sys
json.dump(sys.argv[1:], open(os.environ["ARGS"], "w"))
sys.stdout.write(os.environ["FALSO_DIZ"])
"""


@unittest.skipIf(os.name == "nt", "o wrapper é bash")
class TestRunPesquisa(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "bin").mkdir()
        falso = self.tmp / "bin" / "claude"
        falso.write_text(FALSO)
        falso.chmod(0o755)
        (self.tmp / "query.txt").write_text("cargo de teste")

    def rodar(self, saida="saida.json", resposta='```json\n{"cargo": "x"}\n```', slug="x"):
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}",
               "ARGS": str(self.tmp / "args.json"), "FALSO_DIZ": resposta, "TMPDIR": str(self.tmp)}
        return subprocess.run(["bash", str(SCRIPT), "--slug", slug, "--query-file", "query.txt", "--output", saida],
                              cwd=self.tmp, env=env, capture_output=True, text=True)

    def opcao(self, nome):
        args = json.loads((self.tmp / "args.json").read_text())
        return args[args.index(nome) + 1].split(",")

    def test_nao_pula_permissoes_nem_da_comando_ou_escrita(self):
        r = self.rodar()
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.loads((self.tmp / "args.json").read_text())
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertEqual(self.opcao("--permission-mode"), ["dontAsk"])
        for nome in ("--tools", "--allowedTools"):
            self.assertFalse({"Bash", "Write", "Edit", "Read"} & set(self.opcao(nome)), nome)
        self.assertTrue({"Bash", "Write", "Edit", "NotebookEdit"} <= set(self.opcao("--disallowedTools")))
        self.assertIn("WebSearch", self.opcao("--allowedTools"))

    def test_o_wrapper_grava_o_json_da_resposta(self):
        r = self.rodar()
        self.assertEqual(r.stdout.strip(), "OK saida.json", r.stderr)
        self.assertEqual(json.loads((self.tmp / "saida.json").read_text()), {"cargo": "x"})

    def test_resposta_sem_json_falha_e_guarda_o_log_em_nome_imprevisivel(self):
        r = self.rodar(resposta="não consegui", slug="meu-cargo")
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.tmp / "saida.json").exists())
        logs = list(self.tmp.glob("rh-pesquisa.*"))
        self.assertEqual(len(logs), 1)
        self.assertIn(str(logs[0]), r.stderr)
        self.assertNotIn("meu-cargo", logs[0].name)

    def test_nome_do_arquivo_de_saida_nao_vira_codigo(self):
        saida = "a'+str(open('INVADIU','w'))+'.json"
        (self.tmp / saida).write_text("{}")  # o arquivo já existe, como se a pesquisa o tivesse gravado
        self.rodar(saida=saida)
        self.assertFalse((self.tmp / "INVADIU").exists())


if __name__ == "__main__":
    unittest.main()
