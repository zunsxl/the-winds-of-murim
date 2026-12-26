places.MP = {
    region:"Southwestern forest", title:"Wait for the second ridge", datum:"lower pool", tone:"forest",
    bounds:[0,0,520,460],
    lead:"Come down to the narrow strip of ground between two pools. A diver breaks the lower surface. Watch the same row of upside-down needles come apart in one pool and hold steady in the other.",
    terrain:[
        ["grove","M0 0H520V460H0Z"],
        ["cliff","M0 0H205L169 74 137 128 99 180 71 246 0 232ZM244 0H451L398 80 336 123 266 101 233 69Z"],
        ["rock","M30 66L50 12 88 20 135 102 102 151 47 176 19 129ZM282 33L318 14 353 34 340 86 303 94 270 71Z"],
        ["hill","M92 138L164 47 222 35 276 94 353 112 387 205 361 247 366 331 337 366 184 387 147 340 135 253 92 222Z"],
        ["earth","M124 158L164 111 249 88 331 139 345 194 290 227 372 252 415 282 384 344 316 367 263 401 215 373 175 334 209 273 150 223Z"],
        ["water","M0 281L48 316 96 340 133 396 207 423 280 460H0Z"],
        ["sand","M22 287L121 335 145 382 215 409 276 460 203 425 127 401 94 345 35 311Z"],
        ["scree","M348 295L439 251 492 272 461 321 373 323Z"],
        ["reed","M129 157Q116 209 202 207L186 171ZM197 307Q184 359 253 372L251 328ZM275 338L292 384 337 358 322 331Z"],
        ["pool","M144 164Q149 119 209 115L243 113Q259 123 291 120Q339 130 332 178L311 188Q285 187 282 213L269 230 238 223 219 229 205 219 195 199Q177 182 162 190Q139 189 144 164Z"],
        ["water","M253 220L263 240 261 263 269 288 281 286 269 259 271 239 265 220ZM342 306L362 312 405 299 456 289 460 295 404 305 363 319 340 316Z"],
        ["pool","M206 311Q220 281 264 279L306 286Q343 270 355 302L346 337Q320 379 278 358L248 361 225 343Q197 343 206 311Z"],
        ["rock","M275 172L293 168 302 176 290 182 274 181ZM243 317L253 306 263 314 259 324 247 327Z"],
        ["contour","M21 172L72 192 109 147 131 87 164 43M5 189L73 211 112 173M357 87Q405 159 383 236L437 248M382 70Q439 149 408 220L465 236M162 288Q121 305 145 349L180 392M195 296L177 325 202 361"]
    ],
    sites:{
        D1:[215,233,8,"Still bank","Kneel at the end of a worn strip of limestone. A fork in the high ridge and its reflection meet between two low boughs. One step into the water breaks the image. Leave the central 12 m of shore clear of boats."],
        D2:[224,105,8,"Stone ear","A thin runnel rings inside a hollow stone. Lean close to hear it, then find the seam behind the falling water. Someone has wedged a rolled breathing exercise high on the dry side."],
        D3:[265,256,7.6,"Seven drops","Cross above seven short falls. Each terrace breaks a different part of the reflection. Sit beside the last drop to watch a current turn back on itself when the bronze lip catches a breath of qi."],
        D4:[382,275,3,"Diver’s line","Follow the wet length of hemp running out of the repair hut toward a tiny landing. Two apprentice divers take turns coiling the line. The drier upper track branches off behind the balancing stones."],
        D5:[266,378,1.6,"Reed cradle","A pole skiff fits the notch between two reed beds. Set a recovered tile in one of the empty wicker sockets. If a pursuit reaches the water, swim to the gravel ramp or take cover in the scrub above the bank."],
        H1:[177,37,32,"Cold seep","A pair of bare trunks stands above the moss on the climb to Thread Pass. Put a palm under the seep to rinse off dust. Walkers first see a second sky in the pool below through a hole in the roots."],
        H2:[464,272,2,"Gravel swallow","The brook runs into a bed of stones below the path to Sunken Court. Follow the bubbles to the last loose tile. A cut stair above the swallow lets a diver climb out under rising water."],
        H3:[122,374,3,"Shell cove","Dragonflies give way to sea wind at a strip of sand. Pick through a broken tile basket for its maker’s knot. A stone bench above the reach of spray faces the way back to the forest."],
        H4:[60,135,28,"Hollow spur","An opening on the limestone shoulder frames the sea. A second, lower opening shows the sheltered upper pool. Watch the divers change shifts, then descend to the stone ear behind a screen of broad leaves."]
    },
    walk:[2.8,"H1 168,66,22 206,83,12 D2 159,103,9 122,145,8 120,193,8 154,215,8 193,213,8 D1 244,247,7.6 D3 285,255,7.6 319,246,5 D4 423,245,4 H2"],
    ways:[
        ["trail",2.6,"161,0 H1"],["steps",2.8,"159,103 106,87 H4 85,169 120,193"],
        ["trail",3,"D2 279,101 328,113 365,155 350,203 391,219 D4"],
        ["bridge",3,"244,247 D3 285,255"],["steps",2.8,"D1 218,230"],
        ["trail",2.6,"244,247 210,274 173,317 206,365 231,380 D5"],
        ["trail",2.8,"D5 325,385 369,343 378,317"],
        ["bridge",3,"378,317 382,304"],["trail",3,"382,304 D4"],
        ["trail",3,"D4 424,289 453,280 H2 520,245"],["steps",2.6,"H2 468,292 495,286 520,245"],
        ["trail",2.8,"154,215 114,267 145,298 173,317 132,343 H3 158,385 206,365"],
        ["pier",3,"D5 266,348"],["pier",3,"382,304 344,306"],["boat",4,"266,348 307,340 323,304 344,306"],
        ["view",3,"D1 D2 H1"],["view",3,"H4 D1"]
    ],
    courts:[["Listening ledge",224,105,10,6],["Coil yard",382,275,12,10],["Tile rest",266,378,12,8]],
    houses:[
        ["D4","Line and tile hut",398,291,16,10,1,"N",398,280.33],
        ["H3","Shell warden’s shelter",151,358,12,9,1,"S",151,382.86],
        ["D2","Rubbing room",229,82,14,9,1,"S",229,104.64]
    ],lanes:[],
    traverse:"Walk the west bank to find the reflected cleft. Turn east above the falls to the coiling yard. Return under the hanging boughs on the east bank for a higher view of the little rock island. Take a skiff around the lower island or follow the entire shore on foot. West of the reed cradle a gap in the brush gives back the sea.",
    job:["A name under water","A diver’s memorial tile has washed out of its cradle. At the gravel swallow the back shows a second name. Bring a rubbing to the diver’s sister in the north room before resetting the tile, or let the boat party read both names aloud. The sister offers a quiet meditation lesson. The party offers passage with the next lamp carriers. A lost tile catches in the keeper’s downstream basket."],
    life:"At dawn the shell warden washes the tiles. Divers bring small pieces of pale clay to the repair bench at midday and return finished pieces to bereaved families at dusk. After dark the skiff lies inverted above the reeds. Rain ruffles the upper image and swells the brook. Exposed stone at the high fork still carries white handprints.",
    section:"Hold the upper pool at +7 m and the lower at +0 m. Drop a metre at each limestone lip, with the 3 m footbridge above the first. At the lower island keep the skiff east of the rock. Provide exit shelves on the west gravel bank and beside both landings. Put drains below the repair hut so dark water marks end at the stone feet.",
    room:["Line and tile hut","A wall slot beside the north door takes a wet rope. Uncoil it at the left bench. Keep a dry turning space to the right where a family can examine a tile face up. A cut in the east shutter frames the gravel swallow.",[
        ["Rope rollers",1,1,4,2],["Drying pegs",1,5,2,4],["Clay basin",4,7,2,2],["Reading bench",10,2,4,2],["Tile racks",11,7,4,2]
    ]],
    tests:[
        ["D1","H1","Still dawn, then rain","Separate the two trunks and their reflections. In rain remove the reflected guide and walk back using the pale bank. The real path must remain legible."],
        ["D3","D4","High water at noon","Look downhill from the crossing. The near edge of every tread survives glare. Turn the qi effect off and follow the same route by stone and hemp."],
        ["D5","D4","Wet dusk","Row around the island. The occupied doorway, clear turning water and two ways out of the pool must survive the change in angle."],
        ["H3","H4","Clear afternoon","Return from bright sand into forest shade. Check a dark sleeve against the deep shelter and the first low branch against the open trail."]
    ]
};
