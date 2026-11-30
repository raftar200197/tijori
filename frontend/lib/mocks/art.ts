// Generates simple SVG "photos" for mock items so previews look real without assets.

interface ArtOptions {
  title: string;
  lines: string[];
  accent?: string;
  paper?: string;
  qr?: boolean;
  handwritten?: boolean;
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function qrBlock(x: number, y: number, size: number, seed: number) {
  const cells = 21;
  const cell = size / cells;
  let rects = "";
  let s = seed;
  for (let r = 0; r < cells; r++) {
    for (let c = 0; c < cells; c++) {
      const finder = (r < 7 && c < 7) || (r < 7 && c > 13) || (r > 13 && c < 7);
      s = (s * 9301 + 49297) % 233280;
      const on = finder
        ? r % 6 === 0 || c % 6 === 0 || (r > 1 && r < 5 && c > 1 && c < 5) || (c > 15 && c < 19 && r > 1 && r < 5) || (r > 15 && r < 19 && c > 1 && c < 5) || r === 20 || c === 20 || c === 14 || r === 14
        : s / 233280 > 0.5;
      if (on) rects += `<rect x="${x + c * cell}" y="${y + r * cell}" width="${cell}" height="${cell}"/>`;
    }
  }
  return `<g fill="#0a0708">${rects}</g>`;
}

export function mockArt({ title, lines, accent = "#96101c", paper = "#fffdf8", qr, handwritten }: ArtOptions) {
  const font = handwritten ? "'Comic Sans MS', 'Segoe Print', cursive" : "Helvetica, Arial, sans-serif";
  const body = lines
    .map(
      (l, i) =>
        `<text x="40" y="${150 + i * 44}" font-family="${font}" font-size="26" fill="#2a2523">${esc(l)}</text>`,
    )
    .join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800" viewBox="0 0 600 800">
<rect width="600" height="800" fill="#e8e4da"/>
<rect x="20" y="20" width="560" height="760" rx="20" fill="${paper}"/>
<rect x="20" y="20" width="560" height="90" rx="20" fill="${accent}"/>
<rect x="20" y="80" width="560" height="30" fill="${accent}"/>
<text x="40" y="78" font-family="Helvetica, Arial, sans-serif" font-size="32" font-weight="700" fill="#fff">${esc(title)}</text>
${body}
${qr ? qrBlock(180, 500, 240, title.length * 97) : ""}
</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}
