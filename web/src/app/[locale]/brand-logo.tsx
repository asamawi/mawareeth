// The Mawareeth lockup: the geometric symbol, a gold divider and the wordmark of the
// page's script. Navy parts use currentColor so the mark follows the theme (dark mode too).
const NAVY = "currentColor";
const TEAL = "#087F68";
const GOLD = "#C5A46D";

const STAR =
  "M 527,84 L 601,160 L 715,160 L 715,271 L 790,345 L 715,420 L 715,530 L 601,530 L 527,602 L 455,530 L 338,530 L 338,420 L 264,345 L 338,271 L 338,160 L 454,160 Z M 527,133 L 560,166 L 539,180 L 583,225 L 615,194 L 682,194 L 682,271 L 636,225 L 601,260 L 621,280 L 633,269 L 696,333 L 710,313 L 743,345 L 710,377 L 696,357 L 633,421 L 621,410 L 601,430 L 636,465 L 682,419 L 682,496 L 615,496 L 583,465 L 539,510 L 560,524 L 527,557 L 494,524 L 515,510 L 471,465 L 439,496 L 372,496 L 372,419 L 418,465 L 453,430 L 433,410 L 421,421 L 358,357 L 344,377 L 311,345 L 344,313 L 358,333 L 421,269 L 433,280 L 453,260 L 418,225 L 372,271 L 372,194 L 439,194 L 471,225 L 515,180 L 494,166 Z";
const DIAMOND = "M 527,243 L 629,345 L 527,447 L 425,345 Z";
const DIVIDER = "M 840,157 L 849,157 L 849,534 L 840,534 Z";

const ARABIC = [
  "M 935,255 L 965,260 C 958,280 955,299 970,308 C 976,312 984,313 997,313 L 1088,313 C 1110,313 1119,305 1119,290 L 1119,245 L 1151,245 L 1151,290 C 1151,306 1161,313 1181,313 L 1268,313 C 1282,313 1287,308 1287,294 L 1287,242 L 1319,242 L 1319,301 C 1319,332 1306,345 1275,345 L 1179,345 C 1160,345 1145,341 1135,330 C 1125,340 1110,345 1092,345 L 990,345 C 949,345 928,327 928,294 C 928,279 930,266 935,255 Z",
  "M 1375,242 L 1407,242 L 1407,342 C 1407,382 1387,402 1353,402 C 1341,402 1331,400 1324,397 L 1328,368 C 1335,370 1342,372 1351,372 C 1367,372 1375,362 1375,343 Z",
  "M 1434,169 L 1467,169 L 1467,345 L 1434,345 Z",
  "M 1573,313 L 1573,291 C 1573,275 1566,266 1552,266 C 1536,266 1528,276 1528,291 C 1528,307 1536,313 1554,313 Z M 1573,345 L 1549,345 C 1514,345 1495,327 1495,294 C 1495,259 1518,236 1551,236 C 1585,236 1605,257 1605,291 L 1605,313 L 1634,313 C 1659,313 1670,307 1672,291 C 1676,257 1697,236 1729,236 C 1764,236 1786,260 1786,294 C 1786,328 1768,349 1739,349 C 1718,349 1701,343 1685,333 C 1674,342 1662,345 1643,345 L 1604,345 C 1600,382 1580,402 1547,402 C 1531,402 1518,400 1507,396 L 1512,368 C 1522,371 1531,372 1542,372 C 1559,372 1570,363 1573,345 Z M 1702,307 C 1713,314 1724,318 1736,318 C 1748,318 1754,310 1754,295 C 1754,278 1745,266 1730,266 C 1714,266 1705,278 1702,307 Z",
];
const ARABIC_DOTS: [number, number][] = [[1041, 186], [1016, 222], [1065, 222], [1240, 382], [1286, 382]];

// The Latin wordmark, from the English-with-symbol variant (symbol at -224,-44 from its place above).
const ENGLISH = [
  "M 706 389 L 706 213 L 743.1 213 L 800.9 307.9 L 858.8 213 L 895.9 213 L 895.9 389 L 861.2 389 L 861.2 270.9 L 810.2 354.3 L 791.7 354.3 L 740.7 270.9 L 740.7 389 Z",
  "M 972.3 389 L 1044.1 213 L 1076.5 213 L 1148.3 389 L 1111.3 389 L 1095.1 349.6 L 1025.6 349.6 L 1009.4 389 Z M 1037.2 319.5 L 1083.5 319.5 L 1060.3 257 Z",
  "M 1183.1 213 L 1220.1 213 L 1259.5 333.4 L 1294.2 213 L 1324.3 213 L 1361.4 333.4 L 1398.4 213 L 1433.2 213 L 1377.6 389 L 1345.2 389 L 1308.1 270.9 L 1271.1 389 L 1238.6 389 Z",
  "M 1472.5 389 L 1544.3 213 L 1576.7 213 L 1648.5 389 L 1611.5 389 L 1595.3 349.6 L 1525.8 349.6 L 1509.6 389 Z M 1537.4 319.5 L 1583.7 319.5 L 1560.5 257 Z",
  "M 1715.7 389 L 1715.7 213 L 1787.5 213 C 1831.5 213 1856.9 233.8 1856.9 270.9 C 1856.9 298.7 1843.1 317.2 1819.9 324.2 L 1870.8 389 L 1826.8 389 L 1782.8 328.8 L 1750.4 328.8 L 1750.4 389 Z M 1750.4 243.1 L 1750.4 298.7 L 1785.2 298.7 C 1808.3 298.7 1822.2 289.4 1822.2 270.9 C 1822.2 252.4 1808.3 243.1 1785.2 243.1 Z",
  "M 1928.7 213 L 2046.8 213 L 2046.8 243.1 L 1963.5 243.1 L 1963.5 284.8 L 2037.6 284.8 L 2037.6 314.9 L 1963.5 314.9 L 1963.5 358.9 L 2049.2 358.9 L 2049.2 389 L 1928.7 389 Z",
  "M 2130.2 213 L 2248.3 213 L 2248.3 243.1 L 2164.9 243.1 L 2164.9 284.8 L 2239.1 284.8 L 2239.1 314.9 L 2164.9 314.9 L 2164.9 358.9 L 2250.6 358.9 L 2250.6 389 L 2130.2 389 Z",
  "M 2317.8 213 L 2459.1 213 L 2459.1 245.4 L 2405.8 245.4 L 2405.8 389 L 2371.1 389 L 2371.1 245.4 L 2317.8 245.4 Z",
  "M 2537.8 213 L 2572.5 213 L 2572.5 284.8 L 2651.3 284.8 L 2651.3 213 L 2686 213 L 2686 389 L 2651.3 389 L 2651.3 314.9 L 2572.5 314.9 L 2572.5 389 L 2537.8 389 Z",
];

/** The symbol alone: the eight-pointed star around the teal diamond. */
export function BrandSymbol({ className }: { className?: string }) {
  return (
    <svg viewBox="254 74 546 538" className={className} aria-hidden="true" focusable="false">
      <path fill={NAVY} fillRule="evenodd" d={STAR} />
      <path fill={TEAL} d={DIAMOND} />
    </svg>
  );
}

/** Symbol, divider and wordmark; Arabic pages get the Arabic lockup, the others the Latin one. */
export function BrandLogo({ script, className }: { script: "arabic" | "latin"; className?: string }) {
  if (script === "latin") {
    return (
      <svg viewBox="30 30 2666 538" className={className} aria-hidden="true" focusable="false">
        <g transform="translate(-224 -44)">
          <path fill={NAVY} fillRule="evenodd" d={STAR} />
          <path fill={TEAL} d={DIAMOND} />
          <path fill={GOLD} d={DIVIDER} />
        </g>
        <g fill={NAVY} fillRule="evenodd">
          {ENGLISH.map((d) => <path key={d} d={d} />)}
        </g>
      </svg>
    );
  }
  return (
    <svg viewBox="254 74 1542 538" className={className} aria-hidden="true" focusable="false">
      <path fill={NAVY} fillRule="evenodd" d={STAR} />
      <path fill={TEAL} d={DIAMOND} />
      <path fill={GOLD} d={DIVIDER} />
      {/* Centred on the symbol, as in the Arabic-with-symbol variant. */}
      <g fill={NAVY} fillRule="evenodd" transform="translate(0 58)">
        {ARABIC.map((d) => <path key={d} d={d} />)}
        {ARABIC_DOTS.map(([cx, cy]) => <circle key={`${cx},${cy}`} cx={cx} cy={cy} r={18.5} />)}
      </g>
    </svg>
  );
}
