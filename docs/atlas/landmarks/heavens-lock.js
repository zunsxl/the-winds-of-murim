places.HL = {
    region:"Northern ascent", title:"The river held at shoulder height", datum:"lower plunge pool", tone:"alpine",
    bounds:[0,0,648,510],
    lead:"A wet streak high on the wall moves while you climb. From below it looks like a crack in the dam. At the last return it becomes the lake, almost level with your shoulders. Beyond the gate timbers two snow paths open on opposite shores.",
    terrain:[
        ["rock","M0 0H648V510H0Z"],
        ["snow","M0 0H648V89L593 76 542 113 482 79 445 127 366 57 225 121 146 75 65 132 0 117Z"],
        ["earth","M0 176L80 192 171 144 227 172 266 252 202 295 188 347 84 318 0 365ZM424 174L544 120 648 191V320L529 307 453 372 416 462 402 510H242L327 385 351 294Z"],
        ["cliff","M0 400L72 359 162 374 228 304 252 233 312 248 287 345 233 420 179 510H0ZM648 390L546 344 447 449 422 510H648Z"],
        ["pine","M536 154L601 118 648 149V214L586 187 546 206ZM648 327L580 301 539 316 503 392 573 359 648 408ZM0 438L98 390 141 416 152 510H0Z"],
        ["scree","M0 159L77 154 127 107 153 116 116 175 69 210 0 168ZM0 297L74 261 151 307 120 350 65 332 0 378Z"],
        ["water","M185 0Q162 54 229 102L196 151 212 216 316 232 416 216 430 156 487 108 444 61 457 0Z"],
        ["ice","M185 0Q162 54 229 102L203 143 260 122 277 72 226 33 237 0ZM408 0L402 55 467 91 444 61 457 0Z"],
        ["water","M274 232L298 235 289 299 320 303 327 234 351 230 342 304Q380 371 300 403L232 510H158L195 438 248 393Q220 333 272 293Z"],
        ["paving","M184 202L316 222 445 202 448 226 403 232 401 246 383 249 378 236 354 240 355 256 339 259 336 243 314 246 307 262 291 259 290 243 260 239 254 255 236 252 237 235 184 226Z"],
        ["paving","M403 137L425 120 471 115 467 142 445 157 424 192 400 189Z"],
        ["contour","M31 0L61 72 24 106M77 0L96 47 77 83 105 99M139 0L157 64 193 106 147 141M0 322L85 281 150 341 185 333M512 0L571 56 629 37M648 92L574 111 552 143M391 510L422 434 490 358 616 318M448 510L472 466 575 398 648 427"]
    ],
    sites:{
        D1:[444,212,45,"East winding yard","A recess behind the winding house takes a full coil without blocking the road. Look through a gap under the brake beam for the first glint of the upper lake. A stone sill keeps spray out of the gear teeth."],
        D2:[316,232,46,"Crest between the gates","Two sluices pass under a common walk. Compare the lifting marks on their oak stems. They should agree at the same bell. A keeper can draw an inspection cord across either gate without cutting the public bypass."],
        D3:[185,212,45,"West brake","Turn the spare brake by hand under a low tiled roof. A chalk line carries right across a newly fitted axle. Split steps at the abutment separate salt carriers from climbers bound for the peak."],
        D4:[383,353,8,"Foam court","The first warning paddle strikes a hollow post here. A carter can turn a loaded dray clear of the stairs. Carry a strip of foam-stained cloth up to the keeper or join the net crew on the lower shelf."],
        D5:[460,294,24,"Blind switch","Take three flights behind black rock. In the lee of a short screen, hear the spill change pitch before seeing the gate. A dropped parcel lands in a shallow catch trough beside the turn."],
        D6:[481,116,40,"Ice boat berth","Where the shore folds back, a workboat can reach the upstream face of the dam. The short outer jetty has a swim ladder and a boom. Recover a loose float here before it reaches the intakes."],
        H1:[43,237,55,"Last dry cave","The Saltwind trail comes out of a pale saddle under a split overhang. There is room for two porters to weigh a leaking bundle. Salt crystals end abruptly where spray reaches the path."],
        H2:[342,462,3,"Three warning posts","Stay on the capital bank. From a raised line of paving, watch foam overtake a runner below. Pull a half-submerged net onto the slope or follow the dry road to the gate crew."],
        H3:[593,246,35,"Billet exchange","A blackened wall gives a charcoal mule room to unload. Follow short cuts of clean timber back to a concealed kiln track or deliver the full bundles along the upper apron."],
        H4:[507,38,51,"Iced chain","The frozen hand chain runs uphill toward the abbey. Just above the water a roofed stone recess takes a brazier and a seated ferryman. Follow its dry coping to the first snow stakes."],
        H5:[128,44,67,"Ice stair foot","The western stair folds behind a fin of dark rock. A wind scoop hides the next flight. Tie a strip of spare cloth to the lowest marker so a returning climber can find the dry cave."]
    },
    walk:[3,"H2 392,406,5 D4 424,326,13 402,303,18 D5 426,266,31 468,241,38 D1 378,222,46 D2 248,222,46 D3"],
    ways:[
        ["street",5,"325,510 H2 392,406 D4"],["bridge",8,"D3 D2 D1"],
        ["trail",3,"0,249 H1 93,211 132,236 D3"],["steps",2.5,"D3 164,184 128,144 154,94 H5 109,0"],
        ["trail",3,"H1 77,178 128,144"],["trail",3,"D1 495,256 552,227 H3 648,230"],
        ["trail",3,"D4 468,350 526,296 558,278 H3"],["trail",3,"D1 465,173 D6 519,87 H4 524,0"],
        ["pier",3,"D6 454,116 446,109"],["boat",5,"446,109 410,96 372,127 368,192 291,190 275,146 322,96 410,96"],
        ["wall",1.2,"423,317 448,314 465,307"],["view",5,"D2 H4"],["view",4,"D4 D2"]
    ],
    courts:[["Turn",383,353,22,20],["Coil",444,212,20,16],["Brake",185,212,16,14],["Billets",593,246,18,14]],
    houses:[
        ["D1","Winding house",493,212,24,16,2,"W",444,212],
        ["D3","Brake shed",162,233,16,10,1,"N",162,222.42],
        ["D4","River watch",416,385,16,12,1,"W",388.44,385],
        ["D6","Float maker",508,139,14,10,1,"W",474.54,139],
        ["H3","Charcoal scales",572,207,14,11,1,"S",572,236.27],
        ["H4","Chain rest",531,57,12,9,1,"W",511.65,57]
    ],lanes:[],
    traverse:"Come up from Danyang with the dray, unload at the foam court and take the inner stair on foot. Cross the crest for the western routes or double back to the berth for Snowmelt Abbey. On the descent the open charcoal trail restores a view of the river all the way to the warning posts. The boom closes the workboat circuit above the gates. Portage ends at the dray yard.",
    job:["Two strokes short","One lift stem is two chalk strokes short. Take a fresh rubbing to the brake crew or relay a warning first so the netters can clear the lower shelf. Early warning saves their catch. A rubbing exposes a false reading and earns the use of the inspection skiff. A missed signal leaves a snagged float to retrieve at the berth after the spill."],
    life:"The first crew tests the hollow post at dawn. Through the day charcoal goes into the brake shed, and a family of netters carries iron staples down in the same sacks. At dusk a child chalks the final lake line for the night keeper. Frost grips only the side coves. A dark lane of current remains between the boom and the ice.",
    section:"Set the lake at +39 m and the upstream foot of the berth at +40 m. Two 24 m gate openings flank the centre pier. Reserve 3 m of the 8 m crest for the unbroken public walk. Divide the 37 m rise from foam court to winding yard among 222 risers with rests at all five turns. Keep the release channel below the whole stair.",
    room:["Winding house","Enter from the west behind the brake. Recess the treadle in the north bay. A seated observer on the south side can compare two stem marks through the same slit. Use the return stair to inspect the axle from above.",[
        ["Brake drum",2,1,6,5],["Treadle",10,3,4,3],["Axle stair",19,1,3,5],["Worn bench",2,11,7,2],["Chalk desk",12,11,5,3],["Dry packing",19,10,3,5]
    ]],
    tests:[
        ["D5","D2","Dry noon, then spray","Hold the upper lake behind the near rock until the last stair return. Keep the inner tread noses readable under the screen."],
        ["D2","H4","Winter morning","Find the upper pass between two dark gate timbers. Ice, open water and the first snow stakes should survive a colourless view."],
        ["D4","D2","Spill at dusk","Hear the post before seeing either lift stem. Keep the dray turn and the rescue shelf out of the white plume."],
        ["H3","D4","Autumn rain","Reverse down the charcoal route. Find the dry coping, moving foam and safe road to Danyang with the shed lamps out."]
    ]
};
