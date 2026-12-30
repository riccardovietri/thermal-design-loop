// The 3D view at the top of the page: the picked plate, with the temperature map of the chosen heat layout floating above it.
// Maps come from maps.js, written by validation/hotspots.py. Nothing is calculated here except the drawing.
{
  const VIEWS = {
    even: ['Spread evenly', () => 'Heat covers the whole 50 mm plate. The coolant warms up as it crosses, so the outlet edge is hottest.'],
    chip: ['One 35 mm chip', () => `The same 1 kW through a smaller square. The hottest point rises ${above('chip', 'even')} °C.`],
    memory: ['Processor + memory', () => `800 W in the middle and 50 W in each of four memory blocks. ${above('memory', 'even')} °C hotter than spreading it evenly.`],
    pair: ['Two chips', () => 'One at 625 W and one at 375 W. The coolant reaches the 625 W chip first, while it is still cold.'],
    pair_reversed: ['Two chips, flow reversed', () => `Only the flow direction changed. The 625 W chip now gets coolant that the other chip has warmed, and runs ${above('pair_reversed', 'pair')} °C hotter.`],
  };
  const RAMP = [[0, 0, 4], [40, 11, 84], [101, 21, 110], [159, 42, 99], [212, 72, 66], [245, 125, 21], [250, 193, 39], [252, 255, 164]];
  const LOW = 40, HIGH = 80, GAP = 0.21, FIN = 0.2, HEIGHT = 4, BASE = 2, LIFT = 17;
  const above = (a, b) => Math.round(MAPS[a].hottest - MAPS[b].hottest);
  const $ = id => document.getElementById(id), canvas = $('plate'), g = canvas.getContext('2d');
  let view = 'memory', yaw = -0.52, tilt = 0.62, drag = null;

  const color = t => {
    const v = Math.min(1, Math.max(0, (t - LOW) / (HIGH - LOW))) * (RAMP.length - 1), k = Math.min(RAMP.length - 2, Math.floor(v));
    return `rgb(${RAMP[k].map((c, n) => Math.round(c + (v - k) * (RAMP[k + 1][n] - c))).join(',')})`;
  };

  function draw() {
    const W = canvas.clientWidth, H = canvas.clientHeight, ratio = Math.min(devicePixelRatio || 1, 2), map = MAPS[view];
    canvas.width = W * ratio; canvas.height = H * ratio; g.scale(ratio, ratio);
    const c = Math.cos(yaw), s = Math.sin(yaw), u = Math.sin(tilt), v = Math.cos(tilt), size = 58 * (Math.abs(s) + Math.abs(c));
    const wide = W > 620, room = wide ? 150 : 24, scale = Math.min((W - room * 2) / size, (H - 36) / (size * u + 19 * v));
    const at = (x, y, z) => [W / 2 + scale * ((x - 25) * c - (y - 25) * s), H / 2 - scale * (((x - 25) * s + (y - 25) * c) * u + (z - 9) * v)];
    const path = (points, fill, line, width = 1) => {
      g.beginPath(); points.forEach((p, k) => k ? g.lineTo(...p) : g.moveTo(...p));
      if (fill) { g.closePath(); g.fillStyle = fill; g.fill(); }
      if (line) { g.strokeStyle = line; g.lineWidth = width; g.stroke(); }
    };
    const plane = (x, y, b, e, z) => [at(x, y, z), at(b, y, z), at(b, e, z), at(x, e, z)];
    const box = (x, y, b, e, z, h, top, long, end) => {
      const low = plane(x, y, b, e, z), up = plane(x, y, b, e, z + h);
      for (const n of [c > 0 ? 0 : 2, s > 0 ? 3 : 1]) { const m = (n + 1) % 4; path([low[n], low[m], up[m], up[n]], n % 2 ? end : long); }
      path(up, top);
    };
    // fins below the base, coolant colored between them
    box(0, 0, 50, 50, 0, HEIGHT, '#7dd3fc', '#38a3d6', '#7cc8ee');
    const count = Math.floor(50 / (GAP + FIN));
    for (let k = 0; k < count; k++) { const y = (c > 0 ? count - 1 - k : k) * (GAP + FIN); box(0, y, 50, y + FIN, 0, HEIGHT, '#f0a36c', '#c0713f', '#a9582f'); }
    box(0, 0, 50, 50, HEIGHT, BASE, '#e6a06f', '#bd6d3f', '#a45a33');
    // the map, lifted off the copper
    g.setLineDash([3, 4]);
    for (const x of [0, 50]) for (const y of [0, 50]) path([at(x, y, HEIGHT + BASE), at(x, y, LIFT)], null, '#cbd5e199');
    g.setLineDash([]);
    g.save(); g.transform(scale * c, -scale * s * u, -scale * s, -scale * c * u, ...at(0, 0, LIFT));
    g.fillStyle = '#dfe3e8'; g.fillRect(0, 0, 50, 50);
    let hot = [0, 0, -1];
    map.t.forEach((column, i) => column.forEach((t, j) => {
      if (t === null) return;
      const x = map.x[i], y = map.y[j], dx = map.x[i + 1] - x, dy = map.y[j + 1] - y;
      g.fillStyle = color(t); g.fillRect(x, y, Math.min(dx + 0.1, 50 - x), Math.min(dy + 0.1, 50 - y));
      if (t > hot[2] || (t === hot[2] && Math.abs(y + dy / 2 - 25) < Math.abs(hot[1] - 25))) hot = [x + dx / 2, y + dy / 2, t];
    }));
    g.restore();
    path([...plane(0, 0, 50, 50, LIFT), at(0, 0, LIFT)], null, '#ffffffaa');
    const text = (words, x, y, align = 'left', weight = 500) => { g.font = `${weight} 13px "Libre Franklin", Arial, sans-serif`; g.textAlign = align; g.fillStyle = '#f1f5f9'; words.split('\n').forEach((w, k) => g.fillText(w, x, y + 16 * k)); };
    const [hx, hy] = at(hot[0], hot[1], LIFT);
    path([[hx - 6, hy - 6], [hx + 6, hy + 6]], null, '#0b1220', 3); path([[hx + 6, hy - 6], [hx - 6, hy + 6]], null, '#0b1220', 3);
    // coolant arrow in front of the fins
    const flip = view === 'pair_reversed', from = at(flip ? 47 : 3, -5, HEIGHT / 2), to = at(flip ? 3 : 47, -5, HEIGHT / 2), angle = Math.atan2(to[1] - from[1], to[0] - from[0]);
    path([from, to], null, '#7dd3fc', 3);
    g.save(); g.translate(...to); g.rotate(angle); path([[8, 0], [-6, -6], [-6, 6]], '#7dd3fc'); g.restore();
    const mid = at(25, -5, HEIGHT / 2);
    text('coolant', mid[0] - 8, mid[1] + 24, 'right');
    if (wide && Math.abs(yaw + 0.52) < 0.35 && tilt < 1.1) {
      const label = (words, point) => { const x = W - 138; path([point, [x - 8, point[1]]], null, '#94a3b8'); text(words, x, point[1] + 4 - 8 * (words.split('\n').length - 1)); };
      label('temperature on\nthe chip side', at(50, 40, LIFT));
      label('2 mm copper base', at(50, 30, HEIGHT + BASE / 2));
      label('121 channels,\n0.21 mm wide', at(50, 12, HEIGHT / 2));
    }
  }

  function show(next) {
    view = next;
    for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.view === view);
    $('hot').textContent = MAPS[view].hottest.toFixed(1) + ' °C';
    $('why').textContent = VIEWS[view][1]();
    canvas.setAttribute('aria-label', `${VIEWS[view][0]}: hottest point ${MAPS[view].hottest.toFixed(1)} °C`);
    draw();
  }

  for (const [key, [name]] of Object.entries(VIEWS)) {
    const b = document.createElement('button');
    b.dataset.view = key; b.type = 'button';
    b.append(name, Object.assign(document.createElement('b'), { textContent: MAPS[key].hottest.toFixed(1) + ' °C' }));
    b.onclick = () => show(key);
    $('views').append(b);
  }
  canvas.onpointerdown = e => { canvas.setPointerCapture(e.pointerId); drag = [e.clientX, e.clientY, yaw, tilt]; };
  canvas.onpointermove = e => { if (drag) { yaw = drag[2] + (e.clientX - drag[0]) * 0.009; tilt = Math.min(Math.PI / 2, Math.max(0.2, drag[3] + (e.clientY - drag[1]) * 0.008)); draw(); } };
  canvas.onpointerup = canvas.onpointercancel = () => { drag = null; };
  canvas.onkeydown = e => {
    const step = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
    if (step) { e.preventDefault(); yaw += step[0]; tilt = Math.min(Math.PI / 2, Math.max(0.2, tilt + step[1])); draw(); }
  };
  const resized = new ResizeObserver(draw);
  resized.observe(canvas);
  document.querySelector('.stage').hidden = false;
  show(view);
}
