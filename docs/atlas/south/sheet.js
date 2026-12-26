"use strict";
const find=id=>document.getElementById(id);
const notes=[...document.querySelectorAll(".stop")], pins=[...document.querySelectorAll(".pin")];
const embedded=window.top!==window.self || !/^(file|https?):$/.test(location.protocol);
for (const a of document.querySelectorAll("a[data-href]")) a.setAttribute("href",a.dataset.href);
if (embedded || !/\/south\/((index|journey)\.html)?$/i.test(location.pathname))
    document.querySelectorAll(".external").forEach(a=>a.hidden=true);

const paths=find("paths"), currents=find("currents"), pick=find("pick"), labels=find("labels");
labels.hidden=false;
labels.onclick=()=>{
    const on=labels.getAttribute("aria-pressed")!=="true";
    labels.setAttribute("aria-pressed",String(on));
    labels.textContent=on?"Hide markers":"Show markers";
    for(const pin of pins) pin.hidden=!on;
};
paths.hidden=false;
pick.parentElement.hidden=false;
paths.onclick=()=>{
    const on=paths.getAttribute("aria-pressed")!=="true";
    paths.setAttribute("aria-pressed",String(on));
    paths.textContent=on?"Hide routes":"Show routes";
    currents.toggleAttribute("hidden",!on);
    document.querySelector(".legend").hidden=!on;
};
function locateSite() {
    const active=document.querySelector(".realm:not([hidden]) .site[open]");
    for (const mark of document.querySelectorAll(".locator")) mark.hidden=mark.id!==active?.dataset.location;
}
for (const site of document.querySelectorAll(".site")) site.addEventListener("toggle", locateSite);
function select(id){
    const note=notes.find(s=>s.id===id)||notes[0];
    for(const s of notes) s.hidden=s!==note;
    for(const a of pins) {
        if (a.getAttribute("href")==="#"+note.id) a.setAttribute("aria-current","location");
        else a.removeAttribute("aria-current");
    }
    pick.value=note.id;
    locateSite();
}
function show(id,scroll) {
    const target=find(id);
    if (!target || target.matches(".stop")) {
        select(id);
        if (scroll) {
            const chart=find("map"), box=chart.getBoundingClientRect();
            const small=window.matchMedia("(max-width:940px)").matches;
            if (small) find("notes").scrollIntoView({block:"nearest"});
            else if (box.top<0 || box.top>innerHeight*.4) chart.scrollIntoView({block:"start"});
        }
    } else if (scroll) target.scrollIntoView({block:"start"});
}
function go(id,scroll) {
    if (!embedded && location.hash!=="#"+id) history.pushState(null,"","#"+id);
    show(id,scroll);
}
document.addEventListener("click",e=>{
    const a=e.target.closest('a[href^="#"]');
    if (!a || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    e.preventDefault();
    go(a.getAttribute("href").slice(1),true);
});
pick.onchange=()=>go(pick.value,false);
window.addEventListener("hashchange",()=>show(location.hash.slice(1),true));
const initial=location.hash.slice(1);
select(initial);
document.documentElement.classList.add("enhanced");
// The default fragment jump would leave all the context above a small screen.
if (initial) window.addEventListener("load",()=>requestAnimationFrame(()=>{
    if (location.hash!=="#"+initial) return;
    if (find(initial)?.matches(".stop")) window.scrollTo(0,0);
    else show(initial,true);
}));
