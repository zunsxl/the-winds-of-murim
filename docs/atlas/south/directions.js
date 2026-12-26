"use strict";
const cards = [...document.querySelectorAll("article")];
const result = document.getElementById("pick-result");
const dialog = document.querySelector("dialog"), full = dialog.querySelector("img");
const title = document.getElementById("art-title");
const local = window.top===window.self && /^(file|https?):$/.test(location.protocol);
if (local && /\/south\/directions\.html$/i.test(location.pathname)) {
    for (const link of document.querySelectorAll("[data-href]")) {
        link.href = link.dataset.href;
        link.hidden = false;
    }
}
const nameOf = card => card.id+" · "+card.querySelector("h2").textContent;
function choose(selected) {
    for (const card of cards) {
        const button = card.querySelector("[data-pick]"), on = selected===card;
        button.setAttribute("aria-pressed", String(on));
        button.textContent = (on?"✓ Reviewing ":"Review ")+card.id;
        card.classList.toggle("chosen",on);
    }
    result.textContent = selected ? "Reviewing "+nameOf(selected)+". The published direction remains A · The Hollow Sun." :
        "Select a painting to enlarge it. The published direction is A · The Hollow Sun.";
}
let current = 0;
function show(index) {
    current = (index+cards.length)%cards.length;
    const card = cards[current], image = card.querySelector("img");
    full.src = image.src;
    full.alt = image.alt;
    title.textContent = nameOf(card);
    if (!dialog.open) dialog.showModal();
}
for (const [i,card] of cards.entries()) {
    const button = card.querySelector("[data-pick]");
    button.hidden = false;
    button.onclick = () => {
        const selected = card.classList.contains("chosen") ? null : card;
        choose(selected);
        if (local) history.replaceState(null,"",location.href.split("#")[0]+(selected?"#"+selected.id:""));
    };
    const zoom = card.querySelector(".art button");
    zoom.hidden = false;
    zoom.onclick = () => show(i);
}
dialog.querySelector(".prev").onclick = () => show(current-1);
dialog.querySelector(".next").onclick = () => show(current+1);
dialog.querySelector(".close").onclick = () => dialog.close();
dialog.onkeydown = e => {
    if (e.key==="ArrowLeft") show(current-1);
    if (e.key==="ArrowRight") show(current+1);
};
result.hidden = false;
document.documentElement.classList.add("enhanced");
choose(cards.find(card=>"#"+card.id===location.hash) || document.querySelector(".published"));
