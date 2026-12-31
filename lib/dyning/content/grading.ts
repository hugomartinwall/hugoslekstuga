/**
 * Where people have been at the ground with a spade: the terraces the town
 * stands on, and the road up the mountain. land/survey.ts cuts and fills
 * the land by this list after the rain has had its say, so the ground one
 * walks on, the ground that is drawn and the ground the models were built
 * against (scripts/dyning/land-dump.ts) are the same.
 *
 * The land has a height every three metres. A step narrower than six is
 * drawn as a slope: stand a wall in front of it.
 */

export type Stroke =
  | {
      k: "pad";
      /** Its middle, how long it is along its own x and z, m, and how it is turned (0 looks south, towards the east it grows). */
      x: number;
      z: number;
      w: number;
      d: number;
      yaw?: number;
      /** How high it stands, m over the still sea, and how much it rises for each metre along its own x and z. */
      y: number;
      lean?: readonly [number, number];
      /** How far out it takes to become the land that was there, m. */
      soft: number;
      /** 0..1: how much of what would grow here is gone. 1 is bare. From 0.75 to 0.95 nothing with a trunk stands here and everything low does; at 0.7 a palm here and there. */
      clear: number;
      /** Dug under the sea as well. Only where no wave comes: the swell was worked out over the bottom as it was. */
      wet?: true;
    }
  | {
      /** Only a clearing: the land stays as it is. */
      k: "glade";
      x: number;
      z: number;
      r: number;
      soft: number;
      clear: number;
    }
  | {
      k: "road";
      /** x, z and how high the road is there, m. */
      at: readonly (readonly [x: number, z: number, y: number])[];
      /** From edge to edge, m. */
      wide: number;
      soft: number;
      clear: number;
    };

/** The town, Saltvik: five streets, one over the other, and the ledge its bell tower stands on. */
export const TOWN: readonly Stroke[] = [
  { k: "pad", x: 70, z: -183, w: 214, d: 18, y: 24, soft: 7, clear: 1 },
  { k: "pad", x: 85, z: -212, w: 46, d: 20, y: 31.5, soft: 7, clear: 1 },
  { k: "pad", x: 70, z: -155, w: 220, d: 18, y: 16.4, soft: 6, clear: 1 },
  { k: "pad", x: 70, z: -125, w: 226, d: 20, y: 9.6, soft: 6, clear: 1 },
  { k: "pad", x: 70, z: -94, w: 232, d: 26, y: 4.6, soft: 6, clear: 1 },
  { k: "pad", x: 44, z: -67, w: 184, d: 18, y: 2.7, soft: 6, clear: 0.7 },
  // The foot of the wall behind the quay: the slope up to the street above came through the paving there.
  { k: "pad", x: 42.9, z: -78, w: 179, d: 3.2, y: 2.7, soft: 1.4, clear: 1 },
  // The hotel's empty pool: a pit under its deck.
  { k: "pad", x: -20, z: -183.5, w: 22, d: 11, y: 20, soft: 4.5, clear: 1 },
  // The gully behind the highest street, filled up: it was fifteen metres deep, and whoever fell in stayed there. Now a small green valley.
  { k: "pad", x: 45, z: -216, w: 22, d: 48, y: 24, lean: [0, -0.05], soft: 10, clear: 0.5 },
  // The same, small, where the aqueduct comes down.
  { k: "pad", x: 118, z: -203, w: 12, d: 12, y: 24.4, soft: 6, clear: 0.7 },
  // Two banks that stood a metre over the street they were the edge of.
  { k: "pad", x: -14, z: -142.5, w: 62, d: 7, y: 15.9, soft: 3.5, clear: 1 },
  { k: "pad", x: 5, z: -171, w: 88, d: 8, y: 22.5, soft: 3.5, clear: 1 },
];

/** Where the island's own trees keep off, because something else stands there. */
export const GLADES: readonly Stroke[] = [
  // Trädtopparna: nine big trees of its own, with decks and bridges between them. Under them it grows as before.
  { k: "glade", x: -205, z: -184, r: 44, soft: 6, clear: 0.85 },
  { k: "glade", x: -240, z: -192, r: 24, soft: 6, clear: 0.85 },
  { k: "glade", x: -216, z: -150, r: 20, soft: 6, clear: 0.85 },
  // The square under the trees is trodden, and the zip comes down by the road.
  { k: "glade", x: -211, z: -160, r: 7, soft: 4, clear: 1 },
  { k: "glade", x: -212, z: -138, r: 9, soft: 4, clear: 0.9 },
  // Akvedukten: along it on both sides, then down to the town.
  ...[-304, -292, -280, -268, -256, -244, -232, -222].map((z): Stroke => ({ k: "glade", x: 164, z, r: 9, soft: 4, clear: 0.85 })),
  ...([[166, -212], [160, -203], [150, -200], [140, -199], [130, -197], [120, -193]] as const).map(([x, z]): Stroke => ({ k: "glade", x, z, r: 7, soft: 4, clear: 0.85 })),
  // Duschen: the face, the cave, the pool on top and the run-up to the dive.
  { k: "glade", x: 346, z: -684, r: 15, soft: 4, clear: 1 },
  { k: "glade", x: 326, z: -684, r: 10, soft: 4, clear: 0.95 },
  { k: "glade", x: 364, z: -684, r: 9, soft: 4, clear: 0.95 },
  // A waterfall digs its own pool: he dives eighteen metres here.
  { k: "pad", x: 341, z: -702.5, w: 22, d: 13, y: -3.6, soft: 4.5, clear: 1, wet: true },
  // Footpaths: from the town's west wall to the village in the trees, up to it from the road, and uphill beside the aqueduct.
  ...(
    [
      [-88, -183], [-98, -180], [-110, -176], [-122, -174], [-134, -172], [-146, -170], [-156, -169], [-172, -170],
      [-222, -142], [-220, -150],
      [170, -196], [171, -206], [160, -226], [156, -238], [152, -250], [153, -262], [155, -274], [156, -286], [158, -298],
    ] as const
  ).map(([x, z]): Stroke => ({ k: "glade", x, z, r: 2.5, soft: 2, clear: 0.9 })),
  // Fyren: the tower and its plinth, the keeper's house and garden, the grass between them and Hällen, Hällen itself, the landing.
  { k: "glade", x: -494, z: -4, r: 13, soft: 4, clear: 1 },
  { k: "glade", x: -479, z: 4, r: 15, soft: 4, clear: 0.95 },
  { k: "glade", x: -500, z: 30, r: 19, soft: 6, clear: 0.9 },
  { k: "glade", x: -508, z: 66, r: 27, soft: 4, clear: 0.97 },
  { k: "glade", x: -474, z: 72, r: 14, soft: 4, clear: 0.9 },
  // The fields below the road, and what one sees of them.
  { k: "glade", x: -300, z: -138, r: 24, soft: 4, clear: 0.95 },
  { k: "glade", x: -285, z: -114, r: 13, soft: 4, clear: 0.95 },
  { k: "glade", x: -252, z: -119, r: 19, soft: 4, clear: 0.95 },
  { k: "glade", x: -221, z: -111, r: 15, soft: 4, clear: 0.95 },
  // Where the road stops to look: the vault, the big hairpin, the lost boards, the bench half way.
  { k: "glade", x: -301, z: -262, r: 12, soft: 5, clear: 0.9 },
  { k: "glade", x: -386, z: -338, r: 9, soft: 5, clear: 0.8 },
  { k: "glade", x: -207, z: -398, r: 10, soft: 5, clear: 0.9 },
  { k: "glade", x: -115, z: -314, r: 13, soft: 5, clear: 0.9 },
  // Radio Saltvik: the slope under its windows, so that it sees the town and the town sees its name. The yard.
  { k: "glade", x: -58, z: -345, r: 15, soft: 5, clear: 0.85 },
  { k: "glade", x: -56, z: -372, r: 17, soft: 4, clear: 1 },
  // Utsikten hangs out over this.
  { k: "glade", x: 128, z: -336, r: 17, soft: 5, clear: 0.9 },
  // Genvägen: a green lane straight down, seen from the square.
  ...([-346, -334, -322, -304, -292, -280, -268, -256, -244, -232, -220, -208, -197] as const).map((z): Stroke => ({ k: "glade", x: 2, z, r: 7, soft: 4, clear: 0.93 })),
  // The top: the plateau with the hut, the harp and the ramp, and nothing in front of the ramp.
  { k: "glade", x: -158, z: -588, r: 24, soft: 5, clear: 0.97 },
  { k: "glade", x: -160, z: -556, r: 12, soft: 5, clear: 0.95 },
  { k: "glade", x: -124, z: -580, r: 12, soft: 4, clear: 0.95 },
  // Closer to the walls of the keeper's house, to his tomatoes, and to the floor of Utsikten.
  { k: "glade", x: -479, z: 5, r: 14, soft: 3, clear: 0.985 },
  { k: "glade", x: -482, z: -9, r: 9, soft: 3, clear: 0.985 },
  { k: "glade", x: 124, z: -338, r: 14, soft: 3, clear: 0.98 },
  // The tall arches of Akvedukten are to be seen, from the path under them and from the town.
  ...(
    [
      [172, -284, 8, 0.9], [173, -271, 10, 0.95], [173, -256, 9, 0.9], [171, -242, 8, 0.9], [174, -226, 9, 0.9], [172, -212, 8, 0.9], [184, -262, 11, 0.8],
    ] as const
  ).map(([x, z, r, clear]): Stroke => ({ k: "glade", x, z, r, soft: 4, clear })),
  // The way in to Trädtopparna from the road, and the square with its fire. The camp on the ridge path, and what one sees from it.
  ...(
    [
      [-222.6, -140.5, 3.2, 1.5, 1], [-221.2, -145.5, 3.6, 1.5, 1], [-219.2, -151, 3.6, 1.5, 1], [-215.2, -156, 4, 1.5, 1], [-211.5, -160, 7.5, 2, 0.985],
      [-106.5, -166.5, 6.5, 2, 1], [-105, -157, 9, 4, 0.85],
      // The stairs beside the aqueduct, and the bench half way up to Utsikten.
      [149.8, -221.4, 4.5, 1.5, 1], [151.6, -213, 3.6, 1.5, 1], [150.6, -242.4, 2.4, 1.5, 1], [144.4, -317.4, 3.4, 1.5, 1],
    ] as const
  ).map(([x, z, r, soft, clear]): Stroke => ({ k: "glade", x, z, r, soft, clear })),
  // Bryggan where it comes ashore: the boat shed and its slip, the bathing huts, the nets, the path to the breakwater.
  // Byn where its bridge does. The islets: landings, fires, tables, a hammock, a chair that looks the other way.
  ...(
    [
      [-92, -47.5, 8, 0.97], [-122.5, -31, 9, 0.97], [-83, -40, 6, 0.97], [-103.5, -31, 7, 1], [-137.2, -23, 4, 1],
      [-104, -44, 3, 0.95], [-111, -42.5, 3, 0.95], [-117, -41, 3, 0.95], [-124, -38.5, 3, 0.95], [-130, -36, 3, 0.95],
      [466.6, -137.5, 6, 0.97], [461.6, -131.6, 4, 1], [472.8, -132.6, 4, 1],
      [451, 206, 5, 0.97], [452.8, 216.4, 4, 1], [461.4, 221.6, 5, 0.95], [470.5, 232.5, 6, 0.97], [437, 215, 4, 0.95], [481, 243, 3, 0.95], [486.4, 268, 3, 0.9], [492.6, 250.6, 2.5, 0.9],
      [582, 99, 5, 0.97], [593, 95.6, 6, 0.95], [598.6, 104.8, 4, 0.95], [589.6, 89.6, 3, 0.95], [641, 99, 2.5, 0.95],
    ] as const
  ).map(([x, z, r, clear]): Stroke => ({ k: "glade", x, z, r, soft: r > 7 ? 4 : r > 4.5 ? 3 : 2, clear })),
  // Footpaths of the mountain: from the radio to the top, from the road to Fyren. As the ones to the village.
  ...(
    [
      [-70, -386], [-72, -391], [-77, -395], [-81, -399], [-80, -405], [-80, -411], [-80, -417], [-78, -423], [-80, -428], [-85, -432],
      [-90, -435], [-95, -438], [-99, -442], [-100, -448], [-101, -454], [-101, -460], [-103, -465], [-106, -470], [-112, -471], [-118, -470],
      [-124, -472], [-128, -476], [-129, -482], [-130, -487], [-129, -493], [-129, -499], [-132, -504], [-133, -510], [-131, -516], [-128, -521],
      [-125, -526], [-121, -530], [-116, -535], [-112, -539], [-108, -542], [-103, -546], [-99, -549], [-96, -555], [-93, -560], [-94, -565],
      [-97, -570], [-100, -575], [-101, -581], [-100, -586], [-97, -591], [-101, -596], [-106, -599], [-111, -602], [-117, -605], [-120, -601],
      [-126, -599], [-132, -599], [-137, -597], [-142, -599], [-147, -603],
      [-396, -230], [-397, -224], [-399, -219], [-403, -214], [-406, -209], [-409, -204], [-412, -199], [-416, -195], [-421, -190], [-424, -185],
      [-427, -180], [-430, -175], [-432, -169], [-435, -164], [-436, -158], [-438, -153], [-440, -147], [-440, -141], [-440, -135], [-440, -129],
      [-440, -123], [-440, -117], [-440, -111], [-440, -105], [-441, -99], [-444, -94], [-447, -89], [-448, -83], [-448, -77], [-448, -71],
      [-450, -65], [-452, -60], [-453, -54], [-456, -48], [-458, -43], [-461, -38], [-464, -32], [-466, -27], [-470, -22], [-474, -18],
      [-479, -15],
    ] as const
  ).map(([x, z]): Stroke => ({ k: "glade", x, z, r: 2.5, soft: 2, clear: 0.9 })),
  // One bush, one tree at a time: on the stairs from Skolgatan, at Hällen, in the field's gate.
  ...([[16, -201], [12, -225], [13, -250], [14, -287], [21, -340], [-472, 50], [-469, 55], [-233, -124]] as const).map(([x, z]): Stroke => ({ k: "glade", x, z, r: 2.5, soft: 2, clear: 0.98 })),
  // Round his house, and the way from its porch up to the promenade.
  { k: "glade", x: -67, z: -44.5, r: 7.6, soft: 1.5, clear: 1 },
  { k: "glade", x: -59.4, z: -47.2, r: 1.6, soft: 1.5, clear: 1 }, // the palm on the boards goes, the one beside them (-56.5, -42.8) stays
  { k: "glade", x: -55.5, z: -50.5, r: 4, soft: 1.5, clear: 1 },
  { k: "glade", x: -52.8, z: -55.4, r: 4, soft: 1.5, clear: 1 },
  { k: "glade", x: -49.4, z: -60, r: 3.5, soft: 1.5, clear: 1 },
  { k: "glade", x: -76.2, z: -42.5, r: 3.5, soft: 1.5, clear: 1 },
  // The view from the bench half way up: the old waterway, the town, the sea.
  { k: "glade", x: 143.7, z: -307.3, r: 5, soft: 1.5, clear: 1 },
  { k: "glade", x: 152.8, z: -316.2, r: 3.6, soft: 1.5, clear: 0.98 },
  { k: "glade", x: 149.2, z: -291.2, r: 4.6, soft: 1.5, clear: 0.98 },
  { k: "glade", x: 146.8, z: -280.2, r: 3.6, soft: 1.5, clear: 0.98 },
];

/** The road, Serpentinen: from the town's western gate, past the fields, up to the radio station. Never steeper than one in eight. */
export const ROAD: readonly (readonly [x: number, z: number, y: number])[] = [
    [-48, -92, 4.6], [-57, -92, 4.6], [-66, -92, 4.6], [-75, -92, 4.7], [-84, -92, 4.8], [-93.1, -92, 4.9], [-102.1, -92, 5], [-111.1, -92, 5.2],
    [-120.1, -92, 5.3], [-129.1, -92.2, 5.4], [-138.1, -93, 5.6], [-146.9, -94.9, 5.8], [-155.3, -98, 6], [-163.5, -101.8, 6.2],
    [-171.6, -105.8, 6.5], [-179.6, -109.8, 6.7], [-187.7, -113.8, 7], [-195.8, -117.9, 7.4], [-203.8, -121.9, 7.7], [-211.9, -125.9, 8.1],
    [-219.9, -130, 8.6], [-228, -134, 9], [-236.1, -138, 9.5], [-244.1, -142.1, 10.1], [-252.2, -146.1, 10.7], [-260.2, -150.1, 11.3],
    [-268.3, -154.1, 11.9], [-276.4, -158.2, 12.6], [-284.4, -162.2, 13.2], [-292.5, -166.2, 13.9], [-300.5, -170.3, 14.6], [-308.6, -174.3, 15.3],
    [-316.7, -178.3, 15.9], [-324.7, -182.4, 16.6], [-332.8, -186.4, 17.2], [-340.8, -190.4, 17.8], [-348.9, -194.4, 18.3], [-357.1, -198.2, 18.8],
    [-365.5, -201.4, 19.2], [-374, -204.4, 19.7], [-382, -208.6, 20.1], [-387.7, -215.4, 20.6], [-390.6, -223.9, 21.1], [-391.7, -232.9, 21.7],
    [-391.9, -241.9, 22.4], [-392, -250.9, 23.1], [-392, -259.9, 23.8], [-392, -268.9, 24.5], [-392, -277.9, 25.2], [-392, -286.9, 25.9],
    [-392, -295.9, 26.7], [-392, -304.9, 27.6], [-391.8, -314, 28.5], [-390.8, -322.9, 29.5], [-387.4, -331.2, 30.5], [-379.7, -335.3, 31.6],
    [-371.2, -333.1, 32.7], [-364.1, -327.6, 33.8], [-357.8, -321.1, 34.9], [-352.3, -313.9, 35.9], [-347.5, -306.3, 37], [-343.1, -298.4, 38],
    [-338.7, -290.6, 39.1], [-333.5, -283.2, 40.2], [-327.2, -276.8, 41.3], [-319.5, -272.3, 42.4], [-310.6, -271.5, 43.6], [-302, -274.3, 44.7],
    [-294.4, -279, 45.8], [-287.5, -284.8, 46.8], [-281, -291.1, 47.8], [-274.6, -297.4, 48.8], [-268.3, -303.8, 49.8], [-262.2, -310.5, 50.7],
    [-256.6, -317.5, 51.7], [-251.4, -324.9, 52.6], [-246.1, -332.2, 53.6], [-240.4, -339.2, 54.6], [-234.3, -345.8, 55.7], [-228.4, -352.6, 56.8],
    [-223.1, -359.9, 57.9], [-218.4, -367.6, 59], [-214.1, -375.5, 60.2], [-209.2, -383.1, 61.3], [-202.8, -389.3, 62.5], [-194.2, -391.2, 63.6],
    [-186.4, -387.2, 64.8], [-180.7, -380.2, 65.9], [-176.1, -372.4, 67.1], [-171.5, -364.7, 68.2], [-165.6, -357.8, 69.4], [-158.3, -352.7, 70.5],
    [-150, -349.3, 71.7], [-141.5, -346.3, 72.8], [-134.1, -341.3, 74], [-129.7, -333.5, 75.2], [-127.7, -324.7, 76.3], [-125.8, -315.9, 77.5],
    [-122.5, -307.6, 78.6], [-117.1, -300.4, 79.8], [-109.4, -296, 80.9], [-100.5, -296, 82.1], [-92.1, -299.3, 83.2], [-84.7, -304.4, 84.4],
    [-77.9, -310.3, 85.5], [-71.2, -316.3, 86.7], [-64.2, -322, 87.8], [-56.4, -326.5, 89], [-47.8, -329.1, 90.1], [-38.8, -328.9, 91.3],
    [-30.3, -326, 92.4], [-22.5, -321.6, 93.6], [-14.8, -316.9, 94.7], [-6.6, -313.3, 95.9], [2.3, -312.4, 97], [10.9, -315, 98.2],
    [18.5, -319.8, 99.3], [25.4, -325.6, 100.4], [32.1, -331.7, 101.5], [39, -337.4, 102.5], [46.8, -341.9, 103.5], [55.5, -344.2, 104.4],
    [64.4, -343.8, 105.4], [73.2, -341.4, 106.5], [81.7, -338.5, 107.6], [90.2, -335.7, 108.7], [99.1, -334.3, 109.8], [107.3, -337.3, 110.8],
    [107.6, -345.6, 111.8], [100.6, -351.1, 112.7], [92.2, -354.2, 113.5], [83.5, -356.7, 114.2], [74.8, -359, 114.8], [66, -361, 115.6],
    [57.1, -362.5, 116.4], [48.1, -362.9, 117.4], [39.2, -361.6, 118.4], [30.6, -358.8, 119.4], [22.3, -355.4, 120.4], [13.7, -352.7, 121.3],
    [4.8, -352.5, 122.1], [-3.8, -355.3, 122.9], [-11.6, -359.8, 123.6], [-19.3, -364.5, 124.4], [-27.4, -368.3, 125.2], [-36.1, -370.8, 126],
    [-45, -371.8, 126.7], [-48, -372, 126.9],
];

export const GRADING: readonly Stroke[] = [
  { k: "road", at: ROAD, wide: 8, soft: 9, clear: 1 },
  // Where one turns round, and where one stops to look.
  { k: "pad", x: -56, z: -373, w: 26, d: 20, y: 127.2, soft: 9, clear: 1 },
  { k: "pad", x: 121, z: -339, w: 12, d: 16, y: 113.4, soft: 8, clear: 1 },
  ...TOWN,
  ...GLADES,
];
