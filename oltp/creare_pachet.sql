create or replace package pkg_billing as
   type t_facturi_set is
      table of number index by pls_integer;
   procedure golire_var_globale;
   procedure adauga_factura_global (
      p_id_factura in number
   );
   procedure recalculare_status;
   procedure inregistreaza_plata (
      p_serie_factura in factura.serie%type,
      p_suma          in plata.suma%type,
      p_metoda        in metoda_plata.denumire_metoda_plata%type,
      p_status_plata  in status_plata.denumire_status_plata%type,
      p_referinta     in plata.referinta_tranzactie%type default null,
      p_observatii    in plata.observatii%type default null
   );
   procedure schimba_status_plata (
      p_id_plata     in plata.id_plata%type,
      p_status_plata in status_plata.denumire_status_plata%type
   );
end pkg_billing;
/

create or replace package body pkg_billing as
   g_facturi t_facturi_set;
   g_cnt     pls_integer := 0;
   e_factura_inexistenta exception;
   e_factura_status_invalid exception;
   e_metoda_inexistenta exception;
   e_status_plata_invalid exception;
   e_plata_inexistenta exception;
   e_plata_status_final exception;
   e_supraplata exception;
   e_tranzitie_invalida exception;

   procedure golire_var_globale is
   begin
      g_facturi.delete;
      g_cnt := 0;
   end;

   procedure adauga_factura_global (
      p_id_factura in number
   ) is
   begin
      if p_id_factura is null then
         return;
      end if;
      g_cnt := g_cnt + 1;
      g_facturi(g_cnt) := p_id_factura;
   end;

   procedure recalculare_status is
      v_total_factura     factura.total%type;
      v_sum_confirmat     number;
      v_id_status_trimisa status_factura.id_status_factura%type;
      v_id_status_partial status_factura.id_status_factura%type;
      v_id_status_platita status_factura.id_status_factura%type;
      v_status_curent     status_factura.id_status_factura%type;
   begin
      select id_status_factura
        into v_id_status_trimisa
        from status_factura
       where denumire_status_factura = 'Trimisa';
      select id_status_factura
        into v_id_status_partial
        from status_factura
       where denumire_status_factura = 'Partial';
      select id_status_factura
        into v_id_status_platita
        from status_factura
       where denumire_status_factura = 'Platita';

      for i in 1..g_cnt loop
         begin
            select total,
                   id_status_factura
              into
               v_total_factura,
               v_status_curent
              from factura
             where id_factura = g_facturi(i)
            for update;

            select nvl(
               sum(p.suma),
               0
            )
              into v_sum_confirmat
              from plata p
              join status_plata sp
            on sp.id_status_plata = p.id_status_plata
             where p.id_factura = g_facturi(i)
               and sp.denumire_status_plata = 'Confirmata';

        -- doar daca factura e trimisa/partial/platita
            if v_sum_confirmat > v_total_factura then
               raise_application_error(
                  -20007,
                  'Suma platilor confirmate depaseste totalul facturii.'
               );
            end if;
            if v_status_curent in ( v_id_status_trimisa,
                                    v_id_status_partial,
                                    v_id_status_platita ) then
               if v_sum_confirmat = v_total_factura then
                  update factura
                     set
                     id_status_factura = v_id_status_platita
                   where id_factura = g_facturi(i);
               elsif v_sum_confirmat > 0 then
                  update factura
                     set
                     id_status_factura = v_id_status_partial
                   where id_factura = g_facturi(i);
               else
                  update factura
                     set
                     id_status_factura = v_id_status_trimisa
                   where id_factura = g_facturi(i);
               end if;
            end if;

         exception
            when others then
               golire_var_globale;
               raise;
         end;
      end loop;
      golire_var_globale;
   end;

  --inregistreaza plata
   procedure inregistreaza_plata (
      p_serie_factura in factura.serie%type,
      p_suma          in plata.suma%type,
      p_metoda        in metoda_plata.denumire_metoda_plata%type,
      p_status_plata  in status_plata.denumire_status_plata%type,
      p_referinta     in plata.referinta_tranzactie%type default null,
      p_observatii    in plata.observatii%type default null
   ) is
      v_id_factura     factura.id_factura%type;
      v_id_metoda      metoda_plata.id_metoda_plata%type;
      v_id_status      status_plata.id_status_plata%type;
      v_status_factura status_factura.denumire_status_factura%type;
   begin
   -- factura + status (permise: trimisa/partial)
      begin
         select f.id_factura,
                sf.denumire_status_factura
           into
            v_id_factura,
            v_status_factura
           from factura f
           join status_factura sf
         on sf.id_status_factura = f.id_status_factura
          where f.serie = p_serie_factura
         for update of f.id_factura;
      exception
         when no_data_found then
            raise_application_error(
               -20001,
               'Factura inexistenta.'
            );
      end;

      if v_status_factura not in ( 'Trimisa',
                                   'Partial' ) then
         raise_application_error(
            -20002,
            'Status factura invalid.'
         );
      end if;

   --cauta metoda plata
      begin
         select id_metoda_plata
           into v_id_metoda
           from metoda_plata
          where denumire_metoda_plata = p_metoda;
      exception
         when no_data_found then
            raise_application_error(
               -20003,
               'Metoda de plata inexistenta.'
            );
      end;

   --cauta status plata
      begin
         select id_status_plata
           into v_id_status
           from status_plata
          where denumire_status_plata = p_status_plata;
      exception
         when no_data_found then
            raise_application_error(
               -20004,
               'Status plata invalid.'
            );
      end;

      if p_status_plata = 'Rambursata' then
         raise_application_error(
            -20008,
            'O plata noua nu poate avea statusul Rambursata.'
         );
      end if;
      insert into plata (
         id_factura,
         data_plata,
         suma,
         id_metoda_plata,
         referinta_tranzactie,
         id_status_plata,
         observatii
      ) values
         ( v_id_factura,
           systimestamp,
           p_suma,
           v_id_metoda,
           p_referinta,
           v_id_status,
           p_observatii );
   end inregistreaza_plata;

  --update status plata - triggerii vor recalcula factura
   procedure schimba_status_plata (
      p_id_plata     in plata.id_plata%type,
      p_status_plata in status_plata.denumire_status_plata%type
   ) is
      v_id_status_nou status_plata.id_status_plata%type;
      v_status_curent status_plata.denumire_status_plata%type;
   begin
      begin
  --verifica status curent
         select sp.denumire_status_plata
           into v_status_curent
           from plata p
           join status_plata sp
         on sp.id_status_plata = p.id_status_plata
          where p.id_plata = p_id_plata
         for update of p.id_plata;
      exception
         when no_data_found then
            raise_application_error(
               -20005,
               'Plata inexistenta.'
            );
      end;
      begin
         select id_status_plata
           into v_id_status_nou
           from status_plata
          where denumire_status_plata = p_status_plata;
      exception
         when no_data_found then
            raise_application_error(
               -20004,
               'Status plata invalid.'
            );
      end;

      if v_status_curent = p_status_plata then
         return;
      end if;

  --blocheaza daca statusul este final
      if v_status_curent in ( 'Esuata',
                              'Rambursata' ) then
         raise_application_error(
            -20006,
            'Plata se afla intr-un status final.'
         );
      end if;

      if not ( (
         v_status_curent = 'Initiata'
         and p_status_plata in ( 'In asteptare',
                                 'Confirmata',
                                 'Esuata' )
      )
      or (
         v_status_curent = 'In asteptare'
         and p_status_plata in ( 'Confirmata',
                                 'Esuata' )
      )
      or (
         v_status_curent = 'Confirmata'
         and p_status_plata = 'Rambursata'
      ) ) then
         raise_application_error(
            -20008,
            'Tranzitie de status nepermisa.'
         );
      end if;

      update plata
         set
         id_status_plata = v_id_status_nou
       where id_plata = p_id_plata;

      if sql%rowcount = 0 then
         raise_application_error(
            -20005,
            'Plata inexistenta.'
         );
      end if;
   end schimba_status_plata;
end pkg_billing;
/