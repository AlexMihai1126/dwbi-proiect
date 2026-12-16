# Studio Media · M3

Aplicația pornește de la [interfața OLTP realizată de Răzvan Caruntu](https://github.com/CaruntuRazvan/studio-media-app/tree/4ecf8ed6cdd61ec3ca64484be0f2079e51380db9). Codul aplicației este inclus integral în acest director.

## Pornire locală

Folosește o bază Oracle în care schemele OLTP și DW sunt deja încărcate. Aplicația folosește `PKG_BILLING` din OLTP și [`PKG_ETL`](../dw/04_pkg_etl.sql) din DW. Utilizatorul DW trebuie să poată citi tabelele OLTP. Dacă baza este deja configurată, nu relua scripturile de creare a utilizatorilor.

Din directorul `studio-media-app`, în PowerShell, creează un mediu Python și instalează dependențele.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Creează aici un fișier local `.env`. Completează parolele celor două scheme și adaptează conexiunea la instanța ta Oracle. Dacă schemele sunt pe servicii diferite, adaugă și `DW_DSN`. În lipsa lui, aplicația folosește `OLTP_DSN` pentru ambele scheme.

```dotenv
OLTP_DSN=localhost:1521/FREEPDB1
OLTP_USER=OLTP_ADMIN
OLTP_PASSWORD=
DW_USER=DW_ADMIN
DW_PASSWORD=
```

Poți seta și `SECRET_KEY` în același fișier. În lipsa ei, aplicația generează o cheie de sesiune la fiecare pornire. Fișierul `.env` este exclus din Git.

```powershell
.\.venv\Scripts\python.exe -m flask --app app run
```

Deschide [aplicația locală](http://127.0.0.1:5000/).

## De la client la rapoarte

1. **M3.1** · Adaugă un client și alege un pachet activ la crearea producției media. Din dreptul proiectului deschide „Servicii și factură”. Adaugă serviciile suplimentare, verifică totalul și emite factura. În „Încasări & Plăți” poți înregistra una sau mai multe tranșe. Doar plățile confirmate intră în încasări.
2. **M3.2** · În „Propagare în DW”, verifică plata după ID. La confirmare, `PKG_ETL.PROPAGA_MODIFICARI` sincronizează **toate diferențele** dintre OLTP și DW. ID-ul ales servește la verificarea înregistrării. Calendarul inițial începe la 1 ianuarie 2020, iar procedura îl extinde numai spre viitor.
3. **M3.3** · Deschide sau reîncarcă „Rapoarte DW” și selectează anul plății. Cele cinci grafice folosesc [cererile M2.10](../rapoarte/rapoarte_dw.sql) adaptate pentru filtrele din interfață. Poți consulta și tabelul de sub fiecare grafic.

## Pachete, servicii și facturi

Pentru ca toate rapoartele să includă aceleași plăți, aplicația acceptă date de plată începând cu 1 ianuarie 2020, prima zi din `DIM_TIMP`. La importurile directe în Oracle, verifică separat această limită.

- În „Pachete” și „Servicii suplimentare” poți adăuga, căuta, edita și șterge înregistrări. Dacă sunt deja folosite, le poți dezactiva pentru a le exclude din selecțiile noi.
- În „Facturi” caută după număr sau serie, ori deschide un proiect după ID. Fiecare serviciu apare o singură dată pe proiect. Modifică numărul de unități și prețul aplicat, apoi apasă „Salvează”. Un preț lăsat liber la adăugare preia tariful curent din catalog.
- Totalul este prețul pachetului plus suma produselor dintre cantități și prețurile aplicate. Odată emisă factura, totalul rămâne fix, iar pachetul și serviciile proiectului sunt blocate. Se poate emite o singură factură pe proiect, inclusiv din formularul primei plăți.
- Pentru o factură fără plăți poți modifica seria și datele, marca factura drept trimisă, anula sau șterge factura. Marcarea drept trimisă schimbă doar starea în Oracle. O factură anulată poate fi ștearsă pentru a permite reemiterea. Facturile cu plăți se consultă împreună cu soldul și istoricul plăților.

## Teste unitare

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```
