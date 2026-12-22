// Projeksjon (Miller) og stedfestede data. Forekomstene er omtrentlig plassert.
export const W = 800, H = 363, LAT_TOP = 78;
const mil = lat => 1.25 * Math.log(Math.tan(Math.PI / 4 + 0.4 * lat * Math.PI / 180));
export const toXY = (lon, lat) => [
  Math.max(0, Math.min(W - 1, Math.floor((lon + 180) / 360 * W))),
  Math.max(0, Math.min(H - 1, Math.floor((mil(LAT_TOP) - mil(lat)) * W / (2 * Math.PI))))];

// type, navn, lon, lat
export const DEPOSITS = [
  ['oil','Ekofisk',3.2,56.5],['oil','Johan Sverdrup',2.5,58.8],['gas','Troll',3.7,60.6],['oil','Haltenbanken',7,65],['oil','Johan Castberg',20.3,72.5],
  ['oil','Permian',-102.5,31.8],['oil','Bakken',-103,48],['oil','Mexicogolfen',-90,27.6],['oil','Prudhoe Bay',-148.5,70],['oil','Athabasca',-111.5,57],
  ['oil','Maracaibo',-71,10],['oil','Orinoco',-64.5,8.5],['oil','Santos-bassenget',-42.8,-25],['gas','Vaca Muerta',-69,-38.3],['oil','Cantarell',-92,19.6],
  ['oil','Ghawar',49.3,25],['oil','Burgan',47.8,29],['oil','Rumaila',47.3,30.3],['gas','South Pars',52.5,26.7],['oil','Hassi Messaoud',6,31.7],
  ['oil','Sirte',19,29],['oil','Nigerdeltaet',6.5,4.8],['oil','Cabinda',12,-5.3],['oil','Samotlor',76.7,61.1],['gas','Urengoj',76.8,66],
  ['oil','Tengiz',53.4,46.1],['oil','Azeri–Chirag',51.3,40],['oil','Daqing',125,46.5],['gas','North West Shelf',116,-19.6],['gas','Rovuma',41,-10.8],
  ['oil','Minas',101.4,.8],['gas','Sakhalin',143.6,52.5],
  ['iron','Kiruna',20.2,67.8],['iron','Pilbara',118.5,-22.7],['iron','Carajás',-50.2,-6],['iron','Kursk',36.5,51.5],['iron','Mesabi',-92.8,47.5],
  ['iron','Labrador',-67,53],['iron','Sishen',23,-27.8],['iron','Krivyj Rih',33.4,47.9],['iron','Simandou',-8.9,8.6],['iron','Singhbhum',85.5,22.2],['iron','Anshan',123,41.1],
  ['copper','Chuquicamata',-68.9,-22.3],['copper','El Teniente',-70.4,-34.1],['copper','Kobberbeltet',27,-12],['copper','Bingham',-112.1,40.5],['copper','Olympic Dam',136.9,-30.4],
  ['copper','Norilsk',88.2,69.3],['copper','Grasberg',137.2,-4],['copper','Oyu Tolgoi',106.9,43],['copper','Lubin',16.2,51.4],
  ['lithium','Atacama',-68.2,-23.6],['lithium','Uyuni',-67.5,-20.2],['lithium','Greenbushes',116.1,-33.8],['lithium','Jadar',19.3,44.5],['lithium','Manono',27.4,-7.3],['lithium','Thacker Pass',-118,41.7],
  ['rare','Bayan Obo',110,41.8],['rare','Mountain Pass',-115.5,35.5],['rare','Fensfeltet',9.3,59.3],['rare','Kvanefjeld',-46,61],['rare','Mount Weld',122.5,-28.9],
  ['uranium','Athabasca-bassenget',-105.5,58],['uranium','Kasakhstan',67.5,44.5],['uranium','Arlit',7.3,18.7],
  ['gold','Witwatersrand',27.3,-26.4],['gold','Kalgoorlie',121.5,-30.8],['gold','Muruntau',64.6,41.5],['gold','Carlin',-116.3,40.8],['gold','Klondike',-139,64],['gold','Ashanti',-1.7,6.2],['gold','Yanacocha',-78.5,-7],['gold','Sukhoj Log',115.2,58.6]
];
// Boter heter etter kratoner, plater og bassenger
export const NATIONS = [
  ['Baltika',24,62],['Laurentia',-85,50],['Avalonia',-2,53],['Armorica',2,47],['Iberia',-4,40],['Adria',12,43],['Sarmatia',34,49],
  ['Sibir-kratonet',108,62],['Kazakhstania',68,48],['Nord-Kina-kratonet',114,37],['Yangtze',108,29],['Dharwar',77,15],['Arabia',45,23],['Anatolia',33,39],
  ['Vest-Afrika-kratonet',-6,12],['Kongo-kratonet',22,-3],['Kaapvaal',27,-28],['Zimbabwe-kratonet',30,-19],['Sahara-metakratonet',22,22],['Nubia',37,8],
  ['Pilbara',120,-23],['Yilgarn',119,-30],['Gawler',134,-31],['Amazonia',-60,-4],['São Francisco',-44,-14],['Rio de la Plata',-60,-35],['Patagonia',-69,-46],
  ['Wyoming-kratonet',-107,43],['Slave-kratonet',-114,64],['Cordillera',-120,52],['Yucatán',-89,19],['Ouachita',-94,34],['Grønland',-42,67],
  ['Sundaland',102,15],['Borneo',114,1],['Omolon',158,64],['Timan',54,64],['Jungar',86,45],['Honshu',138,36],['Madagaskar',47,-19],['Kolyma',148,67],['Tarim',82,39]
];
export const RANGES = [ // bredde (ruter), høyde 3=fjell 2=høyland, punkter
  [7,3,[-150,63],[-138,61],[-128,55],[-120,51],[-114,46],[-109,41],[-106,37],[-105,33]],[4,3,[-122,49],[-121,43],[-119,37]],[4,3,[-108,30],[-105,25],[-100,19],[-92,15]],
  [3,2,[-85,34],[-80,38],[-74,43],[-70,46]],[5,3,[-74,10],[-77,3],[-78,-4],[-75,-12],[-69,-17],[-68,-24],[-70,-32],[-71,-40],[-73,-49]],[6,2,[-67,-17],[-66,-24]],
  [3,3,[6.5,60],[8,62],[13.5,65.5],[17,68],[21,69.4]],[3,3,[6,44.5],[7.5,46],[11,47],[14.5,47]],[2,3,[-1.5,42.8],[1.5,42.5]],[2,3,[18,49.2],[24,48],[25.5,45.5]],
  [2,2,[-4,57.2],[-5.5,57.6]],[2,2,[15,41.5],[13,42.8]],[3,2,[16,44],[20,42],[23,41]],[3,3,[39,43.7],[43,42.8],[47,41.5]],[4,3,[30,37.5],[36,38],[43,38.5],[48,34],[53,30.5]],
  [3,3,[59,52],[59,58],[60,63],[65,67]],[7,3,[70,35],[73,37],[78,34],[84,30],[91,29],[96,29]],[9,2,[80,34],[88,33],[95,34],[100,32]],[4,3,[73,40],[80,42.2],[87,43.5]],
  [4,3,[85,50],[90,50],[98,51],[104,52]],[4,2,[112,55],[120,56],[130,58]],[5,3,[128,65],[137,66],[143,64],[150,62]],[3,3,[158,53],[161,57]],[3,3,[-8,31],[-3,33],[4,35.5],[9,36]],
  [5,3,[37,8],[39,12]],[3,2,[30,-1],[35,-1],[37,-4],[34,-9]],[3,2,[27,-31],[29.5,-29]],[3,2,[143,-37],[149,-35],[151,-31],[147,-22]],[3,3,[138,-4],[143,-6]],[2,3,[137,36],[140,38]],
  [2,3,[169,-44.5],[172,-42]],[3,2,[45,16],[42,20]],[3,2,[74,18],[76,12]],[14,2,[-38,72],[-42,66]],[3,2,[-45,-21],[-42,-19]],[3,2,[7,23],[18,20]]
];
