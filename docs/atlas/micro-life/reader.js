"use strict";
const get = id => document.getElementById(id);
const pages = [...document.querySelectorAll("main > section")];
const search = get("query");
const embedded = window.top!==window.self || !/^(file|https?):$/.test(location.protocol);
const inAtlas = !embedded && /\/micro-life\/(?:index\.html)?$/i.test(location.pathname);
const stops = [...document.querySelectorAll(".stop")];
let active="places", last, deck=[];

// A script-free srcdoc can navigate the whole book away when a fragment
// resolves against its host. Enable links only once local navigation is ready.
function display(section) {
    for (const page of pages) page.hidden=page!==section;
    for (const link of document.querySelectorAll("header nav a"))
        if (link.hash==="#"+section.id || (link.hash==="#places" && section.matches(".chapter")) ||
            (link.hash==="#routes" && section.matches(".route"))) link.setAttribute("aria-current","page");
        else link.removeAttribute("aria-current");
}
function navigate(id) {
    search.value="";
    const target=get(id), valid=target?.matches(".stop, .chapter, .route, #places, #routes, #recognise");
    const start=valid ? target : get("places");
    const section=start.closest("section");
    active=start.id;
    display(section);
    if (section.id==="recognise" && !last) deal();
    if (section.matches(".chapter") && !section.querySelector("figure img")) {
        const artwork=document.querySelector('img[data-art="'+section.id+'"]');
        section.querySelector("figure").append(artwork.cloneNode());
    }
    document.querySelector(".current")?.classList.remove("current");
    if (section!==start) {
        start.classList.add("current");
        start.scrollIntoView({block:"start"});
    } else window.scrollTo(0,0);
    start.tabIndex=-1;
    start.focus({preventScroll:true});
    document.title=(start.dataset.title || start.querySelector("h1").textContent)+" · Yunchuan micro-life";
}

function normal(s) {
    return s.toLowerCase().replace(/[’']/g,"").replace(/[.\/\s-]+/g," ").trim();
}
const catalogue=[...document.querySelectorAll("[data-title]")].map(el=>{
    const parent=el.closest(".chapter");
    const name=parent && parent!==el ? parent.dataset.title+" · "+el.dataset.title : el.dataset.title;
    const fields=[...el.querySelectorAll(el.matches(".chapter") ? ".profile p,.pair p,.clock dd" : "dd,.path p,.ends a")];
    const prose=fields.map(f=>f.textContent);
    return {id:el.id,name,title:normal(el.id+" "+name),prose,index:prose.map(normal)};
});
function findNotes() {
    const key=normal(search.value);
    if (!key) {
        navigate(active);
        search.focus();
        return;
    }
    const hits = get("hits");
    hits.replaceChildren();
    const entries=[];
    for (const item of catalogue) {
        const i=item.index.findIndex(s=>s.includes(key));
        if (i<0 && !item.title.includes(key)) continue;
        const link=document.createElement("a"), title=document.createElement("b");
        title.textContent=item.name+" · "+item.id;
        link.href="#"+item.id;
        link.append(title,item.prose[Math.max(0,i)]);
        entries.push({link,rank:item.title.startsWith(key)?0:item.title.includes(key)?1:2});
    }
    for (const {link} of entries.sort((a,b)=>a.rank-b.rank)) hits.append(link);
    get("count").textContent=entries.length ? entries.length+(entries.length===1?" match":" matches") :
        "No matches. Try a stop code or a shorter word.";
    display(get("results"));
    window.scrollTo(0,0);
}

function deal() {
    // Every stop gets a turn before any repeats. Omit artwork, labels and names.
    if (!deck.length) deck=stops.slice();
    last=deck.splice(Math.floor(Math.random()*deck.length),1)[0];
    const clues=get("clues");
    clues.replaceChildren();
    get("round").textContent=(stops.length-deck.length)+" of "+stops.length;
    for(const field of ["trace","fauna","motion"]) clues.append(last.querySelector("."+field).cloneNode(true));
    get("answer").replaceChildren();
    get("people").hidden=false;
    get("reveal").hidden=false;
}
function showWork() {
    if (get("people").hidden) return;
    const clue=last.querySelector(".work").cloneNode(true);
    const text=clue.querySelector("dd");
    // Keep a visitor's origin in the full study, withhold it in the exercise.
    text.textContent=text.textContent.replace(" from Mulebell","").replace(" from Rime Peak"," from below");
    get("clues").append(clue);
    get("people").hidden=true;
}
get("people").onclick=showWork;
get("next").onclick=deal;
get("reveal").onclick=()=>{
    showWork();
    const chapter=last.closest(".chapter"), link=document.createElement("a"), title=document.createElement("h3");
    link.href="#"+last.id;
    link.textContent=chapter.dataset.title+" · "+last.dataset.title+" →";
    title.append(link);
    get("answer").append(title,chapter.querySelector(".signature").cloneNode(true),chapter.querySelector(".check div:last-child").cloneNode(true));
    get("reveal").hidden=true;
};
search.addEventListener("input",findNotes);
document.addEventListener("click",e=>{
    const link=e.target.closest('a[href^="#"]');
    if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    // A preview frame resolves hashes against its host. Switch locally in that case.
    if (embedded || link.hash===location.hash) {
        e.preventDefault();
        navigate(link.hash.slice(1));
    }
});
window.addEventListener("hashchange",()=>navigate(location.hash.slice(1)));
if (!inAtlas) document.querySelectorAll(".external").forEach(el=>el.hidden=true);
for (const a of document.querySelectorAll("a[data-href]")) a.setAttribute("href",a.dataset.href);
document.documentElement.classList.add("enhanced");
navigate(location.hash.slice(1));
