// Păstrează câmpurile completate atunci când Oracle refuză salvarea.
for (const form of document.querySelectorAll("form[data-salvare]")) {
    form.addEventListener("submit", async event => {
        event.preventDefault();
        if (form.dataset.ocupat) return;
        form.dataset.ocupat = "1";
        form.querySelector(".msg")?.remove();
        const buton = form.querySelector("button[type=submit]");
        buton.disabled = true;
        try {
            const raspuns = await fetch(form.action, {
                method: "POST", body: new FormData(form), headers: {Accept: "application/json"}
            });
            const rezultat = await raspuns.json();
            if (raspuns.ok && rezultat.destinatie) {
                window.location.assign(rezultat.destinatie);
                return;
            }
            throw new Error(rezultat.eroare || "");
        } catch (eroare) {
            const mesaj = document.createElement("p");
            mesaj.className = "msg error";
            mesaj.setAttribute("role", "alert");
            mesaj.textContent = eroare instanceof TypeError || eroare instanceof SyntaxError
                ? "Nu am putut verifica salvarea. Verifică lista înainte de a reîncerca."
                : eroare.message;
            form.prepend(mesaj);
            mesaj.scrollIntoView({block: "nearest"});
            delete form.dataset.ocupat;
            buton.disabled = false;
        }
    });
}

for (const input of document.querySelectorAll("input[list]")) {
    const api = input.name === "client_input" ? "/api/clienti" : "/api/locatii";
    let timer;
    input.addEventListener("input", () => {
        clearTimeout(timer);
        const q = input.value.trim();
        if (/^#\d+ - /.test(q)) return;
        timer = setTimeout(async () => {
            try {
                const r = await fetch(api + "?q=" + encodeURIComponent(q));
                if (!r.ok) return;
                const rezultate = await r.json();
                if (q !== input.value.trim()) return;
                input.list.replaceChildren(...rezultate.map(item => new Option("", item.label)));
            } catch {
                input.list.replaceChildren();
            }
        }, 220);
    });
}
