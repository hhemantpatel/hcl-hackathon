// Owner: Hemant. Small flat illustrations of families for the home page (no image files to load:
// they are drawn here as SVG, so they stay sharp on every screen and need no licence).
// Each person is a head (circle) on a body (rounded shape). Adults are taller than children.
type Kind = "couple" | "single" | "big";

interface Person {
  x: number; // centre of the person, left to right
  adult: boolean;
  shirt: string;
  skin: string;
  grow?: number; // extra height for older children
}

const GROUND = 128; // the y line everybody stands on

const SCENES: Record<Kind, Person[]> = {
  couple: [
    { x: 85, adult: true, shirt: "#0d6e7a", skin: "#e8b48f" },
    { x: 155, adult: true, shirt: "#f0a035", skin: "#c58c63" },
  ],
  // A parent on their own with three children: no spouse needed to get a quote.
  single: [
    { x: 62, adult: true, shirt: "#0d6e7a", skin: "#c58c63" },
    { x: 118, adult: false, shirt: "#f0a035", skin: "#e8b48f", grow: 8 },
    { x: 156, adult: false, shirt: "#7bb6c0", skin: "#c58c63", grow: 3 },
    { x: 192, adult: false, shirt: "#e07a5f", skin: "#e8b48f" },
  ],
  big: [
    { x: 36, adult: true, shirt: "#0d6e7a", skin: "#e8b48f" },
    { x: 78, adult: true, shirt: "#f0a035", skin: "#c58c63" },
    { x: 118, adult: false, shirt: "#7bb6c0", skin: "#e8b48f", grow: 10 },
    { x: 150, adult: false, shirt: "#e07a5f", skin: "#c58c63", grow: 6 },
    { x: 180, adult: false, shirt: "#9ccc8f", skin: "#e8b48f", grow: 2 },
    { x: 207, adult: false, shirt: "#f0a035", skin: "#c58c63" },
  ],
};

const CAPTIONS: Record<Kind, string> = {
  couple: "A couple",
  single: "A parent with their children",
  big: "Two parents and four children",
};

function Figure({ p }: { p: Person }) {
  const bodyH = (p.adult ? 54 : 30) + (p.grow ?? 0);
  const bodyW = p.adult ? 32 : 22;
  const headR = p.adult ? 13 : 9.5;
  const top = GROUND - bodyH;
  return (
    <g>
      <ellipse cx={p.x} cy={GROUND + 2} rx={bodyW * 0.7} ry={3} fill="#0d6e7a" opacity="0.12" />
      <rect x={p.x - bodyW / 2} y={top} width={bodyW} height={bodyH} rx={bodyW / 2.4} fill={p.shirt} />
      <circle cx={p.x} cy={top - headR + 3} r={headR} fill={p.skin} />
      {/* simple hair cap */}
      <path
        d={`M ${p.x - headR} ${top - headR + 3} a ${headR} ${headR} 0 0 1 ${headR * 2} 0 q ${-headR} ${-headR * 0.5} ${-headR * 2} 0 z`}
        fill="#2b2b33"
      />
    </g>
  );
}

export default function FamilyScene({ kind, className }: { kind: Kind; className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 240 150"
      role="img"
      aria-label={CAPTIONS[kind]}
      xmlns="http://www.w3.org/2000/svg"
    >
      <rect x="0" y="0" width="240" height="150" rx="14" fill="#e4f3f5" />
      <circle cx="204" cy="30" r="14" fill="#fff3e0" />
      {/* a shield over the family: the cover */}
      <path
        d="M 120 14 l 26 8 v 14 c 0 16 -11 27 -26 32 c -15 -5 -26 -16 -26 -32 v -14 z"
        fill="#ffffff"
        stroke="#0d6e7a"
        strokeWidth="2.5"
        opacity="0.95"
        transform="translate(0 -4) scale(1 0.9) translate(0 4)"
      />
      <path d="M 109 38 l 8 8 l 15 -16" fill="none" stroke="#0d6e7a" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="10" y={GROUND} width="220" height="6" rx="3" fill="#b9dde2" />
      {SCENES[kind].map((p) => (
        <Figure key={p.x} p={p} />
      ))}
    </svg>
  );
}

export { CAPTIONS };
