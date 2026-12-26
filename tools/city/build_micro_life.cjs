// Generate one searchable book, including a continuous edition for script-free previews.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {read,dir,root,join,fields,times} = require("./micro_life.cjs");
const entry = path.join(dir,"index.html");
const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const link = (id,title) => `<a data-href="#${id}">${esc(title)}</a>`;
const external = (href,title) => `<a class="external" data-href="${href}">${esc(title)} ↗</a>`;
const number = n => String(n).padStart(2,"0");
const labels = {work:"At work",fauna:"Animal life",trace:"Left behind",motion:"Movement & sound",change:"What changes",
    dawn:"Dawn",day:"Day",dusk:"Dusk",night:"Night",weather:"Weather",season:"Season"};
const notes = (row,names) => names.map(k=>`<div class="${k}"><dt>${esc(labels[k])}</dt><dd>${esc(row[k])}</dd></div>`).join("");
const art = id => path.join(root,id==="SJ" ? "cities/shuangjin/images/shuangjin-arrival.png" :
    "area-studies/plates/"+id.toLowerCase()+".png");

async function preview(d) {
    const image=require("sharp")(art(d.id));
    if (d.choice) {
        const {width,height}=await image.metadata();
        const row="ABC".indexOf(d.choice);
        image.extract({left:0,top:Math.round(row*height/3)+8,width,height:Math.floor(height/3)-16});
    }
    return (await image.resize(480,232).webp({quality:57,effort:5}).toBuffer()).toString("base64");
}

function render({destinations,segments},images) {
    const byId = Object.fromEntries(destinations.map(d=>[d.id,d]));
    const stops = destinations.flatMap(d=>d.stops);
    const byRef = Object.fromEntries(stops.map(s=>[s.ref,s]));
    const place = ref=>byId[ref.split(".")[0]].name;
    const terminal = ref=>link(ref,place(ref)+" · "+byRef[ref].title);
    const touching = ref=>segments.filter(r=>r.a===ref||r.b===ref);
    const caption = d=>d.choice ? d.choice+" · "+d.direction : d.direction;
    const travel = r=>`${r.travel} · ${r.metres.toLocaleString("en-US")} m`;
    const image = d=>{
        const data=images.get(d.id);
        const hash=createHash("sha256").update(fs.readFileSync(art(d.id))).update(data).digest("hex");
        return `<img data-art="${d.id}" data-source="${hash}" src="data:image/webp;base64,${data}" width="480" height="232" alt="">`;
    };
    const pager = (list,index,back,title)=>{
        const step = n=>list[(index+n+list.length)%list.length];
        return `<nav class="pager" aria-label="Browse studies">${link(step(-1).id,"← Previous")}${link(back,title)}${link(step(1).id,"Next →")}</nav>`;
    };
    function site(s) {
        const [id,key]=s.ref.split(".");
        const at=id+"/"+key;
        const onward=touching(s.ref).map(r=>link(r.id,r.title+" →")).join("");
        const atlas=external("../index.html#"+at,"Measured stop");
        const visual=id==="SJ"?"":external("../area-studies/index.html#"+at,"Visual notes");
        return `<article class="stop" id="${s.ref}" data-title="${esc(s.title)}">
<div><span class="tag">${s.ref}</span><h3>${esc(s.title)}</h3><small>${s.lots.length===0?"Open ground":s.lots.length+" footprint"+(s.lots.length===1?"":"s")}</small>
<nav>${atlas}${visual}${onward}${link(id,"↑ "+place(s.ref))}</nav></div>
<dl>${notes(s,fields)}</dl></article>`;
    }
    function chapter(d,i) {
        const id=d.id;
        const visual = id==="SJ"?"../cities/shuangjin/README.md":"../area-studies/index.html#"+id;
        const reach=segments.filter(r=>[r.a,r.b].some(a=>a.startsWith(id+".")));
        const group=(prefix,name)=>{
            const set=d.stops.filter(s=>s.ref.split(".")[1].startsWith(prefix));
            return `<div class="stoplist"><h2>${name} <small>${set.length}</small></h2>${set.map(site).join("\n")}</div>`;
        };
        return `<section class="chapter" id="${id}" data-title="${esc(d.name)}">
<div class="profile"><div><span class="tag">${id} · ${esc(d.kind)} · ${esc(d.region)}</span>
<h1>${esc(d.name)}</h1><p class="signature">${esc(d.signature)}</p>
<nav>${external("../index.html#"+id,"Measured plan")}${external(visual,caption(d))}</nav></div>
<figure></figure></div>
<nav class="local">${d.stops.map(s=>link(s.ref,s.ref.split(".")[1]+" "+s.title)).join("")}</nav>
<div class="pair"><div><h3>Work &amp; neighbours</h3><p>${esc(d.exchange)}</p></div>
<div><h3>Habitat</h3><p>${esc(d.habitat)}</p></div></div>
<h2>A day here</h2><dl class="clock">${notes(d.rhythm,times)}</dl>
<div class="pair check"><div><span class="tag">Leave space</span><p>${esc(d.rest)}</p></div>
<div><span class="tag">Recognition check</span><p>${esc(d.test)}</p></div></div>
<h2>Ways out</h2><nav class="ways">${reach.map(r=>link(r.id,r.title+" · "+place(r.a.startsWith(id+".")?r.b:r.a)+" →")).join("")}</nav>
${group("D","At the centre")}
${group("H","Surroundings")}
${pager(destinations,i,"places","All destinations")}</section>`;
    }
    function crossing(r,i) {
        return `<section class="route" id="${r.id}" data-title="${esc(r.title)}">
<span class="tag">Route ${number(i+1)} · ${esc(travel(r))} between plans · ${r.width} m clear</span>
<h1>${esc(r.title)}</h1><nav class="ends">${terminal(r.a)} <span>↔</span> ${terminal(r.b)}</nav>
${r.mode==="flight"?'<p class="limit">Only high-realm cultivators can cross. On foot, turn back to the summit bell.</p>':""}
<div class="path"><div><span class="tag">From ${esc(place(r.a))}</span><p>${esc(r.out)}</p></div>
<div><span class="tag">Between the two</span><p>${esc(r.middle)}</p></div>
<div><span class="tag">From ${esc(place(r.b))}</span><p>${esc(r.back)}</p></div></div>
<dl class="cross">${notes(r,fields.slice(1))}</dl>
<h3>Continue from either end</h3><nav class="ways">${[r.a,r.b].map(ref=>link(ref.split(".")[0],place(ref))+
            touching(ref).filter(other=>other!==r).map(other=>link(other.id,other.title+" →")).join("")).join("")}</nav>
${pager(segments,i,"routes","All routes")}</section>`;
    }
    const grid=destinations.map((d,i)=>`<a data-href="#${d.id}">${image(d)}<span class="tag">${number(i+1)} · ${esc(d.kind)}</span>
<h3>${esc(d.name)}</h3><small>${esc(caption(d))}</small></a>`).join("\n");
    const roads=segments.map((r,i)=>`<a data-href="#${r.id}"><span class="tag">${number(i+1)} · ${esc(travel(r))}</span><h3>${esc(r.title)}</h3>
${esc(place(r.a))} ↔ ${esc(place(r.b))}</a>`).join("\n");
    return `<!doctype html>
<!-- Generated by tools/city/build_micro_life.cjs. Edit the data and reader sources. -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Yunchuan · Micro-life</title><style>
${read(path.join(dir,"reader.css"))}</style></head>
<body><header><a class="brand" data-href="#places"><i aria-hidden="true"></i>Yunchuan</a>
<nav>${link("places","Places")}${link("routes","Routes")}<a class="interactive" data-href="#recognise">Recognition test</a></nav>
<label class="interactive"><input type="search" id="query" placeholder="Find a place, animal, task…" aria-label="Search all field notes"></label></header>
<main>
<noscript><p class="check">Continuous edition. Scroll or use Find to reach any stop. The 38 route studies follow the destinations. Open the file in a browser with scripts enabled for interactive navigation and the recognition test.</p></noscript>
<section id="places"><span class="tag">Environment design · ${destinations.length} destinations · ${stops.length} local areas · ${segments.length} routes</span>
<h1>Micro-life in Yunchuan</h1><p class="lead">Follow a working hand, a feeding animal or a mark left after closing. Each field study starts with what you can recognise before you see a sign.</p>
<div class="grid">${grid}</div></section>
<section id="routes"><span class="tag">Roads · paths · water · high realm</span><h1>Between places</h1>
<p class="lead">Each crossing has two readings. Follow the work out, notice the change along the way and look for a different reason to return.</p>
<div class="roads">${roads}</div></section>
${destinations.map(chapter).join("\n")}
${segments.map(crossing).join("\n")}
<section id="recognise" hidden><span class="tag">Review exercise · <span id="round"></span></span><h1>Where are you?</h1>
<p class="lead">Try to name the destination from three observations. Bring in the people if you need a fourth clue. Which detail rules out the nearest alternative?</p>
<dl class="cross" id="clues" aria-live="polite"></dl><div class="controls"><button id="people">Add the people</button><button id="reveal">Reveal the stop</button><button id="next">Another stop →</button></div>
<div id="answer" aria-live="polite"></div></section>
<section id="results" hidden><h2 id="count" role="status"></h2><div id="hits"></div></section>
</main>
<footer><span>Design study · AI concept plates</span><nav>${external("README.md","Team guide")}${external("../index.html","Field atlas")}${external("../../../output/pdf/Yunchuan-Micro-Life.pdf","Print edition")}</nav></footer>
<script>
${read(path.join(dir,"reader.js"))}</script></body></html>
`;
}

// Read the picture proofs from the book for dependency-free validation.
// Each digest pairs the original artwork with its exact embedded WebP.
function current(book) {
    if (!fs.existsSync(entry)) return false;
    const html=read(entry);
    const pics=new Map([...html.matchAll(/data-art="(\w+)" data-source="\w+" src="data:image\/webp;base64,([\w+/=]+)"/g)].map(([,k,v])=>[k,v]));
    return book.destinations.every(d=>pics.has(d.id)) && html===render(book,pics);
}
async function build() {
    const book=join(), images=new Map();
    for(const d of book.destinations) images.set(d.id,await preview(d));
    const html=render(book,images);
    fs.writeFileSync(entry,html);
    console.log("Built",entry,Buffer.byteLength(html),"bytes");
}
module.exports={current};
if(require.main===module) build().catch(e=>{console.error(e);process.exitCode=1;});
