"""Teste locale pentru M3.2, fără a deschide conexiuni Oracle."""
import unittest
from datetime import datetime
from unittest.mock import patch

from app import create_app
from services import propagare_service as service
from services.date_utils import format_timestamp, parse_timestamp


class TestPropagare(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="cheie-doar-pentru-teste")
        self.client = app.test_client()
        self.enterContext(patch.object(service, "dw_cursor"))
        self.read = self.enterContext(patch.object(service.repo, "citeste_pereche"))
        self.run_etl = self.enterContext(patch.object(service.repo, "propaga_modificari"))
        self.enterContext(patch.object(service.repo, "citeste_jurnal", return_value=[
            "F_PLATI - plati noi/modificate:         1",
            "F_PLATI - plati sterse:                 0",
        ]))

    def formular(self, tip="plata", ident=854):
        self.client.get("/propagare", query_string={"tip": tip, "id": ident})
        with self.client.session_transaction() as sesiune:
            return {"tip": tip, "id": ident, "token": sesiune["token_propagare"]}

    def test_schimbare_status(self):
        vechi = {"stare": "In asteptare", "suma": 7500}
        nou = {"stare": "Esuata", "suma": 7500}
        initial = {"oltp": nou, "dw": vechi}
        self.read.side_effect = [initial, initial, {"oltp": nou, "dw": nou}]
        formular = self.formular()
        self.run_etl.assert_not_called()
        r = self.client.post("/propagare", data=formular, follow_redirects=True)
        self.assertEqual(r.history[0].status_code, 303)
        for text in ("DW înainte", "DW după", "In asteptare", "Esuata", "7.500,00",
                     "Actualizat", "Propagare verificată", "1 rând afectat"):
            self.assertIn(text, r.text)
        self.client.get(r.request.full_path)
        self.client.post("/propagare", data=formular)
        self.run_etl.assert_called_once()

    def test_stari(self):
        plata = {"stare": "Confirmata"}
        for tip, sursa, destinatie, asteptat in [
            ("plata", plata, None, "inserare"),
            ("plata", None, plata, "stergere"),
            ("client", None, plata, "pastrat"),
            ("proiect", None, plata, "pastrat"),
            ("plata", None, None, "absent"),
            ("plata", plata, plata, "identic"),
        ]:
            with self.subTest(tip=tip, stare=asteptat):
                self.assertEqual(service.stare(tip, {"oltp": sursa, "dw": destinatie}), asteptat)

    def test_validare_stergere(self):
        initial = {"oltp": None, "dw": {"suma": 12}}
        self.read.side_effect = [initial, initial, {"oltp": None, "dw": None}]
        r = self.client.post("/propagare", data=self.formular(), follow_redirects=True)
        self.assertIn("Ștergere verificată", r.text)

    def test_procedura_reusita_cu_diferente_ramase(self):
        self.read.return_value = {"oltp": {"suma": 10}, "dw": {"suma": 9}}
        r = self.client.post("/propagare", data=self.formular(), follow_redirects=True)
        self.assertIn("încă există diferențe", r.text)
        self.assertNotIn("Propagare verificată", r.text)

    def test_input_invalid_sau_id_inexistent(self):
        self.read.return_value = {"oltp": None, "dw": None}
        formular = self.formular()
        for date in (formular, {**formular, "token": "gresit"}):
            self.client.post("/propagare", data=date)
        for tip, ident in [("plata", "-1"), ("altceva", "1"), ("client", "99999999999")]:
            with self.assertRaises(ValueError):
                service.selectie(tip, ident)
        self.run_etl.assert_not_called()

    def test_jurnal_oracle_cu_etichete_trunchiate(self):
        totaluri = service.rezumat([
            "--- Propagare finalizata ---",
            "DIM_METODA_PLATA - randuri noi/modificat12",
            "F_PLATI - plati sterse:                 7",
        ])
        self.assertEqual(totaluri, [
            ("DIM_METODA_PLATA", "Inserări și actualizări", 12),
            ("F_PLATI", "Ștergeri", 7),
        ])

    def test_data_nu_se_schimba_la_editare(self):
        data = datetime(2026, 12, 15, 11, 45, 37, 123400)
        self.assertEqual(parse_timestamp(format_timestamp(data)), data)
