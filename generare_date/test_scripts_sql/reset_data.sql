SET SERVEROUTPUT ON

DECLARE
    c_confirm_reset CONSTANT BOOLEAN := TRUE; -- Change to TRUE to authorize deletion.
    c_payment_batch CONSTANT PLS_INTEGER := 10000;
    v_rows PLS_INTEGER;
    v_payments NUMBER := 0;
    v_existing_payments NUMBER;

    PROCEDURE remove_rows(p_table IN VARCHAR2) IS
        v_count NUMBER;
    BEGIN
        EXECUTE IMMEDIATE 'DELETE FROM ' || DBMS_ASSERT.SIMPLE_SQL_NAME(p_table);
        v_count := SQL%ROWCOUNT;
        DBMS_OUTPUT.PUT_LINE(RPAD(p_table, 22) || v_count || ' rows deleted');
    END;
BEGIN
    IF USER <> 'OLTP_ADMIN' OR SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') <> 'OLTP_ADMIN' THEN
        RAISE_APPLICATION_ERROR(-20990, 'Connect as OLTP_ADMIN before resetting data.');
    END IF;
    IF NOT c_confirm_reset THEN
        RAISE_APPLICATION_ERROR(-20991, 'Reset not authorized. Set c_confirm_reset to TRUE.');
    END IF;

    SAVEPOINT reset_oltp;
    BEGIN
        -- Keep payment triggers enabled; limit rows processed in each statement.
        -- No intermediate commits: the entire reset is transactional.
        SELECT COUNT(*) INTO v_existing_payments FROM plata;
        IF v_existing_payments > 0 THEN
            LOOP
                DELETE FROM plata WHERE ROWNUM <= c_payment_batch;
                v_rows := SQL%ROWCOUNT;
                v_payments := v_payments + v_rows;
                EXIT WHEN v_rows < c_payment_batch;
            END LOOP;
        END IF;
        DBMS_OUTPUT.PUT_LINE(RPAD('PLATA', 22) || v_payments || ' rows deleted');

        remove_rows('FACTURA');
        remove_rows('SERVICIU_PROIECT');
        remove_rows('PROIECT_MEDIA');
        remove_rows('CLIENT');
        remove_rows('LOCATIE');
        remove_rows('ORAS');
        remove_rows('JUDET');
        remove_rows('SERVICIU_EXTRA');
        remove_rows('PACHET');
        remove_rows('GRAD_LOIALITATE');
        remove_rows('STATUS_PROIECT');
        remove_rows('STATUS_FACTURA');
        remove_rows('STATUS_PLATA');
        remove_rows('METODA_PLATA');
        remove_rows('UNITATE_SERVICIU');

        COMMIT;
        DBMS_OUTPUT.PUT_LINE('RESET COMPLETED. All 16 tables are empty.');
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK TO reset_oltp;
            RAISE;
    END;
END;
/
