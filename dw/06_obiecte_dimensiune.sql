-- =====================================================================
-- 06_obiecte_dimensiune.sql  |  M2 - cerinta 7
-- Definirea si validarea obiectelor de tip dimensiune (curs 6).
-- Se ruleaza ca DW_ADMIN.
-- =====================================================================

CREATE DIMENSION dim_timp_obj
    LEVEL zi        IS (dim_timp.id_timp)
    LEVEL luna      IS (dim_timp.luna_an)
    LEVEL trimestru IS (dim_timp.trimestru_an)
    LEVEL an        IS (dim_timp.an)
    HIERARCHY h_timp (
        zi CHILD OF luna CHILD OF trimestru CHILD OF an
    )
    ATTRIBUTE zi        DETERMINES (dim_timp.data_calendaristica, dim_timp.zi)
    ATTRIBUTE luna      DETERMINES (dim_timp.luna, dim_timp.nume_luna)
    ATTRIBUTE trimestru DETERMINES (dim_timp.trimestru);

CREATE DIMENSION dim_locatie_obj
    LEVEL locatie IS (dim_locatie_proiect.id_locatie)
    LEVEL oras    IS (dim_locatie_proiect.id_oras)
    LEVEL judet   IS (dim_locatie_proiect.id_judet)
    LEVEL regiune IS (dim_locatie_proiect.regiune)
    LEVEL tara    IS (dim_locatie_proiect.tara)
    HIERARCHY h_locatie (
        locatie CHILD OF oras CHILD OF judet CHILD OF regiune CHILD OF tara
    )
    ATTRIBUTE locatie DETERMINES (dim_locatie_proiect.denumire_locatie,
                                  dim_locatie_proiect.adresa)
    ATTRIBUTE oras    DETERMINES (dim_locatie_proiect.oras)
    ATTRIBUTE judet   DETERMINES (dim_locatie_proiect.judet);

-- Starea obiectelor (INVALID = N inseamna ca sunt definite corect)
SELECT dimension_name, invalid, compile_state
FROM user_dimensions;

-- Validarea datelor: fiecare nivel copil are un singur parinte,
-- iar coloanele nivelurilor nu au valori nule (check_nulls = TRUE)
BEGIN
    DBMS_DIMENSION.VALIDATE_DIMENSION('DW_ADMIN.DIM_TIMP_OBJ', FALSE, TRUE, 'val_timp');
    DBMS_DIMENSION.VALIDATE_DIMENSION('DW_ADMIN.DIM_LOCATIE_OBJ', FALSE, TRUE, 'val_locatie');
END;
/

-- Rezultatul validarii: 0 randuri pentru fiecare dimensiune = datele respecta ierarhiile
SELECT 'DIM_TIMP_OBJ' AS dimensiune, COUNT(*) AS randuri_invalide
FROM dimension_exceptions WHERE statement_id = 'val_timp'
UNION ALL
SELECT 'DIM_LOCATIE_OBJ', COUNT(*)
FROM dimension_exceptions WHERE statement_id = 'val_locatie';
