(() => {
    const lei = new Intl.NumberFormat("ro-RO", {style: "currency", currency: "RON"});
    const tranzitii = {
        "Initiata": ["In asteptare", "Confirmata", "Esuata"],
        "In asteptare": ["Confirmata", "Esuata"],
        "Confirmata": ["Rambursata"]
    };

    function configurare(form) {
        const cauta = form.querySelector(".cauta-factura");
        const optiuni = form.querySelector(".sugestii");
        const rezumat = form.querySelector(".rezumat-factura");
        const acord = form.elements.acord_factura;
        const ref = form.elements.proiect_factura_input;
        const salveaza = form.querySelector("button[type=submit]");
        const completeaza = form.querySelector(".completeaza-sold");
        const suma = form.elements.suma;
        const status = form.elements.id_status_plata;
        let veche, curenta, timer, ultimaCerere = 0;

        function actualizeaza() {
            if (!curenta) return;
            const f = curenta;
            const aceeasi = veche && veche.id_factura === f.id_factura;
            const sold = Math.round((f.sold + (aceeasi && veche.status_den === "Confirmata" ? Number(veche.suma) : 0)) * 100) / 100;
            const confirmata = status.selectedOptions[0]?.dataset.status === "Confirmata";
            const blocata = (!aceeasi && f.status === "Platita") ||
                ((!aceeasi || confirmata) && f.status === "Anulata");
            const deEmis = !f.id_factura;
            const deTrimis = f.status === "Emisa" && (!aceeasi || confirmata);
            acord.required = deEmis || deTrimis;
            if (!acord.required) acord.checked = false;
            acord.parentElement.hidden = !acord.required;
            acord.nextElementSibling.textContent = deEmis
                ? "Creează factura pentru acest proiect și marcheaz-o „Trimisă” în baza de date la salvarea plății."
                : "Marchează factura „Trimisă” în baza de date la salvarea plății.";
            rezumat.hidden = false;
            rezumat.textContent = (f.status || "Factură nouă") + " · Total " + lei.format(f.total) +
                " · Confirmat " + lei.format(f.achitat) + " · Sold " + lei.format(f.sold);
            if (blocata) {
                rezumat.textContent += ". Alege o altă factură pentru plata nouă.";
            } else if (sold !== f.sold) {
                rezumat.textContent += " · Disponibil la editare " + lei.format(sold);
            }
            completeaza.hidden = sold <= 0 || blocata;
            completeaza.onclick = () => { suma.value = sold.toFixed(2); };
            suma.max = confirmata ? sold.toFixed(2) : "99999999.99";
            salveaza.disabled = blocata || (acord.required && !acord.checked) || !!form.dataset.ocupat;
        }

        function alege(f) {
            ultimaCerere++;
            clearTimeout(timer);
            curenta = f;
            ref.value = f.id_factura ? "#" + f.id_factura : "#P" + f.id_proiect;
            cauta.value = f.label;
            optiuni.hidden = true;
            acord.checked = false;
            actualizeaza();
        }

        function reseteaza() {
            clearTimeout(timer);
            ultimaCerere++;
            curenta = null;
            ref.value = "";
            salveaza.disabled = true;
            acord.required = acord.checked = false;
            acord.parentElement.hidden = optiuni.hidden = rezumat.hidden = completeaza.hidden = true;
        }

        async function incarca(q, exact) {
            const cerere = ++ultimaCerere;
            optiuni.hidden = false;
            optiuni.textContent = "Se caută…";
            try {
                const r = await fetch(form.dataset.api + "?q=" + encodeURIComponent(q));
                if (!r.ok) throw new Error();
                const items = await r.json();
                if (cerere !== ultimaCerere) return;
                if (exact && items.length === 1) return alege(items[0]);
                optiuni.textContent = items.length ? "" : "Nu s-a găsit nicio factură sau producție.";
                for (const f of items) {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.textContent = f.label + " · " + (f.status || "De emis") + " · Sold " + lei.format(f.sold);
                    btn.onclick = () => alege(f);
                    optiuni.append(btn);
                }
            } catch {
                if (cerere === ultimaCerere) optiuni.textContent = "Căutarea nu a reușit. Reîncearcă.";
            }
        }

        cauta.addEventListener("focus", () => {
            if (curenta) cauta.select();
            else if (!cauta.value) incarca("", false);
        });
        cauta.addEventListener("input", () => {
            reseteaza();
            const q = cauta.value.trim();
            timer = setTimeout(() => incarca(q, false), 250);
        });
        cauta.addEventListener("keydown", event => {
            if (event.key === "Escape") optiuni.hidden = true;
            if (event.key === "ArrowDown" && !optiuni.hidden) {
                event.preventDefault();
                optiuni.querySelector("button")?.focus();
            }
            if (event.key === "Enter") {
                event.preventDefault();
                if (!optiuni.hidden && optiuni.childElementCount === 1) optiuni.firstElementChild.click();
            }
        });
        acord.addEventListener("change", actualizeaza);
        status.addEventListener("change", actualizeaza);
        if (form.dataset.proiect) incarca("#P" + form.dataset.proiect, true);

        return plata => {
            form.reset();
            reseteaza();
            form.querySelector(".msg")?.remove();
            veche = plata;
            for (const cheie of ["id_plata", "suma", "data_plata", "id_metoda_plata", "id_status_plata", "observatii"]) {
                form.elements[cheie].value = plata[cheie] ?? "";
            }
            form.elements.referinta_tranzactie.value = plata.referinta ?? "";
            for (const option of status.options) {
                const urmator = option.dataset.status;
                option.disabled = urmator !== plata.status_den && !tranzitii[plata.status_den]?.includes(urmator);
            }
            cauta.value = "#" + plata.id_factura;
            incarca(cauta.value, true);
        };
    }

    configurare(document.querySelector(".card .formular-plata"));
    const modal = document.getElementById("editPlataModal");
    const editeaza = configurare(modal.querySelector("form"));
    for (const b of modal.querySelectorAll("[data-inchide]")) b.onclick = () => modal.close();
    for (const b of document.querySelectorAll("[data-plata]")) {
        b.onclick = () => {
            const plata = JSON.parse(b.dataset.plata);
            document.getElementById("titlu-plata").textContent = "Editează plata #" + plata.id_plata;
            editeaza(plata);
            modal.showModal();
        };
    }
})();
