// Aria fiecărui dreptunghi este proporțională cu încasările.
// La fiecare nivel împărțim latura mai lungă între două grupe de valori.
window.deseneazaHarta = function (root, date) {
    const bani = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const scurt = new Intl.NumberFormat("ro-RO", { notation: "compact", maximumFractionDigits: 1 });
    const culori = ["#245988", "#14766e", "#624e91", "#3b7397", "#456928", "#96502b", "#875074", "#17687e"];
    function adauga(parinte, tag, clasa, text) {
        const nod = document.createElement(tag);
        nod.className = clasa;
        if (text) nod.textContent = text;
        parinte.append(nod);
        return nod;
    }

    const antet = adauga(root, "div", "antet-harta");
    const inapoi = adauga(antet, "button", "secondary", "← Toate regiunile");
    const total = adauga(antet, "strong", "total-harta");
    const selectie = adauga(antet, "select", "alege-zona");
    const harta = adauga(root, "div", "harta");
    const detalii = adauga(root, "p", "nota");
    detalii.setAttribute("role", "status");
    let regiune = null;
    let zone = [];

    function imparte(lista, x, y, w, h) {
        if (lista.length === 1) {
            const {nod, zona} = lista[0];
            Object.assign(nod.style, {left: x+"px", top: y+"px", width: w+"px", height: h+"px"});
            nod.replaceChildren();
            if (w >= 54 && h >= 28) {
                adauga(nod, "strong", "", zona.nume);
                if (w >= 85 && h >= 62) {
                    const suma = w >= 165 ? bani.format(zona.suma) : scurt.format(zona.suma);
                    adauga(nod, "span", "", suma + " lei");
                }
            }
            return;
        }
        const suma = lista.reduce((acc, r) => acc + r.zona.suma, 0);
        let k = 1, stanga = lista[0].zona.suma;
        while (k < lista.length - 1 && stanga + lista[k].zona.suma / 2 < suma / 2) {
            stanga += lista[k++].zona.suma;
        }
        const p = stanga / suma;
        if (w >= h) {
            imparte(lista.slice(0, k), x, y, w*p, h);
            imparte(lista.slice(k), x+w*p, y, w*(1-p), h);
        } else {
            imparte(lista.slice(0, k), x, y, w, h*p);
            imparte(lista.slice(k), x, y+h*p, w, h*(1-p));
        }
    }

    function redimensioneaza() {
        if (zone.length) imparte(zone, 0, 0, harta.clientWidth, harta.clientHeight);
    }

    function arata(zona) {
        const suma = regiune ? regiune.suma : date.total;
        detalii.textContent = zona.nume + " · " + bani.format(zona.suma) + " lei · " +
            bani.format(100 * zona.suma / suma) + (regiune ? "% din regiune" : "% din total");
    }

    function nivel(ales) {
        regiune = ales;
        inapoi.hidden = !ales;
        total.textContent = (ales ? ales.nume : "Total general") + " · " +
            bani.format(ales ? ales.suma : date.total) + " lei";
        const mesaj = ales ? "Alege un județ" : "Alege o regiune";
        selectie.setAttribute("aria-label", mesaj);
        selectie.replaceChildren(new Option(mesaj, ""));
        detalii.textContent = ales ? "Selectează un județ pentru a vedea ponderea în regiune."
            : "Selectează o regiune pentru a vedea încasările pe județe.";
        harta.replaceChildren();
        const lista = ales ? ales.judete : date.regiuni;
        zone = [...lista].sort((a,b) => b.suma - a.suma).map((zona, i) => {
            const nod = adauga(harta, "button", "zona");
            nod.type = "button";
            nod.style.background = zona.nume === "Necunoscut" ? "#596675" : culori[i % culori.length];
            const titlu = zona.nume + " · " + bani.format(zona.suma) + " lei";
            nod.setAttribute("aria-label", titlu);
            nod.title = titlu;
            selectie.add(new Option(zona.nume, String(i)));
            nod.onpointerenter = nod.onfocus = () => arata(zona);
            nod.onclick = () => {
                if (!regiune) {
                    nivel(zona);
                    inapoi.focus();
                } else {
                    selectie.value = String(i);
                    arata(zona);
                }
            };
            return {nod, zona};
        });
        redimensioneaza();
    }
    inapoi.onclick = () => {
        const precedent = regiune;
        nivel(null);
        zone.find(z => z.zona === precedent)?.nod.focus();
    };
    selectie.onchange = () => {
        if (selectie.value !== "") zone[Number(selectie.value)].nod.click();
    };
    nivel(null);
    new ResizeObserver(redimensioneaza).observe(harta);
};
