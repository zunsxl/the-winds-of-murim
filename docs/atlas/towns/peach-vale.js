places.PV = {
    region:"Southern orchards", title:"The tree with two names", datum:"lower orchard pond", tone:"fields",
    bounds:[0,0,574,454],
    lead:"A peach branch sticks through a hole in the orchard wall. On one side a faded strip of cloth names the household. On the other a new graft bears a different name. Follow the cut bank to the place where both families sharpen their knives.",
    terrain:[
        ["orchard","M0 0H574V454H0Z"],
        ["hill","M0 0H316L300 71 205 105 145 159 101 214 124 293 80 354 0 374ZM366 0H574V120L467 87 392 113Z"],
        ["earth","M124 164L207 113 271 116 341 135 363 222 318 260 216 264 119 236ZM159 308L253 289 341 291 381 327 331 364 172 371Z"],
        ["rock","M0 188L88 194 81 238 131 254 103 282 79 308 28 308 0 252ZM385 165L425 134 425 201 405 236 375 244Z"],
        ["blossom","M26 79L121 40 176 117 100 169 22 138ZM289 37L356 65 390 133 303 125 250 87ZM133 372L251 382 321 454H121ZM431 18L553 0 535 86 436 93ZM356 236L306 274 260 259 307 223Z"],
        ["field","M460 283L574 248V384L475 369Z"],
        ["water","M448 102Q476 97 504 104L513 74Q485 57 515 49Q544 50 523 74L516 107Q548 112 574 152V208Q557 254 491 248L452 278 446 290 471 313 458 332Q389 350 389 320T432 289L439 269 425 257 316 278 230 274 157 290 94 280 65 266 71 254 96 268 157 278 229 262 315 266 406 246Q375 212 424 187Q451 170 424 151Q411 119 448 102Z"],
        ["reed","M470 224L505 219 543 231 486 243Z"],
        ["blossom","M379 369L393 341 453 353 456 374Z"],
        ["garden","M176 187L267 193 284 235 220 259 171 240Z"],
        ["contour","M0 33L88 21 170 88 206 86 231 53M91 157Q160 112 178 81M359 76L404 98 386 173 372 218M99 343L145 308 213 288 270 290M280 396L191 400 122 427"]
    ],
    sites:{
        D1:[225,138,17,"Cutting house","An old branch emerges through the earth wall above a rack of marked pruning knives. Bring a scion down from the saddle and match the cut at the north bench. A clean side gate lets a family move past the morning lesson."],
        D2:[301,164,14,"Names court","A pair of raised timber porches share a table of split bamboo labels. Find the same old tree listed under two families. An elder in the eastern corner offers to witness a new name if both growers attend."],
        D3:[360,231,11,"Blossom cut","Lime chips give way to fine red clay under the wall. Turn at a cleft in the rock to see a flowering crown above the water. Take a damp graft wrap to the pool or cross the low bench bridge with a barrow."],
        D4:[333,326,8,"Preserve yard","Carriers lash three jars to a frame on the clean north side of the yard. Test a ceramic stopper by turning a jar over the drain. Wait under the covered return while kettles are hauled through the west door."],
        D5:[220,228,14,"Knife school","Pruners practise one slow cut against reed bundles by the wall. A travelling swordswoman uses the cleared floor after work. Join a bout, or watch from the low north bench and spot a maker’s mark in the grip."],
        D6:[184,341,10,"Nursery houses","Families keep young trees above the wet lower ground. The outside of the lane carries low drying roofs. The inside carries two steps into kitchens where a visitor can warm their hands and borrow a dry wrap."],
        H1:[526,390,6,"Jar grass","Carters heading to Plum Ferry weave a rough grass lip along the outside bend to catch rolling jars. The reed lashings keep a perfect ring where an empty place has opened in a load."],
        H2:[162,45,29,"Last graft","Tie a green cutting below the last fence before the saddle to Bellwater. A slotted stone bench under the branches takes a porter’s load. Winter pruning exposes the same row of knots all the way down to the houses."],
        H3:[48,235,9,"Swallow mouth","The irrigation run ends at a slot in the limestone. Follow scraps of fruit paper to a stone lip. A maintenance ledge beside a pear trellis leads west toward Sunken Court, out of reach of the spring surge."],
        H4:[97,399,12,"Old seed garden","A single knotted trunk stands in an abandoned bed. A raised branch scar repeats the mark on the old pruning knife. Sit on the spring-facing stone for secluded practice. A broken stile leads back to the nursery."],
        H5:[490,64,18,"Cold spring","Cotton bundles of scions cool in the moving water. Distinguish a damp outer cloth from a dry core. The open strip beside the catch pool is the only place on this walk to see both the wall bend and the southern fields."]
    },
    walk:[4,"H2 193,96,23 D1 269,164,15 D2 333,164,14 360,189,12 D3 360,250,11 360,281,11 D4 390,372,7 479,385,6 H1"],
    ways:[
        ["trail",3,"142,0 H2"],["street",4,"H1 574,417"],
        ["trail",3,"0,252 H3 103,221 141,186 179,195 D1"],
        ["street",4,"179,195 D5 268,228 301,206 D2"],
        ["street",4,"D5 216,262 216,298 D6 258,326 D4"],
        ["bridge",4,"360,250 360,281"],["bridge",4,"216,255 216,287"],
        ["trail",3,"D6 139,375 H4 81,359 110,325 110,291 103,221"],
        ["bridge",3,"110,291 107,256"],["trail",3,"360,189 365,129 420,96 H5"],
        ["steps",3,"D3 376,226 387,218 391,220"],["trail",3,"D4 310,376 250,408 175,400 139,375"],
        ["wall",1.2,"191,139 203,149 207,150"],["wall",1.2,"217,153 226,155 256,175"],["wall",1.2,"344,141 350,161 356,167"],["wall",1.2,"366,177 370,181 373,210"],
        ["wall",1.2,"344,189 345,201"],["wall",1.2,"346,213 346,225 334,249"],["view",5,"D3 442,198"],["view",4,"H4 D6"]
    ],
    courts:[
        ["Knives",225,138,20,14],["Naming",301,164,24,22],["Training",220,228,24,20],
        ["Packing",333,326,25,18],["Saplings",183,342,20,14],["Catch grass",524,388,18,9]
    ],
    houses:[
        ["D1","Cutting house",235,115,24,14,2,"S",235,143.91],
        ["D2","East lineage room",319,137,18,12,1,"S",319,164],
        ["D2","West lineage room",281,137,18,12,1,"S",281,164],
        ["D3","Wrap keeper",334,207,13,11,1,"E",360,207],
        ["D4","Kettle house",370,311,19,18,1,"W",342,311],
        ["D5","Pruners’ hall",225,202,24,13,1,"S",225,228],
        ["D6","Night nursery",159,319,17,11,1,"S",159,359.9],
        ["H5","Spring shelter",464,59,15,9,1,"S",464,75.9]
    ],
    lanes:[
        ["D1","149,187.89 174,193.82",3,"Sharpening wheel|Blade wraps|Reed ties","Chisel maker|Stick tea|Porter mats",7],
        ["D2","301,181 301,199",4,"Records loft/2|Green ink","Wedding coats/2|Ancestor lamps",8],
        ["D5","238,228 267,228",4,"Bamboo staff|Reed targets|Hand salve","Grip carver|Wall chalk|Red cord",7],
        ["D4","267,326 314,326",4,"Broken jars|Stopper trial|Clay seals|Packing straw|Pan repair","Sugar store/2|Slice kitchen|Peel cakes|Preserve broker/2|Fruit pulp",8],
        ["D6","200,337.76 247,328.23",4,"School meals|Tree ties|Seed family/2|Twine loops","Grafting family/2|Drying loft/2|Basket family|Shoe mending",8],
        ["D6","188,401.39 240,406.93",3,"Borrowed quilts|Tea room/2|Plaster worker|Scion family/2|Herb room","Widower’s kitchen|Seed drawers|Nursery tutor/2|Stone shoes|Lantern repairs",7],
        ["D4","399,373.31 466,383.1",4,"Jar tally|Ceramic cups|Creek runner|Lashings|Cover cloth/2|Jar porter","Rope brake|Cart axles|Mule stable|Travellers’ rooms/2|Sweet rice|Pot lids",8]
    ],
    traverse:"Walk from the last graft to the knife rack and the naming table. A short passage between the orchard walls hides the pool to the east. At the opening step down to wet a wrapping, then take the level bridge to the preserve yard. Bring the full barrow back by the second crossing beside the school. The cut bank replaces the flowering skyline on the return.",
    job:["Two hands on the knife","Two growers claim a fruitful graft. Compare the old blade against the tree scar, then ask them to share the cut at the naming table or bring one grower a fresh slip in private. A shared name opens a joint lesson at the school. A private gift puts your mark on a shipment bound for Plum Ferry. If the branch dries, recover a wrapped sister cutting at the spring."],
    life:"Before the sun clears the bank an apprentice soaks the outside wraps. A knife master sends labelled cuttings to the nursery. Families return bruised fruit to the kettles and save a spoonful of syrup for the apprentice. At closing, cloth screens fold and the fire is banked. Rain mats the petals into the ditch below an untouched band under the eave. In winter red graft ties replace the bloom.",
    section:"Face the cutting house south from a stone sill. Carry the 4 m lane between sloped earth walls on a lime footing with a tiled cap. Stop the right wall before the view of the cut opens. Set two 8 m beams on a centre bent at the intake, with stone rests on both banks. Keep the +11 m deck level and widen the downstream seat by 2 m so a carrier can put down a basket.",
    room:["Cutting house","Cross a recessed threshold beside the wet basket. A light slot in the north wall illuminates two different cuts on one branch. The low visitor bench stays out of reach of the blades. Return the knife at the rack before climbing to the seed loft.",[
        ["North cutting bench",2,1,8,2],["Whetstone",2,5,3,3],["Knife pegs",1,10,6,2],["Scion cradle",14,1,5,4],["Dry bench",15,9,4,2],["Loft stair",21,2,2.5,10]
    ]],
    tests:[
        ["D2","D3","Spring morning","The earthen bend screens the pond. At the rock cut keep a pink crown above a dark lip, cool water beneath and the bridge seat clear of the traveller."],
        ["D3","D4","Rain after picking","Walk a full barrow over the deck while a second carrier waits on the widened seat. Preserve a matte retreat to the packing bench."],
        ["H4","D6","Winter dusk","Trace the nursery lane by the branch cuts and warm kitchens without petals. The bare graft scar needs to survive a turn back toward the seed tree."],
        ["D5","D1","Midday practice","Keep the blade against quiet plaster. Stage both the spectator and the returning basket outside the sweep and the public approach."]
    ]
};
