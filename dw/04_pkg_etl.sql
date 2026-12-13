-- =====================================================================
-- 04_pkg_etl.sql  |  M2 - cerinta 4 (actualizarea DW din OLTP)
-- Pachetul este folosit si de aplicatia din M3 (modulul de propagare).
-- Se ruleaza ca DW_ADMIN, dupa 03_incarcare_initiala.sql.
--
-- propaga_modificari compara OLTP cu DW si aplica diferentele:
--   - DIM_TIMP: adauga zilele lipsa
--   - dimensiuni: MERGE (SCD tip 1 - suprascriere)
--   - F_PLATI: MERGE dupa ID_PLATA (plati noi + plati modificate)
--              si DELETE pentru platile sterse din OLTP
-- =====================================================================

CREATE OR REPLACE PACKAGE pkg_etl AS
    PROCEDURE propaga_modificari;
END pkg_etl;
/

CREATE OR REPLACE PACKAGE BODY pkg_etl AS

    PROCEDURE log_rand(p_mesaj IN VARCHAR2, p_nr IN NUMBER) IS
    BEGIN
        DBMS_OUTPUT.PUT_LINE(RPAD(p_mesaj, 40) || p_nr);
    END log_rand;

    PROCEDURE propaga_modificari IS
        v_max_data DATE;
        v_max_dim  DATE;
    BEGIN
        DBMS_OUTPUT.PUT_LINE('--- Propagare OLTP -> DW: '
                             || TO_CHAR(SYSTIMESTAMP, 'YYYY-MM-DD HH24:MI:SS') || ' ---');

        -- 1. DIM_TIMP: zilele lipsa pana la ultima plata (sau azi)
        SELECT GREATEST(NVL(MAX(TRUNC(data_plata)), TRUNC(SYSDATE)), TRUNC(SYSDATE))
        INTO v_max_data
        FROM oltp_admin.plata;

        SELECT MAX(data_calendaristica) INTO v_max_dim FROM dim_timp;

        INSERT INTO dim_timp (
            id_timp, data_calendaristica, zi, luna, nume_luna,
            luna_an, trimestru, trimestru_an, an
        )
        SELECT TO_NUMBER(TO_CHAR(d, 'YYYYMMDD')), d,
               EXTRACT(DAY FROM d), EXTRACT(MONTH FROM d),
               TRIM(TO_CHAR(d, 'Month', 'NLS_DATE_LANGUAGE = ROMANIAN')),
               TO_NUMBER(TO_CHAR(d, 'YYYYMM')),
               TO_NUMBER(TO_CHAR(d, 'Q')),
               TO_NUMBER(TO_CHAR(d, 'YYYY') || TO_CHAR(d, 'Q')),
               EXTRACT(YEAR FROM d)
        FROM (SELECT v_max_dim + LEVEL AS d
              FROM dual
              CONNECT BY LEVEL <= GREATEST(v_max_data - v_max_dim, 1))
        WHERE d <= v_max_data;
        log_rand('DIM_TIMP - zile adaugate:', SQL%ROWCOUNT);

        -- 2. DIM_CLIENT
        MERGE INTO dim_client d
        USING (SELECT c.id_client, c.nume, c.tip_client, g.titlu_grad AS grad_loialitate
               FROM oltp_admin.client c
               JOIN oltp_admin.grad_loialitate g ON g.id_grad = c.id_grad_loialitate) s
        ON (d.id_client = s.id_client)
        WHEN MATCHED THEN UPDATE
            SET d.nume = s.nume, d.tip_client = s.tip_client,
                d.grad_loialitate = s.grad_loialitate
            WHERE d.nume <> s.nume OR d.tip_client <> s.tip_client
               OR d.grad_loialitate <> s.grad_loialitate
        WHEN NOT MATCHED THEN
            INSERT (id_client, nume, tip_client, grad_loialitate)
            VALUES (s.id_client, s.nume, s.tip_client, s.grad_loialitate);
        log_rand('DIM_CLIENT - randuri noi/modificate:', SQL%ROWCOUNT);

        -- 3. DIM_PACHET
        MERGE INTO dim_pachet d
        USING (SELECT id_pachet, denumire_pachet, pret_baza AS pret_baza_curent, durata_min,
                      nr_foto_incluse, nr_video_incluse, termen_livrare_zile,
                      NVL(activ, FALSE) AS activ
               FROM oltp_admin.pachet) s
        ON (d.id_pachet = s.id_pachet)
        WHEN MATCHED THEN UPDATE
            SET d.denumire_pachet = s.denumire_pachet,
                d.pret_baza_curent = s.pret_baza_curent,
                d.durata_min = s.durata_min,
                d.nr_foto_incluse = s.nr_foto_incluse,
                d.nr_video_incluse = s.nr_video_incluse,
                d.termen_livrare_zile = s.termen_livrare_zile,
                d.activ = s.activ
            WHERE d.denumire_pachet <> s.denumire_pachet
               OR d.pret_baza_curent <> s.pret_baza_curent
               OR d.durata_min <> s.durata_min
               OR d.nr_foto_incluse <> s.nr_foto_incluse
               OR d.nr_video_incluse <> s.nr_video_incluse
               OR d.termen_livrare_zile <> s.termen_livrare_zile
               OR d.activ <> s.activ
        WHEN NOT MATCHED THEN
            INSERT (id_pachet, denumire_pachet, pret_baza_curent, durata_min,
                    nr_foto_incluse, nr_video_incluse, termen_livrare_zile, activ)
            VALUES (s.id_pachet, s.denumire_pachet, s.pret_baza_curent, s.durata_min,
                    s.nr_foto_incluse, s.nr_video_incluse, s.termen_livrare_zile, s.activ);
        log_rand('DIM_PACHET - randuri noi/modificate:', SQL%ROWCOUNT);

        -- 4. DIM_PROIECT
        MERGE INTO dim_proiect d
        USING (SELECT pm.id_proiect, pm.data_proiect, pm.data_livrare,
                      sp.denumire_status_proiect AS status_proiect
               FROM oltp_admin.proiect_media pm
               JOIN oltp_admin.status_proiect sp
                 ON sp.id_status_proiect = pm.id_status_proiect) s
        ON (d.id_proiect = s.id_proiect)
        WHEN MATCHED THEN UPDATE
            SET d.data_proiect = s.data_proiect,
                d.data_livrare = s.data_livrare,
                d.status_proiect = s.status_proiect
            WHERE DECODE(d.data_proiect, s.data_proiect, 0, 1) = 1
               OR DECODE(d.data_livrare, s.data_livrare, 0, 1) = 1
               OR d.status_proiect <> s.status_proiect
        WHEN NOT MATCHED THEN
            INSERT (id_proiect, data_proiect, data_livrare, status_proiect)
            VALUES (s.id_proiect, s.data_proiect, s.data_livrare, s.status_proiect);
        log_rand('DIM_PROIECT - randuri noi/modificate:', SQL%ROWCOUNT);

        -- 5. Nomenclatoare
        MERGE INTO dim_metoda_plata d
        USING oltp_admin.metoda_plata s
        ON (d.id_metoda_plata = s.id_metoda_plata)
        WHEN MATCHED THEN UPDATE SET d.denumire_metoda_plata = s.denumire_metoda_plata
            WHERE d.denumire_metoda_plata <> s.denumire_metoda_plata
        WHEN NOT MATCHED THEN
            INSERT (id_metoda_plata, denumire_metoda_plata)
            VALUES (s.id_metoda_plata, s.denumire_metoda_plata);
        log_rand('DIM_METODA_PLATA - randuri noi/modificate:', SQL%ROWCOUNT);

        MERGE INTO dim_status_plata d
        USING oltp_admin.status_plata s
        ON (d.id_status_plata = s.id_status_plata)
        WHEN MATCHED THEN UPDATE SET d.denumire_status_plata = s.denumire_status_plata
            WHERE d.denumire_status_plata <> s.denumire_status_plata
        WHEN NOT MATCHED THEN
            INSERT (id_status_plata, denumire_status_plata)
            VALUES (s.id_status_plata, s.denumire_status_plata);
        log_rand('DIM_STATUS_PLATA - randuri noi/modificate:', SQL%ROWCOUNT);

        -- 6. DIM_LOCATIE_PROIECT (aceeasi regula de regiune ca la incarcarea initiala)
        MERGE INTO dim_locatie_proiect d
        USING (SELECT l.id_locatie, o.id_oras, j.id_judet,
                      NVL(l.denumire_locatie, 'Necunoscut') AS denumire_locatie,
                      NVL(l.adresa, 'Necunoscut') AS adresa,
                      o.denumire_oras AS oras,
                      j.denumire_judet AS judet,
                      regiune_judet(j.denumire_judet) AS regiune,
                      'Romania' AS tara
               FROM oltp_admin.locatie l
               JOIN oltp_admin.oras o  ON o.id_oras = l.id_oras
               JOIN oltp_admin.judet j ON j.id_judet = o.id_judet) s
        ON (d.id_locatie = s.id_locatie)
        WHEN MATCHED THEN UPDATE
            SET d.id_oras = s.id_oras, d.id_judet = s.id_judet,
                d.denumire_locatie = s.denumire_locatie, d.adresa = s.adresa,
                d.oras = s.oras, d.judet = s.judet,
                d.regiune = s.regiune, d.tara = s.tara
            WHERE d.id_oras <> s.id_oras OR d.id_judet <> s.id_judet
               OR d.denumire_locatie <> s.denumire_locatie OR d.adresa <> s.adresa
               OR d.oras <> s.oras OR d.judet <> s.judet
               OR d.regiune <> s.regiune OR d.tara <> s.tara
        WHEN NOT MATCHED THEN
            INSERT (id_locatie, id_oras, id_judet, denumire_locatie, adresa,
                    oras, judet, regiune, tara)
            VALUES (s.id_locatie, s.id_oras, s.id_judet, s.denumire_locatie, s.adresa,
                    s.oras, s.judet, s.regiune, s.tara);
        log_rand('DIM_LOCATIE_PROIECT - randuri noi/modificate:', SQL%ROWCOUNT);

        -- 7. F_PLATI: plati noi si plati modificate (status, suma, metoda etc.)
        MERGE INTO f_plati d
        USING (SELECT p.id_plata,
                      f.serie AS serie_factura,
                      TO_NUMBER(TO_CHAR(p.data_plata, 'YYYYMMDD')) AS id_timp,
                      pm.id_client,
                      pm.id_pachet,
                      f.id_proiect,
                      p.id_metoda_plata,
                      p.id_status_plata,
                      NVL(pm.id_locatie, 0) AS id_locatie,
                      p.suma AS suma_plata
               FROM oltp_admin.plata p
               JOIN oltp_admin.factura f        ON f.id_factura = p.id_factura
               JOIN oltp_admin.proiect_media pm ON pm.id_proiect = f.id_proiect) s
        ON (d.id_plata = s.id_plata)
        WHEN MATCHED THEN UPDATE
            SET d.serie_factura = s.serie_factura, d.id_timp = s.id_timp,
                d.id_client = s.id_client, d.id_pachet = s.id_pachet,
                d.id_proiect = s.id_proiect, d.id_metoda_plata = s.id_metoda_plata,
                d.id_status_plata = s.id_status_plata, d.id_locatie = s.id_locatie,
                d.suma_plata = s.suma_plata
            WHERE d.serie_factura <> s.serie_factura OR d.id_timp <> s.id_timp
               OR d.id_client <> s.id_client OR d.id_pachet <> s.id_pachet
               OR d.id_proiect <> s.id_proiect OR d.id_metoda_plata <> s.id_metoda_plata
               OR d.id_status_plata <> s.id_status_plata OR d.id_locatie <> s.id_locatie
               OR d.suma_plata <> s.suma_plata
        WHEN NOT MATCHED THEN
            INSERT (id_plata, serie_factura, id_timp, id_client, id_pachet,
                    id_proiect, id_metoda_plata, id_status_plata, id_locatie, suma_plata)
            VALUES (s.id_plata, s.serie_factura, s.id_timp, s.id_client, s.id_pachet,
                    s.id_proiect, s.id_metoda_plata, s.id_status_plata, s.id_locatie,
                    s.suma_plata);
        log_rand('F_PLATI - plati noi/modificate:', SQL%ROWCOUNT);

        -- 8. F_PLATI: plati sterse din OLTP
        DELETE FROM f_plati d
        WHERE NOT EXISTS (SELECT 1 FROM oltp_admin.plata p WHERE p.id_plata = d.id_plata);
        log_rand('F_PLATI - plati sterse:', SQL%ROWCOUNT);

        COMMIT;
        DBMS_OUTPUT.PUT_LINE('--- Propagare finalizata ---');
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK;
            DBMS_OUTPUT.PUT_LINE('Eroare la propagare: ' || SQLERRM);
            RAISE;
    END propaga_modificari;

END pkg_etl;
/

-- Verificare compilare
SELECT object_name, object_type, status
FROM user_objects
WHERE object_name IN ('PKG_ETL', 'REGIUNE_JUDET')
ORDER BY object_type;
