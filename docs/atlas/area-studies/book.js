"use strict";

const ids = Object.keys(legend).filter(id=>Object.hasOwn(themes,id));
const letters = "ABC";
const titleFor = id => legend[id][0];
const letter = (id, key) => themes[id].opts[letters.indexOf(key)];
const url = id => "plates/" + id.toLowerCase() + ".png";
const volume = document.querySelector("#volume");
const dialog = document.querySelector("#lightbox");
const storeKey = "yunchuan-visual-studies-v1";
const choices = {};
let persistent = true;

// Choices belong to this reader. Keep the proposed art direction separate.
try {
    const saved = JSON.parse(localStorage.getItem(storeKey) || "{}");
    for (const id of ids) if (/^[ABC]$/.test(saved?.[id])) choices[id] = saved[id];
} catch { persistent = false; }

function save() {
    try {
        localStorage.setItem(storeKey, JSON.stringify(choices));
        persistent = true;
    } catch { persistent = false; }
    refresh();
}

const num = n => String(n).padStart(2, "0");
function refresh() {
    const n = Object.keys(choices).length;
    document.querySelector("#review").textContent = "My choices · " + n + "/" + ids.length;
    for (const btn of document.querySelectorAll("[data-pick]")) {
        const [id, key] = btn.dataset.pick.split("/");
        const chosen = choices[id] === key;
        btn.setAttribute("aria-pressed", String(chosen));
        btn.textContent = chosen ? "✓ Chosen " + key : "Choose " + key;
        btn.setAttribute("aria-label", (chosen ? "Remove " : "Choose ") + key + " · " + letter(id,key).title);
    }
    const status = document.querySelector("#status");
    if (status) status.textContent = (persistent ? "Saved in this browser. " : "Saved for this session only. ") +
        (n ? n + " of " + ids.length + " chosen." : "No choices yet.");
}

function picture(id, i, lazy=false) {
    const opt = themes[id].opts[i];
    return '<span class="frame" style="--row:'+i+'"><img src="'+url(id)+'" '+
        (lazy?'loading="lazy" ':'')+'alt="'+opt.visual.replaceAll('"',"&quot;")+'"></span>';
}

function picker(id, key) {
    return '<button data-pick="'+id+'/'+key+'">Choose '+key+'</button>';
}

function enlarge(id, i) {
    const opt = themes[id].opts[i];
    document.querySelector("#light-title").textContent = titleFor(id) + " · " + opt.title;
    document.querySelector("#large").innerHTML = picture(id,i);
    document.querySelector("#switches").innerHTML = '<div class="switcher">'+
        themes[id].opts.map((o,j)=>'<button data-zoom="'+id+'/'+j+'" aria-pressed="'+(i===j)+
            '" aria-label="View '+o.title+'">'+letters[j]+'</button>').join("")+'</div>'+
        '<a href="'+url(id)+'">Full plate ↗</a>'+picker(id,letters[i]);
    refresh();
    if (!dialog.open) dialog.showModal();
    else dialog.querySelector('[data-zoom][aria-pressed="true"]').focus();
}

function chooser(id, field='destination') {
    const i = ids.indexOf(id);
    const adjacent = step => ids[(i + step + ids.length)%ids.length];
    return '<div class="strip"><label for="'+field+'" class="eyebrow">Study '+num(i+1)+' / '+ids.length+'</label>'+
        '<select class="dest-select" id="'+field+'">'+ids.map(k=>'<option value="'+k+'"'+(k===id?' selected':'')+'>'+titleFor(k)+'</option>').join("")+'</select>'+
        '<a href="#'+adjacent(-1)+'" aria-label="Previous destination">←</a>'+
        '<a href="#'+adjacent(1)+'" aria-label="Next destination">→</a></div>';
}

function card(id, opt, i) {
    const key = letters[i];
    return '<article><button class="picture" data-zoom="'+id+'/'+i+'" aria-label="Enlarge '+opt.title+'">'+picture(id,i)+'</button>'+
        '<div class="opt-head"><span>'+key+'</span><h2>'+opt.title+'</h2></div>'+
        '<a class="station-ref" href="../index.html#'+id+'/'+opt.site+'">'+opt.site+' · '+places[id].sites[opt.site][3]+' ↗</a>'+
        '<div class="swatches">'+opt.colors.split(" ").map(color=>
            '<span><i style="background:#'+color+'"></i>#'+color.toUpperCase()+'</span>').join("")+'</div>'+
        '<p>'+opt.art+'</p><p class="check"><b>Check</b> '+opt.trade+'</p>'+
        '<div class="choose">'+picker(id,key)+'</div></article>';
}

function stationInfo(id, site) {
    const p = places[id];
    return '<section class="regional"><div><span class="eyebrow">Local studies</span><h2>On the ground</h2>'+
        '<p>Keep these details across all three directions. Select a stop to see its position on the plan.</p>'+
        '<a href="../index.html#'+id+'">Open measured plan ↗</a></div><div>'+
        ['D','H'].map(prefix=>'<h3>'+(prefix==="D"?"Centre":"Surroundings")+'</h3>'+
            Object.entries(p.sites).filter(([k])=>k[0]===prefix).map(([k,s])=>
                '<div class="cue'+(k===site?' targeted':'')+'" id="stop-'+k+'"><a href="../index.html#'+id+'/'+k+'"><b>'+k+
                '</b> '+s[3]+' ↗</a><p>'+siteNotes[id][k]+'</p></div>').join("")).join("")+'</div></section>';
}

function routeInfo(id) {
    const segments = routes.filter(([a,b])=>[a,b].some(k=>k.startsWith(id+".")));
    return '<section class="regional"><div><span class="eyebrow">Regional studies</span><h2>Between places</h2>'+
        '<p>Follow each stretch in either direction. The two stops share a single treatment.</p></div><div>'+
        segments.map(([a,b,mode,name])=>{
            const [start,end] = a.startsWith(id+".")?[a,b]:[b,a];
            const [remote,k] = end.split(".");
            const next = ids.includes(remote) ? "#"+remote+"/"+k : "../index.html#"+remote+"/"+k;
            return '<div class="crossing"><span class="eyebrow">'+modes[mode]+' · '+start+' ↔ '+end+'</span>'+
                '<h3>'+name+'</h3><p>'+routeNotes[a+"-"+b]+'</p>'+
                '<a href="'+next+'">Continue to '+titleFor(remote)+' →</a></div>';
        }).join("")+'</div></section>';
}

function comparison(id, site) {
    const t = themes[id];
    return '<div class="study-row intro"><div><span class="eyebrow">'+legend[id][1]+' · '+places[id].region+
        '</span><h1>'+titleFor(id)+'</h1></div>'+chooser(id)+'</div>'+
        '<div class="study-row lead"><p>'+t.keep+'</p><a href="../index.html#'+id+'">Measured plan ↗</a></div>'+
        '<div class="columns">'+t.opts.map((opt,i)=>card(id,opt,i)).join("")+'</div>'+
        '<div class="recommend"><div><span class="eyebrow">Suggested direction</span><h3>'+t.pick+' · '+letter(id,t.pick).title+'</h3></div>'+
        '<p>'+t.why+'</p><div><a href="#review">Review choices →</a><small id="status" role="status"></small></div></div>'+
        stationInfo(id,site)+routeInfo(id)+'<div class="end">'+chooser(id,"next-destination")+'</div>';
}

function gallery() {
    return '<div class="intro"><span class="eyebrow">'+ids.length+' destinations · '+ids.length*3+' directions</span>'+
        '<h1>Visual index</h1><p>Each picture shows a suggested starting point. Open a destination to compare the three options side by side.</p></div>'+
        '<div class="gallery">'+ids.map((id,i)=>{
            const t = themes[id];
            return '<a href="#'+id+'">'+picture(id,letters.indexOf(t.pick),true)+
                '<span class="eyebrow">'+num(i+1)+' · '+legend[id][1]+'</span><h3>'+titleFor(id)+'</h3>'+
                '<span>'+t.pick+' · '+letter(id,t.pick).title+'</span></a>';
        }).join("")+'</div>';
}

function review() {
    return '<div class="study-row intro"><div><span class="eyebrow">Personal selection</span><h1>My choices</h1></div>'+
        '<button id="download">Download choices · Markdown</button></div>'+
        '<p>Follow a name to compare all three directions. Choose a letter here to update the list. Choose it again to clear it.</p>'+
        '<p id="status" role="status"></p><div class="choices">'+ids.map(id=>
            '<div class="choice"><a href="#'+id+'">'+titleFor(id)+' ↗</a>'+themes[id].opts.map((o,i)=>
            '<button data-review="'+id+'/'+letters[i]+'" aria-pressed="'+(choices[id]===letters[i])+'">'+
            '<strong>'+letters[i]+'</strong> '+o.title+'</button>').join("")+'</div>').join("")+'</div>';
}

function download() {
    const rows = ids.map(id=>{
        const k = choices[id], t = themes[id];
        const heading = "## "+id+" · "+titleFor(id);
        if (!k) return heading+"\n\nOpen";
        const o = letter(id,k);
        return [heading+" · "+k+" · "+o.title,t.keep,o.site+" · "+places[id].sites[o.site][3]+" · "+
            o.colors.split(" ").map(c=>"#"+c.toUpperCase()).join(" "),o.art,"**Check** "+o.trade].join("\n\n");
    });
    const body = "# Yunchuan · Visual choices\n\n"+Object.keys(choices).length+" of "+ids.length+
        " selected for discussion. Open destinations have no selection.\n\n"+rows.join("\n\n")+"\n";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body],{type:"text/markdown;charset=utf-8"}));
    a.download = "Yunchuan-visual-choices.md";
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}

function openPage() {
    if (dialog.open) dialog.close();
    const [page,site] = location.hash.slice(1).split("/");
    const id = ids.includes(page)?page:ids[0];
    const index = !ids.includes(page) && page!=="review", list = page==="review";
    volume.innerHTML = index ? gallery() : list ? review() : comparison(id,site);
    document.title = (index?"Visual index":list?"My choices":titleFor(id))+" · Yunchuan visual studies";
    for (const [key,target] of [["gallery",index],["review",list]]) {
        const el = document.getElementById(key);
        if (target) el.setAttribute("aria-current","page");
        else el.removeAttribute("aria-current");
    }
    refresh();
    const row = document.querySelector(".targeted");
    if (row) row.scrollIntoView({block:"center"});
    else window.scrollTo(0,0);
}

document.addEventListener("change",e=>{
    if (e.target.matches(".dest-select")) location.hash = e.target.value;
});
document.addEventListener("click",e=>{
    const btn = e.target.closest("button");
    if (!btn) return;
    const {zoom,pick,review:toggle} = btn.dataset;
    if (zoom) {
        const [id,i] = zoom.split("/");
        enlarge(id, Number(i));
    } else if (pick || toggle) {
        const [id,key] = (pick || toggle).split("/");
        if (choices[id]===key) delete choices[id];
        else choices[id] = key;
        save();
        if (toggle) for (const b of btn.parentNode.querySelectorAll("button")) {
            b.setAttribute("aria-pressed",b.dataset.review===id+"/"+choices[id]?"true":"false");
        }
    } else if (btn.id==="close") dialog.close();
    else if (btn.id==="download") download();
});
window.addEventListener("hashchange",openPage);
openPage();
