// All drawings share the study's metre grid. Keep paint and labels inside exported SVGs.
const ns = "http://www.w3.org/2000/svg";
const esc = value => String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const u = n => Math.round(n * 1000) / 1000;
const at = p => p.map(u).join(",");
const stroke = (points,color,width,style="") =>
    '<polyline points="'+points.map(at).join(" ")+'" fill="none" stroke="'+color+'" stroke-width="'+width+'" '+style+'/>';
const mark = (x,y,r,fill,attr="") => '<circle cx="'+u(x)+'" cy="'+u(y)+'" r="'+u(r)+'" fill="'+fill+'" '+attr+'/>';
const rect = (x,y,w,h,fill,attr="") =>
    '<rect x="'+u(x)+'" y="'+u(y)+'" width="'+u(w)+'" height="'+u(h)+'" fill="'+fill+'" '+attr+'/>';
const axis = (x,y,text,size,extra="") => '<text x="'+u(x)+'" y="'+u(y)+'" font-size="'+u(size)+'" '+extra+'>'+esc(text)+'</text>';
const titleTag = s => "<title>"+esc(s)+"</title>";

const paint = {
    earth:"#e3d4af", hill:"#c1c39a", rock:"#aba78c", field:"#dbca81", grove:"#97a580",
    orchard:"#b2bf89", crop:"#d7ad58", reed:"#9eb08a", mud:"#baac86", paving:"#d5c6a6",
    garden:"#b9c2a4", water:"#326268", pool:"#508584", lotus:"#598e89", snow:"#ecede6",
    ice:"#b1ced1", pine:"#94aaa1", cliff:"#8d9283", cloud:"#bad2cf", blossom:"#dfb69c",
    scree:"#b9b9ad", shadow:"#576e67", sand:"#ddad79", autumn:"#c49462"
};
const seasons = {
    desert:{earth:"#e2b47e",hill:"#cd8757",rock:"#b26d48",scree:"#d9945a",paving:"#eac99a",cliff:"#a75e38"},
    fields:{earth:"#e6d6a4",field:"#daca80",hill:"#c2b887"},
    forest:{earth:"#d5cdac",hill:"#a7b494",grove:"#81a282"},
    autumn:{earth:"#dfc7a0",hill:"#b6b083",grove:"#a59565"},
    alpine:{earth:"#dedfcf",hill:"#c2caca",rock:"#8e9e99",cliff:"#788785",water:"#54838a",paving:"#d5d2be"},
    karst:{earth:"#d2caa7",hill:"#acb597",rock:"#929779",cliff:"#747e6e",shadow:"#314e47"},
    celestial:{earth:"#eedfc2",hill:"#b6c9ad",garden:"#bdcfa4",paving:"#f4e9cd",water:"#5b9694",pool:"#79aaa0"}
};

// Repeating engraved marks describe surface, never counted objects or planted positions.
function groundDefs(tone) {
    const colors = {...paint,...seasons[tone]};
    const pattern = (id,w,h,marks,extra="") =>
        '<pattern id="t-'+id+'" width="'+w+'" height="'+h+'" patternUnits="userSpaceOnUse" '+extra+'>'+
        rect(0,0,w,h,colors[id]) + marks + '</pattern>';
    const water = '<path d="M-1 7h12l4-2h12 M34 18h11l2 1h20 M9 25h6 M24 14h4 M47 5h7" stroke="#d1e4cb" opacity=".28" fill="none" stroke-width=".7"/>';
    let defs = "";
    for (const name of ["water","pool","lotus","cloud","ice"]) {
        const leaves = '<g fill="#a8bd80" stroke="#536e60" stroke-width=".6"><path d="M12 15a4 4 0 1 0 3-3l2 4ZM45 7a3 3 0 1 0 2-2l2 4Z"/></g>';
        defs += pattern(name,62,29,water + (name === "lotus" ? leaves + mark(21,13,1.8,"#f5d2c2") : ""));
    }
    const plants = [[7,6,4],[18,14,6],[9,29,5],[32,23,4.5],[44,7,6.5],[50,25,3],[58,17,4],[24,35,3.5],[31,5,3]];
    const trees = {
        grove:["#627e59","#84976b","#496c54"], orchard:["#75854e","#95a86a","#687b50"],
        autumn:["#a44f31","#c76739","#7d6739"], blossom:["#c68879","#f1c2ae","#b55f5c"],
        pine:["#455f54","#59776a","#728779"]
    };
    for (const [name,hues] of Object.entries(trees)) {
        let grove = "";
        const positions = name==="orchard" ? [[6,6,4],[18,6,4],[6,18,4],[18,18,4]] : plants;
        for (const [i,[x,y,r]] of positions.entries()) {
            grove += mark(x+1.2,y+1.4,r,"#394a34",'opacity=".22"');
            grove += name==="pine" ?
                '<path d="M'+(x-r)+' '+(y+r*.7)+'l'+r+' '+(-1.8*r)+' '+r+' '+(1.8*r)+'Z" fill="'+hues[i%3]+'"/>' :
                mark(x,y,r,hues[i%3],'stroke="#344c3b" stroke-opacity=".39" stroke-width=".7"');
            grove += mark(x-r*.25,y-r*.32,r*.54,"#fff4bf",'opacity=".19"');
        }
        defs += name==="orchard" ? pattern(name,24,24,grove,'patternTransform="rotate(18)"') : pattern(name,64,40,grove);
    }
    const terrace = '<path d="M-2 8H98M-2 14H98M-2 20H98" fill="none" stroke="#897e48" stroke-width=".7" opacity=".32"/>';
    defs += pattern("field",96,48,terrace+'<path d="M0 0H96V48H0ZM0 25H96M48 0V25M20 25V48" fill="none" stroke="#928f49" stroke-width="2"/>','patternTransform="rotate(-19)"');
    defs += pattern("crop",96,26,terrace+'<path d="M-1 2H98" stroke="#fff1b4" opacity=".6"/>','patternTransform="rotate(27)"');
    defs += pattern("reed",32,21,'<path d="M4 12l-2-6m3 6V4m1 8 3-5m8 11-1-8m3 7 3-6m4-4V2" stroke="#546f55" fill="none" stroke-width=".9"/>');
    for (const key of ["cliff","rock","scree","sand","mud","shadow"]) {
        defs += pattern(key,46,24,'<path d="M1 18l5-10 2 5m1 0 4-7 11 2m-10-1-3 10m24-4-4 8m-4-1 3-5" stroke="#332c26" opacity=".24" stroke-width=".9" fill="none"/><path d="M25 20l5-7 12-2M8 8l5-3" stroke="#fff4d3" opacity=".45" stroke-width="1" fill="none"/>');
    }
    for (const key of ["earth","hill","garden","snow","paving"]) {
        defs += pattern(key,43,37,mark(5,7,.6,"#574125",'opacity=".35"')+mark(7,5,.55,"#574125",'opacity=".32"')+
            '<path d="M20 24l4-1M36 31l1-2" stroke="#695637" opacity=".24" stroke-width=".6"/>');
    }
    return '<defs>'+defs+'<pattern id="court" width="7" height="5" patternUnits="userSpaceOnUse">'+
        rect(0,0,7,5,"#f0e1bf")+'<path d="M0 0H7V5H0Z" fill="none" stroke="#a58a62" stroke-width=".35"/></pattern></defs>';
}

function landscape(id) {
    const place = places[id], [x,y,w,h] = place.bounds;
    const base = place.tone==="celestial" ? "cloud" : "earth";
    let land = rect(x,y,w,h,"url(#t-"+base+")");
    for (const [key,shape] of place.terrain) {
        if (key==="contour") {
            land += '<path d="'+shape+'" fill="none" stroke="#455936" stroke-width="1.25" opacity=".44"/>';
        } else {
            const water = ["water","pool","lotus"].includes(key);
            if (water) land += '<path d="'+shape+'" fill="none" stroke="#f9eec7" stroke-width="5" opacity=".72"/>';
            land += '<path d="'+shape+'" fill="url(#t-'+key+')" stroke="'+(water?"#80a59b":"#6f6b4b")+
                '" stroke-width="'+(water?1.8:.95)+'" stroke-opacity="'+(water ? .95 : .5)+'"/>';
        }
    }
    if (id==="SJ") {
        land += study02.trees.map(([e,s,r],i)=>mark(e,s,r,["#6b825d","#8a9c68","#597864"][i%3],
            'stroke="#53634d" stroke-width=".42"')).join("");
    }
    return '<g stroke-linejoin="round">'+land+'</g>';
}

function buildingSymbol(lot) {
    const [x,y]=lot.center, w=lot.w/2, d=lot.d/2, len=Math.max(1,Math.abs(w-d));
    const color=lot.landmark ? "#a04a31" : lot.floors>1 ? "#304e47" : "#727b68";
    const l=w>=d?len:0, v=d>w?len:0;
    const door=offset([0,0],-lot.angle,lot.door[0]-x,lot.door[1]-y);
    return '<g data-lot="'+lot.id+'" transform="translate('+u(x)+' '+u(y)+') rotate('+u(lot.angle)+')">'+
        titleTag(lot.id+" · "+lot.name+" · "+round(lot.w)+" × "+round(lot.d)+" m")+
        rect(-w+.85,-d+1.55,lot.w,lot.d,"#333a29",'opacity=".32"')+
        rect(-w,-d,lot.w,lot.d,color,'class="roof" stroke="#263e38" stroke-width=".58"')+
        '<path d="M'+at([-w,-d])+'L'+at([w,-d])+' '+at([l,v])+' '+at([-l,-v])+'Z" fill="#fff2c6" opacity=".21"/>'+
        stroke([[-w,-d],[-l,-v],[l,v],[w,d]],"#e5d0ab",.46)+
        stroke([[-w,d],[-l,v],[l,-v],[w,-d]],"#e5d0ab",.42)+
        mark(...door,1.05,"#ffe58d",'stroke="#4f361d" stroke-width=".38"')+'</g>';
}

function baseDrawing(id,plan) {
    const tail='stroke-linecap="round" stroke-linejoin="round"';
    let edge="", floor="", deck="", water="", high="", sight="", walk="";
    for (const {kind,width:w,points:p} of plan.ways) {
        if (kind==="wall") {
            edge += stroke(p,"#51483b",w+1.6)+stroke(p,"#94836a",w)+
                stroke(p,"#cebd99",w*.52,'stroke-dasharray="3 2"');
        } else if (kind==="boat" || kind==="flight") {
            water += stroke(p,"#214d51",3.6)+stroke(p,kind==="boat"?"#b5f3dd":"#ffdc83",2.1,'stroke-dasharray="7 5"');
        } else if (kind==="bridge" || kind==="pier") {
            deck += stroke(p,"#553e2b",w+2.5)+stroke(p,"#b78457",w+.6)+
                stroke(p,"#e5bf89",w,'stroke-dasharray="1.9 .65"');
        } else if (kind==="ridge") {
            high += stroke(p,"#464427",3.9)+stroke(p,"#f9cf5d",2.2,'stroke-dasharray="5 3"');
        } else if (kind==="view") {
            sight += stroke(p,"#962e28",Math.max(5,w),'opacity=".32"')+stroke(p,"#882822",1.45,'stroke-dasharray="6 3"');
        } else {
            edge += stroke(p,"#a49471",w+1.4,tail);
            floor += stroke(p,"#fff5d9",w,tail);
            if (kind==="steps") floor += stroke(p,"#9d8b6c",w,'stroke-dasharray=".6 1.5"');
            if (kind==="walk") walk += stroke(p,"#fff2c9",3.8,tail)+stroke(p,"#c35325",2.35,tail);
        }
    }
    const byId = new Map(plan.lots.map(lot=>[lot.id, lot]));
    for (const pair of plan.roofs) {
        const p=pair.map(key=>byId.get(key).center);
        high += stroke(p,"#2a3e35",2.7)+stroke(p,"#fdd673",1.65,'stroke-dasharray="3 1.3"');
    }
    const yards = plan.courts.map(([name,x,y,w,d,angle=0])=>
        '<g transform="translate('+x+' '+y+') rotate('+angle+')">'+titleTag(name+" · "+w+" × "+d+" m")+
        rect(-w/2,-d/2,w,d,"url(#court)",'stroke="#a08a64" stroke-width=".7"')+'</g>').join("");
    const entries = plan.lots.map(lot=>stroke([lot.door,lot.approach],"#fbf1d7",2)).join("");
    const layer = (name,content) => '<g data-layer="'+name+'" pointer-events="none">'+content+'</g>';
    return groundDefs(places[id].tone)+landscape(id)+edge+floor+deck+yards+entries+
        layer("water",water)+plan.lots.map(buildingSymbol).join("")+layer("walk",walk)+
        layer("high",high)+layer("views",sight);
}

function worldDrawing(highlight = [], endpoints = [], network = false) {
    let mask=rect(0,0,2592,2592,"white"), pins="", labels="", lines="";
    for (const [id,[name,,[x,y],box]] of Object.entries(legend)) {
        const active=endpoints.includes(id);
        mask+=rect(...box,"black",'rx="6"');
        pins+='<g data-place="'+id+'">'+titleTag(name)+
            mark(x,y,32,"transparent")+mark(x,y,active?19:13,"none",'class="ring" stroke="'+
            (active?"#ffc451":"transparent")+'" stroke-width="6"')+'</g>';
        labels+='<g data-place="'+id+'">'+titleTag(name)+rect(...box,"transparent",
            'class="ring" rx="7" stroke="'+(active?"#ffbd48":"transparent")+'" stroke-width="6"')+'</g>';
    }
    const routeColors={road:"#9c3524",foot:"#613f31",boat:"#075456",flight:"#7a4c14"};
    if (network || highlight.length) {
        const show = [...routes.keys()].filter(i=>network && !highlight.includes(i)).concat(highlight);
        for (const i of show) {
            const [a,b,kind,name,,,bends]=routes[i];
            const pinsOf = key=>legend[key.split(".")[0]][2];
            const line=[pinsOf(a),...bends,pinsOf(b)];
            const dash={road:"",foot:'stroke-dasharray="10 9"',boat:'stroke-dasharray="19 8"',flight:'stroke-dasharray="4 13"'}[kind];
            const bold=highlight.includes(i);
            lines+='<g data-link="'+i+'" opacity="'+(bold ? 1 : highlight.length ? .45 : .84)+'">'+titleTag(name)+
                stroke(line,"#fff2c9",bold?16:10)+stroke(line,routeColors[kind],bold?9:5,dash)+
                stroke(line,"transparent",24)+'</g>';
        }
    }
    return '<image href="../references/Yunchuan-Map.png" width="2592" height="2592"/>'+
        '<defs><mask id="paper" maskUnits="userSpaceOnUse" x="0" y="0" width="2592" height="2592">'+mask+'</mask></defs>'+
        '<g mask="url(#paper)" stroke-linecap="round" stroke-linejoin="round">'+lines+'</g>'+pins+labels;
}

const labelContext = document.createElement("canvas").getContext("2d");
function labelWidth(name) {
    labelContext.font = "600 12px Segoe UI, sans-serif";
    return labelContext.measureText(name).width;
}

// Place leaders in screen space. Always keep the stations at their proposed coordinates.
function annotations(id, box, width, selected) {
    const [left,top,wide,tall]=box, k=wide/width, height=tall/k;
    const place=places[id], small=width<515;
    const size=small?10:11, radius=small?10.5:12;
    const pins=Object.entries(place.sites).map(([key,[x,y,,name]])=>
        ({key,x:(x-left)/k,y:(y-top)/k,name})).filter(p=>p.x>=0 && p.x<=width && p.y>=0 && p.y<=height);
    pins.sort((a,b)=>Number(b.key===selected)-Number(a.key===selected));
    const occupied=pins.map(p=>[p.x-radius-2,p.y-radius-2,2*radius+4,2*radius+4]);
    occupied.push([0,height-48,138,48],[width-130,height-48,130,48],[width-52,0,52,60]);
    const clear = ([x,y,w,h]) => x>2 && x+w<width-2 && y>2 && y+h<height-2 &&
        !occupied.some(([u,v,a,b])=>x<u+a+2 && x+w>u-2 && y<v+b+2 && y+h>v-2);
    let symbols="", labels="";
    for (const {key,x,y,name} of pins) {
        const chosen=key===selected, outside=key[0]==="H";
        const ink=chosen?"#963418":outside?"#17494c":"#873e2c";
        const nearest=Math.min(...pins.filter(p=>p.key!==key).map(p=>Math.hypot(p.x-x,p.y-y)));
        const r=Math.min(radius+(chosen?1.5:0),Math.max(7.5,(nearest-2)/2));
        const attr='stroke="#fff6d9" stroke-width="1.6"';
        const group='<g data-site="'+key+'">'+titleTag(key+" · "+name);
        symbols+=group+(chosen?mark(x,y,r+5,"none",'stroke="#fff0ac" stroke-width="3"'):"")+
            (outside?rect(x-r,y-r,2*r,2*r,ink,attr+' rx="3"'):mark(x,y,r,ink,attr))+
            axis(x,y+size*.35,key,size,'font-weight="700" text-anchor="middle" fill="#fffae7"')+'</g>';
        if (small && !chosen) continue;
        const w=Math.ceil(labelWidth(name))+14, h=21;
        const first=x>width*.68?-1:1;
        let found=false;
        for (const dy of [0,-22,22,-45,45]) {
            for (const side of [first,-first]) {
                const dx=side*(r+4), l=x+dx-(side<0?w:0), t=y+dy-h/2;
                if (!clear([l,t,w,h])) continue;
                occupied.push([l,t,w,h]);
                labels+=group+stroke([[x,y],[x+dx,y+dy]],ink,1.4)+
                    rect(l,t,w,h,chosen?ink:"#fff7e3",'rx="3" fill-opacity=".96" stroke="'+ink+'" stroke-width=".7"')+
                    axis(l+w/2,t+14.7,name,12,'fill="'+(chosen?"#fff7e3":"#233a34")+'" font-weight="600" text-anchor="middle"')+'</g>';
                found=true;
                break;
            }
            if (found) break;
        }
    }
    return '<g transform="translate('+left+' '+top+') scale('+k+')" font-family="Segoe UI, sans-serif">'+labels+symbols+'</g>';
}

function floorPlan(id, plan) {
    const [name,,items] = places[id].room;
    const lot = plan.lots.find(b=>b.name===name);
    const {w,d,side}=lot, tall="NS".includes(side);
    const {doors,passage}=plan.room;
    const k=Math.min(440/w,258/d), width=w*k, depth=d*k;
    const px=(500-width)/2, py=36;
    const z= depth+90;
    const [cx,cy] = {N:[width/2,0],S:[width/2,depth],W:[0,depth/2],E:[width,depth/2]}[side];
    const sign = "ES".includes(side)?1:-1;
    const inside=[cx-(tall?0:sign*19),cy-(tall?sign*19:0)];
    const outside=[cx+(tall?0:sign*21),cy+(tall?sign*21:0)];
    const across= (x,y) => u(x)+" "+u(y);
    let svg='<svg xmlns="'+ns+'" viewBox="0 0 500 '+u(z)+'" role="img" aria-label="'+esc(name)+' furnished ground plan, door at local '+side+'">'+
        '<g transform="translate('+u(px)+' '+py+')" font-family="Segoe UI,sans-serif" fill="#273b35">'+
        rect(0,0,width,depth,"#f8efd7",'stroke="#344c44" stroke-width="4"')+
        (tall?rect((width-passage*k)/2,2,passage*k,depth-4,"#bdd3c3"):
            rect(2,(depth-passage*k)/2,width-4,passage*k,"#bdd3c3"));
    for (const [wall,along,clear] of doors) {
        const span=[along-clear/2,along+clear/2].map(n=>
            "NS".includes(wall) ? [n*k,wall==="N"?0:depth] : [wall==="W"?0:width,n*k]);
        svg+=stroke(span,"#bdd3c3",5);
    }
    for (const [i,[item,x,y,a,b]] of items.entries()) {
        svg+='<g>'+titleTag(item+" · "+a+" × "+b+" m")+
            rect(x*k,y*k,a*k,b*k,i%2?"#c49c70":"#ae7951",'stroke="#74492d" stroke-width="1.25"')+
            mark((x+a/2)*k,(y+b/2)*k,9,"#334b41")+
            axis((x+a/2)*k,(y+b/2)*k+4,i+1,12,'text-anchor="middle" fill="#fff8e5"')+'</g>';
    }
    svg+=stroke([outside,inside],"#ab4423",2.4)+
        '<path d="M'+across(...inside)+'l'+(tall?"-5 "+(sign*8)+"h10":(sign*8)+" -5v10")+'Z" fill="#ab4423"/>'+
        axis(width/2,depth+41,round(w)+" × "+round(d)+" m   ·   "+side+" entry   ·   "+passage+" m clear strip",14,'text-anchor="middle"')+
        '</g></svg>';
    return svg;
}

function elevation(plan) {
    const p=plan.profile, z=p.map(q=>q.z), top=Math.max(...z), base=Math.min(...z);
    const run=p.at(-1).distance, relief=top-base;
    const xs=q=>28+624*q.distance/run, ys=q=>124-80*(q.z-base)/Math.max(1,relief);
    const line=p.map(q=>[xs(q),ys(q)]);
    let svg='<svg xmlns="'+ns+'" viewBox="0 0 680 166" role="img" aria-label="Walking surfaces over '+run+' metres, height range '+base+' to '+top+' metres">'+
        '<g font-family="Segoe UI, sans-serif" fill="#2a4a3f" font-size="13">'+
        '<polygon points="28,135 '+line.map(at).join(" ")+' 652,135" fill="#a4b197" fill-opacity=".65"/>'+
        stroke(line,"#994128",2.8)+stroke([[28,135],[652,135]],"#ad9c78",1);
    let last=-Infinity;
    p.forEach((q,i)=>{
        const x=xs(q),y=ys(q);
        const edge=i===0 || i===p.length-1;
        svg+=mark(x,y,edge?4.5:3.25,"#863c2b",'stroke="#fffee9" stroke-width="1.2"');
        if (!edge && (x-last<86 || 652-x<86)) return;
        last=x;
        const label=q.key || q.name;
        const align=i===0?"start":i===p.length-1?"end":"middle";
        svg+=axis(x,y-13,(label?label+"  ":"")+heightText(q.z),14,'font-weight="600" text-anchor="'+align+'"')+
            axis(x,153,round(q.distance)+" m",13,'text-anchor="'+align+'"');
    });
    return svg+"</g></svg>";
}
