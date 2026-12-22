import type { ReactNode } from "react";

// Flat drawings of what the shop sells, lit from the top left. They share one small palette so
// that they sit well on both light and dark tags.
const O = "#ff6a2b";
const o = "#d4480f";
const G = "#ffc24b";
const g = "#e39a14";
const V = "#8f89ff";
const v = "#5c54e0";
const K = "#1d1a4a";
const S = "#c9c6f2";
const W = "#ffffff";

const ART: Record<string, ReactNode> = {
  TNT: (
    <>
      <path d="M48 18 8 78h80z" fill={O} />
      <path d="M48 18 88 78H60z" fill={o} />
      <path d="M48 34 32 78h28z" fill={K} />
      <path d="M48 34 32 78h10z" fill={G} />
      <path d="M48 18v-7M8 78l-4 6M88 78l4 6" stroke={K} strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  SLP: (
    <>
      <path d="M22 26c0-12 12-17 26-17s26 5 26 17l-6 52c-1 9-39 9-40 0z" fill={v} />
      <path d="M48 9c14 0 26 5 26 17l-6 52c-.5 5-10 7-20 7z" fill={V} />
      <ellipse cx="48" cy="27" rx="17" ry="11" fill={K} />
      <path d="M36 30c4-6 20-6 24 0-3 5-21 5-24 0z" fill={G} />
      <path d="M27 48c14 5 28 5 42 0M29 64c12 4 26 4 38 0" stroke={W} strokeOpacity=".5" strokeWidth="3" fill="none" />
    </>
  ),
  PCK: (
    <>
      <path d="M38 16c0-10 20-10 20 0" fill="none" stroke={K} strokeWidth="5" />
      <rect x="13" y="46" width="70" height="26" rx="9" fill={K} />
      <path d="M24 32c0-12 10-18 24-18s24 6 24 18v46c0 6-3 9-9 9H33c-6 0-9-3-9-9z" fill={O} />
      <path d="M56 14.5C66 17 72 23 72 32v46c0 6-3 9-9 9h-7z" fill={o} />
      <path d="M24 34c14 7 34 7 48 0v8c-14 7-34 7-48 0z" fill={G} />
      <rect x="33" y="54" width="30" height="23" rx="5" fill={K} fillOpacity=".3" />
      <path d="M33 61h30" stroke={G} strokeWidth="3" />
    </>
  ),
  BTS: (
    <>
      <path d="M26 14h26v26c4 9 14 11 24 14 9 3 11 9 11 17H26z" fill={O} />
      <path d="M26 14h9v57h-9z" fill={o} />
      <path d="M22 70h66v7c0 4-2 6-6 6H28c-4 0-6-2-6-6z" fill={K} />
      <path d="M24 10h30v9H24z" fill={G} />
      <path d="M44 29h12M45 38h13M50 47l12-3M58 54l9-6" stroke={W} strokeWidth="4" strokeLinecap="round" />
    </>
  ),
  JKT: (
    <>
      <path d="M36 16 14 28 6 68l14 4 8-26z" fill={V} />
      <path d="m60 16 22 12 8 40-14 4-8-26z" fill={v} />
      <path d="M34 15h28l8 18v49H26V33z" fill={V} />
      <path d="M48 20h14l8 13v49H48z" fill={v} />
      <path d="M35 17c0-14 26-14 26 0L48 30z" fill={K} />
      <path d="M48 30v52" stroke={G} strokeWidth="4" />
      <path d="M32 60h9M56 60h8" stroke={W} strokeWidth="3" strokeLinecap="round" />
    </>
  ),
  STV: (
    <>
      <path d="M48 6c9 9 13 15 9 24H39c-4-8 2-13 9-24z" fill={G} />
      <path d="M48 17c4 5 5 8 3 13h-6c-2-5 1-8 3-13z" fill={O} />
      <path d="M22 32h52M30 32l10 12M66 32 56 44" stroke={K} strokeWidth="5" strokeLinecap="round" />
      <rect x="41" y="40" width="14" height="13" fill={S} />
      <path d="M22 62c0-7 5-10 12-10h28c7 0 12 3 12 10v17c0 5-3 8-8 8H30c-5 0-8-3-8-8z" fill={O} />
      <path d="M58 52h4c7 0 12 3 12 10v17c0 5-3 8-8 8h-8z" fill={o} />
      <path d="M22 65h52v9H22z" fill={W} />
    </>
  ),
  LMP: (
    <>
      <path d="M8 46C8 16 88 16 88 46" fill="none" stroke={v} strokeWidth="10" />
      <path d="M8 46c0 30 80 30 80 0" fill="none" stroke={K} strokeWidth="10" />
      <rect x="26" y="42" width="44" height="34" rx="10" fill={O} />
      <path d="M54 42h6c6 0 10 4 10 10v14c0 6-4 10-10 10h-6z" fill={o} />
      <circle cx="48" cy="59" r="12" fill={K} />
      <circle cx="48" cy="59" r="8.5" fill={G} />
      <circle cx="45" cy="56" r="3" fill={W} />
    </>
  ),
  BTL: (
    <>
      <rect x="38" y="6" width="20" height="14" rx="4" fill={K} />
      <path d="M34 20h28v7l6 8v46c0 5-3 8-8 8H36c-5 0-8-3-8-8V35l6-8z" fill={V} />
      <path d="M54 20h8v7l6 8v46c0 5-3 8-8 8h-6z" fill={v} />
      <path d="M28 46h40v25H28z" fill={W} />
      <path d="m34 66 9-13 6 8 4-5 9 10z" fill={O} />
    </>
  ),
  FLC: (
    <>
      <path d="M34 16 14 27 6 70l14 4 8-26z" fill={G} />
      <path d="m62 16 20 11 8 43-14 4-8-26z" fill={g} />
      <path d="M34 15h28l8 17v50H26V32z" fill={G} />
      <path d="M48 20h14l8 12v50H48z" fill={g} />
      <path d="M36 10h24v14c0 6-24 6-24 0z" fill={O} />
      <path d="M48 24v22" stroke={K} strokeWidth="4" strokeLinecap="round" />
      <path d="M54 44h11v11H54z" fill={O} />
    </>
  ),
  GLV: (
    <>
      <path d="M30 86V60L16 48c-6-6 2-14 9-9l7 5V18c0-8 10-8 10 0v-5c0-8 11-8 11 0v5c0-8 10-7 10 0v7c0-7 10-6 10 1v32c0 8-3 12-3 18v10z" fill={O} />
      <path d="M58 86V14c2-5 5-2 5 4v7c0-7 10-6 10 1v32c0 8-3 12-3 18v10z" fill={o} />
      <path d="M28 72h44v15H28z" fill={K} />
      <path d="M42 20v20M53 18v22M63 27v13" stroke={K} strokeOpacity=".35" strokeWidth="2.5" strokeLinecap="round" />
    </>
  ),
  MAT: (
    <>
      <path d="M40 58h46c5 0 5 24 0 24H28z" fill={v} />
      <path d="M50 58v24M62 58v24M74 58v24" stroke={V} strokeWidth="4" />
      <circle cx="32" cy="52" r="30" fill={V} />
      <circle cx="32" cy="52" r="22" fill={v} />
      <circle cx="32" cy="52" r="14" fill={V} />
      <circle cx="32" cy="52" r="6" fill={K} />
      <path d="M32 22v14" stroke={G} strokeWidth="6" />
    </>
  ),
  SOK: (
    <>
      <path d="M52 12h24v36c0 8-6 11-12 16L48 79c-10 8-22-4-14-13l18-18z" fill={v} />
      <path d="M52 12h24v10H52z" fill={G} />
      <path d="M30 8h24v38c0 8-5 11-11 16L28 77C17 86 4 73 13 63l17-17z" fill={V} />
      <path d="M30 8h24v11H30z" fill={O} />
      <path d="M13 63c-9 10 4 23 15 14l5-4-15-15z" fill={O} />
      <path d="M30 27h24M30 34h24" stroke={W} strokeWidth="3" />
    </>
  ),
  reply_only: (
    <>
      <rect x="8" y="22" width="80" height="56" rx="7" fill={W} />
      <path d="M8 72 40 46h16l32 26c0 4-3 6-7 6H15c-4 0-7-2-7-6z" fill={S} />
      <path d="M9 27c1-3 3-5 6-5h66c3 0 5 2 6 5L53 56c-3 3-7 3-10 0z" fill={V} />
      <circle cx="48" cy="54" r="9" fill={O} />
    </>
  ),
  escalate: (
    <>
      <path d="M60 30V5" stroke={K} strokeWidth="6" strokeLinecap="round" />
      <rect x="27" y="24" width="42" height="66" rx="9" fill={v} />
      <path d="M56 24h4c5 0 9 4 9 9v48c0 5-4 9-9 9h-4z" fill={K} />
      <rect x="34" y="32" width="28" height="17" rx="3" fill={G} />
      <path d="M36 58h24M36 66h24M36 74h24" stroke={W} strokeWidth="4" strokeLinecap="round" />
      <path d="M14 14c-6 7-6 17 0 24M80 14c6 7 6 17 0 24" fill="none" stroke={W} strokeWidth="4" strokeLinecap="round" />
    </>
  ),
};

/** A drawing for a product code such as "TNT-2P", or for an action that has no product. */
export function Gear({ name }: { name: string }) {
  return (
    <svg className="gear" viewBox="0 0 96 96" aria-hidden="true">
      {ART[name] ?? ART[name.split("-")[0]] ?? ART.PCK}
    </svg>
  );
}

function Larkspur({ x, y, scale }: { x: number; y: number; scale: number }) {
  // Pairs of petals that get smaller towards the tip.
  return (
    <g transform={`translate(${x} ${y}) scale(${scale})`}>
      <g className="sway" style={{ animationDelay: `${-x / 90}s` }}>
      <path d="M0 0c-3-60 2-120 0-210" stroke="#2f7a63" strokeWidth="5" fill="none" />
      <path d="M0-20c-22-4-32-18-34-34 18 2 30 12 34 34zM0-34c20-6 28-18 30-32-16 2-26 12-30 32z" fill="#2f7a63" />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <g key={i} transform={`translate(${i % 2 ? 3 : -3} ${-78 - i * 21}) scale(${1 - i * 0.11})`}>
          <path d="M0 0c-26 2-30-20-18-26 8 2 16 12 18 26z" fill={v} />
          <path d="M0 0c26 2 30-20 18-26-8 2-16 12-18 26z" fill={V} />
          <path d="M0 2c-13-8-11-26 0-32 11 6 13 24 0 32z" fill="#b3aeff" />
          <circle cy="-8" r="4" fill={W} />
        </g>
      ))}
      </g>
    </g>
  );
}

const STARS = [
  [860, 70], [905, 170], [1010, 60], [1100, 250], [820, 230], [1160, 200], [700, 40], [955, 120],
  [560, 60], [1030, 190], [420, 30], [1180, 40],
];

/** The opening picture: a lit tent at sunset with larkspur in the foreground. */
export function Scene() {
  return (
    <svg className="scene" viewBox="0 0 1200 700" preserveAspectRatio="xMaxYMax slice" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1c1147" />
          <stop offset=".3" stopColor="#5a2391" />
          <stop offset=".52" stopColor="#d62f7f" />
          <stop offset=".7" stopColor="#ff7a45" />
          <stop offset=".85" stopColor="#ffc24b" />
        </linearGradient>
        <linearGradient id="glow" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ff8a3d" />
          <stop offset="1" stopColor="#ffd36b" />
        </linearGradient>
        <radialGradient id="light">
          <stop offset="0" stopColor="#ffd36b" stopOpacity=".75" />
          <stop offset="1" stopColor="#ffb14b" stopOpacity="0" />
        </radialGradient>
      </defs>
      <path fill="url(#sky)" d="M0 0h1200v700H0z" />
      <g className="stars">
        {STARS.map(([x, y], i) => (
          <circle key={x} cx={x} cy={y} r={i % 3 ? 2 : 3.5} style={{ animationDelay: `${-i * 0.7}s` }} />
        ))}
        <path className="shooting" d="M0 0h90" />
      </g>
      <g className="layer moon">
        <circle cx="1100" cy="130" r="46" fill="#fff1cf" />
      </g>
      <g className="layer far">
        <path d="M-60 470 150 380l120 60 190-150 170 130 150-170 190 190 90-60 200 130v280H-60z" fill="#7a2a94" />
        <path d="m780 250 190 190-70 10-60-50-40 30z" fill="#ff8f6b" />
        <path d="m460 290 170 130-60 14-60-40-30 20z" fill="#ff8f6b" />
      </g>
      <g className="layer mid">
        <path d="M-60 560c180-90 360-70 520-30s330 20 480-30 220-20 340 0v240H-60z" fill="#4d1f7d" />
      </g>
      <g className="layer near">
        <path d="M-60 625c240-75 480-35 700-25s380-50 640-30v170H-60z" fill="#33165f" />
        <circle className="lamp" cx="880" cy="560" r="270" fill="url(#light)" />
        <g transform="translate(760 432)">
          <ellipse cx="120" cy="172" rx="190" ry="16" fill="#1f0d42" />
          <path d="M120 0-30 170h300z" fill="url(#glow)" />
          <path d="m120 0 150 170H176z" fill={o} />
          <path d="M120 58 68 170h104z" fill="#fff1cf" />
          <path d="M120 58 68 170h34z" fill={O} />
          <path d="M120 0v-22" stroke="#1f0d42" strokeWidth="6" />
        </g>
      </g>
      <g className="layer front">
        <path d="M-60 672c300-36 860-34 1320-10v78H-60z" fill="#1c0d3d" />
        <Larkspur x={1085} y={716} scale={1.35} />
        <Larkspur x={1165} y={722} scale={1} />
        <Larkspur x={1015} y={722} scale={0.8} />
      </g>
    </svg>
  );
}
