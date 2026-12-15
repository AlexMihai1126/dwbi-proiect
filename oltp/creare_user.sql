SELECT SYS_CONTEXT('USERENV', 'CON_NAME')
FROM DUAL;
-- ORCLPDB1 (conectare ca SYS)

CREATE USER oltp_admin
    IDENTIFIED BY "oltp_admin1234"
    DEFAULT TABLESPACE USERS
    TEMPORARY TABLESPACE TEMP
    QUOTA 500M ON USERS;

GRANT CREATE SESSION,
      CREATE TABLE,
      CREATE VIEW,
      CREATE SEQUENCE,
      CREATE PROCEDURE,
      CREATE TRIGGER
TO oltp_admin;

SELECT username, account_status, default_tablespace
FROM dba_users
WHERE username = 'OLTP_ADMIN';

SELECT privilege
FROM dba_sys_privs
WHERE grantee = 'OLTP_ADMIN';