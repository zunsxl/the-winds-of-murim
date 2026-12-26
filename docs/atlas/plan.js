// Drawing units are horizontal metres east / south. Clockwise from the east axis.
// Local heights are walking surfaces. The world painting has no metric projection.
const point = (place, key) => place.sites[key] || key.split(",").map(Number);
const path = (place, keys) => keys.split(/ +/).map(key => point(place, key).slice(0, 2));
const gap = ([x, y], [u, v]) => Math.hypot(u - x, v - y);
const round = n => Math.round(n * 100) / 100;
const degree = Math.PI / 180;
function offset([x, y], angle, u, v) {
    const c = Math.cos(angle * degree), s = Math.sin(angle * degree);
    return [x + c*u - s*v, y + s*u + c*v];
}

function profile(place) {
    if (place === places.SJ) return study02.profile.map(([x,y,z,name,distance]) =>
        ({key: name === "Centre" ? "D4" : "", name, at:[x,y], z, distance}));
    const stations = [];
    let distance = 0, previous;
    for (const key of place.walk[1].split(/ +/)) {
        const p = point(place, key);
        if (previous) distance += gap(p, previous);
        previous = p;
        if (p.length > 2) stations.push({
            key: place.sites[key] ? key : "", name: p[3] || "", at: p.slice(0, 2),
            z: p[2], distance: round(distance)
        });
    }
    return stations;
}

function makePlan(id) {
    const place = places[id], lots = [], ways = [], roofs = [], counts = {};
    function way(kind, width, keys) {
        ways.push({kind, width, points: typeof keys === "string" ? path(place, keys) : keys});
    }
    function building(area, name, x, y, w, d, floors, side, ax, ay, angle = 0, key, landmark = true) {
        counts[area] = (counts[area] || 0) + 1;
        const door = {N:[0,-d/2], S:[0,d/2], W:[-w/2,0], E:[w/2,0]}[side];
        const lot = {
            id: key || area + "-" + String(counts[area]).padStart(2, "0"),
            name, area, center: [x,y], w, d, angle, floors, side, landmark,
            door: offset([x,y], angle, ...door), approach: [ax,ay]
        };
        lots.push(lot);
        return lot;
    }

    // Keep Study 02 IDs, doors, alignments, two crossings and roof pairs intact.
    if (id === "SJ") {
        study02.streets.forEach(([width, points]) => way("street", width, points));
        way("boat", 8, study02.water);
        study02.lots.forEach(([key, name, x, y, w, d, a, f, side, tx, ty], i) =>
            building(key.split("-")[0], name, x, y, w, d, f, side, tx, ty, a, key, i < 8));
        roofs.push(...study02.edges);
    }
    way("walk", ...place.walk);
    place.ways.forEach(row => way(...row));
    place.houses.forEach(row => building(...row));

    // A frontage includes its whole street. Divide each side into the listed tenancies
    // in walking order. Set back the counter from the clear way. Keep gaps for runoff.
    for (const [area, keys, clear, left, right, depth = 10, setback = 2] of place.lanes) {
        const [start, end] = path(place, keys);
        const a = Math.atan2(end[1]-start[1], end[0]-start[0]) / degree;
        way("street", clear, [start, end]);
        for (const [bank, list] of [[-1,left],[1,right]]) {
            if (!list) continue;
            const names = list.split("|");
            const bay = gap(start, end) / names.length;
            let last;
            names.forEach((entry, i) => {
                const [name, floors = "1"] = entry.split("/");
                const span = bay - (i % 3 === 0 ? 2.4 : 1.8);
                const d = depth - (i % 3 === 1 ? 1.5 : 0);
                const distance = (i + .5) * bay;
                const center = offset(start, a, distance, bank * (clear/2 + setback + d/2));
                const lot = building(area, name, ...center, span, d, +floors, bank < 0 ? "S" : "N",
                    ...offset(start, a, distance, 0), a, null, false);
                if (last && last.floors === lot.floors) roofs.push([last.id, lot.id]);
                last = lot;
            });
        }
    }
    const courts = (place.courts || []).slice();
    if (id === "SJ") {
        for (const [name,x,y,w,d] of study02.courts) courts.push([name,x+w/2,y+d/2,w,d]);
    }
    // Openings run from the west end of a horizontal wall or north end of a vertical wall.
    const hall = lots.find(l=>l.name===place.room[0]);
    const passage = place.passage ?? 2;
    const span = "NS".includes(hall.side) ? hall.w : hall.d;
    const primary = place.openings || [[span/2,passage]];
    const doors = primary.map(([start,width])=>[hall.side,start,width]).concat(place.sideDoors || []);
    const areas = localAreas(place,lots,courts,ways);
    return {ways, lots, courts, roofs, areas, profile:profile(place), room:{passage, doors}};
}

// Fit a district to its assigned buildings and the nearby open spaces. The frame
// is for inspection only. It is not a parcel boundary or a land-area estimate.
function localAreas(place,lots,courts,ways) {
    const sites=Object.entries(place.sites);
    const nearest = ([,x,y]) => sites.reduce((best,row) =>
        gap(row[1],[x,y])<gap(best[1],[x,y]) ? row : best)[0];
    const result={};
    for (const [key,station] of sites) {
        const members=lots.filter(l=>l.area===key);
        const spaces=courts.filter(c=>nearest(c)===key);
        const points=[station];
        function extend(center,w,d,angle=0) {
            for (const sign of [-1,1]) for (const side of [-1,1])
                points.push(offset(center,angle,w*sign/2,d*side/2));
        }
        for (const lot of members) {
            extend(lot.center,lot.w,lot.d,lot.angle);
            points.push(lot.approach);
        }
        for (const [,x,y,w,d,a] of spaces) extend([x,y],w,d,a);
        const east=points.map(s=>s[0]), south=points.map(s=>s[1]);
        const minX=Math.min(...east),maxX=Math.max(...east),minY=Math.min(...south),maxY=Math.max(...south);
        const [,,wide,tall]=place.bounds;
        const span=Math.max(maxX-minX+60,(maxY-minY+60)*wide/tall,Math.min(175,wide*.32));
        const approaches=[];
        for (const way of ways) {
            if (["view","wall"].includes(way.kind) || !way.points.some(p=>gap(p,station)<.01)) continue;
            if (!approaches.some(a=>a.kind===way.kind && a.width===way.width))
                approaches.push({kind:way.kind,width:way.width});
        }
        result[key]={
            focus:[(minX+maxX)/2,(minY+maxY)/2,Math.min(wide,span)],
            lots:members.map(l=>l.id), spaces:spaces.map(c=>c[0]), approaches,
            ground:round(members.reduce((s,l)=>s+l.w*l.d,0)),
            gross:round(members.reduce((s,l)=>s+l.w*l.d*l.floors,0))
        };
    }
    return result;
}

// Reverse travel keeps the same two ends, width and gap. Each end has a different cue.
function exits(id) {
    return routes.flatMap(([a,b,mode,title,length,width,,out,back], i) => {
        if (b.startsWith(id+".")) [a,b,out,back] = [b,a,back,out];
        if (!a.startsWith(id+".")) return [];
        const [to, arrival] = b.split(".");
        return [{index:i, from:a.split(".")[1], to, arrival, mode, title, length, width, out, back}];
    });
}
