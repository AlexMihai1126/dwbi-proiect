from db.oracle_conn import dw_cursor
from repositories import rapoarte_repo as repo

RAPOARTE = {
    "luni": "10.1. Evoluția lunară a încasărilor",
    "metode": "10.2. Metode de plată pe tip de client",
    "geografie": "10.3. Încasări pe regiuni și județe",
    "pachete": "10.4. Top 5 pachete de servicii",
    "loialitate": "10.5. Încasări pe grade de loialitate",
}
LUNI = ("Ian", "Feb", "Mar", "Apr", "Mai", "Iun", "Iul", "Aug", "Sep", "Oct", "Nov", "Dec")
TIPURI = {"PF": "Persoane fizice", "PJ": "Persoane juridice"}


def numar(valoare, zecimale=2):
    if valoare is None:
        return "—"
    return f"{valoare:,.{zecimale}f}".translate(str.maketrans(",.", ".,"))


def lei(valoare):
    return numar(valoare) + " lei"


def perioada(an, trimestru):
    """Limita de început este inclusivă, cea de sfârșit este exclusivă."""
    if not an:
        return None, None
    if not trimestru:
        return an * 10000 + 101, (an + 1) * 10000 + 101
    inceput = an * 10000 + (3 * trimestru - 2) * 100 + 1
    sfarsit = inceput + 300 if trimestru < 4 else (an + 1) * 10000 + 101
    return inceput, sfarsit


def filtre_raport(cod, ani, regiuni):
    optiuni_an = [(a, str(a)) for a in ani]
    if cod != "pachete":
        optiuni_an.insert(1 if cod == "luni" else 0, (0, "Toți anii"))
    filtre = [("an", "An", optiuni_an)]
    if cod == "luni":
        filtre.append(("trimestru", "Trimestru", [(0, "Toate trimestrele")] +
                       [(i, f"Trimestrul {i}") for i in range(1, 5)]))
    if cod in ("luni", "metode", "loialitate"):
        filtre.append(("regiune", "Regiune", [("", "Toate regiunile")] + [(r, r) for r in regiuni]))
    return filtre


def selectie(args, filtre):
    valori = {}
    for cod, eticheta, variante in filtre:
        optiuni = {str(v): v for v, _ in variante}
        raw = args.get(cod, str(variante[0][0]))
        if raw not in optiuni:
            raise ValueError(f"Opțiune invalidă pentru „{eticheta}”.")
        valori[cod] = optiuni[raw]
    return valori


def lunar(randuri, an, trimestru, compara):
    if trimestru:
        randuri = [r for r in randuri if (r["luna"] - 1) // 3 + 1 == trimestru]
    curente = [r for r in randuri if not an or r["an"] == an]
    if not curente:
        return {}
    ani = sorted({r["an"] for r in randuri}, reverse=True)
    luni = range(3 * trimestru - 2, 3 * trimestru + 1) if trimestru else range(1, 13)
    index = {(r["an"], r["luna"]): r for r in randuri}
    masuri = []
    for camp, nume, unitate in [
        ("total_incasari", "Încasări", "lei"),
        ("nr_plati_confirmate", "Plăți confirmate", "plăți"),
    ]:
        serii = [{"nume": str(a), "valori": [index.get((a, m), {}).get(camp, 0) for m in luni]}
                 for a in ani]
        masuri.append({"nume": nume, "unitate": unitate, "serii": serii})
    total = sum(r["total_incasari"] for r in curente)
    nr = sum(r["nr_plati_confirmate"] for r in curente)
    indicatori = [(f"Încasări în {an}" if an else "Încasări totale", lei(total)),
                  ("Plăți confirmate", numar(nr, 0))]
    if compara:
        anterior = sum(r["total_incasari"] for r in randuri if r["an"] == an - 1)
        if anterior:
            indicatori.append((f"Variație față de {an - 1}", numar(100 * (total - anterior) / anterior) + "%"))
    return {
        "indicatori": indicatori,
        "grafic": {"tip": "linie", "etichete": [LUNI[m - 1] for m in luni], "masuri": masuri},
        "coloane": ["An", "Lună", "Încasări (lei)", "Plăți confirmate"],
        "tabel": [[r["an"], LUNI[r["luna"] - 1], numar(r["total_incasari"]), numar(r["nr_plati_confirmate"], 0)]
                  for r in randuri],
    }


def metode(randuri):
    metode_plata = list(dict.fromkeys(r["metoda_plata"] for r in randuri))
    index = {(r["tip_client"], r["metoda_plata"]): r for r in randuri}
    masuri = []
    for camp, nume, unitate in [
        ("nr_tranzactii", "Tranzacții", "tranzacții"),
        ("nr_confirmate", "Confirmate", "confirmate"),
        ("rata_confirmare_pct", "Rata de confirmare", "%"),
        ("total_incasari", "Încasări", "lei"),
    ]:
        serii = [{"nume": TIPURI[tip], "valori": [index.get((tip, m), {}).get(camp) for m in metode_plata]}
                 for tip in TIPURI]
        masuri.append({"nume": nume, "unitate": unitate, "serii": serii})
    nr = sum(r["nr_tranzactii"] for r in randuri)
    confirmate = sum(r["nr_confirmate"] for r in randuri)
    return {
        "indicatori": [("Tranzacții", numar(nr, 0)), ("Confirmate", numar(confirmate, 0)),
                       ("Rata de confirmare", numar(100 * confirmate / nr) + "%"),
                       ("Încasări", lei(sum(r["total_incasari"] for r in randuri)))],
        "grafic": {"tip": "coloane", "etichete": metode_plata, "masuri": masuri},
        "coloane": ["Tip client", "Metodă de plată", "Tranzacții", "Confirmate", "Rată de confirmare", "Încasări (lei)"],
        "tabel": [[r["tip_client"], r["metoda_plata"], numar(r["nr_tranzactii"], 0),
                   numar(r["nr_confirmate"], 0), numar(r["rata_confirmare_pct"]) + "%", numar(r["total_incasari"])]
                  for r in randuri],
        "nota": "Rata de confirmare se calculează din toate tranzacțiile pentru același tip de client și aceeași metodă.",
    }


def geografie(randuri):
    regiuni, tabel = {}, []
    total = 0
    for r in randuri:
        nume, nivel, suma = r["regiune"], r["nivel_agregare"], r["total_incasari"]
        if nivel == "TOTAL_GENERAL":
            total = suma or 0
            tabel.append(["Total general", "—", numar(total)])
            continue
        zona = regiuni.setdefault(nume, {"nume": nume, "judete": []})
        if nivel == "REGIUNE":
            zona["suma"] = suma
            tabel.append([nume, "Subtotal regiune", numar(suma)])
        else:
            zona["judete"].append({"nume": r["judet"], "suma": suma})
            tabel.append([nume, r["judet"], numar(suma)])
    if not regiuni:
        return {}
    return {
        "grafic": {"tip": "treemap", "regiuni": list(regiuni.values()), "total": total},
        "coloane": ["Regiune", "Județ", "Încasări (lei)"], "tabel": tabel,
        "nota": "Categoria „Necunoscut” include proiectele fără locație asociată.",
    }


def pachete(randuri):
    return {
        "grafic": {"tip": "orizontal", "pachete": randuri},
        "coloane": ["An", "Poziție", "Pachet", "Încasări (lei)", "Proiecte distincte"],
        "tabel": [[r["an"], r["pozitie"], r["denumire_pachet"], numar(r["total_incasari"]),
                   numar(r["nr_proiecte"], 0)] for r in randuri],
        "nota": "Un proiect se numără o singură dată, chiar dacă are mai multe plăți confirmate în acel an.",
    }


def loialitate(randuri):
    categorii = []
    for tip, denumire in TIPURI.items():
        grade = [r for r in randuri if r["tip_client"] == tip]
        if grade:
            categorii.append({"nume": denumire, "grade": grade,
                              "suma": sum(r["total_incasari"] for r in grade)})
    nr = sum(r["nr_clienti_platitori"] for r in randuri)
    total = sum(r["total_incasari"] for r in randuri)
    return {
        "indicatori": [("Încasări", lei(total)), ("Clienți plătitori", numar(nr, 0)),
                       ("Media per client plătitor", lei(total / nr))],
        "grafic": {"tip": "suprapus", "categorii": categorii},
        "coloane": ["Tip client", "Grad", "Clienți plătitori", "Proiecte distincte", "Încasări (lei)",
                    "Media per client (lei)", "Pondere în categorie"],
        "tabel": [[r["tip_client"], r["grad_loialitate"], numar(r["nr_clienti_platitori"], 0),
                   numar(r["nr_proiecte"], 0), numar(r["total_incasari"]),
                   numar(r["incasari_medii_per_client"]), numar(r["pondere_incasari_pct"]) + "%"]
                  for r in randuri],
        "nota": "Fiecare bară reprezintă 100% din încasările categoriei. Gradul de loialitate este cel curent.",
    }


def raport(args):
    cod = args.get("raport", "luni")
    if cod not in RAPOARTE:
        raise ValueError("Opțiune invalidă pentru „Raport”.")
    with dw_cursor() as cur:
        ani, regiuni = repo.optiuni(cur)
        if not ani:
            raise ValueError("Depozitul nu conține plăți. Verifică încărcarea datelor.")
        filtre = filtre_raport(cod, ani, regiuni)
        ales = selectie(args, filtre)
        an, trim, regiune = ales["an"], ales.get("trimestru", 0), ales.get("regiune", "")
        compara = cod == "luni" and an - 1 in ani
        randuri = repo.randuri(cur, cod, *perioada(an, trim), regiune, compara)

    date = {}
    if randuri:
        if cod == "luni":
            date = lunar(randuri, an, trim, compara)
        else:
            afisare = {"metode": metode, "geografie": geografie, "pachete": pachete, "loialitate": loialitate}
            date = afisare[cod](randuri)
    context = [str(an) if an else "Toți anii"]
    if trim:
        context.append(f"Trimestrul {trim}")
    if "regiune" in ales:
        context.append(regiune or "Toate regiunile")
    context.append("Încasări din plăți confirmate" if cod == "metode" else "Plăți confirmate")
    return {
        "selectie": {"raport": cod, **ales}, "filtre": filtre, "titlu": RAPOARTE[cod],
        "context": " · ".join(context), **date,
    }
