// The envelope crosses the original north and west drawing margins. Keep the Study 02 origin.
places.SJ = {
    region: "Eastern delta", title: "A load above the tide", datum: "estuary water", tone: "delta",
    openings: [[12,2.4]],
    bounds: [-216,-176,864,800],
    lead: "Look past a hanging tea chest. A skiff disappears behind the market and comes out beneath a different bridge. On the way back, look between the two decks for the sheltered market stair.",
    terrain: [
        ["water","M-220 -180H660V640H-220Z"],
        ["earth","M-220 -180H660V640H500L350 598Q306 552 240 535L137 508 86 483 96 457 151 421 108 413 65 426 48 389Q61 376 117 378Q218 375 252 289Q282 208 205 158Q142 120 57 137L34 99 58 62 20 36-36 29Q-120 -8 -220 51Z"],
        ["earth","M39 219L79 190 127 182Q188 185 207 231L213 266Q206 306 165 327L96 338 73 312 47 311 58 275 31 251Z"],
        ["hill","M-218 -178H654V617L416 535 310 441 378 306 346 163 254 36 104 -6-180 -43Z"],
        ["grove","M305 -177H650V320L526 244 474 99 424 24 281 -28Z"],
        ["orchard","M-173 -170H192L281 -47 215 9 74 -28-160 -50Z"],
        ["rock","M223 503L354 446 466 504 564 599 344 585Z"],
        ["water","M254 245H277V252L271 256 253 256Z"],
        ["contour","M265 -91Q488 46 472 193T421 433M389 -93Q514 75 506 217T489 429M-51 -83Q113 -37 249 -53"]
    ],
    sites: {
        D1:[82,229,2,"Twin-Ford Wharves","Leave the sling sweep empty on the west face. A salt-white rope passes through a repair room into the Black-Market Den. Leave by the second door for the lighter landing."],
        D2:[178,284,4,"Canal Market","Follow the dry packing bench around the 24 × 15 m warehouse. A missing awning makes room for a water stair. The last bend admits the whole south arch."],
        D3:[178,93,8,"Guild and Customs","Carts climb the 6 m north deck. Compare two stamps in the Customs House or wait for the guild runner under the second gate. Keep a covered pedestrian route outside both queues."],
        D4:[291,259,10,"Lantern Street","Reach the Martial Hall from the screened bank walk. The 18 × 24 m practice floor has two public exits. Follow the covered return north into the Grand Teahouse or look southwest to the unlit beacon."],
        D5:[387,82,32,"Orchard terraces","Potters walk to the communal well while carriers take the garden bends. A half-finished bolt faces the rill from the loom house. Look back between the walls for both arms of the channel."],
        D6:[159,470,24,"Shrine and signal","Behind the watch cottages turn back into the wind. Count the low shrine and roofed tower as one precinct. At E151 S470 a +34 m brazier stands above the sheltered watch store."],
        H1:[66,-112,17,"Pear gate","Beyond E251 S−23, turn northwest past the high orchard. Rest a cart in a 6 × 12 m recess and see the last roof disappear below a cut in the hedge. Wheel ruts and an open ditch continue to the feeder bridge."],
        H2:[-145,449,0,"Leeward boarding buoy","Board at the west pier. Swing south past the market nose before making for the split skyline. Fit a boarding ring and two low recovery steps here. Leave uninterrupted water between the cities."],
        H3:[551,-41,38,"Shell ridge","Take the upper track where the carriers turn west. A basket of sharp discards hangs above the rock stair. Find a clean path to the eel camps by staying above its white spill."],
        H4:[-159,102,0,"Sounding poles","Read the depth cuts while approaching the inspection quay. Keep the first pole well off the skiff line and the boat queue clear of the island. A cutter can drift back to the sand tongue."],
        H5:[409,516,27,"Watch pasture","A keeper’s family cuts hay behind the headland. Step past a trough to frame the upper signal above the tea shelter and herb shop. The unguarded escape from a shore pursuit ends here at a return stair, outside the shrine."],
        H6:[-59,-35,6,"Silt garden","A ditch tender lifts mud from a settling bed and spreads it on a low orchard. Step between the baskets to see a levy tally concealed under the barrow. Rejoin the high road by the drain."]
    },
    walk: [4,"162,325,4 162.78,327.35,4 168.634,344.902,8 176.03,367.09,5.6 183,388,5.6 210,367,6.4 230,337,7.2 250,307,8.4 264,286,9.4 274,271,10 274,259,10 282,259,10 D4"],
    ways: [
        ["bridge",6,"140,184 141,126"],["bridge",5,"162,325 183,388"],
        ["street",4,"251,-23 184,-52 126,-95 H1 -15,-119 -112,-94 -215,-113"],
        ["trail",3,"H1 30,-62 H6 -124,-56 -112,-94"],
        ["trail",3,"413,27 457,5 503,8 H3 605,-116 623,-176"],
        ["trail",3,"321,416 372,438 398,477 H5 357,523 302,502 251,494"],
        ["pier",4,"42,236 8,231"],["pier",4,"63,299 55,300 26,310"],
        ["pier",4,"259,208 243,208"],["pier",3,"264,243 258,243"],
        ["boat",9,"8,231 -54,282 -61,378 H2 -216,491"],
        ["boat",9,"-18,354 -61,378"],["boat",9,"-12,163 -71,134 H4 -216,94"],
        ["view",8,"D4 151,470"],["view",3,"H5 151,470"]
    ],
    courts:[["Rest bay",106,-89,12,6],["Cut hay",431,495,18,14]],
    houses:[], lanes:[],
    traverse: "Walk the 245 m from the market to the practice floor. Watch the landing lamps replace the skiff, pass two sheltered pinches and turn east at the end of the wall. Take the tea gallery and north bridge home. Carts stay north. On a roof run, come down to the public decks before changing banks.",
    job:["The second tally","A porter’s tea chest weighs less at the scales than at the sling. Take a clerk to compare worn bindings in the warehouse or trail a runner to the silt garden. A witnessed match releases the family’s cart. Selling the hidden tally wins a den contact and a more thorough inspection next trip. After defeat recover the torn tag from the repair bench."],
    life:"Weavers bring meals down at dawn. Clerks send marked chests back across the bridge by noon. At dusk the teahouse takes the last crockery and returns empties beneath the gallery. After closing the shop screen shuts and the side door stays usable. Rain darkens the sling rope before it reaches the dry bench.",
    section:"Keep the island at +2 to +4 m. Reserve 8 × 5 m under both bridges for the skiff. The south deck has a 20 m arch and a +8 m crown. At the orchard turn begin the drop outside Study 02. Test a laden descent to the pear gate and a separate foot ascent to the shell ridge.",
    room:["Martial Hall","Enter west from the practice floor. Keep a 2 m internal veranda, a 12 × 16 m training floor and two end strips. Store long weapons lengthwise. Test a full staff sweep and the turn back into rain.",[
        ["Staff cradles",3,0.5,9,1.2],["Practice pads",10,2,2,1.6],["Robes",3,21,4,2],["Spare mats",9,21,4,2]
    ]],
    tests:[
        ["D4","D6","Rain and clear dawn","From the yard centre keep the unlit tower in the 8 m strip with water on the right. Repeat the full SJ-01 to SJ-05 walk."],
        ["H1","D5","Wind after rain","The orchard hides the city on the way out. The rill and two channels lead home. A loaded cart must clear the waiting bay."],
        ["H2","D1","Unlit noon and dusk","Turn through the gap between the two ports. Separate hoist, inner arch and tower without adding a causeway or a third bridge."]
    ]
};
