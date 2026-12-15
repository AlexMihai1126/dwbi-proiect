CREATE INDEX idx_plata_factura
ON plata (id_factura);

CREATE INDEX idx_proiect_client
ON proiect_media (id_client);

CREATE INDEX idx_proiect_pachet
ON proiect_media (id_pachet);

CREATE INDEX idx_proiect_locatie
ON proiect_media (id_locatie);

CREATE INDEX idx_serviciu_proiect_serviciu
ON serviciu_proiect (id_serviciu);

CREATE INDEX idx_oras_judet
ON oras (id_judet);

CREATE INDEX idx_locatie_oras
ON locatie (id_oras);

SELECT index_name,
       table_name,
       index_type,
       uniqueness,
       status
FROM user_indexes
WHERE index_name LIKE 'IDX\_%' ESCAPE '\'
ORDER BY table_name, index_name;