-- =====================================================================
-- 02_schema_dw.sql  |  M2 - cerintele 3, 5 si 8
-- Tabelele depozitului, constrangerile specifice DW si partitiile.
-- Se ruleaza ca DW_ADMIN (conexiunea "Oracle 23ai - DW").
-- Fisierul trebuie salvat in UTF-8 (diacriticele din functia regiune_judet).
-- =====================================================================

-- ---------------------------------------------------------------------
-- Regula unica judet -> regiune de dezvoltare.
-- Folosita atat la incarcarea initiala, cat si la propagarea modificarilor,
-- ca acelasi judet sa primeasca intotdeauna aceeasi regiune.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION regiune_judet (p_judet IN VARCHAR2)
RETURN VARCHAR2
DETERMINISTIC
IS
    v_judet VARCHAR2(100) :=
        UPPER(TRANSLATE(TRIM(p_judet), 'ĂÂÎȘŞȚŢăâîșşțţ', 'AAISSTTaaisstt'));
BEGIN
    RETURN CASE
        WHEN v_judet IN ('BACAU', 'BOTOSANI', 'IASI', 'NEAMT', 'SUCEAVA', 'VASLUI')
            THEN 'Nord-Est'
        WHEN v_judet IN ('BIHOR', 'BISTRITA-NASAUD', 'CLUJ', 'MARAMURES', 'SATU MARE', 'SALAJ')
            THEN 'Nord-Vest'
        WHEN v_judet IN ('ALBA', 'BRASOV', 'COVASNA', 'HARGHITA', 'MURES', 'SIBIU')
            THEN 'Centru'
        WHEN v_judet IN ('BRAILA', 'BUZAU', 'CONSTANTA', 'GALATI', 'TULCEA', 'VRANCEA')
            THEN 'Sud-Est'
        WHEN v_judet IN ('ARGES', 'CALARASI', 'DAMBOVITA', 'GIURGIU', 'IALOMITA', 'PRAHOVA', 'TELEORMAN')
            THEN 'Sud-Muntenia'
        WHEN v_judet IN ('BUCURESTI', 'MUNICIPIUL BUCURESTI', 'ILFOV')
            THEN 'Bucuresti-Ilfov'
        WHEN v_judet IN ('DOLJ', 'GORJ', 'MEHEDINTI', 'OLT', 'VALCEA')
            THEN 'Sud-Vest Oltenia'
        WHEN v_judet IN ('ARAD', 'CARAS-SEVERIN', 'HUNEDOARA', 'TIMIS')
            THEN 'Vest'
        ELSE 'Necunoscut'
    END;
END regiune_judet;
/

-- ---------------------------------------------------------------------
-- Dimensiuni
-- PK-urile referite de chei externe RELY trebuie sa fie si ele RELY.
-- ---------------------------------------------------------------------
CREATE TABLE dim_timp (
    id_timp             NUMBER(8,0)  NOT NULL,
    data_calendaristica DATE         NOT NULL,
    zi                  NUMBER(2,0)  NOT NULL,
    luna                NUMBER(2,0)  NOT NULL,
    nume_luna           VARCHAR2(20) NOT NULL,
    luna_an             NUMBER(6,0)  NOT NULL,
    trimestru           NUMBER(1,0)  NOT NULL,
    trimestru_an        NUMBER(5,0)  NOT NULL,
    an                  NUMBER(4,0)  NOT NULL,
    CONSTRAINT pk_dim_timp PRIMARY KEY (id_timp) RELY ENABLE VALIDATE,
    CONSTRAINT uq_dim_timp_data UNIQUE (data_calendaristica) ENABLE VALIDATE,
    CONSTRAINT ck_dim_timp_luna CHECK (luna BETWEEN 1 AND 12) ENABLE VALIDATE,
    CONSTRAINT ck_dim_timp_trim CHECK (trimestru BETWEEN 1 AND 4) ENABLE VALIDATE
);

CREATE TABLE dim_client (
    id_client       NUMBER(10,0)  NOT NULL,
    nume            VARCHAR2(127) NOT NULL,
    tip_client      VARCHAR2(10)  NOT NULL,
    grad_loialitate VARCHAR2(20)  NOT NULL,
    CONSTRAINT pk_dim_client PRIMARY KEY (id_client) ENABLE VALIDATE,
    CONSTRAINT ck_dim_client_tip CHECK (tip_client IN ('PF', 'PJ')) ENABLE VALIDATE
);

CREATE TABLE dim_pachet (
    id_pachet           NUMBER(4,0)   NOT NULL,
    denumire_pachet     VARCHAR2(100) NOT NULL,
    pret_baza_curent    NUMBER(10,2)  NOT NULL,
    durata_min          NUMBER(4,0)   NOT NULL,
    nr_foto_incluse     NUMBER(3,0)   NOT NULL,
    nr_video_incluse    NUMBER(3,0)   NOT NULL,
    termen_livrare_zile NUMBER(2,0)   NOT NULL,
    activ               BOOLEAN       NOT NULL,
    CONSTRAINT pk_dim_pachet PRIMARY KEY (id_pachet) ENABLE VALIDATE
);

CREATE TABLE dim_proiect (
    id_proiect     NUMBER(10,0) NOT NULL,
    data_proiect   TIMESTAMP,
    data_livrare   TIMESTAMP,
    status_proiect VARCHAR2(20) NOT NULL,
    CONSTRAINT pk_dim_proiect PRIMARY KEY (id_proiect) ENABLE VALIDATE
);

CREATE TABLE dim_metoda_plata (
    id_metoda_plata       NUMBER(1,0)  NOT NULL,
    denumire_metoda_plata VARCHAR2(20) NOT NULL,
    CONSTRAINT pk_dim_metoda_plata PRIMARY KEY (id_metoda_plata) RELY ENABLE VALIDATE
);

CREATE TABLE dim_status_plata (
    id_status_plata       NUMBER(1,0)  NOT NULL,
    denumire_status_plata VARCHAR2(20) NOT NULL,
    CONSTRAINT pk_dim_status_plata PRIMARY KEY (id_status_plata) RELY ENABLE VALIDATE
);

-- Partitionare LIST dupa regiune (cerinta 8).
CREATE TABLE dim_locatie_proiect (
    id_locatie       NUMBER(10,0)  NOT NULL,
    id_oras          NUMBER(10,0)  NOT NULL,
    id_judet         NUMBER(4,0)   NOT NULL,
    denumire_locatie VARCHAR2(255) NOT NULL,
    adresa           VARCHAR2(255) NOT NULL,
    oras             VARCHAR2(100) NOT NULL,
    judet            VARCHAR2(100) NOT NULL,
    regiune          VARCHAR2(100) NOT NULL,
    tara             VARCHAR2(100) NOT NULL,
    CONSTRAINT pk_dim_locatie PRIMARY KEY (id_locatie) ENABLE VALIDATE
)
PARTITION BY LIST (regiune) (
    PARTITION p_nord_est         VALUES ('Nord-Est'),
    PARTITION p_nord_vest        VALUES ('Nord-Vest'),
    PARTITION p_centru           VALUES ('Centru'),
    PARTITION p_sud_est          VALUES ('Sud-Est'),
    PARTITION p_sud_muntenia     VALUES ('Sud-Muntenia'),
    PARTITION p_bucuresti_ilfov  VALUES ('Bucuresti-Ilfov'),
    PARTITION p_sud_vest_oltenia VALUES ('Sud-Vest Oltenia'),
    PARTITION p_vest             VALUES ('Vest'),
    PARTITION p_necunoscut       VALUES ('Necunoscut')
);

-- Daca o locatie isi schimba judetul, randul trebuie mutat in alta partitie.
ALTER TABLE dim_locatie_proiect ENABLE ROW MOVEMENT;

-- ---------------------------------------------------------------------
-- Tabelul de fapte: partitionare RANGE pe trimestre (cerinta 8).
-- Cheia primara (ID_PROIECT, ID_PACHET, ID_PLATA), schema multi-stea.
-- RELY DISABLE NOVALIDATE: fara index, permite INSERT/UPDATE/DELETE,
-- unicitatea este garantata de ETL (ID_PLATA este unic in OLTP),
-- iar RELY permite optimizatorului sa foloseasca relatia.
-- ---------------------------------------------------------------------
CREATE TABLE f_plati (
    id_plata        NUMBER(10,0) NOT NULL,
    serie_factura   VARCHAR2(15) NOT NULL,
    id_timp         NUMBER(8,0)  NOT NULL,
    id_client       NUMBER(10,0) NOT NULL,
    id_pachet       NUMBER(4,0)  NOT NULL,
    id_proiect      NUMBER(10,0) NOT NULL,
    id_metoda_plata NUMBER(1,0)  NOT NULL,
    id_status_plata NUMBER(1,0)  NOT NULL,
    id_locatie      NUMBER(10,0) NOT NULL,
    suma_plata      NUMBER(10,2) NOT NULL,
    CONSTRAINT pk_f_plati PRIMARY KEY (id_proiect, id_pachet, id_plata)
        RELY DISABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_timp    FOREIGN KEY (id_timp)
        REFERENCES dim_timp (id_timp)                       RELY DISABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_metoda  FOREIGN KEY (id_metoda_plata)
        REFERENCES dim_metoda_plata (id_metoda_plata)       RELY DISABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_status  FOREIGN KEY (id_status_plata)
        REFERENCES dim_status_plata (id_status_plata)       RELY DISABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_client  FOREIGN KEY (id_client)
        REFERENCES dim_client (id_client)                   ENABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_pachet  FOREIGN KEY (id_pachet)
        REFERENCES dim_pachet (id_pachet)                   ENABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_proiect FOREIGN KEY (id_proiect)
        REFERENCES dim_proiect (id_proiect)                 ENABLE NOVALIDATE,
    CONSTRAINT fk_f_plati_locatie FOREIGN KEY (id_locatie)
        REFERENCES dim_locatie_proiect (id_locatie)         ENABLE NOVALIDATE,
    CONSTRAINT ck_f_plati_suma CHECK (suma_plata > 0)       ENABLE NOVALIDATE
)
PARTITION BY RANGE (id_timp) (
    PARTITION p_2020_t1 VALUES LESS THAN (20200401),
    PARTITION p_2020_t2 VALUES LESS THAN (20200701),
    PARTITION p_2020_t3 VALUES LESS THAN (20201001),
    PARTITION p_2020_t4 VALUES LESS THAN (20210101),
    PARTITION p_2021_t1 VALUES LESS THAN (20210401),
    PARTITION p_2021_t2 VALUES LESS THAN (20210701),
    PARTITION p_2021_t3 VALUES LESS THAN (20211001),
    PARTITION p_2021_t4 VALUES LESS THAN (20220101),
    PARTITION p_2022_t1 VALUES LESS THAN (20220401),
    PARTITION p_2022_t2 VALUES LESS THAN (20220701),
    PARTITION p_2022_t3 VALUES LESS THAN (20221001),
    PARTITION p_2022_t4 VALUES LESS THAN (20230101),
    PARTITION p_2023_t1 VALUES LESS THAN (20230401),
    PARTITION p_2023_t2 VALUES LESS THAN (20230701),
    PARTITION p_2023_t3 VALUES LESS THAN (20231001),
    PARTITION p_2023_t4 VALUES LESS THAN (20240101),
    PARTITION p_2024_t1 VALUES LESS THAN (20240401),
    PARTITION p_2024_t2 VALUES LESS THAN (20240701),
    PARTITION p_2024_t3 VALUES LESS THAN (20241001),
    PARTITION p_2024_t4 VALUES LESS THAN (20250101),
    PARTITION p_2025_t1 VALUES LESS THAN (20250401),
    PARTITION p_2025_t2 VALUES LESS THAN (20250701),
    PARTITION p_2025_t3 VALUES LESS THAN (20251001),
    PARTITION p_2025_t4 VALUES LESS THAN (20260101),
    PARTITION p_2026_t1 VALUES LESS THAN (20260401),
    PARTITION p_2026_t2 VALUES LESS THAN (20260701),
    PARTITION p_2026_t3 VALUES LESS THAN (20261001),
    PARTITION p_2026_t4 VALUES LESS THAN (20270101),
    PARTITION p_2027_t1 VALUES LESS THAN (20270401),
    PARTITION p_2027_t2 VALUES LESS THAN (20270701),
    PARTITION p_2027_t3 VALUES LESS THAN (20271001),
    PARTITION p_2027_t4 VALUES LESS THAN (20280101),
    -- plasa de siguranta pentru plati ulterioare anului 2027
    PARTITION p_viitor  VALUES LESS THAN (MAXVALUE)
);

ALTER TABLE f_plati ENABLE ROW MOVEMENT;

-- Verificare constrangeri (captura pentru cerinta 5)
SELECT table_name, constraint_name, constraint_type, status, validated, rely
FROM user_constraints
WHERE table_name IN ('F_PLATI', 'DIM_TIMP', 'DIM_CLIENT', 'DIM_PACHET', 'DIM_PROIECT',
                     'DIM_METODA_PLATA', 'DIM_STATUS_PLATA', 'DIM_LOCATIE_PROIECT')
  AND constraint_name NOT LIKE 'SYS%'
ORDER BY table_name, constraint_type;

-- Verificare partitii (captura pentru cerinta 8)
SELECT table_name, partition_name, high_value
FROM user_tab_partitions
ORDER BY table_name, partition_position;
