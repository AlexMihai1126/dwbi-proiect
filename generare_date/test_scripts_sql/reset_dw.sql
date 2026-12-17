-- Reset rapid al depozitului DW_ADMIN. Datele se regenereaza din OLTP.
-- ATENTIE: TRUNCATE si ALTER TABLE fac COMMIT implicit.
-- Golirea nu poate fi anulata prin ROLLBACK.
-- Opriti ETL si alte sesiuni care scriu in DW. Folositi o sesiune noua.
-- Setati c_confirm_reset la TRUE pentru executie.
-- Dupa reset rulati 03_incarcare_initiala.sql si actualizati MV-ul (daca exista).
-- In PyCharm rulati blocul PL/SQL si activati DBMS Output.

SET SERVEROUTPUT ON

DECLARE
    c_confirm_reset CONSTANT BOOLEAN := TRUE;
    c_dimensiuni CONSTANT SYS.ODCIVARCHAR2LIST := SYS.ODCIVARCHAR2LIST(
        'DIM_PROIECT', 'DIM_CLIENT', 'DIM_PACHET',
        'DIM_LOCATIE_PROIECT', 'DIM_METODA_PLATA',
        'DIM_STATUS_PLATA', 'DIM_TIMP'
    );
    c_fk CONSTANT SYS.ODCIVARCHAR2LIST := SYS.ODCIVARCHAR2LIST(
        'FK_F_PLATI_CLIENT', 'FK_F_PLATI_PACHET',
        'FK_F_PLATI_PROIECT', 'FK_F_PLATI_LOCATIE'
    );
    v_nr NUMBER;
    v_eroare_fk BOOLEAN := FALSE;

    PROCEDURE golire(p_tabel VARCHAR2) IS
    BEGIN
        EXECUTE IMMEDIATE 'TRUNCATE TABLE DW_ADMIN.' || p_tabel || ' REUSE STORAGE';
        DBMS_OUTPUT.PUT_LINE(p_tabel || ' - golit');
    END;

    -- Reface starea ENABLE NOVALIDATE definita in 02_schema_dw.sql.
    -- Se incearca restaurarea tuturor FK-urilor, inclusiv in caz de eroare.
    PROCEDURE restaurare_fk IS
    BEGIN
        FOR i IN 1 .. c_fk.COUNT LOOP
            BEGIN
                SELECT COUNT(*) INTO v_nr
                FROM user_constraints
                WHERE table_name = 'F_PLATI'
                  AND constraint_name = c_fk(i)
                  AND status = 'DISABLED';

                IF v_nr = 1 THEN
                    EXECUTE IMMEDIATE 'ALTER TABLE DW_ADMIN.F_PLATI ENABLE NOVALIDATE CONSTRAINT ' || c_fk(i);
                    DBMS_OUTPUT.PUT_LINE(c_fk(i) || ' - reactivata');
                END IF;
            EXCEPTION
                WHEN OTHERS THEN
                    v_eroare_fk := TRUE;
                    DBMS_OUTPUT.PUT_LINE('Eroare la reactivare ' || c_fk(i) || ': ' || SQLERRM);
            END;
        END LOOP;
    END;
BEGIN
    IF SYS_CONTEXT('USERENV', 'SESSION_USER') <> 'DW_ADMIN'
       OR SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') <> 'DW_ADMIN' THEN
        RAISE_APPLICATION_ERROR(-20980, 'Conectati-va ca DW_ADMIN.');
    END IF;

    IF NOT c_confirm_reset THEN
        DBMS_OUTPUT.PUT_LINE('Nicio modificare. Setati c_confirm_reset la TRUE pentru golire definitiva.');
        RETURN;
    END IF;

    IF DBMS_TRANSACTION.LOCAL_TRANSACTION_ID(FALSE) IS NOT NULL THEN
        RAISE_APPLICATION_ERROR(-20981, 'Exista o tranzactie activa. Folositi o sesiune noua.');
    END IF;

    -- Verificam schema inainte de orice operatie ireversibila.
    SELECT COUNT(*) INTO v_nr
    FROM user_tables
    WHERE table_name = 'F_PLATI' OR table_name IN (SELECT column_value FROM TABLE(c_dimensiuni));
    IF v_nr <> 8 THEN
        RAISE_APPLICATION_ERROR(-20982, 'Lipsesc tabele din schema DW.');
    END IF;

    SELECT COUNT(*) INTO v_nr
    FROM user_constraints
    WHERE table_name = 'F_PLATI'
      AND constraint_type = 'R'
      AND constraint_name IN (SELECT column_value FROM TABLE(c_fk))
      AND validated = 'NOT VALIDATED';
    IF v_nr <> 4 THEN
        RAISE_APPLICATION_ERROR(-20983, 'Cheile externe nu corespund schemei din 02_schema_dw.sql.');
    END IF;

    -- Nu permitem alte FK-uri active catre tabelele care vor fi golite.
    SELECT COUNT(*) INTO v_nr
    FROM all_constraints copil
    JOIN user_constraints parinte
      ON copil.r_owner = 'DW_ADMIN'
     AND copil.r_constraint_name = parinte.constraint_name
    WHERE copil.constraint_type = 'R'
      AND copil.status = 'ENABLED'
      AND (parinte.table_name = 'F_PLATI' OR
           parinte.table_name IN (SELECT column_value FROM TABLE(c_dimensiuni)))
      AND NOT (copil.owner = 'DW_ADMIN' AND copil.table_name = 'F_PLATI'
               AND copil.constraint_name IN (SELECT column_value FROM TABLE(c_fk))
               AND parinte.table_name <> 'F_PLATI');
    IF v_nr <> 0 THEN
        RAISE_APPLICATION_ERROR(-20984, 'Exista alte chei externe active. Verificati dependentele.');
    END IF;

    golire('F_PLATI');

    BEGIN
        -- Celelalte 3 FK-uri sunt deja RELY DISABLE NOVALIDATE.
        FOR i IN 1 .. c_fk.COUNT LOOP
            EXECUTE IMMEDIATE 'ALTER TABLE DW_ADMIN.F_PLATI DISABLE NOVALIDATE CONSTRAINT ' || c_fk(i);
        END LOOP;

        FOR i IN 1 .. c_dimensiuni.COUNT LOOP
            golire(c_dimensiuni(i));
        END LOOP;

        restaurare_fk;
        IF v_eroare_fk THEN
            RAISE_APPLICATION_ERROR(-20985, 'Reactivarea FK a esuat. Nu reincarcati DW pana la remediere.');
        END IF;
    EXCEPTION
        WHEN OTHERS THEN
            restaurare_fk;
            DBMS_OUTPUT.PUT_LINE('Reset posibil partial. Verificati mesajele; TRUNCATE nu se anuleaza.');
            RAISE;
    END;

    -- Verificare pentru indecsii bitmap locali, inclusiv bitmap join.
    -- Trunchierea tabelului de fapte poate reface partitiile de index inutilizabile.
    SELECT COUNT(*) INTO v_nr
    FROM user_ind_partitions p
    JOIN user_indexes i ON i.index_name = p.index_name
    WHERE i.table_name = 'F_PLATI' AND p.status = 'UNUSABLE';
    IF v_nr <> 0 THEN
        golire('F_PLATI');
    END IF;

    SELECT COUNT(*) INTO v_nr
    FROM user_ind_partitions p
    JOIN user_indexes i ON i.index_name = p.index_name
    WHERE i.table_name = 'F_PLATI' AND p.status = 'UNUSABLE';
    IF v_nr <> 0 THEN
        DBMS_OUTPUT.PUT_LINE('ATENTIE: exista partitii de index UNUSABLE. Refaceti indecsii din 05_indecsi.sql.');
    END IF;

    -- Actualizam vizualizarea materializata daca a fost deja creata.
    SELECT COUNT(*) INTO v_nr
    FROM user_mviews WHERE mview_name = 'MV_M29_INCASARI_2026';
    IF v_nr = 1 THEN
        DBMS_MVIEW.REFRESH('DW_ADMIN.MV_M29_INCASARI_2026', 'C');
        DBMS_OUTPUT.PUT_LINE('MV_M29_INCASARI_2026 - actualizata');
    END IF;

    DBMS_OUTPUT.PUT_LINE('Reset rapid finalizat. Nu este necesar COMMIT separat.');
END;
/

-- Dupa 03_incarcare_initiala.sql, daca exista MV-ul, rulati separat:
-- BEGIN
--     DBMS_MVIEW.REFRESH('DW_ADMIN.MV_M29_INCASARI_2026', 'C');
-- END;
-- /

BEGIN
    DBMS_MVIEW.REFRESH('DW_ADMIN.MV_M29_INCASARI_2026', 'C');
END;
/
