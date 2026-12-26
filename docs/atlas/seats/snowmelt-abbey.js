places.SA = {
    sideDoors:[["N",12,2]],
    region:"Northern ascent", title:"The weight of a stranger", datum:"foot of the lake stair", tone:"alpine",
    bounds:[0,0,560,480],
    lead:"From the lake the abbey looks shut. Climb beside a thread of steam and a novice slides a panel back for a traveller with both hands full. In the yard above, two novices lift a practice litter. At a tap of the rear pole, they exchange ends without setting it down.",
    terrain:[
        ["snow","M0 0H560V480H0Z"],
        ["cliff","M0 0H197L166 25 105 21 43 95 0 143ZM280 0H434L420 43 358 42 328 65 294 32 226 56ZM560 46V240L503 252 482 203 496 149 471 117 534 94ZM0 289L58 273 96 320 83 359 0 392Z"],
        ["rock","M26 178L89 124 145 152 192 120 236 86 305 67 363 71 420 100 467 79 497 165 463 270 383 342 303 360 155 389 103 327 126 241 53 266Z"],
        ["pine","M0 195L0 149 104 86 154 96 134 150 56 171ZM447 266L560 221V342L483 348 438 318ZM105 421L188 368 259 383 249 450 170 480H82ZM312 395L413 349 497 414 557 407V480H264Z"],
        ["earth","M101 316L134 205 122 122 191 99 211 169 287 159 313 204 359 236 353 332 238 357 173 371Z"],
        ["paving","M152 102H263V242H152ZM247 67H378V166H247ZM253 176H379V266H253ZM174 277H366V335H174ZM418 130H482V254H418Z"],
        ["garden","M426 137H473V166H426ZM201 181H239V207H201ZM196 317H232V332H196Z"],
        ["ice","M413 56Q420 12 462 21T470 49L444 70Z"],
        ["water","M450 35Q404 46 394 100L394 304Q370 350 315 375L291 405 201 452 187 480H201L214 458 298 413 322 383Q379 357 402 306V103Q411 56 454 45Z"],
        ["contour","M0 130L102 31 184 47 304 12M14 206L107 154 93 231 107 294M100 390L122 356 169 386 278 368M118 405L180 397 259 382M434 105L491 61 553 82M516 169L538 139 560 140M402 367L442 354 519 439"]
    ],
    sites:{
        D1:[154,348,18,"Brush gate","Dry reeds stand in a low stone trough to brush snow from boots and stretcher poles. Stow a pack against the inner wall. The path divides here between a shallow hospital ramp and the guest stair."],
        D2:[268,305,28,"Open kitchen","A deep serving hatch faces a 26 × 18 m court. Set an empty bowl on the outside rail before approaching the hot counter. The split queue leaves a public way for alms porters coming across the rill."],
        D3:[322,218,34,"Relief court","Turn a weighted litter on a 24 × 28 m floor between two moving staves. Watch a partner’s free hand to time the handover. Learn the same turn empty-handed to slip a staff thrust and take the attacker’s wrist."],
        D4:[322,121,42,"Hall of the first thaw","A long bronze channel beneath the eave receives meltwater a drop at a time. Sit in the lee of the west door. During a meditation exercise a single ribbon lifts toward the source. Keep the snowy ridge visible between two roof returns."],
        D5:[459,186,35,"Quiet cells","The far bank holds a small archive, two sleeping cells and a copier’s porch. Turn a page at the desk when the kitchen gong reaches the gorge. The roof over the porch falls short of the view toward the western stair."],
        D6:[177,217,29,"Rescue cloister","Set a stretcher down on a dry platform between the infirmary and the supply rack. Tea from the rear stove reaches the waiting family through a low opening. The stretcher party can leave without entering the practice court."],
        H1:[506,382,14,"Alms steps","The path from Foxglove Wood emerges between a tall pine and a younger twin. Pass a bowl of grain hand to hand across a drift. The stone return by the trunk leads to a sheltered pause below the last climb."],
        H2:[64,419,6,"Chain ledge","At the upper end of the chain from Heaven’s Lock, the lake appears once before the long climb. A notch catches the end of a rescue sled. Follow the fresh brush marks on the inside of the turn."],
        H3:[74,56,54,"Procession fence","Count people at a break between two snow screens before heading up to Rime Peak. An attendant lends out brazier covers here. Glimpse the same roof profile carved into a pocket of warm timber on the return."],
        H4:[460,47,53,"First drip","Snow breaks away from a dark spring mouth. Sound the ice with a measuring rod from the dry side. Record when the first trickle reaches the channel and take the time back to the hall."],
        H5:[44,230,32,"Sled lookoff","A stone bench and a single bent pine face the lake. Hoist a rescue pennant above the tree line. At night a slit in the wind wall reveals just the infirmary door, even under fresh snow."]
    },
    walk:[4,"H2 99,411,10 D1 192,348,21 192,305,26 D2 289,278,31 322,278,32 D3 322,177,37 D4"],
    ways:[
        ["trail",3,"37,480 H2"],["trail",3,"D1 129,287 152,242 D6"],
        ["street",4,"D6 192,261 192,305"],["street",4,"D6 177,121 229,121 D4 442,121 D5"],
        ["street",3,"D6 218,217 218,177 322,177"],["trail",3,"D6 118,217 83,202 H5 75,248 113,242 152,242"],
        ["street",4,"D3 371,218 422,218 D5"],["street",3,"371,218 371,305"],
        ["street",4,"D2 371,305 422,305 452,305"],["street",3,"422,218 422,305"],
        ["bridge",4,"382,121 414,121"],["bridge",4,"382,218 414,218"],["bridge",4,"382,305 414,305"],
        ["steps",3,"452,305 444,342 479,333 H1 548,404 560,433"],
        ["steps",3,"442,121 424,89 464,77 H4"],
        ["trail",3,"177,121 135,92 93,108 H3 18,30 0,24"],
        ["wall",1.4,"79,49 100,61 111,79"],["wall",1.4,"50,53 72,70 70,93"],
        ["view",4,"H5 D6"],["view",4,"D4 H3"]
    ],
    courts:[
        ["Service",268,305,26,18],["Practice",322,218,24,28],["Thaw",322,121,32,18],
        ["Rescue",177,217,20,16],["Writing",459,186,14,12],["Snow brush",154,348,16,10]
    ],
    houses:[
        ["D1","Snow lodge",165,322,18,12,1,"S",165,348],
        ["D2","Kitchen of return bowls",252,279,24,16,1,"S",252,305],
        ["D2","Dining house",270,328,28,14,2,"N",270,305],
        ["D3","Bearers’ hall",274,218,22,36,2,"E",322,218],
        ["D3","Staff shed",354,246,16,12,1,"N",354,218],
        ["D4","Hall of the first thaw",322,87,42,22,2,"S",322,121],
        ["D4","Water clock",360,145,16,12,1,"N",360,121],
        ["D4","Robe chamber",282,145,18,13,1,"N",282,121],
        ["D5","Winter archive",433,165,18,20,2,"E",453.51,165],
        ["D5","Copier’s porch",441,237,21,12,1,"N",441,201.57],
        ["D6","Rescue infirmary",146,187,22,16,2,"E",177,187],
        ["D6","Sled shed",164,263,14,11,1,"E",192,263],
        ["H3","Procession store",129,48,14,11,1,"S",129,94.29]
    ],
    lanes:[
        ["D2","206,305 237,305",4,"Grain scale|Salt room|Water porter","Guest beds/2|Traveller bath|Boot drying",8],
        ["D2","306,305 359,305",4,"Dish return|Copper smith|Soot collector|Firewood|Jar mender","Guest family/2|Lay tutor/2|Lamp oil|Sick meals|Spoon carver",8],
        ["D4","200,121 259,121",4,"Senior cells/2|Copy desk/2|Tea room|Scroll store|Stone rubbings","Linen wash|Quilt room|Winter robes|Felt cutter|Cotton rolls",9],
        ["D6","177,145 177,196",4,"Herb drying|Bandage store|Crutch fitter|Assistant’s cell/2|Medicine","",8],
        ["D5","422,253 422,283",3,"East cell|West cell|Paper weights","",8],
        ["D3","234,177 299,177",3,"Mat repair|Litter webbing|Practice shoes|Water rack|Pine handles|Staff bench","",7]
    ],
    traverse:"Drop the grain at the serving hatch and reach the high hall through the practice yard. Return over the upper rill bridge, through the writing cells and back by the low bridge. A rescue party uses the broad west path to the infirmary. Recover a missed roof crossing on the low wash walk. Keep both mountain exits open when the kitchen closes.",
    job:["A hand at the turn","The rescue pennant rises while a new bearer practises the handover. Descend together to carry an injured pilgrim, or borrow two hot bricks and warm the waiting sled until the senior team arrives. Teaching the turn gains a partner on the procession road. Warming the sled lets the patient identify a second straggler sooner. A dropped pole can be replaced at the cloister."],
    life:"Porters bring wood and grain from opposite valleys before breakfast. The kitchen punches a crescent under each loan bowl. Apprentices wash them at noon while infirmary families bring chipped ones to the smith. At dusk a novice brushes slush off the guest steps. Steam ceases at the hatch after closing, but a square of warm paper still marks the occupied ward.",
    section:"Set the infirmary within 1 m of the kitchen level. Above it divide the climb from +34 to +42 m into four twelve-rise flights at the west edge of the rill. Slot the hall into three dry terraces. Protect a 3 m covered return behind the staff line and retain 4 m clear between the bridge rails. Let the drip channel empty into the rill below the upper crossing.",
    room:["Kitchen of return bowls","Use four 6 m bays. Step in from the south, hand in a cold bowl at the left wall and collect a warm one at the right. Keep the end of the stove behind a screen and allow a stretcher bearer to pass straight through.",[
        ["Cold rack",1,11,7,3],["Wash trough",2,5,6,3],["Sack bench",2,1,7,2],["Paired hearths",15,1,7,5],["Fire screen",15,7,8,1],["Serving bench",16,11,7,3]
    ]],
    tests:[
        ["D1","D2","Dawn snowfall","Track a bowl from the blue shadow into the open kitchen. Dry fibres in the brush gate and snow on the exposed return must separate before the lamp is lit."],
        ["D3","D4","Cold high noon","Check a full staff exchange against quiet plaster. Separate the lifted ribbon, dark tile lip and upper snow slope with the water effect disabled."],
        ["H5","D6","Night rescue","Walk both paths back toward the ward. Keep the paper screen a local accent. A stretcher should clear the rack and turn under cover."],
        ["D5","D3","Spring thaw","Follow a copied sheet over the middle bridge. Compare the wet outer rail with a dry sleeve and the opposite open gate."]
    ]
};
