"""Reguli pentru catalog și facturare. Testele nu necesită Oracle."""
from decimal import Decimal
import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from services import catalog_service as service
from repositories import catalog_repo, factura_repo, proiect_repo


class TestCatalog(unittest.TestCase):
    def setUp(self):
        self.pachet = dict(denumire="Foto", pret="990,50", foto="4", video="0",
                           durata="90", termen="0", activ="1")
        self.serviciu = dict(denumire="Montaj", pret="0", unitate="2",
                             descriere="Montaj scurt", activ="1")

    def test_pachet(self):
        date = service.date_catalog("pachete", self.pachet)
        self.assertEqual(date["pret_baza"], Decimal("990.50"))
        for arg in ({"pret": "0"}, {"foto": "0"}, {"video": "1000"},
                    {"durata": "1441"}, {"termen": "-1"}, {"activ": "2"}):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                service.date_catalog("pachete", dict(self.pachet, **arg))

    def test_serviciu(self):
        date = service.date_catalog("servicii", self.serviciu)
        self.assertIsNone(date["durata_suplimentara_min"])
        for arg in ({"pret": "-1"}, {"pret": "0.001"}, {"durata": "0"},
                    {"descriere": " "}, {"pret": "NaN"}, {"unitate": ""}):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                service.date_catalog("servicii", dict(self.serviciu, **arg))

    @patch.object(catalog_repo, "asociaza")
    def test_pret_implicit_sau_negociat(self, scrie):
        form = dict(serviciu="2", cantitate="3")
        service.asociaza(1, form, False)
        scrie.assert_called_with(1, 2, 3, None, False)
        service.asociaza(1, dict(form, pret="0"), True)
        scrie.assert_called_with(1, 2, 3, Decimal(0), True)
        with self.assertRaises(ValueError):
            service.asociaza(1, dict(form, cantitate="100"), False)
        with self.assertRaises(ValueError):
            service.asociaza(1, form, True)

    def test_date_factura(self):
        form = dict(serie="sm-1", emitere="2026-12-16", scadenta="2026-12-16")
        self.assertEqual(service.date_factura(form)["serie"], "SM-1")
        with self.assertRaises(ValueError):
            service.date_factura(dict(form, scadenta="2026-12-15"))

    def test_pachet_dezactivat(self):
        cur = MagicMock()
        cur.fetchone.return_value = (False,)
        with self.assertRaisesRegex(ValueError, "activ"):
            proiect_repo.verifica_pachet(cur, None, 2)
        cur.fetchone.return_value = (2,)
        proiect_repo.verifica_pachet(cur, 1, 2)

    def test_schimbare_pachet_dupa_facturare(self):
        cur = MagicMock()
        cur.fetchone.side_effect = [(2,), (18,)]
        with self.assertRaisesRegex(ValueError, "facturare"):
            proiect_repo.verifica_pachet(cur, 7, 3)

    @patch.object(catalog_repo, "oltp_cursor")
    def test_proiect_facturat(self, context):
        cur = MagicMock()
        context.return_value.__enter__.return_value = (None, cur)
        cur.fetchone.side_effect = [(7,), (18,)]
        with self.assertRaisesRegex(ValueError, "deja facturat"):
            catalog_repo.elimina(7, 2)
        self.assertEqual(cur.execute.call_count, 2)

    @patch.object(factura_repo, "oltp_cursor")
    def test_total_schimbat_inainte_de_emitere(self, context):
        cur = MagicMock()
        context.return_value.__enter__.return_value = (None, cur)
        cur.fetchone.side_effect = [(7,), None, (1200,)]
        with self.assertRaisesRegex(ValueError, "Totalul s-a modificat"):
            factura_repo.emite(7, {}, False, Decimal("900"))
        self.assertEqual(cur.execute.call_count, 3)

    @patch.object(factura_repo, "oltp_cursor")
    def test_facturi_cu_plati(self, context):
        cur = MagicMock()
        context.return_value.__enter__.return_value = (None, cur)
        for act in ("editare", "sterge", "anulare"):
            cur.fetchone.side_effect = [("Partial",), (1,)]
            with self.subTest(act=act), self.assertRaisesRegex(ValueError, "plăți"):
                factura_repo.modifica(7, 18, act)

    @patch.object(catalog_repo, "sterge_catalog")
    def test_fara_token_nu_sterge(self, sterge):
        app = create_app()
        app.config.update(TESTING=True)
        self.assertEqual(app.test_client().post("/pachete/delete/12").status_code, 400)
        sterge.assert_not_called()
