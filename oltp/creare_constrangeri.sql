--tabele lookup
ALTER TABLE grad_loialitate
ADD CONSTRAINT uq_grad_loialitate_titlu
UNIQUE (titlu_grad);

ALTER TABLE status_proiect
ADD CONSTRAINT uq_status_proiect_denumire
UNIQUE (denumire_status_proiect);

ALTER TABLE status_factura
ADD CONSTRAINT uq_status_factura_denumire
UNIQUE (denumire_status_factura);

ALTER TABLE status_plata
ADD CONSTRAINT uq_status_plata_denumire
UNIQUE (denumire_status_plata);

ALTER TABLE metoda_plata
ADD CONSTRAINT uq_metoda_plata_denumire
UNIQUE (denumire_metoda_plata);

ALTER TABLE unitate_serviciu
ADD CONSTRAINT uq_unitate_serviciu_denumire
UNIQUE (denumire_unitate);

-- locatie
ALTER TABLE judet
ADD CONSTRAINT uq_judet_denumire
UNIQUE (denumire_judet);

--client
ALTER TABLE client
ADD CONSTRAINT ck_client_tip
CHECK (tip_client IN ('PF', 'PJ'));

ALTER TABLE client
ADD CONSTRAINT ck_client_cui
CHECK (
    (tip_client = 'PF' AND cui IS NULL)
    OR
    (tip_client = 'PJ' AND cui IS NOT NULL)
);

ALTER TABLE client
ADD CONSTRAINT uq_client_cui
UNIQUE (cui);

ALTER TABLE client
ADD CONSTRAINT ck_client_telefon
CHECK (
    REGEXP_LIKE(telefon, '^[0-9]{10}$')
);

ALTER TABLE client
ADD CONSTRAINT ck_client_email
CHECK (
    REGEXP_LIKE(
        email,
        '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
    )
);

-- pachet foto
ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_pret
CHECK (pret_baza > 0);

ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_durata
CHECK (durata_min BETWEEN 1 AND 1440);

ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_nr_foto
CHECK (nr_foto_incluse >= 0);

ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_nr_video
CHECK (nr_video_incluse >= 0);

ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_termen_livrare
CHECK (termen_livrare_zile >= 0);

ALTER TABLE pachet
ADD CONSTRAINT ck_pachet_continut
CHECK (
    nr_foto_incluse + nr_video_incluse > 0
);

-- serviciu extra
ALTER TABLE serviciu_extra
ADD CONSTRAINT ck_serviciu_extra_pret
CHECK (pret_unitar >= 0);

ALTER TABLE serviciu_extra
ADD CONSTRAINT ck_serviciu_extra_durata
CHECK (
    durata_suplimentara_min IS NULL
    OR durata_suplimentara_min BETWEEN 1 AND 1440
);

-- proiect
ALTER TABLE proiect_media
ADD CONSTRAINT ck_proiect_media_date
CHECK (data_livrare >= data_proiect);

-- serviciu
ALTER TABLE serviciu_proiect
ADD CONSTRAINT ck_serviciu_proiect_cantitate
CHECK (cantitate > 0);

ALTER TABLE serviciu_proiect
ADD CONSTRAINT ck_serviciu_proiect_pret
CHECK (pret_aplicat >= 0);

-- factura
ALTER TABLE factura
ADD CONSTRAINT ck_factura_total
CHECK (total > 0);

ALTER TABLE factura
ADD CONSTRAINT ck_factura_date
CHECK (data_scadenta >= data_emitere);

-- plata
ALTER TABLE plata
ADD CONSTRAINT ck_plata_suma
CHECK (suma > 0);

-- verificare
SELECT table_name,
       constraint_name,
       search_condition_vc
FROM user_constraints
WHERE constraint_type = 'C'
  AND constraint_name LIKE 'CK\_%' ESCAPE '\'
ORDER BY table_name, constraint_name;