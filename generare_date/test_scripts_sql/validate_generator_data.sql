--SET SERVEROUTPUT ON

DECLARE
    c_profile CONSTANT VARCHAR2(20) := 'FULL'; -- TEST / DEVELOPMENT / FULL
    c_start CONSTANT DATE := DATE '2020-01-01';
    c_reference CONSTANT DATE := DATE '2026-12-31';
    v_clients NUMBER;
    v_projects NUMBER;
    v_locations NUMBER;
    v_bad NUMBER;
    v_failed PLS_INTEGER := 0;
    v_passed PLS_INTEGER := 0;

    PROCEDURE check_value(p_label VARCHAR2, p_actual NUMBER, p_expected NUMBER DEFAULT 0) IS
    BEGIN
        IF p_actual = p_expected THEN
            v_passed := v_passed + 1;
            DBMS_OUTPUT.PUT_LINE('[PASS] ' || p_label || ' (' || p_actual || ')');
        ELSE
            v_failed := v_failed + 1;
            DBMS_OUTPUT.PUT_LINE('[FAIL] ' || p_label || ': actual=' || p_actual || ', expected=' || p_expected);
        END IF;
    END;

    PROCEDURE check_count(p_table VARCHAR2, p_expected NUMBER) IS
        v_count NUMBER;
    BEGIN
        EXECUTE IMMEDIATE 'SELECT COUNT(*) FROM ' || DBMS_ASSERT.SIMPLE_SQL_NAME(p_table) INTO v_count;
        check_value(p_table || ' row count', v_count, p_expected);
    END;
BEGIN
    IF USER <> 'OLTP_ADMIN' OR SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') <> 'OLTP_ADMIN' THEN
        RAISE_APPLICATION_ERROR(-20990, 'Connect as OLTP_ADMIN.');
    END IF;

    CASE c_profile
        WHEN 'TEST' THEN v_clients := 100; v_projects := 1000; v_locations := 50;
        WHEN 'DEVELOPMENT' THEN v_clients := 5000; v_projects := 50000; v_locations := 250;
        WHEN 'FULL' THEN v_clients := 50000; v_projects := 500000; v_locations := 1000;
        ELSE RAISE_APPLICATION_ERROR(-20991, 'Unknown generation profile.');
    END CASE;

    DBMS_OUTPUT.PUT_LINE('=== OLTP DATA VALIDATION: ' || c_profile || ' ===');
    DBMS_OUTPUT.PUT_LINE('--- Schema and reference data ---');

    SELECT COUNT(*) INTO v_bad FROM user_tables
    WHERE table_name IN ('GRAD_LOIALITATE','STATUS_PROIECT','STATUS_FACTURA','STATUS_PLATA',
        'METODA_PLATA','UNITATE_SERVICIU','JUDET','ORAS','LOCATIE','CLIENT','PACHET',
        'SERVICIU_EXTRA','PROIECT_MEDIA','SERVICIU_PROIECT','FACTURA','PLATA');
    check_value('Expected OLTP tables present', v_bad, 16);

    SELECT COUNT(*) INTO v_bad FROM user_constraints
    WHERE table_name IN ('GRAD_LOIALITATE','STATUS_PROIECT','STATUS_FACTURA','STATUS_PLATA',
        'METODA_PLATA','UNITATE_SERVICIU','JUDET','ORAS','LOCATIE','CLIENT','PACHET',
        'SERVICIU_EXTRA','PROIECT_MEDIA','SERVICIU_PROIECT','FACTURA','PLATA')
      AND (status <> 'ENABLED' OR validated <> 'VALIDATED');
    check_value('Disabled or unvalidated existing constraints', v_bad);

    SELECT COUNT(*) INTO v_bad FROM user_objects
    WHERE object_name = 'PKG_BILLING' AND object_type IN ('PACKAGE','PACKAGE BODY') AND status = 'VALID';
    check_value('Valid package specification and body', v_bad, 2);

    SELECT COUNT(*) INTO v_bad FROM user_triggers t JOIN user_objects o
        ON o.object_name = t.trigger_name AND o.object_type = 'TRIGGER'
    WHERE t.table_name = 'PLATA' AND t.trigger_name IN ('TRG_PLATA_BS','TRG_PLATA_AR','TRG_PLATA_AS')
      AND t.status = 'ENABLED' AND o.status = 'VALID';
    check_value('Valid and enabled payment triggers', v_bad, 3);

    check_count('GRAD_LOIALITATE', 5);
    check_count('STATUS_PROIECT', 6);
    check_count('STATUS_FACTURA', 5);
    check_count('STATUS_PLATA', 5);
    check_count('METODA_PLATA', 5);
    check_count('UNITATE_SERVICIU', 2);
    check_count('JUDET', 42);
    check_count('ORAS', 319);
    check_count('PACHET', 20);
    check_count('SERVICIU_EXTRA', 30);

    DBMS_OUTPUT.PUT_LINE('--- General data consistency ---');
    SELECT COUNT(*) INTO v_bad FROM client
    WHERE (tip_client = 'PF' AND cui IS NOT NULL)
       OR (tip_client = 'PJ' AND cui IS NULL)
       OR tip_client NOT IN ('PF','PJ')
       OR NOT REGEXP_LIKE(telefon, '^[0-9]{10}$');
    check_value('Invalid client type, CUI or phone', v_bad);

    SELECT COUNT(*) INTO v_bad FROM proiect_media
    WHERE data_livrare IS NOT NULL AND (data_proiect IS NULL OR data_livrare < data_proiect);
    check_value('Invalid project delivery chronology', v_bad);

    SELECT COUNT(*) INTO v_bad FROM factura f JOIN proiect_media pm ON pm.id_proiect = f.id_proiect
    JOIN pachet p ON p.id_pachet = pm.id_pachet
    LEFT JOIN (SELECT id_proiect, SUM(cantitate * pret_aplicat) total_extra FROM serviciu_proiect GROUP BY id_proiect) x
        ON x.id_proiect = pm.id_proiect
    WHERE f.total <> p.pret_baza + NVL(x.total_extra,0);
    check_value('Invoice total different from generated project total', v_bad);

    SELECT COUNT(*) INTO v_bad FROM factura WHERE total <= 0 OR data_scadenta < data_emitere;
    check_value('Invalid invoice amount or due date', v_bad);

    SELECT COUNT(*) INTO v_bad FROM plata p JOIN factura f ON f.id_factura = p.id_factura
    WHERE p.suma <= 0 OR p.data_plata < f.data_emitere;
    check_value('Invalid payment amount or chronology', v_bad);

    SELECT COUNT(*) INTO v_bad FROM factura f JOIN status_factura sf ON sf.id_status_factura = f.id_status_factura
    LEFT JOIN (
        SELECT p.id_factura, SUM(p.suma) achitat FROM plata p JOIN status_plata sp
        ON sp.id_status_plata = p.id_status_plata WHERE sp.denumire_status_plata = 'Confirmata'
        GROUP BY p.id_factura
    ) x ON x.id_factura = f.id_factura
    WHERE NVL(x.achitat,0) > f.total
       OR (sf.denumire_status_factura = 'Platita' AND NVL(x.achitat,0) <> f.total)
       OR (sf.denumire_status_factura = 'Partial' AND (NVL(x.achitat,0) <= 0 OR NVL(x.achitat,0) >= f.total))
       OR (sf.denumire_status_factura IN ('Emisa','Trimisa','Anulata') AND NVL(x.achitat,0) <> 0)
       OR sf.denumire_status_factura NOT IN ('Emisa','Trimisa','Partial','Platita','Anulata');
    check_value('Overpaid invoices or inconsistent financial statuses', v_bad);

    DBMS_OUTPUT.PUT_LINE('--- Synthetic dataset rules ---');
    check_count('CLIENT', v_clients);
    check_count('PROIECT_MEDIA', v_projects);
    check_count('LOCATIE', v_locations);
    SELECT COUNT(*) INTO v_bad FROM client WHERE tip_client = 'PF';
    check_value('PF clients', v_bad, v_clients * 0.75);
    SELECT COUNT(*) INTO v_bad FROM client WHERE tip_client = 'PJ';
    check_value('PJ clients', v_bad, v_clients * 0.25);

    SELECT COUNT(*) INTO v_bad FROM proiect_media pm JOIN status_proiect sp ON sp.id_status_proiect = pm.id_status_proiect
    WHERE (sp.denumire_status_proiect = 'Nou' AND (pm.data_proiect IS NOT NULL OR pm.id_locatie IS NOT NULL))
       OR (sp.denumire_status_proiect <> 'Nou' AND pm.data_proiect IS NULL)
       OR (sp.denumire_status_proiect = 'Finalizat' AND pm.data_livrare IS NULL)
       OR (sp.denumire_status_proiect <> 'Finalizat' AND pm.data_livrare IS NOT NULL)
       OR (sp.denumire_status_proiect = 'Programat' AND (TRUNC(pm.data_proiect) <= c_reference OR TRUNC(pm.data_proiect) > c_reference + 60))
       OR (sp.denumire_status_proiect = 'In desfasurare' AND TRUNC(pm.data_proiect) <> c_reference)
       OR (sp.denumire_status_proiect = 'In editare' AND (TRUNC(pm.data_proiect) < c_reference - 14 OR TRUNC(pm.data_proiect) >= c_reference))
       OR (sp.denumire_status_proiect IN ('Finalizat','Anulat') AND pm.data_proiect >= c_reference)
       OR pm.data_proiect < c_start OR pm.data_livrare >= c_reference + 1;
    check_value('Project status/date mismatch', v_bad);

    SELECT COUNT(*) INTO v_bad FROM proiect_media pm JOIN pachet p ON p.id_pachet = pm.id_pachet
    WHERE pm.data_livrare IS NOT NULL AND pm.data_livrare > pm.data_proiect + NUMTODSINTERVAL(p.termen_livrare_zile,'DAY');
    check_value('Delivery later than simulated package deadline', v_bad);

    SELECT COUNT(*) INTO v_bad FROM proiect_media pm JOIN pachet p ON p.id_pachet = pm.id_pachet
    WHERE p.activ = FALSE AND NOT (p.denumire_pachet = 'Portret Cuplu Craciun'
        AND pm.data_proiect IS NOT NULL AND EXTRACT(MONTH FROM pm.data_proiect) = 12
        AND EXTRACT(YEAR FROM pm.data_proiect) < EXTRACT(YEAR FROM c_reference));
    check_value('Inactive package outside historical Christmas exception', v_bad);

    SELECT COUNT(*) INTO v_bad FROM serviciu_proiect sp JOIN serviciu_extra se ON se.id_serviciu = sp.id_serviciu
    JOIN unitate_serviciu u ON u.id_unitate = se.id_unitate
    JOIN proiect_media pm ON pm.id_proiect = sp.id_proiect
    JOIN pachet p ON p.id_pachet = pm.id_pachet
    JOIN status_proiect st ON st.id_status_proiect = pm.id_status_proiect
    WHERE se.activ = FALSE OR sp.pret_aplicat <> se.pret_unitar
       OR (u.denumire_unitate = 'proiect' AND sp.cantitate <> 1)
       OR (u.denumire_unitate = 'fisier' AND sp.cantitate NOT BETWEEN 1 AND 5)
       OR st.denumire_status_proiect IN ('Nou','Anulat')
       OR (p.nr_foto_incluse = 0 AND se.denumire_serviciu IN
           ('Foto retouch extra','Retus avansat portret','Editare foto premium','Album foto premium',
            'Print foto 20x30','Selectie foto preview','Fotograf suplimentar','Livrare fisiere RAW'))
       OR (p.nr_video_incluse = 0 AND se.denumire_serviciu IN
           ('Video extra','Unghi suplimentar video','Clip vertical','Teaser video','Subtitrare video',
            'Muzica licentiata','Filmari cu drona','Videograf suplimentar','Color grading cinematic',
            'Editare audio profesionala','Timelapse'));
    check_value('Incompatible generated extra services', v_bad);

    SELECT COUNT(*) INTO v_bad FROM factura f JOIN proiect_media pm ON pm.id_proiect = f.id_proiect
    JOIN status_proiect sp ON sp.id_status_proiect = pm.id_status_proiect
    JOIN status_factura sf ON sf.id_status_factura = f.id_status_factura
    JOIN client c ON c.id_client = pm.id_client
    WHERE sp.denumire_status_proiect = 'Nou'
       OR (sp.denumire_status_proiect = 'Anulat' AND sf.denumire_status_factura <> 'Anulata')
       OR (sp.denumire_status_proiect <> 'Anulat' AND sf.denumire_status_factura = 'Anulata')
       OR f.data_emitere < c_start OR f.data_emitere >= c_reference + 1
       OR f.data_emitere > pm.data_proiect
       OR f.data_scadenta <> f.data_emitere + NUMTODSINTERVAL(CASE WHEN c.tip_client = 'PF' THEN 14 ELSE 30 END, 'DAY');
    check_value('Invoice inconsistent with generator rules', v_bad);

    SELECT COUNT(*) INTO v_bad FROM plata p JOIN factura f ON f.id_factura = p.id_factura
    JOIN status_factura sf ON sf.id_status_factura = f.id_status_factura
    JOIN status_plata sp ON sp.id_status_plata = p.id_status_plata
    WHERE sf.denumire_status_factura IN ('Emisa','Anulata')
       OR p.data_plata >= c_reference + 1
       OR (sp.denumire_status_plata IN ('Initiata','In asteptare') AND TRUNC(p.data_plata) < c_reference - 7);
    check_value('Payment inconsistent with generator rules', v_bad);

    SELECT COUNT(*) INTO v_bad FROM (SELECT observatii FROM proiect_media GROUP BY observatii HAVING COUNT(*) > 1 OR observatii IS NULL);
    check_value('Duplicate or missing generated project references (groups)', v_bad);
    SELECT COUNT(*) INTO v_bad FROM (SELECT referinta_tranzactie FROM plata GROUP BY referinta_tranzactie HAVING COUNT(*) > 1 OR referinta_tranzactie IS NULL);
    check_value('Duplicate or missing payment references (groups)', v_bad);

    DBMS_OUTPUT.PUT_LINE('--- Dataset totals ---');
    FOR r IN (SELECT 'SERVICIU_PROIECT' AS table_name, COUNT(*) AS n FROM serviciu_proiect
        UNION ALL SELECT 'FACTURA', COUNT(*) FROM factura
        UNION ALL SELECT 'PLATA', COUNT(*) FROM plata) LOOP
        DBMS_OUTPUT.PUT_LINE(RPAD(r.table_name, 22) || r.n);
    END LOOP;

    DBMS_OUTPUT.PUT_LINE('--- Summary ---');
    DBMS_OUTPUT.PUT_LINE('Passed: ' || v_passed || ' | Failed: ' || v_failed);
    IF v_failed > 0 THEN
        RAISE_APPLICATION_ERROR(-20992, 'Dataset validation failed. See DBMS_OUTPUT.');
    END IF;
    DBMS_OUTPUT.PUT_LINE('ALL DATA VALIDATION CHECKS PASSED.');
END;
/
