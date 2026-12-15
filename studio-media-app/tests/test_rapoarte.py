"""Teste pentru ecranul de rapoarte, fără conexiune la Oracle."""
import unittest
from unittest.mock import patch

from app import create_app
from services import rapoarte_service as service


class TestRapoarte(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="cheie-pentru-teste")
        self.client = app.test_client()
        self.enterContext(patch.object(service, "dw_cursor"))
        self.optiuni = self.enterContext(patch.object(service.repo, "optiuni",
            return_value=([2026, 2025], ["Nord-Est", "Centru"])))
        self.randuri = self.enterContext(patch.object(service.repo, "randuri", return_value=[]))

    def test_interval(self):
        self.assertEqual(service.perioada(2026, 0), (20260101, 20270101))
        self.assertEqual(service.perioada(2026, 1), (20260101, 20260401))
        self.assertEqual(service.perioada(2026, 4), (20261001, 20270101))

    def test_filtre_invalide(self):
        for nume, valoare in [("an", "2010"), ("trimestru", "5"), ("regiune", "Cluj"),
                               ("raport", "test")]:
            with self.subTest(nume=nume):
                r = self.client.get("/rapoarte", query_string={nume: valoare})
                self.assertIn("Opțiune invalidă", r.text)
        self.randuri.assert_not_called()

    def test_fara_date(self):
        r = self.client.get("/rapoarte")
        self.assertIn("Nu există date", r.text)
        self.assertNotIn('id="date-raport"', r.text)
        self.optiuni.return_value = ([], [])
        r = self.client.get("/rapoarte")
        self.assertIn("Depozitul nu conține plăți", r.text)

    def test_comparatie_anterior(self):
        self.randuri.return_value = [
            {"an": 2025, "luna": 11, "total_incasari": 1000, "nr_plati_confirmate": 10},
            {"an": 2026, "luna": 10, "total_incasari": 1100, "nr_plati_confirmate": 9},
            {"an": 2026, "luna": 12, "total_incasari": 50, "nr_plati_confirmate": 2},
        ]
        r = self.client.get("/rapoarte?raport=luni&trimestru=4&regiune=Nord-Est")
        self.assertEqual(self.randuri.call_args.args[1:], ("luni", 20261001, 20270101, "Nord-Est", True))
        self.assertEqual(r.status_code, 200)
        self.assertIn("1.150,00 lei", r.text)
        self.assertIn("15,00%", r.text)
        self.assertIn('["Oct", "Nov", "Dec"]', r.text)
        self.assertIn("[1100, 0, 50]", r.text)
        self.assertIn("no-store", r.headers["Cache-Control"])

    def test_fara_an_anterior(self):
        self.randuri.return_value = [{"an": 2025, "luna": 3, "total_incasari": 12.45, "nr_plati_confirmate": 1}]
        r = self.client.get("/rapoarte?raport=luni&an=2025")
        self.assertIn("12,45 lei", r.text)
        self.assertNotIn("2024", r.text)

    def test_toate_lunile_si_numarul_de_plati(self):
        self.randuri.return_value = [
            {"an": 2025, "luna": 11, "total_incasari": 10, "nr_plati_confirmate": 1},
            {"an": 2026, "luna": 12, "total_incasari": 25, "nr_plati_confirmate": 2},
        ]
        date = service.raport({"an": "0", "trimestru": "4"})
        self.assertEqual(len(date["tabel"]), 2)
        self.assertEqual(date["grafic"]["masuri"][1]["serii"][0]["valori"], [0, 0, 2])

    def test_metode_cu_tranzactii_neconfirmate(self):
        self.randuri.return_value = [
            {"tip_client": tip, "metoda_plata": "Card", "nr_tranzactii": nr,
             "nr_confirmate": n, "rata_confirmare_pct": pct, "total_incasari": suma}
            for tip, nr, n, pct, suma in [("PF", 6, 3, 50, 900), ("PJ", 2, 2, 100, 100)]
        ]
        date = service.raport({"raport": "metode"})
        self.assertEqual(date["indicatori"][2][1], "62,50%")
        self.assertEqual(date["indicatori"][3][1], "1.000,00 lei")
        self.assertEqual(date["grafic"]["masuri"][2]["serii"][0]["valori"], [50])

    def test_rollup_fara_dublarea_subtotalurilor(self):
        self.randuri.return_value = [
            {"regiune": reg, "judet": jud, "nivel_agregare": nivel, "total_incasari": suma}
            for reg, jud, nivel, suma in [
                ("Centru", "Alba", "JUDET", 20),
                ("Centru", "TOTAL REGIUNE", "REGIUNE", 20),
                ("Necunoscut", "Necunoscut", "JUDET", 30),
                ("Necunoscut", "TOTAL REGIUNE", "REGIUNE", 30),
                ("TOTAL GENERAL", None, "TOTAL_GENERAL", 50),
            ]
        ]
        g = service.raport({"raport": "geografie"})["grafic"]
        self.assertEqual(g["total"], 50)
        self.assertEqual(sum(r["suma"] for r in g["regiuni"]), 50)
        self.assertEqual(g["regiuni"][1]["nume"], "Necunoscut")
        self.assertEqual(service.geografie([{"regiune": "TOTAL GENERAL", "nivel_agregare": "TOTAL_GENERAL",
                                            "total_incasari": None}]), {})

    def test_an_clasament(self):
        self.randuri.return_value = [{"an": 2025, "pozitie": 1, "denumire_pachet": "Foto",
                                      "total_incasari": 450, "nr_proiecte": 2}]
        date = service.raport({"raport": "pachete", "an": "2025"})
        self.assertEqual(date["tabel"][0], [2025, 1, "Foto", "450,00", "2"])
        self.assertEqual(self.randuri.call_args.args[1:], ("pachete", 20250101, 20260101, "", False))
        with self.assertRaises(ValueError):
            service.raport({"raport": "pachete", "an": "0"})

    def test_loialitate_ponderi_separate_si_medie_ponderata(self):
        self.randuri.return_value = [
            {"tip_client": tip, "grad_loialitate": "Standard", "nr_clienti_platitori": nr,
             "nr_proiecte": 3, "total_incasari": suma, "incasari_medii_per_client": suma/nr,
             "pondere_incasari_pct": 100}
            for tip, nr, suma in [("PF", 2, 100), ("PJ", 1, 200)]
        ]
        date = service.raport({"raport": "loialitate"})
        self.assertEqual(date["indicatori"][2][1], "100,00 lei")
        self.assertEqual([r[-1] for r in date["tabel"]], ["100,00%", "100,00%"])
