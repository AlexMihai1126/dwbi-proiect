DROP USER IF EXISTS dw_admin CASCADE;

CREATE USER dw_admin IDENTIFIED BY dw_admin1234
  DEFAULT TABLESPACE users
  TEMPORARY TABLESPACE temp
  QUOTA UNLIMITED ON users;

GRANT CREATE SESSION,
      CREATE TABLE,
      CREATE VIEW,
      CREATE MATERIALIZED VIEW,
      CREATE DIMENSION,
      CREATE SEQUENCE,
      CREATE PROCEDURE,
      QUERY REWRITE
TO dw_admin;

-- Acces de citire la toate tabelele OLTP (sursa procesului ETL)
BEGIN
  FOR t IN (SELECT table_name FROM dba_tables WHERE owner = 'OLTP_ADMIN') LOOP
    EXECUTE IMMEDIATE 'GRANT SELECT ON oltp_admin.' || t.table_name || ' TO dw_admin';
  END LOOP;
END;
/

-- Verificare
SELECT username, account_status, default_tablespace
FROM dba_users
WHERE username = 'DW_ADMIN';
