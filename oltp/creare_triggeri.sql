create or replace trigger trg_plata_bs
before insert or update or delete on plata
begin
   pkg_billing.golire_var_globale;
end;
/

create or replace trigger trg_plata_ar
after insert or update or delete on plata
for each row
begin
   if inserting then
      pkg_billing.adauga_factura_global(:new.id_factura);

   elsif updating then
      pkg_billing.adauga_factura_global(:new.id_factura);

      if :old.id_factura <> :new.id_factura then
         pkg_billing.adauga_factura_global(:old.id_factura);
      end if;

   elsif deleting then
      pkg_billing.adauga_factura_global(:old.id_factura);

   end if;
end;
/

create or replace trigger trg_plata_as
after insert or update or delete on plata
begin
   pkg_billing.recalculare_status;
end;
/

SELECT o.object_name,
       o.status AS compilation_status,
       t.status AS trigger_status
FROM user_objects o
JOIN user_triggers t
  ON o.object_name = t.trigger_name
WHERE o.object_type = 'TRIGGER'
ORDER BY o.object_name;