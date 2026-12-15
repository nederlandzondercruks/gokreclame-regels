"""Tests voor scripts/bijwerken.py en voor de samenhang van data/regels.json."""
import csv
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bijwerken", ROOT / "scripts" / "bijwerken.py")
bw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bw)

RIJEN = json.loads((ROOT / "data" / "regels.json").read_text(encoding="utf-8"))


class Gegevens(unittest.TestCase):
    def test_opbouw_in_orde(self):
        self.assertEqual(bw.valideer(RIJEN), [])

    def test_csv_hoort_bij_json(self):
        with open(ROOT / "data" / "regels.csv", encoding="utf-8", newline="") as f:
            rijen = list(csv.DictReader(f))
        self.assertEqual({r["id"] for r in rijen}, {r["id"] for r in RIJEN})
        self.assertEqual(list(rijen[0]), bw.VELDEN)

    def test_een_regel_zonder_ingangsdatum_wordt_geweigerd(self):
        slecht = dict(RIJEN[0], ingangsdatum="")
        self.assertTrue(any("ingangsdatum" in f for f in bw.valideer([slecht])))

    def test_dubbel_id_en_vreemde_host_worden_geweigerd(self):
        slecht = dict(RIJEN[0], bron_url="https://example.org/x")
        fouten = bw.valideer([RIJEN[0], dict(RIJEN[0]), slecht])
        self.assertTrue(any("dubbel" in f for f in fouten))
        self.assertTrue(any("toegestane hosts" in f for f in fouten))

    def test_geen_regel_zonder_bron_op_overheidshost(self):
        for r in RIJEN:
            self.assertTrue(r["bron_url"].startswith("https://"), r["id"])


class Controle(unittest.TestCase):
    def test_zin_gevonden_ondanks_krullende_apostrof_en_hoofdletters(self):
        rij = dict(RIJEN[0], controle_zin="de risico's van Onmatige deelneming")
        pagina = "<html><body><p>wijst op de risico’s van onmatige   deelneming</p></body></html>"
        res = bw.controleer_rij(dict(rij, aanvullende_bronnen=[]), lambda u: (200, pagina))
        self.assertTrue(res["zin_gevonden"])

    def test_zin_in_script_telt_niet(self):
        rij = dict(RIJEN[0], controle_zin="geheime zin", aanvullende_bronnen=[])
        pagina = "<html><script>var x='geheime zin'</script><body>niets</body></html>"
        self.assertFalse(bw.controleer_rij(rij, lambda u: (200, pagina))["zin_gevonden"])

    def test_bron_niet_bereikbaar(self):
        res = bw.controleer_rij(dict(RIJEN[0], aanvullende_bronnen=[]), lambda u: (503, ""))
        self.assertFalse(res["zin_gevonden"])
        self.assertIn("niet bereikbaar", res["probleem"])


if __name__ == "__main__":
    unittest.main()
