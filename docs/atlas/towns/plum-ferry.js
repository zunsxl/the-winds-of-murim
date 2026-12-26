places.PF = {
    sideDoors:[["N",10.5,2]],
    region:"Southern orchards", title:"The fare for an empty seat", datum:"ferry pool", tone:"delta",
    bounds:[0,0,624,486],
    lead:"A seated bride waits in the shade of the ferry shed. Beyond her, two men keep a place empty on a boat already low in the water. Walk to the end of the pier and the empty place lines up with a folded chair waiting on the far bank.",
    terrain:[
        ["earth","M0 0H624V486H0Z"],
        ["hill","M192 0H624V146L577 157 496 81 389 94 293 68 230 98ZM364 486L408 402 509 369 547 282 624 243V486Z"],
        ["orchard","M0 0H198L233 87 188 121 125 123 69 166 0 123ZM0 376L192 314 204 411 288 441 315 486H0Z"],
        ["blossom","M220 67L310 83 346 34 243 19ZM70 118L108 92 164 156 115 175ZM131 432L215 409 260 465 149 478Z"],
        ["grove","M430 0H624V107L575 128 494 70 412 63ZM491 425L596 374 624 441 583 486H475Z"],
        ["field","M0 208L121 188 161 212 143 268 0 302ZM496 210L607 193 619 259 517 288Z"],
        ["reed","M0 352L156 298 187 368 94 402 0 426ZM336 338L397 294 427 324 381 372 336 367Z"],
        ["water","M0 292Q68 257 130 264L179 247Q193 200 263 207L304 207 346 213 363 240 409 217 465 208 510 198 550 161 583 163 624 123V141L586 176 556 174 517 210 468 220 411 230 375 250 412 281Q434 307 397 345L364 360 331 349 288 353 213 363 171 341 100 392 0 415Z"],
        ["orchard","M520 264L594 243 623 308 598 324 574 296 525 290Z"],
        ["paving","M263 161L306 145 328 161 315 196 270 198ZM397 115L439 103 457 147 405 163ZM220 366L272 359 280 399 246 404Z"],
        ["contour","M3 57L128 81 176 122 214 102M192 2L258 49 377 72 429 45 491 55M582 93L505 23M442 467L441 408 487 379 516 319 587 286M498 486L571 422 604 401"]
    ],
    sites:{
        D1:[410,145,8,"Chair yard","The chair makers share one long shelter with the litter bearers. Fit a short yoke to the ferry deck or leave it on the high rack for a trip by road. A pair of fresh reed shoes at the door shows a party is expected."],
        D2:[294,170,4,"Fare shed","A narrow roofed queue opens onto a working pier. Watch the keeper move one brass counter from the dry box to the boat hook as each passenger boards. The western aisle gives through traffic an uninterrupted view of the low rail."],
        D3:[186,153,8,"Stopper hill","A square kiln flue peeps over stepped sheds where potters try lids on an old jar. Exchange a cracked stopper before turning west with fruit carriers. Scraps of blue cord from Peach Vale identify the reserved loads."],
        D4:[244,389,3,"South family landing","Unload beneath a plum tree scarred by chair poles. Lift an old passenger into the seat with a relative, then wait clear of the departing load. A path behind the tea counter leads east to firm ground and the dry return."],
        D5:[461,287,6,"Relay green","Drivers put animals into the inside turn beside a damp ash yard. Match a kiln stamp to its owner, hire a litter or challenge a pole bearer to a balance drill. The low crossing to the north serves everyone after the last boat."],
        H1:[572,344,12,"Twin flues","Test a carrier’s route past a fresh clamp. The red ash path ends at a cooling stack. Walk a mule round the orchard side toward Lantern Ward. The two flues separate in silhouette when the road turns east."],
        H2:[39,198,11,"Jar carriers’ rise","A strip of spring water darkens the stone feeding trough. Check the tension on the tied jars before heading to Peach Vale. Find a way back by the square flue above the last cut bank."],
        H3:[540,424,21,"Stone wedding seat","A spare yoke rests between two flat stones above the south shore. Sit here with the bearer to hear why one place travels empty. The full circuit returns by the relay green even if the boat is on the opposite shore."],
        H4:[101,53,22,"Pruned plum ridge","Follow pale, old cuts uphill to a pollarded tree. A high viewing bench lets an escort pick out the western road, chimney and narrow landing without relying on blossom in season."],
        H5:[81,333,0,"Floating basket line","Fallen bundles drift into a loose line of baskets off the reed shelf. Bring a skiff alongside from the open west of the pier. Recover loose property or climb onto the shallow bank by the low pole stair."]
    },
    walk:[5,"H1 510,301,9 D5 440,251,5 440,231,5 440,204,5 440,166,7 D1 351,144,6 D2 280,191,2 280,236,1"],
    ways:[
        ["street",5,"H1 624,368"],["street",4,"D2 237,171 D3 122,174 H2 0,189"],
        ["street",4,"D3 208,109 296,93 350,108 D1"],
        ["trail",3,"122,174 68,126 H4 159,93 208,109"],
        ["street",4,"D5 468,345 430,383 341,394 D4 208,428"],
        ["trail",3,"430,383 468,420 H3 542,380 H1"],
        ["bridge",5,"440,204 440,231"],["pier",5,"280,191 280,236"],
        ["pier",5,"D4 244,327"],["boat",10,"280,236 272,279 244,327"],
        ["boat",5,"244,327 185,314 120,319 H5 81,374"],
        ["pier",3,"81,374 81,401"],["trail",3,"81,401 123,418 173,399 208,428"],
        ["steps",3,"D2 307,194 322,201"],["pier",3,"322,201 322,245"],["boat",6,"322,245 311,271 272,279"],
        ["wall",1.1,"302,179 312,185 329,185"],["view",4,"280,236 244,327"],["view",4,"H4 157,128"]
    ],
    courts:[
        ["Yokes",410,145,28,22],["Passenger apron",294,170,24,16],["Lid test",186,153,20,20],
        ["Family landing",244,389,20,18],["Pole practice",461,287,22,24],["Cooling rack",572,344,22,16]
    ],
    houses:[
        ["D1","Chair house",411,116,24,16,2,"S",411,145.7],
        ["D2","Fare and waiting shed",287,145,25,14,1,"S",287,170],
        ["D2","Pole lockers",259,190,15,11,1,"N",259,170.61],
        ["D3","Lid kiln",157,128,16,14,1,"S",157,162.52],
        ["D4","Homeward tea",271,375,17,11,1,"S",271,390.39],
        ["D5","Bearers’ guild",434,285,21,15,2,"E",461,285],
        ["H1","Ash keeper",582,315,16,11,1,"S",582,348.62],
        ["H3","High shelter",511,397,12,10,1,"S",511,422.39]
    ],
    lanes:[
        ["D1","361,144.17 381,144.51",5,"Bent cane|Chair silk/2","Yoke shoes|Cushion covers",7],
        ["D2","310,162.70 344,147.19",5,"Rice parcels|Hook maker|Oar pegs|Luggage tags","Passenger tea/2|Sole mender/2|Woven hats|Dried plums",8],
        ["D3","206,160.06 234,169.94",4,"Stopper clay|Kiln tools|Slip coats","Blue cord|Jar checks|Straw caps",7],
        ["D3","222,106.45 287,94.64",4,"Kiln family/2|Small potter|Chimney sweep/2|Cup painter/2|Clay turner|Glaze cook","Soup bench|Frit trays|Pottery stall/2|Used handles|Firewood|Twine seller",9],
        ["D4","294,391.58 337,393.79",4,"Bag porter|Plum pruner|Tea cakes/2|Reed shutters","Letters home|South lodging/2|Ferry family/2|Widower’s room",7],
        ["D4","359,391.78 409,385.60",4,"Pole stove|Chair repair|Long wraps|Basket weaver","Willow pins|Plant nursery|Old guest room/2|Music lessons/2",8],
        ["D5","466.07,329 463.17,305",4,"Fine shoes|Hoof oil","Oat bins|Relay cook",7],
        ["D5","491.15,295.61 505,299.57",5,"Pike grips|Spare poles","Hair rope|Straw sandals",7]
    ],
    traverse:"Lead the chair party past the ash court and over the feeder’s low stone deck. Turn west below the stepped roofs, walk out beside the fare shed and cross by passenger scow. Leave a cart on the through road between the two kiln approaches. To return dry, follow the family landing east past the menders and turn north at the relay green. A second stair on the cargo side of the pier lets a swimmer regain the road.",
    job:["The last dry seat","An elder on the south bank needs the seat the wedding party has reserved for its return. Walk the bride’s chair around the feeder so the elder rides now, or carry a folded stool and talk both families into sharing the next crossing. A long escort earns a lesson with the bearers. A shared boat brings both households to supper. Retrieve any dropped bundle from the basket line and deliver it to the tea counter."],
    life:"At dawn the south family ferries empty jars to the foot of the kiln road. Keepers trade a fresh knot of blue cord for each dry counter. A chair maker carries the first meal to the old steerswoman and she brings him letters. At dusk she stacks the loading planks in pole lockers. In wet weather shift the queue under the eave, leave a dry patch below the tally box and let the scow drain into the pool.",
    section:"Carry two independent rows of piles below the 5 m pier. Drop a metre along its 45 m length to the boarding float. Moor a 10 × 4 m scow with a 2.4 m folding leaf. Keep the open crossing clear for 8 m between the mooring poles. At the feeder bridge use a single 16 m opening within the 27 m deck. Give the chair crew 5 m clear and a waiting recess beyond each abutment.",
    room:["Fare and waiting shed","Enter from the south. An open dry aisle runs between relatives on the west bench and the keeper on the east. Return a counter through the side grille and use the other opening behind the bench to regain the high street. Stand a chair under the tall end bay without blocking a view of the gangplank.",[
        ["Family bench",1,1,8,2],["Chair bay",2,6,6,5],["Dry counter",15,3,4,3],["Brass tally box",21,2,3,3],["Woven screens",20,8,4,4],["Luggage rail",15,10,3,2]
    ]],
    tests:[
        ["D2","D4","Rain at first crossing","The shade of a waiting chair gives way to the low rail and a strip of reflected sky. Keep a rider’s feet and the last leaf visible against the water."],
        ["D4","D5","Evening after service","Stow the scow and carry the empty chair out by road. Trace the return from a run of busy menders to the open practice green and then the dark feeder bridge."],
        ["H2","D3","Dry noon","Find the kiln by a square chimney with the fires out. Read pale lid marks and the frayed blue tie separately from the road dust."],
        ["H5","D2","Overcast, low pool","Find the low pole stair from a skiff. A floating bundle must settle against the woven mouths without blocking the ferry approach."]
    ]
};
