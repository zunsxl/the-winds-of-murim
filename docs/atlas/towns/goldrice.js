places.GR = {
    region:"Eastern delta", title:"The wind arrives first", datum:"main irrigation cut", tone:"fields",
    bounds:[0,0,572,456],
    lead:"Stand in the shade of the sluice. Before a traveller rounds the next bend a dark patch moves across the seed heads. Walk into its path and the distant signal tower appears above the low plank crossing.",
    terrain:[
        ["field","M0 0H572V456H0Z"],["earth","M77 89L182 56 265 88 295 181 351 211 322 301 208 352 42 325 67 233 126 190Z"],
        ["reed","M295 0L374 8 359 99 316 125 277 61ZM440 353L572 387V456H445Z"],
        ["orchard","M0 7L95 0 121 63 33 118 0 85Z"],
        ["water","M380 0Q352 84 392 161L394 236 403 306Q399 388 342 456H370Q425 386 421 305L412 233 411 156Q368 58 405 0Z"],
        ["water","M0 357L226 380 357 347 409 344 410 351 363 354 228 388 0 366ZM326 214L402 237 402 243 326 221Z"],
        ["crop","M255 14L275 92 360 147 367 203 307 181 285 99 201 23ZM388 254L387 315 329 307 336 250ZM458 180L562 164 571 238 449 244Z"],
        ["contour","M2 137L101 92 166 14M22 221L84 205 112 158M103 345L214 369 349 331M437 12L457 115 543 144"]
    ],
    sites:{
        D1:[328,232,3,"Sluice shade","Step out from beneath a deep lintel beside the wicket crank. A cracked peg rattles before the gust reaches the grain. Leave one triangular pocket uncut across the path to carry the wind toward the tower."],
        D2:[410,278,2,"Plank crossing","Only the low guard and two figures break the field. A 3 m plank way serves walkers, grain barrows and a tied skiff. Stop to untangle a floating scare line. Carts use the wider north crossing."],
        D3:[211,217,5,"Share floor","The weighing side runs along the north wall of the yard. Two baskets of identical size carry different coloured fibre knots. Return a marked share before the drum sounds. Leave the centre open for a friendly bout."],
        D4:[116,299,4,"Drying barns","Turn a rack along the outside loading bay. The shaded floor under the granary has one unfilled bay and a clean band where sacks are dragged. A high side walk returns to the counting room."],
        H1:[531,351,4,"Stubble lip","The road bends toward the split willow. A broken wheel leaves a drag mark down to a patch of harvested ground. Wait behind the stubble for a runner from the span."],
        H2:[48,73,9,"Long levee","Firm soil carries the city’s tax grain. Reeds change to short-cut grass at a flood mark. A 10 m wide passing table allows a mounted escort to reverse before the queue."],
        H3:[503,57,3,"Outer paddies","Follow raised paths between straight rows until the water loses its regular edges. A tethered ox finds the firm route into the marsh. Give the reins back at the survey pole."],
        H4:[34,320,5,"Wagon turn","The nearest cart bridge over the main river lies farther west. Relay an axle here beside the tow shed. Fresh silt identifies the wheel that has come from the south bank."],
        H5:[297,410,1,"Seed raft","Bring seed to a low landing beyond the drainage ditch. A covered basket of last year’s grain lies beneath a loose board. During spring flooding, pole back to the plank crossing."]
    },
    walk:[3,"D1 351,250,2.6 378,254,2.2 D2 449,284,2 489,326,3 H1"],
    ways:[
        ["street",5,"0,59 H2 139,123 D3 265,221 D1"],["street",5,"D3 164,259 D4 H4 0,308"],
        ["street",5,"139,123 96,179 70,235 D4 201,314 276,279 D1"],
        ["street",4,"139,123 233,112 280,149 329,141 404,124 455,106 H3 572,44"],
        ["trail",3,"D3 241,174 280,149"],["street",5,"455,106 492,179 506,265 H1 572,357"],
        ["bridge",6,"365,132.84 404,124 425,116.59"],["bridge",3,"391,263.75 D2 429,280.92"],
        ["trail",3,"D4 165,344 198,387 237,421 H5"],["bridge",3,"184,368.76 198,387 205,393.1"],
        ["pier",3,"H5 354,416 385,408"],["boat",5,"385,408 406,361 412,303 D2"],
        ["view",4,"D1 D2 555,348"]
    ],
    courts:[["Share",211,217,24,22],["Drying",116,299,30,18],["Turn",48,73,16,10]],
    houses:[
        ["D1","Crank house",308,206,16,10,1,"S",308,228.5],
        ["D3","Share hall",211,181,28,15,2,"S",211,217],
        ["D4","Raised granary",108,327,24,14,2,"N",108,301.05],
        ["H4","Axle shed",45,294,14,11,1,"S",45,317.2]
    ],
    lanes:[
        ["D3","164,155.64 186,184.36",5,"Scales/2|Stamp ink|Husk trays","Farm tea|Spare rope|Mallets",8],
        ["D3","161,120.43 223,113.17",4,"Weigh family/2|Seed family|Thresher house|Miller’s aunt|Old weaver/2|Cloth mender|Brush house","Lime bowls|Barrow maker|Basket awls|Guest room/2|Paddy shoes|Stem mats|Binding reed",9],
        ["D4","139,303.06 193,312.59",5,"Sheaf guards|Drying room|Mice screens|Rice wine|Loading pens","Husk bin|Chaff furnace|Puffed grain|Ash pot|Dyer’s store",8],
        ["D4","88,260.04 104,282.3",5,"Crew meals|Bran cakes|Rope cover","Farm couple|Dray house|Rake repair",7],
        ["D1","245,219.47 296,226.41",5,"Peg turner|Rope spool|Wicket tally/2|Bank keeper","Flood marks|Drain tools|Sluice family/2|Boot shed",7]
    ],
    traverse:"Walk out of the sluice shadow at a measured pace. The board flexes slightly at the tie point. Run the reverse route to see the black lintel against the crop. A full grain cart goes north around the channel, while a walker brings a message back along the narrow bank. From the seed raft use the shallow cut or the footway.",
    job:["One measure for seed","A widow’s seed share is mixed with a taxed delivery. Compare the fibre knots, then turn a wheelbarrow toward the raft or present both baskets in the crowded yard. Saving the seed brings spring labour to the sluice. A public ruling makes the clerk accept your marks in Danyang. If the convoy leaves first, the chaff bin holds the copy tag."],
    life:"A tender pulls the pin at dawn. Growers test the water by watching bits of straw reach the plank. Children bring tea to the rack turners. At closing, racks fold and the household retrieves the pin. After rain keep the earth cool below the lit tips. Flooded spring plots carry a gust as ripples instead of gold.",
    section:"Let the top rail of the low crossing stay below a standing eye. Use two 9 m fields between three bents across the channel. Keep a 4 m open bay for the little skiff to tie up south of it. Set the plank 2 m above the water and step down on the dry side. Keep the near crop within reach of a lowered hand.",
    room:["Crank house","The south entry opens to the dry side of the peg wall. Run the line to a small service opening on the east return. The next keeper can pass a seated tender without leaving the room.",[
        ["Spare pins",1,1,4,2],["Oil bench",1,6,5,2],["Crank drum",11,2,4,4],["Tally shelf",10,8,5,1]
    ]],
    tests:[
        ["D1","D2","Autumn, low sun","Compare the simulated sun to isolated 10° and 6° trials, then noon and reverse. Keep earth cool, tips moving together and one distant signal. Repeat on the normal clock."],
        ["H1","D1","Spring flood","Trace the bank through reflections. A walker, a low plank and an approaching barrow stay separate against the flooded plots."],
        ["D4","D3","Noon dust, then rain","Move a loaded rack past two figures. Protect a dry exit and let chaff collect only under the leeward wall."]
    ]
};
