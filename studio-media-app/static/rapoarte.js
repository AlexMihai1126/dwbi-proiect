// Totul se desenează local, din rezultatul aceleiași cereri ca tabelul.
(() => {
    const formular = document.querySelector(".rapoarte form");
    // La schimbarea raportului încărcăm filtrele specifice noii cereri.
    formular.querySelector("#raport").addEventListener("change", e => {
        const url = new URL(formular.action);
        url.searchParams.set("raport", e.target.value);
        window.location.assign(url);
    });
    const buton = formular.querySelector("button");
    formular.addEventListener("submit", () => {
        buton.disabled = true;
        buton.textContent = "Se încarcă…";
    });
    window.addEventListener("pageshow", () => {
        buton.disabled = false;
        buton.textContent = "Aplică filtrele";
    });
    const date = document.getElementById("date-raport");
    if (!date) return;

    const raport = JSON.parse(date.textContent);
    const { etichete, tip } = raport;
    const culori = ["#245988", "#10776d", "#a85810", "#75509c", "#b44158", "#45768d", "#657534"];
    const grafic = document.querySelector(".rapoarte .grafic");
    const desen = grafic.querySelector(".desen");
    const detaliu = grafic.querySelector(".detaliu");
    const format = new Intl.NumberFormat("ro-RO", { maximumFractionDigits: 2 });
    const scurt = new Intl.NumberFormat("ro-RO", { notation: "compact", maximumFractionDigits: 1 });
    const bani = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const ns = "http://www.w3.org/2000/svg";

    function adauga(parinte, tag, clasa, text) {
        const nod = document.createElement(tag);
        nod.className = clasa;
        if (text !== undefined) nod.textContent = text;
        parinte.append(nod);
        return nod;
    }

    function clasament() {
        const maxim = raport.pachete[0].total_incasari;
        const lista = adauga(desen, "ol", "clasament");
        for (const p of raport.pachete) {
            const rand = adauga(lista, "li", "pachet");
            adauga(rand, "strong", "nume", p.pozitie + ". " + p.denumire_pachet);
            const bara = adauga(rand, "div", "pista");
            adauga(bara, "div", "umplere").style.width = 100 * p.total_incasari / maxim + "%";
            const info = adauga(rand, "div", "date-pachet");
            adauga(info, "strong", "", bani.format(p.total_incasari) + " lei");
            adauga(info, "span", "", format.format(p.nr_proiecte) + " proiecte");
        }
    }

    function suprapus() {
        const ordine = ["Standard", "Bronze", "Silver", "Gold", "Platinum"];
        const grade = new Set(raport.categorii.flatMap(c => c.grade.map(r => r.grad_loialitate)));
        const nume = [...grade].sort((a,b) => ordine.indexOf(a) - ordine.indexOf(b));
        const legenda = adauga(desen, "div", "legenda");
        nume.forEach((g, i) => adauga(legenda, "span", "", g).style.setProperty("--culoare", culori[i]));
        const continut = adauga(desen, "div", "categorii");
        const info = adauga(desen, "div", "info-grad");
        info.setAttribute("role", "status");
        function selecteaza(buton, r) {
            continut.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b === buton));
            info.replaceChildren();
            adauga(info, "strong", "", r.tip_client + " · " + r.grad_loialitate);
            adauga(info, "span", "", bani.format(r.total_incasari) + " lei (" + bani.format(r.pondere_incasari_pct) + "%)");
            adauga(info, "span", "", format.format(r.nr_clienti_platitori) + " clienți plătitori");
            adauga(info, "span", "", format.format(r.nr_proiecte) + " proiecte");
            adauga(info, "span", "", bani.format(r.incasari_medii_per_client) + " lei / client");
        }
        for (const c of raport.categorii) {
            const titlu = adauga(continut, "div", "antet-grad");
            adauga(titlu, "strong", "", c.nume);
            adauga(titlu, "span", "", bani.format(c.suma) + " lei");
            const bara = adauga(continut, "div", "stiva");
            for (const r of c.grade) {
                const buton = adauga(bara, "button", "segment");
                buton.type = "button";
                const procent = bani.format(r.pondere_incasari_pct) + "%";
                buton.style.flexGrow = r.total_incasari / c.suma * 100;
                buton.style.background = culori[nume.indexOf(r.grad_loialitate)];
                buton.setAttribute("aria-label", c.nume + ", " + r.grad_loialitate + ", " + procent);
                adauga(buton, "span", "", procent);
                for (const e of ["click", "pointerenter", "focus"]) {
                    buton.addEventListener(e, () => selecteaza(buton, r));
                }
            }
        }
        continut.querySelector("button").click();
    }

    if (tip === "treemap") return window.deseneazaHarta(desen, raport);
    if (tip === "orizontal") return clasament();
    if (tip === "suprapus") return suprapus();

    let indicator = 0;
    let { serii, unitate } = raport.masuri[0];

    function element(parinte, tag, atribute, text) {
        const nod = document.createElementNS(ns, tag);
        for (const [cheie, valoare] of Object.entries(atribute)) nod.setAttribute(cheie, valoare);
        if (text !== undefined) nod.textContent = text;
        parinte.append(nod);
        return nod;
    }

    function interactiune(nod, text) {
        nod.setAttribute("tabindex", "0");
        nod.setAttribute("role", "img");
        nod.setAttribute("aria-label", text);
        function arata(e) {
            const cadru = grafic.getBoundingClientRect();
            const r = nod.getBoundingClientRect();
            const x = e.clientX ?? (r.x + r.width / 2);
            const y = e.clientY ?? (r.y + r.height / 2);
            detaliu.textContent = text;
            detaliu.hidden = false;
            const limita = cadru.width - detaliu.offsetWidth;
            const stanga = x - cadru.x;
            detaliu.style.left = Math.max(0, stanga + 12 <= limita ? stanga + 12 : stanga - detaliu.offsetWidth - 12) + "px";
            detaliu.style.top = Math.max(0, y - cadru.y - detaliu.offsetHeight - 10) + "px";
        }
        nod.addEventListener("pointermove", arata);
        nod.addEventListener("click", arata);
        nod.addEventListener("focus", arata);
        nod.addEventListener("pointerleave", () => detaliu.hidden = true);
        nod.addEventListener("blur", () => detaliu.hidden = true);
        nod.addEventListener("keydown", e => {
            if (e.key === "Escape") detaliu.hidden = true;
        });
    }

    serii.forEach((s, i) => {
        const eticheta = document.createElement("span");
        eticheta.style.setProperty("--culoare", culori[i % culori.length]);
        eticheta.textContent = s.nume;
        grafic.querySelector(".legenda").append(eticheta);
    });

    function informatii(i) {
        return [etichete[i], ...serii.map(s => {
            const valoare = s.valori[i];
            return s.nume + " · " + (valoare == null ? "—" : (unitate === "lei" || unitate === "%" ? bani : format).format(valoare) + " " + unitate);
        })].join("\n");
    }

    function deseneaza() {
        grafic.querySelectorAll("[data-masura]").forEach(b => {
            b.setAttribute("aria-pressed", Number(b.dataset.masura) === indicator);
        });
        detaliu.hidden = true;
        desen.replaceChildren();
        const mic = desen.clientWidth < 650;
        const latime = Math.max(desen.clientWidth, 62 + (tip === "linie" ? 16 : 43) * etichete.length);
        const inaltime = 290;
        const svg = element(desen, "svg", { width: latime, height: inaltime, fill: "#465c6d" });
        const stanga = mic ? 52 : 73, sus = 16, jos = inaltime - (mic ? 48 : 34);
        if (mic) svg.setAttribute("font-size", "11");
        const pas = (latime - stanga - 10) / etichete.length;
        const x = i => stanga + pas * (i + 0.5);
        const valori = serii.flatMap(s => s.valori).filter(v => v != null);
        const maxim = unitate === "%" ? 100 : Math.max(0, ...valori), minim = 0;
        const marime = Math.pow(10, Math.floor(Math.log10((maxim - minim || 1) / 4)));
        const interval = [1, 2, 2.5, 5, 10].find(v => v * marime >= (maxim - minim) / 5) * marime;
        const baza = Math.floor(minim / interval), varf = Math.ceil(maxim / interval) || (baza ? 0 : 1);
        const y = v => jos - (v / interval - baza) * (jos - sus) / (varf - baza);
        for (let i = baza; i <= varf; i++) {
            const poz = y(i * interval);
            element(svg, "line", { x1: stanga, x2: latime - 10, y1: poz, y2: poz, stroke: i ? "#e1e8ee" : "#b2c3d0" });
            element(svg, "text", { x: stanga - 10, y: poz + 4, "text-anchor": "end" }, scurt.format(i * interval) + (unitate === "%" ? "%" : ""));
        }
        serii.forEach((s, k) => {
            const culoare = culori[k % culori.length];
            const w = Math.min(58, pas * 0.72 / serii.length);
            s.valori.forEach((v, i) => {
                if (v == null) return;
                if (tip === "linie") {
                    if (i && s.valori[i - 1] != null) {
                        element(svg, "line", { x1: x(i-1), x2: x(i), y1: y(s.valori[i-1]), y2: y(v),
                            stroke: culoare, "stroke-width": 3 });
                    }
                    element(svg, "circle", { cx: x(i), cy: y(v), r: 4, fill: culoare, stroke: "#fff" });
                } else {
                    element(svg, "rect", { x: x(i) + (k - serii.length / 2) * w, y: Math.min(y(v), y(0)),
                        width: w - 2, height: Math.abs(y(v) - y(0)), fill: culoare, rx: 2 });
                }
            });
        });
        etichete.forEach((nume, i) => {
            const eticheta = element(svg, "text", { x: x(i), y: jos + 20, "text-anchor": "middle" });
            if (mic && tip === "coloane") {
                nume.split(" ").forEach((parte, j) => {
                    element(eticheta, "tspan", {x: x(i), dy: j ? 13 : 0}, parte);
                });
            } else {
                eticheta.textContent = nume;
                if (pas < 28) eticheta.setAttribute("transform", "rotate(-55 " + x(i) + " " + (jos + 20) + ")");
            }
            const zona = element(svg, "rect", { x: x(i) - pas / 2, y: 0, width: pas, height: jos, fill: "transparent" });
            interactiune(zona, informatii(i));
        });
    }

    grafic.querySelectorAll("[data-masura]").forEach(b => b.addEventListener("click", () => {
        indicator = Number(b.dataset.masura);
        ({ serii, unitate } = raport.masuri[indicator]);
        deseneaza();
    }));
    new ResizeObserver(deseneaza).observe(desen);
})();
