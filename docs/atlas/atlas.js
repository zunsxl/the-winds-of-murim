"use strict";

const book = document.querySelector("#book");
const ids = Object.keys(legend);
const drawings = new Map();
function planFor(id) {
    if (!drawings.has(id)) drawings.set(id,makePlan(id));
    return drawings.get(id);
}
const nameOf = id => legend[id][0];
const directionFor = id => themes[id].opts["ABC".indexOf(themes[id].pick)];
const heightText = n => (n>0?"+":"")+round(n)+" m";
const numbered = n => String(n).padStart(2,"0");
const pos = p => "E"+round(p[0])+" · S"+round(p[1]);
const km = n => n<1000 ? n+" m" : round(n/1000)+" km";
const link = (id,key) => "#"+id+(key?"/"+key:"");
const south = "south/index.html";
const southJourney = "south/journey.html";
const deep = "The Vermillion Deep";
const descent = 'The boat stays on the surface. Only cultivators who can breathe water and withstand the pressure can descend.';
const gateLink = '<a class="ink" href="'+southJourney+'#gate">Descent into the Vermillion Deep ↗</a>';
const townOptions = id => ids.map(key=>'<option value="'+key+'"'+(id===key?' selected':'')+'>'+esc(nameOf(key))+'</option>').join("");
const symbols = {
    "City":"M3 18V9h18v9M1 9l5-4h12l5 4M9 18v-4a3 3 0 0 1 6 0v4M7 2h10",
    "Town":"M2 11l10-8 10 8M5 9v11h14V9M10 20v-6h4v6",
    "Sect seat":"M12 1L9 5 3 8h18l-6-3ZM7 8l-2 4-3 2h20l-3-2-2-4M7 14v6m10-6v6M3 20h18",
    "Landmark":"M1 19L9 4l6 11 3-6 5 10ZM6 10l3 2 2-3",
    "High realm":"M5 15a7 7 0 0 1 14 0M2 15h20M5 19h14M12 1v3M3 5l2 2m16-2-2 2"
};
const icon = kind=>'<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.8"><path d="'+symbols[kind]+'"/></svg>';
const seal = '<svg width="40" height="44" viewBox="0 0 40 44" aria-hidden="true"><rect x="1.5" y="1.5" width="37" height="41" rx="1" fill="#9b4229" stroke="#9b4229"/><g stroke="#f7e8c1" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="M6 21l7-10 5 6 7-10 9 14M8 24l5-7 5 6 7-10 6 10M8 28c24-2 25-4 12 1S4 34 30 37"/><circle cx="9" cy="7" r="1.5"/></g></svg>';

function header(page) {
    const visuals = page==="SJ" ? "cities/shuangjin/README.md"
        : "area-studies/index.html#" + (ids.includes(page) ? page : "all");
    return '<header class="top"><a class="brand" href="#world">'+seal+'<span>Yunchuan<small>The Winds of Murim</small></span></a>'+
        '<nav aria-label="Atlas">'+[["world","Atlas"],["journey","Journeys"]].map(([i,t])=>
            '<a href="#'+i+'"'+(page===i?' aria-current="page"':'')+'>'+t+'</a>').join("")+
            '<a href="'+visuals+'">Visuals</a><a href="micro-life/index.html">Micro-life</a></nav>'+
        '<div class="finder"><label for="query"><svg width="17" height="17" viewBox="0 0 20 20" aria-hidden="true"><circle cx="8" cy="8" r="5.7"/><path d="m12 12 6 6"/></svg></label>'+
        '<input id="query" aria-label="Find a place, area or building" type="search" autocomplete="off" placeholder="Find a place or building"><div id="results" hidden></div></div></header>';
}
const foot = '<footer><span>Design study · Proposed for blockout</span><div><a href="README.md">Field guide</a> · <a href="../../output/pdf/Yunchuan-Field-Atlas.pdf">Printable atlas</a> · <a href="../references/Yunchuan-Map.png">Original painting</a> · <a href="cities/shuangjin/plan/index.html">Shuangjin Study 02</a></div></footer>';

function wireSearch() {
    const input=document.querySelector("#query"), results=document.querySelector("#results");
    const keyFor = s=>s.toLowerCase().replace(/[’']/g,"").trim();
    function find() {
        const q=keyFor(input.value);
        if (!q) { results.hidden=true; return; }
        const hits=[];
        function suggest(id,key,title,subtitle) {
            const text=keyFor(title+" "+id+(key?" "+key:""));
            if (text.includes(q) || keyFor(id+" "+key)===q) {
                hits.push({title,subtitle,href:link(id,key),score:(keyFor(title).startsWith(q)?0:3)+(key?1:0)});
            }
        }
        for (const id of ids) {
            suggest(id,"",nameOf(id),legend[id][1]);
            for (const [key,p] of Object.entries(places[id].sites)) suggest(id,key,p[3],nameOf(id)+" · "+key);
            for (const lot of planFor(id).lots) suggest(id,lot.id,lot.name,nameOf(id)+" · "+lot.id);
        }
        // The world map and the descent share place names but have separate anchors.
        function southernResult(href,title,subtitle,...aliases) {
            const terms=[keyFor(title),...aliases];
            if (terms.some(s=>s.includes(q))) hits.push({title,subtitle,href,
                score:terms.some(s=>s.startsWith(q))?0:3});
        }
        function realm(title,capital,anchor) {
            southernResult(south+anchor,title,deep+" · Capital at "+capital,keyFor(title).replace(/^the /,""));
            southernResult(south+anchor,capital,"Capital of "+title.replace(/^The /,"the "));
        }
        function southernStudy(title,subtitle,anchor,...aliases) {
            southernResult(southJourney+anchor,title,subtitle,anchor.slice(1),...aliases);
        }
        southernResult(south,deep,"Five sovereign realms of the sea demons","vermillion deep","the vermilion deep","vermilion deep",
            "far south","southern abyss","abyss","underwater","demon realm","demons","sea demons","sea-demons");
        realm("The High Straits","Shuangya","#straits");
        realm("The Red Gardens","Luozhu","#gardens");
        realm("The Nine Forges","Baiyan","#forges");
        realm("The Sea of Echoes","Jingge","#echoes");
        realm("The Wandering Courts","Liuguang","#courts");
        southernResult(south+"#mingdu","Accord of the Five Tides","Neutral waters of Mingdu · "+deep);
        southernStudy("Gate of Soundings",deep,"#gate");
        southernStudy("Red Fan Forest",deep,"#fans");
        southernStudy("White Chimneys",deep,"#vents");
        southernStudy("Whale Choir",deep,"#bones");
        southernStudy("Hanging Reef",deep,"#reef");
        southernStudy("Lantern Drift",deep,"#drift");
        southernStudy("Mingdu","The Hollow Sun · Neutral living city","#mingdu","the hollow sun","living shell","living city");
        results.innerHTML=hits.sort((a,b)=>a.score-b.score).slice(0,14).map(r=>
            '<a href="'+r.href+'">'+esc(r.title)+'<small>'+esc(r.subtitle)+'</small></a>').join("") || "<p>No matching place or building</p>";
        results.hidden=false;
        results.scrollTop=0;
    }
    input.oninput=find;
    input.onfocus=find;
    results.onclick=()=>{results.hidden=true; input.value="";};
    input.closest(".finder").onkeydown=e=>{
        if (e.key==="Escape") { input.focus(); results.hidden=true; }
        if (e.key==="Enter" && e.target===input && !results.hidden) {
            results.querySelector("a")?.click();
        }
        if (e.key==="ArrowDown" || e.key==="ArrowUp") {
            e.preventDefault();
            const links=[input,...results.querySelectorAll("a")];
            const i=links.indexOf(e.target);
            links[(i+(e.key==="ArrowDown"?1:-1)+links.length)%links.length].focus();
        }
    };
    document.onpointerdown=e=>{ if (!e.target.closest(".finder")) results.hidden=true; };
    document.onfocusin=e=>{ if (!e.target.closest(".finder")) results.hidden=true; };
}

function mapFrame(ratio, content, title, local) {
    return '<div class="sheet '+(local?"survey":"painting")+'" style="--aspect:'+ratio+'">'+
        '<svg xmlns="'+ns+'" class="canvas" role="img" aria-label="'+esc(title)+'" preserveAspectRatio="xMidYMid meet">'+content+
        '<g id="markers"></g></svg>'+
        (local?'<div class="north" aria-hidden="true">N<svg viewBox="0 0 18 27"><path d="M9 1L1 25 9 19 17 25Z" stroke="#1b4038" fill="#fff8df"/><path d="M9 1V19L1 25Z" fill="#1b4038"/></svg></div><div id="scale"></div>':"")+
        '<div class="zoom"><button data-zoom=".68" aria-label="Zoom in">+</button><button data-zoom="1.47" aria-label="Zoom out">−</button><button data-zoom="0">Fit</button></div></div>';
}

let observer;
function mapControls(bounds, id="", key="") {
    const map=book.querySelector(".canvas"), markers=map.querySelector("#markers");
    let box=bounds.slice(), drag, moved=false;
    const width=()=>map.getBoundingClientRect().width || 720;
    const clamp=(n,min,max)=>Math.max(min,Math.min(n,max));
    const frame = (w,x,y) => {
        const [l,t,b,h]=bounds;
        w=clamp(w,id?Math.min(b,52):440,b);
        const d=w*h/b;
        box=[clamp(x-w/2,l,l+b-w),clamp(y-d/2,t,t+h-d),w,d];
        redraw();
    };
    function redraw() {
        map.setAttribute("viewBox",box.join(" "));
        map.classList.toggle("zoomed",box[2]<bounds[2]);
        if (!id) return;
        markers.innerHTML=annotations(id,box,width(),key);
        const perM=width()/box[2];
        const n=[1,2,5,10,20,25,50,100,200,500].filter(m=>m*perM<=82).pop() || 1;
        book.querySelector("#scale").innerHTML='<span style="width:'+u(n*perM)+'px"></span>'+n+" m";
    }
    function zoom(scale, fx=.5, fy=.5) {
        const [x,y,w,h]=box;
        const factor=clamp(scale,(id?52:440)/w,bounds[2]/w);
        frame(w*factor, x+w*(fx+(0.5-fx)*factor), y+h*(fy+(0.5-fy)*factor));
    }
    for (const btn of book.querySelectorAll("[data-zoom]")) btn.onclick=()=>{
        const z=Number(btn.dataset.zoom);
        if (!z) {box=bounds.slice(); redraw();}
        else zoom(z);
    };
    map.onwheel=e=>{
        if (!e.ctrlKey && !e.metaKey) return;
        e.preventDefault();
        const rect=map.getBoundingClientRect();
        zoom(e.deltaY<0 ? .85 : 1.18,(e.clientX-rect.left)/rect.width,(e.clientY-rect.top)/rect.height);
    };
    map.onpointerdown=e=>{
        if (e.button!==0 || !e.isPrimary) return;
        moved=false;
        drag={x:e.clientX,y:e.clientY,box:box.slice(),target:e.target};
    };
    map.onpointermove=e=>{
        if (!drag || !e.isPrimary) return;
        const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
        if (Math.hypot(dx,dy)<4 && !moved) return;
        moved=true;
        map.setPointerCapture(e.pointerId);
        const [l,t,w,h]=drag.box;
        frame(w,l+w/2-dx*w/width(),t+h/2-dy*w/width());
    };
    map.onpointercancel=()=>{ drag=null; };
    map.onpointerleave=()=>{ if (!moved) drag=null; };
    map.onpointerup=e=>{
        if (!drag || !e.isPrimary) return;
        const target=drag.target.closest("[data-lot],[data-site],[data-place],[data-link]");
        drag=null;
        if (moved || !target) return;
        const d=target.dataset;
        if (d.link!==undefined) {
            const [a,b]=routes[d.link];
            location.hash="journey/"+a.split(".")[0]+"/"+b.split(".")[0]+(routes[d.link][2]==="boat"?"/water":"/land");
        } else if (d.place) location.hash=d.place;
        else location.hash=link(id,d.site||d.lot);
    };
    observer?.disconnect();
    observer=new ResizeObserver(redraw);
    observer.observe(map);
    if (id && key) {
        const lot=planFor(id).lots.find(b=>b.id===key);
        const [x,y]=lot?lot.center:places[id].sites[key];
        if (lot) {
            map.querySelector('[data-lot="'+lot.id+'"] .roof').setAttribute("fill","#e7a53b");
            map.querySelector('[data-lot="'+lot.id+'"]').insertAdjacentHTML("beforebegin",
                stroke([lot.door,lot.approach],"#9a3621",1.7));
        }
        if (lot) frame(Math.max(85,Math.max(lot.w,lot.d)*3),x,y);
        else {
            const area=planFor(id).areas[key];
            for (const id of area.lots) {
                const roof=map.querySelector('[data-lot="'+id+'"] .roof');
                roof.setAttribute("stroke","#fff0ae");
                roof.setAttribute("stroke-width","1.25");
            }
            const [cx,cy,span]=area.focus;
            frame(span,cx,cy);
        }
    } else redraw();
}

// Prefer fewer transfers, then less uncovered ground. These costs exclude local walks.
function itinerary(start, end, boats) {
    const queue=[{id:start,legs:[],length:0}], visited=new Set();
    while (queue.length) {
        queue.sort((a,b)=>a.legs.length-b.legs.length || a.length-b.length);
        const head=queue.shift();
        if (head.id===end) return head;
        if (visited.has(head.id)) continue;
        visited.add(head.id);
        for (const leg of exits(head.id)) {
            if (!boats && leg.mode==="boat") continue;
            queue.push({id:leg.to,legs:head.legs.concat({...leg, origin:head.id}),length:head.length+leg.length});
        }
    }
}

function directory() {
    const totals=ids.reduce((n,id)=>n+Object.keys(places[id].sites).length,0);
    return '<aside class="directory"><span class="eyebrow">Yunchuan · The human continent</span><h1>The River That Climbs</h1>'+
        '<p>Open a name on the painting to explore its streets, approaches and rooms.</p>'+
        Object.keys(symbols).map(kind=>'<section><h2>'+icon(kind)+({"City":"Cities","Town":"Towns","Sect seat":"Sect seats","Landmark":"Landmarks","High realm":"High realm"})[kind]+'</h2><div class="entries">'+ids.filter(id=>legend[id][1]===kind)
            .map(id=>'<a href="#'+id+'" data-index="'+id+'">'+esc(nameOf(id))+'</a>').join("")+'</div></section>').join("")+
        '<p class="tally">Yunchuan · '+ids.length+' destinations · '+totals+' areas · '+routes.length+' routes</p>'+
        '<a class="action" href="#journey">Trace a journey <span>→</span></a>'+
        '<p><a class="ink" href="'+southJourney+'#colony">Mingdu · The living city of the Deep ↗</a></p></aside>';
}

function routeLine(leg) {
    const endpoint=(id,key)=>'<a href="'+link(id,key)+'">'+esc(nameOf(id))+' · '+esc(places[id].sites[key][3])+'</a>';
    const [a,b]=routes[leg.index]; // Both directions share the study in atlas order.
    return '<article class="leg"><span class="eyebrow">'+modes[leg.mode]+' · '+km(leg.length)+' · '+leg.width+' m clear</span>'+
        '<h3>'+esc(leg.title)+'</h3><div class="endpoints">'+endpoint(leg.origin,leg.from)+' → '+endpoint(leg.to,leg.arrival)+'</div>'+
        '<p>'+esc(leg.out)+'</p><details><summary>On the way back</summary><p>'+esc(leg.back)+'</p></details>'+
        '<p><a class="ink" href="micro-life/index.html#'+a+'-'+b+'">Micro-life · '+esc(leg.title)+' ↗</a></p></article>';
}
function journeyPanel(a,b,boats,trip) {
    const flight=trip.legs.some(leg=>leg.mode==="flight");
    const stops=trip.legs.length;
    return '<aside class="journey"><span class="eyebrow">Between the studies</span><h1>Trace a journey</h1>'+
        '<div class="terminals"><label>From<select id="from">'+townOptions(a)+'</select></label>'+
        '<button id="flip" aria-label="Reverse journey" title="Reverse journey">⇅</button>'+
        '<label>To<select id="to">'+townOptions(b)+'</select></label></div>'+
        '<label class="boats"><input type="checkbox" id="boats" '+(boats?"checked":"")+'> Include boats</label>'+
        (flight?'<p class="notice">Crossing the band of air requires high-realm flight. The summit remains accessible on foot.</p>':"")+
        (stops?'<p><strong>'+stops+(stops===1?' crossing':' crossings')+' · '+km(trip.length)+' between plans</strong></p>'+
            '<p class="small">Fewest transfers first, then shortest gaps. Distances exclude travel inside the local plans.</p>'+
            trip.legs.map(routeLine).join(""):
            '<p>Both points lie on the same sheet. <a href="#'+a+'">Open '+esc(nameOf(a))+' →</a></p>')+
        (b==="LW"?'<p class="notice">From <a href="#LW/H5">Storm lip</a>, spot the last human boat. '+
            'Board at <a href="#LW/D6">Southern ways</a> and sail due south for several nights to open water above the abyss. '+
            descent+' Follow a giant fork-tailed ray past the basalt fangs into total darkness.<br>'+gateLink+'</p>':"")+'</aside>';
}

function world(parts) {
    const isTrip=parts[0]==="journey";
    const a=ids.includes(parts[1])?parts[1]:"SJ", b=ids.includes(parts[2])?parts[2]:"DY", boats=parts[3]!=="land";
    const trip=isTrip?itinerary(a,b,boats):null;
    const highlight=trip?trip.legs.map(leg=>leg.index):[];
    book.innerHTML=header(isTrip?"journey":"world")+'<div class="world-grid"><div class="plate">'+
        mapFrame(2496/2220,worldDrawing(highlight,trip?[a,b]:[],false),"Yunchuan. Select a place on the painting or in the directory.",false)+
        (isTrip?"":'<a class="action" href="'+south+'">'+deep+' · World of the sea demons <span aria-hidden="true">↓</span></a>')+
        '<div class="map-foot"><button id="network" aria-pressed="false">All routes</button>'+
        '<select id="registers" aria-label="Export all destinations"><option value="">Export atlas</option><option value="areas">All areas · CSV</option>'+
        '<option value="routes">All routes · CSV</option><option value="buildings">All footprints · CSV</option></select>'+
        '<span id="route-key" '+(isTrip?'':'hidden')+'><i class="line"></i> Road <i class="line foot"></i> Foot <i class="line boat"></i> Boat <i class="line air"></i> Flight</span>'+
        '<span>Illustrative · No fixed scale</span></div></div>'+(isTrip?journeyPanel(a,b,boats,trip):directory())+'</div>'+foot;
    const bounds=[48,236,2496,2220];
    mapControls(bounds);
    book.querySelector("#registers").onchange=e=>{
        const value=e.target.value;
        e.target.value="";
        if (value) exportRegister(value);
    };
    book.querySelector("#network").onclick=e=>{
        const active=e.currentTarget.getAttribute("aria-pressed")!=="true";
        e.currentTarget.setAttribute("aria-pressed",String(active));
        const svg=book.querySelector(".canvas");
        svg.innerHTML=worldDrawing(highlight,trip?[a,b]:[],active)+'<g id="markers"></g>';
        book.querySelector("#route-key").hidden=!active && !isTrip;
    };
    if (isTrip) {
        const value=id=>book.querySelector("#"+id).value;
        const route=(from,to)=>{location.hash="journey/"+from+"/"+to+"/"+(book.querySelector("#boats").checked?"water":"land");};
        for (const select of book.querySelectorAll("select,#boats")) select.onchange=()=>route(value("from"),value("to"));
        book.querySelector("#flip").onclick=()=>route(b,a);
    } else {
        for (const entry of book.querySelectorAll("[data-index]")) {
            const toggle=active=>book.querySelectorAll('[data-place="'+entry.dataset.index+'"]').forEach(p=>p.classList.toggle("lit",active));
            entry.onfocus=entry.onpointerenter=()=>toggle(true);
            entry.onblur=entry.onpointerleave=()=>toggle(false);
        }
    }
}

function stationList(id, selected, prefix) {
    const title=prefix==="H"?"Surroundings":"At the centre";
    const routesFrom = new Set(exits(id).map(r=>r.from));
    return '<div class="station-set"><h3>'+title+'</h3>'+Object.entries(places[id].sites)
        .filter(([key])=>key.startsWith(prefix)).map(([key,[,,,name]])=>
            '<a class="station" href="'+link(id,key)+'"'+(key===selected?' aria-current="location"':'')+'>'+
            '<b class="'+prefix+'">'+key+'</b><span>'+esc(name)+(routesFrom.has(key)?' <i aria-label="Regional connection">↗</i>':'')+'</span></a>').join("")+'</div>';
}

const wayNames={walk:"Walk",street:"Street",trail:"Path",pier:"Pier",bridge:"Bridge",
    steps:"Stair",boat:"Water",flight:"Flight",ridge:"High path"};
const accessAt = area => area.approaches.map(a=>wayNames[a.kind]+" "+a.width+" m").join(" · ");
function areaDetail(id,area,plan) {
    const spaces=plan.courts.filter(c=>area.spaces.includes(c[0]));
    let info='<dl class="survey-data"><dt>At this point</dt><dd>'+accessAt(area)+'</dd>';
    if (spaces.length) info+='<dt>Nearby</dt><dd>'+spaces.map(([name,,,w,d])=>
        esc(name)+" "+w+" × "+d+" m").join("<br>")+'</dd>';
    if (area.lots.length) info+='<dt>Built area</dt><dd>'+Math.round(area.ground).toLocaleString("en-US")+
        ' m² ground · '+Math.round(area.gross).toLocaleString("en-US")+' m² gross</dd>';
    info+='</dl>';
    if (!area.lots.length) return info;
    const items=plan.lots.filter(l=>area.lots.includes(l.id));
    return info+'<details class="lot-list"><summary>'+items.length+(items.length===1?" building":" buildings")+
        ' in this area</summary>'+items.map(l=>'<a href="'+link(id,l.id)+'"><b>'+l.id+'</b> '+esc(l.name)+
            '<small>'+round(l.w)+' × '+round(l.d)+' m</small></a>').join("")+'</details>';
}

function stationPanel(id,key,plan) {
    const p=places[id], lot=plan.lots.find(b=>b.id===key);
    const area=lot?lot.area:key, station=p.sites[area];
    let detail="";
    if (lot) {
        const g=lot.center;
        detail='<span class="eyebrow">'+lot.id+' · '+esc(station[3])+'</span><h2>'+esc(lot.name)+'</h2>'+
            '<p class="dimensions">'+round(lot.w)+' × '+round(lot.d)+' m · '+lot.floors+(lot.floors===1?' storey':' storeys')+' · '+round(lot.angle)+'°</p>'+
            '<dl><dt>Centre</dt><dd>'+pos(g)+'</dd><dt>'+lot.side+' door</dt><dd>'+pos(lot.door)+'</dd><dt>Approach</dt><dd>'+pos(lot.approach)+'</dd></dl>'+
            '<a class="ink" href="'+link(id,area)+'">Visit '+esc(station[3])+' →</a>';
    } else if (station) {
        const edges=exits(id).filter(edge=>edge.from===area);
        detail='<span class="eyebrow">'+key+' · '+pos(station)+' · '+heightText(station[2])+'</span>'+
            '<h2>'+esc(station[3])+'</h2><p>'+esc(station[4])+'</p>'+
            edges.map(edge=>'<a class="ink" href="#journey/'+id+'/'+edge.to+(edge.mode==="boat"?'/water':'/land')+'">'+esc(edge.title)+' to '+esc(nameOf(edge.to))+' →</a>').join("")+areaDetail(id,plan.areas[area],plan);
    } else {
        detail='<span class="eyebrow">'+esc(legend[id][1])+' · '+esc(p.region)+'</span><h2>'+esc(p.title)+'</h2><p>'+esc(p.lead)+'</p>';
    }
    if (station && id!=="SJ") {
        detail+='<a class="ink" href="area-studies/index.html#'+id+'/'+area+'">Visual notes for '+esc(station[3])+' ↗</a>';
    } else if (themes[id]) {
        detail+='<a class="ink" href="area-studies/index.html#'+id+'">Visual direction · '+esc(directionFor(id).title)+' ↗</a>';
    }
    detail+='<a class="ink" href="micro-life/index.html#'+id+(station?"."+area:"")+'">Micro-life · '+
        esc(station?station[3]:nameOf(id))+' ↗</a>';
    if (id==="LW" && ["","D6","H5"].includes(key)) {
        const stair=key==="D6"?"the boat stair":'<a href="#LW/D6">Southern ways</a>';
        detail+='<p class="notice">Board at '+stair+' for open water above the southern abyss. '+descent+'</p>'+gateLink;
    }
    const options=plan.lots.map(item=>'<option value="'+item.id+'"'+(key===item.id?' selected':'')+'>'+item.id+' · '+esc(item.name)+'</option>').join("");
    return '<aside class="station-panel"><div class="detail" aria-live="polite">'+detail+'</div>'+
        '<div class="station-sets">'+stationList(id,area,"D")+stationList(id,area,"H")+'</div>'+
        '<label class="register"><span>Building register · '+plan.lots.length+' footprints</span>'+
        '<select id="lot"><option value="">Select a roof or building</option>'+options+'</select></label>'+
        (key?'<a class="ink" href="#'+id+'">← Whole plan</a>':'<p class="small">Select a marked stop or a roof. ↗ continues outside the drawing.</p>')+
        '</aside>';
}

function walkStudy(id,p,plan) {
    const profile=plan.profile;
    const points=profile.map((s,i)=>'<tr><td>'+esc(s.name || "Bend "+i)+'</td><td>'+round(s.distance)+'</td>'+
        '<td>'+pos(s.at)+'</td><td>'+heightText(s.z)+'</td></tr>').join("");
    const steps='<details><summary>Walk stations · '+profile.length+'</summary><div class="scroll">'+
        '<table><thead><tr><th>Point</th><th>Run (m)</th><th>Plan (m)</th><th>Surface</th></tr></thead><tbody>'+points+'</tbody></table></div></details>';
    return '<section class="study split"><div><span class="eyebrow">01 &nbsp; / &nbsp; Walking section</span><h2>'+round(profile.at(-1).distance)+' m on foot</h2>'+
        '<p>'+esc(p.traverse)+'</p><p>'+esc(p.section)+'</p></div><div><figure class="drawing">'+elevation(plan)+
        '<figcaption>Distance along the orange walk · Height relative to '+esc(p.datum)+' · Vertical scale exaggerated</figcaption></figure>'+steps+'</div></section>';
}

function facadeStudy(p) {
    if (!p.elevation) return "";
    const [src,alt]=p.elevation;
    return '<figure class="frontage"><a href="'+src+'"><img src="'+src+'" alt="'+esc(alt)+'"></a>'+
        '<figcaption><a href="'+src+'">Open the measured elevation ↗</a> · '+esc(alt)+'</figcaption></figure>';
}

function roomStudy(id,p,plan) {
    const [title,description,fittings]=p.room;
    const lot=plan.lots.find(l=>l.name===title);
    return '<section class="study split"><div><span class="eyebrow">02 &nbsp; / &nbsp; A working room</span>'+
        '<h2>'+esc(title)+'</h2><p>'+esc(description)+'</p><p>'+esc(p.life)+'</p>'+
        '<a class="ink" href="'+link(id,lot.id)+'">Find '+lot.id+' on the plan →</a></div><div><figure class="drawing room">'+
        floorPlan(id,plan)+'<figcaption>Ground floor · Local north up · Fittings shown in plan</figcaption></figure>'+
        '<ol class="key">'+fittings.map(([label,,,w,d])=>'<li>'+esc(label)+' <small>'+w+' × '+d+' m</small></li>').join("")+'</ol></div></section>';
}

// The street views describe light and staging. Use the plan for distances.
const studies = {
    SJ:["cities/shuangjin/images/shuangjin-rain.png","Shuangjin · Practice yard",
        "A traveller approaches the signal tower through a rain-darkened practice yard.",
        "Hold the light on the wet paving while keeping the signal cage distinct from the roofs."],
    LW:["cities/lantern-ward/images/lantern-ward-arrival.png", "LW-A1 · The passenger float",
        "The arrival pier points between an unfinished hull and a sail loft. Wet boards lead the eye up the open street.",
        "Keep the strip of daylight between the two working roofs. The picture brings the theatre forward. In the plan, the passenger float and Tide Stage are 240 m apart, with Packet stairs between them."],
    DY:["cities/danyang/images/danyang-petition.png", "DY-A2 · Petition street",
        "A pack horse crosses between two queues in front of a low gate. Above the white wall, the roof of the hearing hall is visible from the scribes’ awning.",
        "Follow the clerk’s raised hand to the crossing. The picture shortens the rise. Allow 63 m from the Petition street mark to the inner wall and a further 66 m to the centre of the court."],
    GR:["../references/art-direction/goldrice-wind.png","GR-01 · The sluice",
        "A traveller leaves the dark sluice for a paddy. The path bends at a plank crossing.",
        "Watch the first band of moving grain. The turn in the path should remain visible as the light drops."],
    RC:["../references/art-direction/radiant-celestial-courts.png","Radiant Celestial Courts · Earlier study",
        "Stone courts and timber halls suspended above the clouds.",
        "Use this earlier study for joinery and stone carving. Follow the current Yunchuan painting for the silhouette, planting and colour."]
};
function streetStudy(id) {
    if (!studies[id]) return "";
    const [src,caption,alt,note]=studies[id];
    return '<figure class="frontage"><a href="'+src+'"><img loading="lazy" src="'+src+'" alt="'+esc(alt)+'"></a>'+
        '<figcaption><a href="'+src+'">'+esc(caption)+' ↗</a> · Concept art. '+esc(note)+'</figcaption></figure>';
}

function directionStudy(id) {
    if (!themes[id]) return "";
    const {pick} = themes[id], option = directionFor(id);
    const station = option.site+' · '+esc(places[id].sites[option.site][3]);
    return '<div class="split direction"><div><span class="eyebrow">Selected direction · '+pick+'</span>'+
        '<h3>'+esc(option.title)+'</h3><p>'+esc(option.art)+'</p><p><b>Check</b> '+esc(option.trade)+'</p>'+
        '<a class="ink" href="'+link(id,option.site)+'">Find '+station+' on the plan →</a></div>'+
        '<a href="area-studies/index.html#'+id+'"><span class="frame" style="--row:'+"ABC".indexOf(pick)+'">'+
        '<img loading="lazy" src="area-studies/plates/'+id.toLowerCase()+'.png" alt="'+esc(option.visual)+'"></span>'+
        '<span class="ink">Compare the three studies ↗</span></a></div>';
}

function fieldStudy(id,p,plan) {
    const connections=exits(id);
    const checkRows=p.tests.map(([a,b,time,test],i)=>{
        const pose=k=>'<a href="'+link(id,k)+'">'+k+' · '+esc(p.sites[k][3])+'</a>';
        const key=id==="GR" && !i ? "GR-01" : id+"-A"+(i+1);
        return '<tr><td><strong>'+key+'</strong><br>'+pose(a)+' → '+pose(b)+'</td><td>'+esc(time)+'</td><td>'+esc(test)+'</td></tr>';
    }).join("");
    const stationRows=Object.entries(p.sites).map(([key,point])=>
        '<tr><td><a href="'+link(id,key)+'">'+key+' · '+esc(point[3])+'</a></td><td>'+pos(point)+'<br>'+heightText(point[2])+'</td><td>'+esc(point[4])+'</td></tr>').join("");
    return '<div class="below">'+
        '<div class="jump"><span>In this study</span>'+["Walk","Room","Encounter","Connections","Review"].map((word,i)=>
            '<button data-jump="'+i+'">'+word+'</button>').join("")+'</div>'+
        walkStudy(id,p,plan)+roomStudy(id,p,plan)+facadeStudy(p)+
        '<section class="study encounter"><div><span class="eyebrow">03 &nbsp; / &nbsp; A possible encounter</span><h2>'+esc(p.job[0])+'</h2></div><p>'+esc(p.job[1])+'</p></section>'+
        '<section class="study"><span class="eyebrow">04 &nbsp; / &nbsp; Beyond the plan</span><h2>Leaving '+esc(nameOf(id))+'</h2>'+
        '<div class="leg-grid">'+connections.map(edge=>routeLine({...edge,origin:id})).join("")+'</div></section>'+
        '<section class="study"><span class="eyebrow">05 &nbsp; / &nbsp; First blockout</span><h2>Views to test</h2>'+
        '<p>Start 1.6 m above the first station. Face the second, move along the approach and reverse. Try the shoulder camera at 2 and 6 m. Use a vessel or flight where indicated, then repeat in a playable build.</p>'+
        '<div class="scroll"><table><thead><tr><th>Station → target</th><th>Conditions</th><th>What must read</th></tr></thead><tbody>'+checkRows+'</tbody></table></div>'+
        directionStudy(id)+streetStudy(id)+
        '<details class="area-notes"><summary>All '+Object.keys(p.sites).length+' area notes</summary><div class="scroll">'+
        '<table><thead><tr><th>Stop</th><th>Location (m)</th><th>Design</th></tr></thead><tbody>'+stationRows+'</tbody></table></div></details>'+
        '<p class="notes">Proposed envelopes and walking surfaces. Every standing building needs a furnished walk-in route. Verify gradients, eaves, roof landings, water and camera clearance in section and in play. '+
        '<a href="../city-life-contract.md">Occupation checks</a> · <a href="../visual-fidelity.md">Lighting review</a></p></section></div>';
}

const showLayers={places:true,walk:true,water:true,high:false,views:false};
function layerBar(plan) {
    const opts=[["places","Stops"],["walk","Walk"]];
    if (plan.ways.some(w=>["boat","flight"].includes(w.kind))) opts.push(["water",plan.ways.some(w=>w.kind==="flight")?"Flight":"Boat"]);
    if (plan.roofs.length || plan.ways.some(w=>w.kind==="ridge")) opts.push(["high","High paths"]);
    if (plan.ways.some(w=>w.kind==="view")) opts.push(["views","Views"]);
    return '<div class="tools" aria-label="Map layers">'+opts.map(([key,word])=>
        '<button data-toggle="'+key+'" aria-pressed="'+showLayers[key]+'"><i class="swatch '+key+'"></i>'+word+'</button>').join("")+
        '<span>Drag to pan</span></div>';
}

function download(filename,type,body) {
    const url=URL.createObjectURL(new Blob([body],{type}));
    const a=document.createElement("a");
    a.href=url;
    a.download=filename;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(url),3000);
}
function saveCSV(name,rows) {
    const data=rows.map(row=>row.map(s=>typeof s==="number" ? round(s) :
        '"'+String(s).replaceAll('"','""')+'"').join(",")).join("\r\n");
    download(name+".csv","text/csv;charset=utf-8","\uFEFF"+data);
}

function footprints(sheets) {
    const rows=[["sheet","id","name","area","east_m","south_m","width_m","depth_m","clockwise_deg","storeys","door_side","door_e_m","door_s_m","approach_e_m","approach_s_m","landmark"]];
    for (const id of sheets) for (const b of planFor(id).lots)
        rows.push([id,b.id,b.name,b.area,...b.center,b.w,b.d,b.angle,b.floors,b.side,...b.door,...b.approach,b.landmark]);
    return rows;
}

function exportRegister(format) {
    let rows;
    if (format==="areas") {
        rows=[["sheet","destination","region","area","group","name","east_m","south_m","height_m","datum","access","nearby_spaces","footprints","ground_m2","gross_m2","departures","design"]];
        for (const id of ids) {
            const p=places[id], plan=planFor(id);
            for (const [key,[x,y,z,name,description]] of Object.entries(p.sites)) {
                const a=plan.areas[key];
                const onward=exits(id).filter(e=>e.from===key).map(e=>e.to+"."+e.arrival).join(" | ");
                rows.push([id,nameOf(id),p.region,key,key.startsWith("H")?"Surroundings":"Centre",name,x,y,z,
                    p.datum,accessAt(a),a.spaces.join(" | "),a.lots.length,a.ground,a.gross,onward,description]);
            }
        }
    } else if (format==="routes") {
        rows=[["from","to","mode","route","gap_m","clear_m","outward","return"],
            ...routes.map(([a,b,m,title,len,width,,out,back])=>[a,b,modes[m],title,len,width,out,back])];
    } else rows=footprints(ids);
    saveCSV("Yunchuan-"+format,rows);
}

function exportPlan(id,plan,format) {
    const name="Yunchuan-"+id;
    if (format==="svg") {
        const svg=book.querySelector(".canvas").cloneNode(true);
        const box=svg.getAttribute("viewBox").split(" ").map(Number);
        svg.setAttribute("width","1800");
        svg.setAttribute("height",String(Math.round(1800*box[3]/box[2])));
        svg.insertAdjacentHTML("afterbegin",titleTag(nameOf(id)+" · E/S metres · north up"));
        download(name+".svg","image/svg+xml;charset=utf-8",new XMLSerializer().serializeToString(svg));
    } else if (format==="csv") {
        saveCSV(name,footprints([id]));
    } else if (format==="json") {
        const data={id,name:nameOf(id),status:"Proposed",coordinateSystem:"east, south, surface height in local metres",
            ...places[id], geometry:plan, departures:exits(id)};
        download(name+".json","application/json;charset=utf-8",JSON.stringify(data,null,2));
    } else if (format==="print") window.print();
}

function local(id,key) {
    const p=places[id], plan=planFor(id);
    if (!Object.hasOwn(p.sites,key) && !plan.lots.some(b=>b.id===key)) key="";
    const i=ids.indexOf(id);
    const sides=step=>ids[(i+step+ids.length)%ids.length];
    const pages='<div class="pager"><a href="#'+sides(-1)+'" aria-label="Previous study" title="'+esc(nameOf(sides(-1)))+'">←</a>'+
        '<span>'+numbered(i+1)+' / '+ids.length+'</span><a href="#'+sides(1)+'" aria-label="Next study" title="'+esc(nameOf(sides(1)))+'">→</a></div>';
    const companion={SJ:["cities/shuangjin/plan/index.html","Study 02"],LW:["cities/lantern-ward/README.md","City dossier"],DY:["cities/danyang/README.md","City dossier"]}[id];
    const reference=(id==="SJ"?'<a class="ink" href="cities/shuangjin/approaches.md">Approaches ↗</a>':"")+
        (companion?'<a class="ink" href="'+companion[0]+'">'+companion[1]+' ↗</a>':"");
    const tools='<select id="export" aria-label="Save study"><option value="">Export</option><option value="svg">Current view · SVG</option>'+
        '<option value="csv">Footprints · CSV</option><option value="json">Study · JSON</option><option value="print">Print study</option></select>';
    book.innerHTML=header(id)+'<div class="local-heading"><h1>'+esc(nameOf(id))+'</h1><div class="actions">'+reference+pages+tools+'</div></div>'+
        '<div class="local-grid"><div class="plate">'+
        mapFrame(p.bounds[2]/p.bounds[3],baseDrawing(id,plan),nameOf(id)+" plan, north up. Use the station list or building register for details.",true)+
        layerBar(plan)+'<div class="colour-key"><span><b></b> Focal building</span><span><b></b> Upper floors</span><span><b></b> One floor</span><span><b></b> Entry</span>'+
        '<span>'+p.bounds[2]+' × '+p.bounds[3]+' m · E right, S down</span></div></div>'+
        stationPanel(id,key,plan)+'</div>'+fieldStudy(id,p,plan)+foot;
    mapControls(p.bounds,id,key);
    function refresh() {
        for (const layer of book.querySelectorAll("[data-layer]"))
            layer.setAttribute("display",showLayers[layer.dataset.layer]?"inline":"none");
        book.querySelector("#markers").setAttribute("display",showLayers.places?"inline":"none");
    }
    refresh();
    for (const b of book.querySelectorAll("[data-toggle]")) b.onclick=()=>{
        const layer=b.dataset.toggle;
        showLayers[layer]=!showLayers[layer];
        b.setAttribute("aria-pressed",String(showLayers[layer]));
        refresh();
    };
    for (const btn of book.querySelectorAll("[data-jump]")) btn.onclick=()=>{
        book.querySelectorAll(".study")[Number(btn.dataset.jump)].scrollIntoView({block:"start"});
    };
    book.querySelector("#lot").onchange=e=>{location.hash=link(id,e.target.value);};
    book.querySelector("#export").onchange=e=>{
        const format=e.target.value;
        e.target.value="";
        exportPlan(id,plan,format);
    };
}

function openPage() {
    const parts=location.hash.slice(1).split("/");
    const id=parts[0];
    if (ids.includes(id)) {
        if (parts[1] && Object.hasOwn(places[id].sites,parts[1])) showLayers.places=true;
        local(id,parts[1]);
    } else world(parts);
    wireSearch();
    document.title=(ids.includes(id)?nameOf(id):id==="journey"?"Journeys":"The River That Climbs")+" · Yunchuan";
    window.scrollTo(0,0);
}
window.addEventListener("hashchange",openPage);
openPage();
