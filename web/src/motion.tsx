import { type CSSProperties, type PointerEvent, useEffect, useRef, useState } from "react";

const still = matchMedia("(prefers-reduced-motion: reduce)");

/** A number that rolls up to its value, and on from the last value when it changes. */
export function Count({ to, show }: { to: number; show: (n: number) => string }) {
  const [now, setNow] = useState(still.matches ? to : 0);
  const from = useRef(0);
  useEffect(() => {
    if (still.matches) {
      setNow(to);
      return;
    }
    const start = performance.now();
    const begin = from.current;
    let frame = requestAnimationFrame(function tick(time) {
      const t = Math.min(1, Math.max(0, time - start) / 900);
      from.current = begin + (to - begin) * (1 - (1 - t) ** 4);
      setNow(from.current);
      if (t < 1) frame = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(frame);
  }, [to]);
  // Screen readers get the final value, not every step on the way.
  return (
    <>
      <span aria-hidden="true">{show(now)}</span>
      <span className="unseen">{show(to)}</span>
    </>
  );
}

/** Gives CSS the pointer's place over an element as --x and --y, from -1 to 1. */
export const follow = {
  onPointerMove(e: PointerEvent<HTMLElement>) {
    if (still.matches || e.pointerType === "touch") return;
    const box = e.currentTarget.getBoundingClientRect();
    const place = (at: number, start: number, size: number) => String(((at - start) / size) * 2 - 1);
    e.currentTarget.style.setProperty("--x", place(e.clientX, box.left, box.width));
    e.currentTarget.style.setProperty("--y", place(e.clientY, box.top, box.height));
  },
  onPointerLeave(e: PointerEvent<HTMLElement>) {
    e.currentTarget.style.setProperty("--x", "0");
    e.currentTarget.style.setProperty("--y", "0");
  },
};

const PETALS = ["#ffc24b", "#ff6a3d", "#ff4f93", "#a99fff", "#ffffff"];

/** A burst of larkspur petals for an approval. */
export function Petals() {
  return (
    <span className="petals" aria-hidden="true">
      {Array.from({ length: 34 }, (_, i) => {
        // The golden angle spreads the petals evenly without looking like a pattern.
        const angle = i * 2.4;
        const reach = 130 + ((i * 53) % 190);
        const style = {
          "--dx": `${Math.cos(angle) * reach * 1.5}px`,
          "--dy": `${Math.sin(angle) * reach - 70}px`,
          "--turn": `${(i % 2 ? 1 : -1) * (200 + ((i * 71) % 400))}deg`,
          background: PETALS[i % PETALS.length],
          animationDelay: `${180 + (i % 6) * 18}ms`,
        } as CSSProperties;
        return <i key={i} style={style} />;
      })}
    </span>
  );
}

// Height lines like the ones on a walking map: uneven rings around two peaks.
const ring = (cx: number, cy: number, r: number, phase: number) =>
  `M${Array.from({ length: 48 }, (_, i) => {
    const a = (i / 48) * Math.PI * 2;
    const wobble = r * (1 + 0.16 * Math.sin(a * 3 + phase) + 0.08 * Math.sin(a * 5 - phase * 2));
    return `${(cx + Math.cos(a) * wobble * 1.5).toFixed(1)} ${(cy + Math.sin(a) * wobble).toFixed(1)}`;
  }).join("L")}Z`;
const LINES = Array.from({ length: 13 }, (_, i) => ring(560, 90, 16 + i * 24, i * 0.17)).join("");

export function Contours() {
  return (
    <svg className="contours" viewBox="0 0 800 300" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
      <path d={LINES} />
    </svg>
  );
}

const TRAIL = "M24 170C90 168 96 128 150 130s70 26 118 12 40-62 96-62 60 34 112 16 54-60 100-70";

/** A walk up to a flag that moves on with each step of a run. */
export function Trail({ steps }: { steps: number }) {
  // Nobody knows how many steps a run will take, so each one covers part of what is left.
  const done = 100 * (1 - 0.86 ** (steps + 0.5));
  return (
    <svg className="trail" viewBox="0 0 600 200" preserveAspectRatio="xMaxYMax slice" aria-hidden="true">
      <path className="far" d="M0 200v-60l90-60 70 40L300 30l110 90 90-80 100 70v90z" />
      <path className="near" d="M0 200v-16c70-4 90-38 150-36s70 26 118 12 40-62 96-62 60 34 112 16 54-60 124-72v158z" />
      <path className="path" d={TRAIL} pathLength={100} />
      <path className="walked" d={TRAIL} pathLength={100} style={{ strokeDashoffset: 100 - done }} />
      <path className="pole" d="M576 26V-14" />
      <path className="flag" d="M576-14l-26 9 26 9z" />
      <g className="walker" style={{ offsetPath: `path("${TRAIL}")`, offsetDistance: `${done}%` }}>
        <circle className="halo" r="20" />
        <circle r="8" />
      </g>
    </svg>
  );
}
