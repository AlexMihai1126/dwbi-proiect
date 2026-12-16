"""Verificări M3.1 care se pot rula și fără conexiune la Oracle."""
from decimal import Decimal
import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from repositories import plata_repo, lookups_repo
from services import plata_service, proiect_service


class TestOperatiuni(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="cheie-pentru-teste")
        self.client = app.test_client()
        self.form = {
            "proiect_factura_input": "#P444", "suma": "25,50", "data_plata": "2026-12-10T12:15",
            "id_metoda_plata": "1", "id_status_plata": "2",
        }

    def test_selectie_proiect_sau_factura(self):
        self.assertEqual(plata_service.referinta("#P444"), (444, None))
        self.assertEqual(plata_service.referinta("#444"), (None, 444))
        self.assertEqual(plata_service.referinta("444"), (None, 444))
        for text in ["", "#P", "Alex", "#P444 - #412", "#0", "1.5"]:
            with self.assertRaises(ValueError):
                plata_service.referinta(text)

    def test_suma_exacta(self):
        self.assertEqual(plata_service.suma_plata("45,61"), Decimal("45.61"))
        for suma in ["-3", "0", "abc", "NaN", "Infinity", "0.001", "100000000"]:
            with self.subTest(suma=suma), self.assertRaises(ValueError):
                plata_service.suma_plata(suma)

    def test_proiect_fara_factura_cere_acord(self):
        cur = MagicMock()
        cur.fetchone.side_effect = [(444,), None]
        with self.assertRaisesRegex(ValueError, "Confirmă emiterea"):
            plata_repo._factura(cur, 444, None, False, None, False)
        self.assertEqual(cur.execute.call_count, 2)

    def test_facturi_indisponibile(self):
        for status in ("Platita", "Anulata", "Emisa"):
            cur = MagicMock()
            cur.fetchone.return_value = (status,)
            with self.assertRaises(ValueError):
                plata_repo._factura(cur, None, 12, False, None, True)

    def test_plati_inainte_de_calendarul_dw(self):
        with patch.object(plata_repo, "salveaza_plata") as save:
            for ident in ("", "854"):
                r = self.client.post("/plata/save", data={
                    **self.form, "id_plata": ident, "data_plata": "2019-12-31T23:59"
                }, headers={"Accept": "application/json"})
                self.assertEqual(r.status_code, 400)
                self.assertIn("01.01.2020", r.json["eroare"])
            save.assert_not_called()

    def test_prima_zi_din_calendarul_dw(self):
        with patch.object(plata_repo, "salveaza_plata", return_value=(854, 412)) as save:
            plata_service.save_plata({**self.form, "data_plata": "2020-01-01T00:00"})
            save.assert_called_once()

    def test_supraplata_respinsa_inainte_de_insert(self):
        with patch.object(plata_repo, "oltp_cursor") as ctx:
            cur = MagicMock()
            ctx.return_value.__enter__.return_value = (None, cur)
            cur.fetchone.side_effect = [("Confirmata",), ("Partial",), (10.02,)]
            with self.assertRaisesRegex(ValueError, "10.02"):
                plata_service.save_plata({**self.form, "id_status_plata": "3", "proiect_factura_input": "#412"})
            self.assertFalse(any("INSERT INTO plata" in c.args[0] for c in cur.execute.call_args_list))

    def test_status_schimbat_prin_pachetul_oracle(self):
        with patch.object(plata_repo, "oltp_cursor") as ctx:
            cur = MagicMock()
            ctx.return_value.__enter__.return_value = (None, cur)
            cur.fetchone.side_effect = [(412, "In asteptare"), ("Confirmata",), ("Trimisa",), (50,)]
            plata_service.save_plata({**self.form, "id_plata": "854", "id_status_plata": "3",
                                      "proiect_factura_input": "#412"})
            cur.callproc.assert_called_once_with("pkg_billing.schimba_status_plata", [854, "Confirmata"])

    def test_formular_pastreaza_datele_la_eroare(self):
        with patch.object(plata_repo, "salveaza_plata") as save:
            r = self.client.post("/plata/save", data={**self.form, "suma": "0"},
                                 headers={"Accept": "application/json"})
            self.assertEqual(r.status_code, 400)
            self.assertIn("pozitivă", r.json["eroare"])
            save.assert_not_called()
            save.return_value = (854, 412)
            r = self.client.post("/plata/save", data=self.form, headers={"Accept": "application/json"})
            self.assertIn("id_filter=854", r.json["destinatie"])
            self.assertEqual(save.call_args.args[1:4], (444, None, False))

    def test_cautare_client_dupa_id(self):
        with patch("blueprints.oltp_routes.search_clienti", return_value=[{"id": 7}]) as cauta:
            r = self.client.get("/api/clienti", query_string={"q": "#7"})
            self.assertEqual(r.json, [{"id": 7}])
            cauta.assert_called_once_with("7")

    def test_locatie_invalida_sau_ambigua(self):
        for gasite in [[], [(21,), (55,)]]:
            cur = MagicMock()
            cur.fetchall.return_value = gasite
            with self.assertRaises(ValueError):
                lookups_repo.create_locatie_if_new(cur, "Studio, Strada Test, Oraș")
            self.assertEqual(cur.execute.call_count, 1)

    def test_livrare_anterioara_proiectului(self):
        with patch.object(proiect_service.client_repo, "client_exists", return_value=True), \
                patch.object(proiect_service, "create_locatie_if_new") as locatie:
            with self.assertRaisesRegex(ValueError, "Livrarea"):
                proiect_service.save_proiect({
                    "data_livrare": "2026-01-01", "data_proiect": "2026-02-01",
                    "client_input": "#7", "locatie_input": "Studio, Bucuresti",
                    "id_pachet": "1", "id_status_proiect": "1",
                })
            locatie.assert_not_called()
