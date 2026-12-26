"use strict";

const ids = Object.keys(legend).filter(id=>themes[id]);
const letters = "ABC";
const titleFor = id => legend[id][0];
const letter = (id, key) => themes[id].opts[letters.indexOf(key)];
const url = id => "plates/" + id.toLowerCase() + ".png";
const volume = document.querySelector("#volume");
// The published copy also works as a single file, including in a sandboxed frame.
const previews = new Map(Array.from(volume.querySelectorAll("img[data-plate]"), img=>[img.dataset.plate, img.src]));
const embedded = window.self !== window.top || !/^(file|https?):$/.test(location.protocol);
const inAtlas = !embedded && /\/area-studies\/(?:index\.html|book\.html)?$/i.test(location.pathname);
const lifeUrl = "../micro-life/index.html";
const dialog = document.querySelector("#lightbox");
const storeKey = "yunchuan-visual-studies-v1";
const selected = Object.fromEntries(ids.map(id=>[id,themes[id].pick]));
const choices = {...selected};
const matchesAtlas = () => ids.every(id=>choices[id]===selected[id]);
let persistent = true;

// New readers start with the atlas. Respect an existing draft, including cleared rows.
try {
    const saved = JSON.parse(localStorage.getItem(storeKey));
    if (saved && typeof saved==="object" && !Array.isArray(saved)) {
        for (const id of ids) {
            if (typeof saved[id]==="string" && /^[ABC]$/.test(saved[id])) choices[id] = saved[id];
            else if (!(id in saved)) delete choices[id];
        }
    }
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
    for (const btn of document.querySelectorAll("[data-review]")) {
        const [id,key] = btn.dataset.review.split("/");
        btn.setAttribute("aria-pressed",String(choices[id]===key));
    }
    const status = document.querySelector("#status"), same = matchesAtlas();
    if (status) status.textContent = same ? "Matches all "+ids.length+" atlas selections." :
        (persistent ? "Draft saved in this browser. " : "Draft saved for this session only. ")+n+" of "+ids.length+" chosen.";
    const restore = document.querySelector("#use-atlas");
    if (restore) restore.hidden = same;
    const summary = document.querySelector("#selection-text");
    if (summary) summary.value = ids.filter(id=>choices[id]).map(id=>
        titleFor(id)+" · "+choices[id]+" · "+letter(id,choices[id]).title).join("\n");
}

// Git LFS may not have fetched the full-size plates yet. Keep comparisons usable.
const missing = new Set();
document.addEventListener("error", e=>{
    const img = e.target, id = img.dataset?.original;
    if (!id || !previews.has(id)) return;
    missing.add(id);
    delete img.dataset.original;
    img.src = previews.get(id);
    dialog.querySelector('[data-full="'+id+'"]')?.remove();
}, true);

function picture(id, i, lazy=false) {
    const opt = themes[id].opts[i];
    const original = !previews.has(id) || (inAtlas && !missing.has(id));
    return '<span class="frame" style="--row:'+i+'"><img '+
        (original?'data-original="'+id+'" src="'+url(id)+'" ':'src="'+previews.get(id)+'" ')+
        (lazy?'loading="lazy" ':'')+'alt="'+opt.visual.replace(/"/g,"&quot;")+'"></span>';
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
        (inAtlas && !missing.has(id)?'<a data-full="'+id+'" href="'+url(id)+'">Full plate ↗</a>':'')+picker(id,letters[i]);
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
    const badge = key===selected[id]?'<span class="atlas-pick">Atlas selection</span>':'';
    return '<article><button class="picture" data-zoom="'+id+'/'+i+'" aria-label="Enlarge '+opt.title+'">'+picture(id,i)+badge+'</button>'+
        '<div class="opt-head"><span>'+key+'</span><h2>'+opt.title+'</h2></div>'+
        '<a class="station-ref" href="../index.html#'+id+'/'+opt.site+'">'+opt.site+' · '+places[id].sites[opt.site][3]+' ↗</a>'+
        '<div class="swatches">'+opt.colors.split(" ").map(color=>
            '<span><i style="background:#'+color+'"></i>#'+color.toUpperCase()+'</span>').join("")+'</div>'+
        '<p>'+opt.art+'</p><p class="check"><b>Check</b> '+opt.trade+'</p>'+
        '<div class="choose">'+picker(id,key)+'</div></article>';
}

function lifeLink(key, name) {
    if (!inAtlas) return "";
    return '<a class="life-link" href="'+lifeUrl+'#'+key+'" aria-label="Micro-life · '+name+'">Micro-life ↗</a>';
}

function stationInfo(id, site) {
    const p = places[id];
    return '<section class="regional"><div><span class="eyebrow">Local studies</span><h2>On the ground</h2>'+
        '<p>Start at '+places[id].sites[letter(id,selected[id]).site][3]+'.'+(inAtlas?' Select a stop to see its position on the plan.':'')+'</p>'+
        '<a href="../index.html#'+id+'">Open measured plan ↗</a></div><div>'+
        ['D','H'].map(prefix=>'<h3>'+(prefix==="D"?"Centre":"Surroundings")+'</h3>'+
            Object.entries(p.sites).filter(([k])=>k[0]===prefix).map(([k,s])=>
                '<div class="cue'+(k===site?' targeted':'')+'" id="stop-'+k+'"><div><a href="../index.html#'+id+'/'+k+'"><b>'+k+
                '</b> '+s[3]+' ↗</a>'+lifeLink(id+"."+k,s[3])+'</div><p>'+siteNotes[id][k]+'</p></div>').join("")).join("")+'</div></section>';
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
                '<div class="crossing-links"><a href="'+next+'">Continue to '+titleFor(remote)+' →</a>'+
                lifeLink(a+"-"+b,name)+'</div></div>';
        }).join("")+'</div></section>';
}

function comparison(id, site) {
    const t = themes[id];
    return '<div class="study-row intro"><div><span class="eyebrow">'+legend[id][1]+' · '+places[id].region+
        '</span><h1>'+titleFor(id)+'</h1></div>'+chooser(id)+'</div>'+
        '<div class="study-row lead"><p>'+t.keep+'</p><a href="../index.html#'+id+'">Measured plan ↗</a></div>'+
        '<div class="columns">'+t.opts.map((opt,i)=>card(id,opt,i)).join("")+'</div>'+
        '<div class="recommend"><div><span class="eyebrow">Selected direction</span><h3>'+t.pick+' · '+letter(id,t.pick).title+'</h3></div>'+
        '<p>'+t.why+'</p><div><a href="#review">Review choices →</a><small id="status" role="status"></small></div></div>'+
        stationInfo(id,site)+routeInfo(id)+'<div class="end">'+chooser(id,"next-destination")+'</div>';
}

function gallery() {
    return '<div class="intro"><span class="eyebrow">'+ids.length+' destinations · '+ids.length*3+' studies</span>'+
        '<h1>Selected directions</h1><p>Each picture shows the atlas selection. Open a destination to compare the alternatives and explore the surrounding area.</p></div>'+
        '<div class="gallery">'+ids.map((id,i)=>{
            const t = themes[id];
            return '<a href="#'+id+'">'+picture(id,letters.indexOf(t.pick),true)+
                '<span class="eyebrow">'+num(i+1)+' · '+legend[id][1]+'</span><h3>'+titleFor(id)+'</h3>'+
                '<span>'+t.pick+' · '+letter(id,t.pick).title+'</span></a>';
        }).join("")+'</div>';
}

function review() {
    return '<div class="study-row intro"><div><span class="eyebrow">Personal selection</span><h1>My choices</h1></div>'+
        (embedded?'':'<button id="download">Download choices · Markdown</button>')+'</div>'+
        '<p>Open a destination to compare the artwork. Choose a letter to try an alternative or choose it again to clear it. Edits affect only your copy.</p>'+
        '<div class="study-row"><p id="status" role="status"></p><button id="use-atlas">Reset to atlas selections</button></div>'+
        (embedded?'<label for="selection-text">Copy your choices before closing this view.</label>'+
            '<textarea id="selection-text" readonly rows="4" placeholder="Choose a direction below."></textarea>':'')+
        '<div class="choices">'+ids.map(id=>
            '<div class="choice"><a href="#'+id+'">'+titleFor(id)+' ↗<small class="eyebrow">Atlas · '+selected[id]+'</small></a>'+themes[id].opts.map((o,i)=>
            '<button data-review="'+id+'/'+letters[i]+'">'+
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
    const body = "# Yunchuan · "+(matchesAtlas()?"Selected visual directions":"Personal draft")+"\n\n"+
        Object.keys(choices).length+" of "+ids.length+" selected.\n\n"+rows.join("\n\n")+"\n";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body],{type:"text/markdown;charset=utf-8"}));
    a.download = "Yunchuan-visual-choices.md";
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}

function openPage(fragment=location.hash) {
    if (dialog.open) dialog.close();
    const [page,site] = fragment.slice(1).split("/");
    const id = ids.includes(page)?page:ids[0];
    const index = !ids.includes(page) && page!=="review", list = page==="review";
    volume.innerHTML = index ? gallery() : list ? review() : comparison(id,site);
    if (inAtlas) {
        const life = document.querySelector("#life");
        life.href = lifeUrl+(index || list ? "" : "#"+id);
        life.hidden = false;
    } else {
        // A standalone reader has no neighbouring plans, print edition or guide.
        for (const link of document.querySelectorAll('a[href]:not([href^="#"])')) {
            if (link.matches(".brand,.station-ref,.cue a")) {
                link.removeAttribute("href");
                if (!link.matches(".brand")) link.lastChild.textContent = link.lastChild.textContent.replace(" ↗","");
            } else link.hidden = true;
        }
        document.querySelector("footer div").hidden = true;
    }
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
    if (!e.target.matches(".dest-select")) return;
    if (embedded) openPage("#"+e.target.value);
    else location.hash = e.target.value;
});
document.addEventListener("click",e=>{
    // A srcdoc document can resolve fragment links against its parent.
    const link = e.target.closest('a[href^="#"]');
    if (embedded && link) {
        e.preventDefault();
        openPage(link.getAttribute("href"));
        return;
    }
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
    } else if (btn.id==="use-atlas") {
        Object.assign(choices,selected);
        save();
    } else if (btn.id==="close") dialog.close();
    else if (btn.id==="download") download();
});
window.addEventListener("hashchange",()=>openPage());
openPage();
