// Fictional playback fixtures. Keep the real UI, avatar, charts and drawing loops.
(() => {
  const seq = (n, f) => Array.from({length: n}, (_, i) => f(i));
  let seed = 77;
  const rand = () => ((seed = (1664525 * seed + 1013904223) >>> 0) / 4294967296);
  const now = 1798439772;
  const b64 = data => btoa(String.fromCharCode(...data));
  let wire;
  window.WebSocket = window.EventSource = class {
    constructor() {
      wire = this;
      setTimeout(() => this.onopen?.(), 5);
    }
    send() {}
    close() {}
  };
  const send = packet => wire.onmessage({data: JSON.stringify(packet)});
  const names =
      ['kaiacord', 'kaia-ops', 'ollama', 'plasmashell', 'pipewire', 'kaia-cava', 'kwin_wayland', 'kitty'];
  function sentinel(t) {
    const tasks = names.map((name, i) => ({
                              name,
                              user: 'kaia',
                              pid: 340 + i,
                              active: true,
                              substate: 'running',
                              cpu: (9 - i) * (1 + rand()),
                              memory_mb: Math.round(2730 / (i + 1))
                            }));
    const rules_counts = {input: 18, forward: 6, output: 4};
    send({
      host: 'astra',
      sentinel_state: 'SentinelWatch',
      threat_level: 'LOW',
      lps: 6 + rand() * 7,
      timestamp_unix: now + t,
      host_telemetry: {
        cpu_pct: 28 + rand() * 17,
        cpu_freq_mhz: 4380,
        ram_pct: 46 + rand() * 4,
        ram_used_gb: 15.2,
        ram_total_gb: 32,
        cpu_temp: 49 + rand() * 7,
        cpu_power: 61,
        gpu_temp: 57 + rand() * 6,
        gpu_fan: 46,
        gpu_power: 124,
        gpu_mem_used_mb: 9284,
        split_lock_events: 0
      },
      services: tasks.slice(0, 5),
      top_processes: tasks,
      process_source: 'eBPF',
      ebpf_waterfall: seq(60, i => ({
                                pid: 4400 - i,
                                comm: names[i % 8],
                                filename: '/usr/bin/' + names[i % 8],
                                timestamp: now + t - i * .95,
                                disposition: i % 4 ? 'safe' : 'observed'
                              })),
      system_security: {
        gate_running: true,
        gate_pid: 213,
        gate_uptime: '6h 28m',
        lockdown_state: 'inactive',
        control_health: {
          fresh: true,
          controls:
              ['Policy', 'Sandbox', 'Audit', 'Firewall', 'Integrity'].map(name => ({name, state: 'active'}))
        },
        tokens_active: 4,
        tokens_expired: 9,
        tokens_rejected: 0,
        yara_rules_count: 325,
        rules_counts
      },
      threat_intel: {rules_counts, active_blocks: 0, honeypot_status: {total_triggers: 0}},
      containment: {
        sentinel_alerts: 0,
        sandbox_tier: 'ENFORCED',
        cgroup_cpu: '2',
        cgroup_mem: '2 GB',
        lattice_str: 'ACTIVE'
      },
      listening: tasks.slice(0, 4).map(
          (p, i) => ({...p, ip: '127.0.0.1', port: 8000 + i, proto: 'tcp', process: p.name})),
      logs: [
        'Starting host monitor', 'Local model ready', 'Health checks passed', 'Policy gate online',
        'Watching file integrity'
      ].map((event, i) => ({event, status: 'ok', timestamp: '02:36:0' + i, detail: 'sentinel'}))
    });
  }
  function companion(t) {
    const labels = [
      'Iris', 'Night shift', 'Pixel', 'Greenhouse', 'Paper moon', 'Sunroom', 'Cloud nine', 'Vinyl', 'Orbit',
      'Aquarium'
    ];
    send({
      mood: t > 3 ? 'happy' : 'curious',
      mode: 'PASSIVE',
      uptime: '02:36:1' + Math.floor(Math.max(0, t)),
      aps_count: 10,
      aps_total: 14,
      aps: labels.map((ssid, i) => ({
                        ssid,
                        ch: i % 3 * 5 + 1,
                        enc: 'WPA2',
                        pwr: -35 - 4 * i - rand() * 7,
                        bssid: '02:00:00:00:00:0' + i
                      })),
      current_channel: 6,
      current_rssi: -61 + Math.sin(t * .6) * 6 + rand() * 9,
      packet_rate: 100 + Math.abs(Math.sin(t * .3)) * 210 + rand() * 134,
      total_packets: {rx: 83004 + Math.floor(t * 220), tx: 0},
      packet_breakdown:
          {beacon: {rx: 166, tx: 0}, probe_req: {rx: 32, tx: 0}, auth: {rx: 1, tx: 0}, eapol: {rx: 0, tx: 0}},
      stations:
          seq(5, i => ({mac: '02:00:00:00:01:0' + i, ch: 6, pwr: -41 - 5 * i, tx_rx: '0 / ' + (23 + i)})),
      chatter: [
        'Kaia is awake', 'Listening to the room', 'Mood changed to curious', 'Ten little lights in the dark.'
      ].map((text, i) => ({time: '02:36:0' + i, text}))
    });
  }
  const mood =
      {valence: .67, arousal: .43, social_energy: .81, interaction_count_today: 188, last_updated: now};
  const events = (n, f) => seq(n, i => [now - (n - i) * 86400 / n + rand() * 150, ...f(i)]);
  const ops = {
    '/crate': {
      count: 6,
      genres: {
        'Trip-hop': ['Angel', 'Night shift', 'Iris', 'Rain glass', 'Signal', 'Night bus'].map(
            (title, i) => ({
              title,
              id: i + 1,
              artist: i ? 'Kaia' : 'Massive Attack',
              key: i % 2 ? '8A' : '8B',
              bpm: 107 + i
            }))
      }
    },
    '/bookmarks': {tags: {}, items: [], gqrx: false},
    '/highlights': {
      new: [],
      top: ['Weather', 'Marine', '2 m', 'Weather'].map((label, i) => ({
                                                         label,
                                                         score: 9 - i,
                                                         kind: 'voice',
                                                         why: ['Night shift'],
                                                         ts: now - 370 * i,
                                                         seconds: 16 - i,
                                                         freq: [162550000, 156800000, 146520000, 162400000][i]
                                                       }))
    },
    '/api/live': {
      now,
      bot: {running: true, pid: 188, rss_mb: 1442, started: now - 24000},
      last_log: now - 8,
      system: {
        gpu: {vram_total_mb: 12288, vram_used_mb: 9230},
        cpu_pct: 37,
        load: [2.7],
        mem_pct: 55,
        mem_used_gb: 17,
        mem_total_gb: 32,
        swap_pct: 3
      },
      mood,
      ollama: {up: true, models: [{name: 'kaia', vram_mb: 8650}]}
    },
    '/api/src/mood': {
      now: mood,
      n: 1120,
      series:
          seq(1120,
              i =>
                  [now - (1120 - i) * 540,
                   ...seq(
                       3,
                       j => .21 + j * .19 + .125 * Math.sin(i / (11 + j * 4)) + .056 * Math.cos(i / 4 + j) +
                           rand() * .073)])
    },
    '/api/src/growth': {
      n: 181,
      events:
          seq(181, i => [now - rand() * 590000, ['music', 'radio', 'art', 'reading', 'conversation'][i % 5]])
    },
    '/api/src/beliefs': {
      n: 220,
      rows: seq(220, i => ({
                       updated: now - rand() * 593000,
                       source: ['books', 'experience', 'conversation'][i % 3],
                       confidence: .35 + .6 * Math.sqrt(rand())
                     }))
    },
    '/api/src/anchors': {
      n: 44,
      rows: seq(44, i => ({created: now - rand() * 590000, user: i % 2 ? 'iris' : 'pixel', weight: rand()}))
    },
    '/api/src/relationships': {people: {}},
    '/api/src/monologue': {rows: []},
    '/api/src/self': {},
    '/api/src/checks': {self_corrections: [], security: [], hallucination: []},
    '/api/src/desires': {now: mood, met: {creative: .8, social: .58, intellectual: .95, rest: .23}},
    '/api/src/radio': {events: events(103, () => [0, 0, 'voice'])},
    '/api/src/git': {commits: []},
    '/api/ring': {
      rows: seq(
          200, i => [now - (200 - i) * 10, 15 + rand() * 19, 0, 0, 9000 + rand() * 400, 40 + rand() * 27]),
      started: now - 2000,
      sample_s: 10
    },
    '/api/logstats': {
      latency: events(188, () => [.6 + rand() * 2]),
      tokens: events(188, () => [2200 + rand() * 4300, 245, 8192]),
      retrieval: events(150, () => [.5 + .35 * rand(), 8]),
      guards: events(16, () => ['style']),
      errors: [],
      boots: [[now - 24000, true]],
      unprompted: events(22, i => [i % 2 ? 'radio' : 'art']),
      levels_hour:
          seq(336, i => [3600 * (Math.floor(now / 3600) - 335 + i), {info: Math.floor(rand() * 400)}]),
      lines: 70211,
      span: [now - 14 * 86400, now],
      read_s: .1
    }
  };
  // Two synthetic three-band envelopes for the scrolling deck displays.
  function waveform(id) {
    const data = new Uint8Array(240 * 64 * 3);
    for (let i = 0; i < data.length / 3; i++) {
      const beat = i / 64 * 107.34 / 60;
      const level = .62 + .25 * Math.sin(i * .002 + id) + .12 * Math.sin(i * .011);
      data[3 * i] = level * (60 + 185 * Math.exp(-6 * (beat % 1)));
      data[3 * i + 1] = level * (25 + 110 * rand() + 70 * Math.cos(beat * Math.PI) ** 8);
      data[3 * i + 2] = level * (5 + 113 * rand() + 70 * Math.sin(beat * Math.PI) ** 12);
    }
    return {data: b64(data), cols_per_s: 64};
  }
  function decks(t) {
    const frame = Math.floor(50 * (t + 10)), bass = 1 / (1 + Math.exp(2.5 * (t - 3.3)));
    const deck = (slot, title, artist, pos, key) => ({
      slot,
      state: 'playing',
      title,
      artist,
      pos,
      id: slot,
      length: 240,
      tempo: 107.34,
      bpm: 107.34,
      genre: 'Trip-hop',
      ratio: 1,
      pitch: 0,
      grid: {bpm: 107.34, contrast: 6.2, bar_known: true, downbeat: .12},
      key
    });
    send({
      live: true,
      channel: 'after-hours',
      started: now - 945,
      played: 4,
      listeners: ['studio'],
      on_air: 1,
      free: 2,
      frame,
      meter: seq(12, i => [frame - i, 1, -13 + rand() * 8, -17 + rand() * 10, -12 + rand() * 9]),
      decks: {
        1: deck(1, 'Angel', 'Massive Attack', 64.37 + t, '8B'),
        2: deck(2, 'Night shift', 'Kaia', 17.42 + t, '8A')
      },
      channels: {1: {low: bass, mid: .9, high: .83}, 2: {low: 1 - bass, mid: .8, high: 1}},
      mix: {
        ratio: 1,
        start: 49.79,
        kind: 'blend',
        started: true,
        out_slot: '1',
        in_slot: '2',
        now: 64.37 + t,
        beat: 60 / 107.34,
        drop: 49.79,
        length: 35.77,
        done: 85.56,
        ramp: 4.47,
        out_ratio: 1,
        in_ratio: 1
      },
      names: ['Iris', 'Rain glass', 'Signal', 'Angel']
    });
  }
  const bands = ['2 m', 'Marine', 'Weather', '70 cm'].map(
      (name, i) =>
          ({name, i, cols: 384, lo: [144, 156, 162, 440][i] * 1e6, hi: [148, 160, 163, 450][i] * 1e6}));
  function row(t) {
    const arr = new Uint8Array(1536);
    for (let i = 0; i < arr.length; i++) arr[i] = 55 + rand() * 36 + 7 * Math.sin(i / 74 + t);
    for (let i = 1; i <= 54; i++) {
      const c = (i * 547 + i * i * 17) % 1527 + 4;
      for (let j = -4; j <= 4; j++)
        arr[c + j] = Math.min(
            255,
            arr[c + j] +
                Math.max(0, 68 + 42 * Math.sin(i) + 87 * Math.sin(t * 1.2 + i * 1.6)) *
                    Math.exp(-j * j / (1 + i % 5)));
    }
    return arr;
  }
  function radio(t) {
    const f = 144.2e6 + 3.65e6 * ((t + 7) % 3) / 3;
    send({
      bands,
      overview:
          {cols: 1536, seq: 600, segments: bands.map(b => ({i: b.i, x0: b.i * 384, x1: b.i * 384 + 384}))},
      live: {state: 'hop', center: f, lo: f - 140000, hi: f + 140000, spec: b64(row(t).subarray(0, 100))},
      mode: 'scanning',
      gain: 32.8,
      hours: '20:00 – 06:00',
      passes: 405 + Math.floor(t / 3),
      audio_level: -36 + rand() * 13,
      kaia: 'There’s a little music in the static.',
      ov: {n: 1, data: b64(row(t))}
    });
  }
  const fetchAsset = window.fetch.bind(window);
  window.fetch = (url, opts) => {
    const path = new URL(url.url || url, location).pathname;
    if (project === 'strudel' && path.endsWith('.json')) return Promise.resolve(Response.json({}));
    if (/\.(json|webp|png|js|wav|mp3)$/.test(path)) return fetchAsset(url, opts);
    if (path === '/span') return new Promise(() => {});
    const data = path.startsWith('/wave/') ? waveform(+path.at(-1)) : ops[path] || [];
    return Promise.resolve(Response.json(data));
  };
  const run = {kaia: sentinel, gotchi: companion, booth: decks, rx: radio}[project];
  window.prepare = () => {
    if (project === 'kaia' || project === 'gotchi') {
      const real = Date.now;
      for (let i = -70; i < 0; i++) {
        Date.now = () => now * 1000 + i * 1000;
        run(i);
      }
      Date.now = real;
    }
    run?.(0);
    if (project === 'rx') {
      const data = new Uint8Array(600 * 1536);
      for (let i = 0; i < 600; i++) data.set(row(i / 43), i * 1536);
      pushOv(data, 600);
    }
  };
  window.advance = t => {
    if (project === 'cord' && Math.round(t * 30) === 134) show('kaia');
    if (project === 'rx' || project === 'booth' || Math.round(t * 30) % 15 === 0) run?.(t);
  };
})();
