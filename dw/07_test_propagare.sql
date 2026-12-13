-- =====================================================================
-- 07_test_propagare.sql  |  M2 - cerinta 4 (demonstratia actualizarii DW)
-- Fiecare pas se ruleaza pe conexiunea indicata in comentariu.
-- Inainte de pasii 4 si 5: Enable SYS.DBMS_OUTPUT (Ctrl+F8) in consola DW.
-- In loc de 854 puneti ID-ul obtinut la pasul 1.
-- =====================================================================

-- PAS 1 [OLTP_ADMIN] - o plata aflata "In asteptare"
SELECT p.id_plata, p.suma, sp.denumire_status_plata
FROM plata p
JOIN status_plata sp ON sp.id_status_plata = p.id_status_plata
WHERE sp.denumire_status_plata = 'In asteptare'
FETCH FIRST 1 ROW ONLY;

-- PAS 2 [DW_ADMIN] - plata in DW, inainte de modificare
SELECT f.id_plata, f.suma_plata, s.denumire_status_plata
FROM f_plati f
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE f.id_plata = 854;

-- PAS 3 [OLTP_ADMIN] - modificarea statusului in OLTP, prin pachetul existent
BEGIN
    pkg_billing.schimba_status_plata(854, 'Esuata');
    COMMIT;
END;
/

-- PAS 4 [DW_ADMIN] - propagarea modificarilor
BEGIN
    pkg_etl.propaga_modificari;
END;
/
-- In Output trebuie sa apara "F_PLATI - plati noi/modificate: 1"

-- PAS 5 [DW_ADMIN] - plata in DW, dupa propagare (status "Esuata")
SELECT f.id_plata, f.suma_plata, s.denumire_status_plata
FROM f_plati f
JOIN dim_status_plata s ON s.id_status_plata = f.id_status_plata
WHERE f.id_plata = 854;
