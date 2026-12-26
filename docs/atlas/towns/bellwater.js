places.BW = {
    sideDoors:[["N",13.5,2]],
    region:"Central basin", title:"A bell for the stopped wheel", datum:"basin at ordinary flow", tone:"heart",
    bounds:[0,0,654,526],
    lead:"A heavy wooden knock follows you down the incline. Between the mill wall and the wet back of a turning wheel there is barely a strip of sky. The moment the knock stops, a small bell answers and the whole basin opens toward Danyang.",
    terrain:[
        ["earth","M0 0H654V526H0Z"],
        ["hill","M0 0H258L210 78 190 173 103 232 86 304 0 349ZM0 358L123 334 207 380 299 362 449 399 528 362 654 413V526H0Z"],
        ["field","M473 226L654 261V386L564 355 503 375 470 313 429 268Z"],
        ["grove","M167 0H252L227 79 208 145 180 171 139 137ZM396 143L483 165 568 220 534 252 472 234 421 187ZM267 389L343 364 420 431 397 526H278Z"],
        ["rock","M0 274L87 292 118 334 141 379 58 371 0 419ZM123 451L203 382 240 390 254 451 212 526H78Z"],
        ["crop","M459 389L523 375 600 408 539 492 478 469ZM132 321L217 307 279 330 213 367Z"],
        ["water","M268 0H654V226L589 241 505 210 445 165 389 154 325 143 286 137 265 111 238 165 243 175 243 194 238 209 238 282 210 308 94 322 0 332V317L91 308 202 296 224 272 224 161 254 102Q228 66 268 0Z"],
        ["rock","M70 304L92 300 92 331 70 335Z"],
        ["paving","M173 203H212V234L178 229ZM250 201L301 196 309 231 279 244 250 226ZM301 168H372L350 207 305 202Z"],
        ["contour","M0 74L84 85 157 159 132 225M0 127L43 151 105 255M14 472L99 426 146 403 216 395M226 507Q312 407 405 426L489 504M337 526Q387 461 450 506"]
    ],
    sites:{
        D1:[185,216,10,"Pin carriers’ bench","A porter lays the load across two trestles before stepping onto the narrow cover over the race. Test the spare pin in a worn stone socket here. The longer freight turn stays visible through the lower rail."],
        D2:[283,216,8,"Bell mill","Find the missing knock by touching the loose wedge at the open bearing hatch. A counterweight pulls the bell when the shaft slows. A recessed runner can shut the feed before a second worker reaches the shaft."],
        D3:[328,182,4,"Packet fan","The race wall ends at a fan of worn steps. Only now does the far corner tower clear the grain roofs. A shelter on the east side takes the slow queue. Follow the steeper tally stair to get a message to the boat before the gangplank rises."],
        D4:[417,218,5,"Carters’ ring","The basin’s wet sacks turn inland here. A brass-tipped yardstick sorts flour from seed without opening a seam. Slip around a confrontation by following the empty harnesses to the southern lane."],
        D5:[353,336,11,"Husk kitchens","At a sheltered supper court families steam bran cakes in interlocking trays. Settle the mill crew’s meal tab or spar on the swept floor after the last cart. A high stair behind the ovens leads to the household roofs."],
        H1:[588,359,8,"Forked bollard","A swallowtail notch points toward Lantern Ward. Tow teams take the wide inside turn while a wet rope dries on pegs along the outside. A stone post gives room to arrest a runaway line."],
        H2:[607,280,7,"Upper bridge track","Past an alder windbreak a high, dry track peels away toward the upper cart bridge and Goldrice. Replace a cracked axle on a baked pad. Keep one side open for walkers with baskets."],
        H3:[440,475,28,"Petal stair","Orchard porters leave a green tie at the first turn uphill. Follow the family path south toward Peach Vale. From the rest above the last red roof the packet landing becomes a white scratch in blue water."],
        H4:[462,88,0,"Deep packet lane","Clear the wet grain barges before steering northeast to Danyang. Keep a rescue shelf beside the alder bank and a ladder at each end of the loading face. The mill wheel framed between trees identifies the way back."],
        H5:[74,53,29,"Dust rack","Mulebell’s road leaves a powder trace on the trough rim. Water a lame mule in the shade, then walk it round the contour to the lower cart deck. The uprights frame a first flash of the turning rim."],
        H6:[57,396,19,"Overspill cleft","The race runs through a covered stone trough above an arch. Duck under it with the water overhead. Climb a second set of steps for a clear look at the spillway lip. A pair of empty mortises points through the rocks toward Thread Pass when the conduit falls silent."]
    },
    walk:[4,"H5 102,133,22 145,188,14 D1 214,216,10 249,216,9 D2 298,211,7 307,190,5 D3 343,159,2"],
    ways:[
        ["street",5,"36,0 H5 43,135 58,206 102,262 168,278 291,278"],
        ["street",6,"291,278 381,317 490,317 H1 654,385"],["street",6,"490,317 H2 654,269"],
        ["street",5,"D1 168,278"],["street",4,"D2 291,278"],["street",4,"D3 379,193 D4 490,317"],
        ["street",4,"291,278 351,244 D4"],["street",4,"291,278 305,330 D5 381,317"],
        ["steps",3,"D5 382,376 423,395 409,433 H3 483,526"],
        ["trail",3,"102,262 80,300 80,344 H6 0,426"],["trail",3,"H6 115,374 137,338 219,311 305,330"],
        ["bridge",4,"214,216 249,216"],["bridge",6,"208,278 253,278"],
        ["wall",1.5,"249,151 246,170"],["wall",1.5,"293,201 299,184 307,177"],
        ["pier",5,"343,159 342,116"],["steps",3,"D3 316,154 343,159"],
        ["pier",6,"379,193 391,147 398,133"],
        ["boat",18,"342,116 366,86 H4 547,0"],["boat",12,"398,133 422,100 H4"],
        ["view",5,"D3 H4"],["view",4,"H3 D3"]
    ],
    courts:[
        ["Pin test",185,216,21,18],["Weighing",281,219,18,16],["Passengers",333,181,29,19],
        ["Cart turn",417,218,32,24],["Supper and sparring",353,336,22,20],["Axle pad",604,283,21,16]
    ],
    houses:[
        ["D1","Porters’ lodge",182,182,22,13,2,"S",182,213.9],
        ["D2","Bell mill",259,188,27,19,2,"S",259,216],
        ["D3","Packet office",365,173,17,12,1,"S",365,189.98],
        ["D4","Meal exchange",421,189,24,16,2,"S",421,223.4],
        ["D5","Supper house",349,359,22,12,2,"N",349,335.5],
        ["H2","Axle rest",585,261,14,10,1,"S",585,287],
        ["H5","Trough shed",98,63,13,9,1,"W",77.5,63]
    ],
    lanes:[
        ["D1","64,212.11 93,250.11",5,"Oak pegs|Wood files|Shaving loft/2|Strap repair","Hitch ropes|Dry hay|Stable wash|Feed cook",8],
        ["D1","123,267.09 155,274.85",5,"Pin turner/2|Clamp forge|Hub mender","Alder planks|Lime sacks|Carters’ tea",8],
        ["D2","187,278 208,278",6,"Flour sacks|Carry poles","Reed screens|Biscuit board",7],
        ["D2","285.45,235 288.81,261",4,"Wedge seller|Corn tester/2","Miller’s household/2|Millstone tools",8],
        ["D4","308,268.37 347,246.27",4,"Tow seals/2|Rope ledger/2|Sack scale|Chaff buyer","Grain broker/2|Cart slip office|Scoop carver|Yardstick repair",8],
        ["D4","437.65,246 478.94,302",4,"Canvas mender|Harness hooks|Spare buckles|Wagon tea/2|Tack loft/2|Felt shoes","Barley buyer|Spelt buyer|Rice scales/2|Seed keeper/2|Dried fish|Ledger runner",9],
        ["D5","313,330.87 335,333.65",4,"Tray steamer|Bran mixer","Coppersmith|Steam cloth",7],
        ["D5","400,317 451,317",6,"Night kitchen/2|Fresh curds|Soup bowls|Wash house|Linen rooms/2|Old barge cook","Teamsters’ inn/2|Stable family|Lamp tender|Bran sacks|Herbalist/2|Herb dryer",9]
    ],
    traverse:"From the trough choose the porter’s line across the upper cover or lead the mule down to the broad deck. Both reach the wedge hatch. Run behind the mill wall and turn into the packet queue. Return via the cart ring and supper court. A runner can try the paired broker roofs, then use the harness stair to regain the cart route.",
    job:["One turn short","A worn pin stops the wheel before a crew earns its flour. Fit the tested spare and ask the cook to witness the restart, or send the split pin to a Danyang clerk on the last packet. A quick repair keeps supper on the table. An inquiry recovers the missing flour allowance but costs the next grind. A missed packet leaves the split pin under the office counter for morning."],
    life:"At dawn a muleteer chalks each pin and a miller strikes out the mark after fitting. Flour goes to the ring, bran to the kitchens. At dusk a cook returns the first stack of cakes to the teams. After closing the gate stays shut and the bell cord hangs slack. In rain the wheel throws a narrow fan of spray below a dry floor of pale dust.",
    section:"Carry the headrace above the dry cleft and step it down to a 14 m channel. The last drop drives a 7 m wheel on the west side of the mill. Its shaft enters below a +8 m working floor. Separate the 4 m porter deck from the 6 m freight deck by 62 m along the race. At the packet stair split the 2 m descent into two equal runs of six rises with a rest at +3 m. Join the ramp at +2 m, then ease onto the +1 m berth over the last 18 m.",
    room:["Bell mill","Through the south opening a brass bell hangs to the left, above a dry service edge. A screened pit exposes the arrested shaft. Keep the 2 m centre aisle straight through to the yard. Inspect the pin from a side recess before using the meal stair.",[
        ["Bearing screen",0.5,5,5,8],["Spare wedges",1,1,8,2],["Bell pull",7,13,3,3],["Stone bed",16,4,6,6],["Meal bins",17,13,6,4],["Loft stair",24,3,2.5,10]
    ]],
    tests:[
        ["D1","D2","Dry afternoon","Separate a bright wheel rim, a moving leg and the dark service recess. Lead a loaded mule into the lower bypass without crossing the work bench."],
        ["D2","D3","Rain breaking","Keep the basin hidden behind the race wall until the last turn. Expose the packet steps and a roof across the water together, then turn back and locate the mill."],
        ["H4","D3","Last packet at dusk","Pick out the paired alders, turning wheel and public landing at boat height. Repeat after shutdown with the wheel still."],
        ["H6","D1","Dry season at noon","Follow the mortises and the built shadow of the flume home after the spill ceases. A figure under the arch keeps both feet visible."]
    ]
};
