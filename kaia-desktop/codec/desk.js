/**
 * KAIA // CORE's codec: her face, moved by the same animator, renderer and
 * shaders as the records booth, KAIA//RX and Kaiagotchi (one engine, copied in
 * from Kaiacord at build), and directed here by what she is doing.
 *
 * The widget drives it through window.desk:
 *   desk.state({ link, set, presence, valence, arousal, energy })   every poll
 *   desk.event(kind, text)   something she did, read from her log:
 *     heard      a message for her           she looks toward the chat
 *     think      a reply is being written    eyes up and aside, the reticle turns
 *     said       a line she sent             she speaks it (its text, or a murmur)
 *     scan       knowledge refresh, model swap   the reticle sweeps; she reads
 *     dream      a dream was written         lids low, a soft smile, lilac
 *     error      an ERROR in her log         a flinch (at most once a minute)
 *     capture    a new piece of art          pleased, the conduits surge
 *     discovery  a new thought               a spark
 *   desk.speak(text), desk.react(kind)   the older names, still answered
 *
 * Her mood comes from her valence, arousal and social energy; an event lends
 * her its own for a few seconds. Between events she does something small every
 * so often, chosen for her mood, her presence line and the hour: looks over at
 * the other widgets, smirks, tilts her head, thinks, slow-blinks at you, yawns
 * late at night. When music plays (kaia-cava's bars, ws://127.0.0.1:47434) she
 * nods along to the beat. Offline, she does none of it.
 *
 * The portrait is inlined by install.sh (portrait.js): a page on file:// can't
 * fetch its own files.
 */
(function () {
  'use strict';

  // ── her own looks, over the engine's moods ───────────────────────
  // A records set is playing: the booth's own look for it.
  KaiaAnimator.registerMood('DeskSet', { glow: 1.25, flowSpeed: 1.5, conduit: 0.8, bloom: 0.7, energy: 1.1, saccade: 0.8 });
  // Content: the resting face of a good day.
  KaiaAnimator.registerMood('DeskContent', {
    smile: 0.28, squint: 0.18, browRaise: 0.08, glow: 1.12, flowSpeed: 1.25, bloom: 0.62, breathRate: 0.22,
  });
  // Thinking: eyes up and aside, one brow up, the reticle turning.
  KaiaAnimator.registerMood('DeskThink', {
    gazeX: -0.38, gazeY: -0.42, browAsym: 0.32, browRaise: 0.18, smileAsym: -0.12, roll: -0.03,
    glyph: 0.78, flowSpeed: 2.3, glow: 1.18, reticle: 0.9, reticleScale: 1.35,
    saccade: 0.45, energy: 0.8, blinkMin: 3.2, blinkMax: 6.5,
  });
  // Dreaming: lids low, a soft smile, lilac.
  KaiaAnimator.registerMood('DeskDream', {
    lid: 0.6, smile: 0.3, roll: 0.06, pitch: 0.14, glow: 0.7, flowSpeed: 0.5, bloom: 0.95, conduit: 0.45,
    tintR: 0.72, tintG: 0.62, tintB: 1.0,
    breathRate: 0.14, breathAmp: 1.3, saccade: 0.2, energy: 0.5, blinkSpeed: 0.5,
  });

  // Where things on the desk are, seen from the codec (the left monitor's top
  // left corner): gaze units, x to the right, y down.
  const SPOTS = {
    you: [0, 0], telemetry: [0.7, -0.08], playing: [0.68, 0.12], chatter: [0.62, 0.34],
    below: [0.04, 0.62], gap: [0.38, 0.18], aside: [-0.36, -0.44],
  };

  // What each event does: the mood it lends and for how long, where she looks,
  // the engine reaction it fires. A higher rank isn't cut short by a lower one
  // (a knowledge refresh while she thinks only sweeps the reticle).
  const EVENTS = {
    heard:     { rank: 2, dur: 3.2, mood: 'awake', look: 'chatter' },
    think:     { rank: 3, dur: 40, mood: 'DeskThink' },
    said:      { rank: 4, dur: 1.2, look: 'gap' },
    scan:      { rank: 1, dur: 3.5, mood: 'debug', react: 'discovery' },
    dream:     { rank: 2, dur: 9, mood: 'DeskDream' },
    error:     { rank: 5, dur: 4, mood: 'frustrated', react: 'alert' },
    capture:   { rank: 2, dur: 4.5, mood: 'happy', react: 'capture', look: 'below' },
    discovery: { rank: 1, dur: 3, mood: 'curious', react: 'discovery' },
  };

  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = (xs) => xs[Math.floor(Math.random() * xs.length)];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  // Her standing mood, from how she feels.
  function feeling(s) {
    const v = s.valence ?? 0, a = s.arousal ?? 0.5, e = s.energy ?? 0.5;
    if (v >= 0.5 && a >= 0.55) return 'happy';
    if (v <= -0.5 && a >= 0.65) return 'angry';
    if (v <= -0.3 && a >= 0.5) return 'frustrated';
    if (v <= -0.3) return 'sad';
    if (a <= 0.2 || e <= 0.12) return 'sleepy';
    if (a <= 0.3) return 'bored';
    if (v >= 0.35 && e >= 0.6) return 'confident';
    if (v >= 0.15) return 'DeskContent';
    if (a >= 0.72) return 'awake';
    return 'neutral';
  }

  // Her presence line ("quiet day. thinking.") as a leaning for what she does idle.
  function flavor(presence) {
    const p = String(presence || '').toLowerCase();
    if (/think|wonder|curious|reading/.test(p)) return 'thinking';
    if (/hum|listen|music|song/.test(p)) return 'music';
    if (/settle|still|sitting|calm|rest/.test(p)) return 'calm';
    if (/nothing|quiet|not much|bored/.test(p)) return 'idle';
    return '';
  }

  // A line she sent without its words in the log still moves her mouth:
  // syllables for the animator's open/closed rhythm, never shown.
  function murmur(n = 90) {
    let s = '';
    while (s.length < n) s += 'bdklmnrstv'[Math.floor(Math.random() * 10)] + 'aeiou'[Math.floor(Math.random() * 5)] + (Math.random() < 0.3 ? ' ' : '');
    return s;
  }

  // The small things she does between events: [name, weight for now, do it].
  const IDLE = [
    ['glance', () => 3, (d) => d.glance(pick(['telemetry', 'playing', 'chatter', 'below', 'gap']), rand(1.2, 2.6))],
    ['look around', () => 1, (d) => {
      const route = ['telemetry', 'chatter', 'below', 'gap', 'playing'].sort(() => Math.random() - 0.5).slice(0, 3);
      d.steps(route.map((s) => [{}, rand(0.9, 1.5), s]));
    }],
    ['at you', () => 1.4, (d) => d.steps([[{ browRaise: 0.14, smile: 0.12, wide: 0.1 }, 2.8, 'you']])],
    ['smirk', (c) => (c.v > 0 ? 1.6 : 0.3), (d) => d.steps([[{ smile: 0.32, smileAsym: 0.5, squint: 0.18, browAsym: 0.12 }, 2.8]])],
    ['tilt', () => 1.1, (d) => d.steps([[{ roll: pick([-1, 1]) * 0.075, browRaise: 0.16, wide: 0.12 }, 3.2]])],
    ['ponder', (c) => (c.flavor === 'thinking' ? 3 : 1), (d) => d.steps([[{ browAsym: 0.3, smileAsym: -0.15, browRaise: 0.12 }, 3.6, 'aside']])],
    ['slow blink', (c) => (c.v > 0.15 ? 1.3 : 0.4), (d) => d.steps([[{ lid: 0.8, smile: 0.14 }, 0.9, 'you'], [{ smile: 0.1 }, 0.8, 'you']])],
    ['yawn', (c) => (c.night ? 2.2 : c.e < 0.3 || c.mood === 'sleepy' ? 1.2 : 0.12), (d) => d.steps([
      [{ mouthOpen: 0.68, lid: 0.65, pitch: -0.14, browRaise: 0.25 }, 1.4],
      [{ mouthOpen: 0.04, lid: 0.32 }, 0.9],
    ])],
    ['sigh', (c) => (c.v < -0.1 || c.flavor === 'calm' ? 1.2 : 0.25), (d) => d.steps([
      [{ pitch: -0.08, lid: 0.12, mouthOpen: 0.1 }, 0.9],
      [{ pitch: 0.16, lid: 0.28, browInner: 0.25 }, 1.6],
    ])],
    ['far away', (c) => (c.flavor === 'idle' || c.mood === 'bored' ? 1.5 : 0.3), (d) => d.steps([[{ lid: 0.3, smileAsym: -0.12 }, 3.5, pick(['telemetry', 'gap', 'below'])]])],
    ['scan', () => 0.6, (d) => d.codec.react('discovery')],
    ['flicker', () => 0.25, (d) => d.flash({ glitch: 0.4, conduitFlash: 0.6 }, 0.6)],
    ['into it', (c) => (c.music ? 3 : 0), (d) => d.steps([[{ lid: 0.38, smile: 0.25, roll: pick([-1, 1]) * 0.05 }, 4]])],
  ];

  class Director {
    constructor(codec) {
      this.codec = codec;
      this.a = codec.animator;
      this.t = 0;
      this.s = { link: true };
      this.act = null;              // the event in charge: { kind, rank, mood, until }
      this.lastError = -1e9;
      this.idleAt = rand(4, 8);
      this.queue = [];              // an idle bit's steps: [offsets, seconds, spot?]
      this.stepUntil = 0;
      this.layers = { feel: {}, night: {}, music: {}, pose: {} };
      this.soundAt = -1e9;
      this.bassAvg = 0;
      this.bassLast = 0;
      this.beatAt = -1e9;
      this.beats = 0;
      this.log = [];                // the last things it did, for anyone looking (desk.director)
      this.hourCheck = -1e9;
    }

    note(what) {
      this.log.push(this.t.toFixed(1) + ' ' + what);
      if (this.log.length > 40) this.log.shift();
      if (window.KAIA_DESK_DEBUG) console.info('[desk] ' + what);
    }

    get music() { return this.t - this.soundAt < 2.5; }

    context() {
      const s = this.s;
      return {
        v: s.valence ?? 0, a: s.arousal ?? 0.5, e: s.energy ?? 0.5,
        mood: feeling(s), flavor: flavor(s.presence), night: this.night, music: this.music,
      };
    }

    state(s) {
      const linked = !!s.link;
      if (linked !== !!this.s.link) this.note(linked ? 'link up' : 'link down');
      this.s = s;
      this.codec.setLink(linked);
      if (!linked) { this.act = null; this.queue = []; this.layers.pose = {}; }
      const v = s.valence ?? 0, a = s.arousal ?? 0.5, e = s.energy ?? 0.5;
      this.layers.feel = {
        smile: 0.3 * v, squint: 0.15 * Math.max(0, v), browInner: 0.25 * Math.max(0, -v),
        wide: 0.3 * (a - 0.5), browRaise: 0.2 * (a - 0.5), glow: 0.5 * (a - 0.5),
        flowSpeed: 1.5 * (e - 0.5), conduit: 0.4 * (e - 0.5),
      };
      this.retarget();
      this.settleMood();
    }

    event(kind, text) {
      const E = EVENTS[kind];
      if (!E) { this.codec.react(kind); return; }
      if (!this.s.link) return;
      if (kind === 'error') {
        if (this.t - this.lastError < 60) return;
        this.lastError = this.t;
      }
      if (E.react) this.codec.react(E.react);
      if (this.act && this.t < this.act.until && this.act.rank > E.rank) {
        this.note(kind + ' (under ' + this.act.kind + ')');
        return;
      }
      let dur = E.dur;
      if (kind === 'said') {
        const line = String(text || '') || murmur();
        this.codec.speak(line);
        dur += this.a.speech.duration;
      }
      this.act = { kind, rank: E.rank, mood: E.mood || null, until: this.t + dur };
      this.queue = [];
      this.stepUntil = 0;
      this.layers.pose = kind === 'said' ? { browRaise: 0.1 } : {};
      this.retarget();
      if (E.look) this.look(E.look, dur);
      this.idleAt = Math.max(this.idleAt, this.act.until + rand(3, 8));
      this.note(kind + (text ? ': ' + String(text).slice(0, 40) : ''));
      this.settleMood();
    }

    look(spot, hold) {
      const [x, y] = SPOTS[spot] || SPOTS.you;
      this.a.lookAt(x, y, hold);
    }

    glance(spot, hold) { this.steps([[{}, hold, spot]]); }

    // An idle bit: poses held in turn, each with somewhere to look.
    steps(list) {
      this.queue = list.slice();
      this.stepUntil = 0;
    }

    flash(params, dur) { this.a.reactions.push({ dur, t: 0, ...params }); }

    retarget() {
      const sum = {};
      for (const layer of Object.values(this.layers)) {
        for (const [k, v] of Object.entries(layer)) sum[k] = (sum[k] || 0) + v;
      }
      this.a.setOffsets(sum);
    }

    settleMood() {
      const s = this.s;
      let m;
      if (!s.link) m = 'sleepy';
      else if (this.act && this.act.mood && this.t < this.act.until) m = this.act.mood;
      else if (s.set) m = 'DeskSet';
      else m = feeling(s);
      if (m.toLowerCase() !== this.a.mood) { this.codec.setMood(m); this.note('mood ' + m); }
    }

    // Every frame, before the animator's own step.
    tick(dt) {
      this.t += dt;
      if (this.t - this.hourCheck > 60) {
        this.hourCheck = this.t;
        const h = new Date().getHours();
        this.night = h < 6;
        this.layers.night = this.night ? { lid: 0.1, glow: -0.15 } : {};
        this.retarget();
      }
      const music = this.music && this.s.link ? { smile: 0.08, lid: 0.05 } : {};
      if (!!music.smile !== !!this.layers.music.smile) { this.layers.music = music; this.retarget(); }

      if (!this.s.link) return;
      if (this.act && this.t >= this.act.until) {
        this.note(this.act.kind + ' done');
        this.act = null;
        this.layers.pose = {};
        this.retarget();
        this.settleMood();
      }

      // An idle bit under way: its next step when this one is held long enough.
      if (this.queue.length && this.t >= this.stepUntil) {
        const [pose, hold, spot] = this.queue.shift();
        this.layers.pose = pose;
        this.retarget();
        if (spot) this.look(spot, hold);
        this.stepUntil = this.t + hold;
      } else if (!this.queue.length && this.stepUntil && this.t >= this.stepUntil) {
        this.stepUntil = 0;
        this.layers.pose = {};
        this.retarget();
      }

      // Time for another: a weighted choice of what suits her now.
      if (!this.act && !this.queue.length && !this.stepUntil && this.t >= this.idleAt) {
        const c = this.context();
        const ws = IDLE.map(([, w]) => Math.max(0, w(c)));
        let r = Math.random() * ws.reduce((x, y) => x + y, 0);
        let i = 0;
        while (i < ws.length - 1 && r >= ws[i]) { r -= ws[i]; i++; }
        IDLE[i][2](this);
        this.note('idle: ' + IDLE[i][0]);
        const pace = c.mood === 'sleepy' ? 0.55 : this.night ? 0.7 : 0.75 + 0.5 * c.e;
        this.idleAt = this.t + rand(9, 24) / pace;
      }
    }

    // A frame of cava's bars (a byte a bar, lows first): she nods on the beat.
    hear(u, n) {
      const k = Math.max(3, Math.round(n * 0.08));
      let bass = 0, all = 0;
      for (let i = 0; i < k; i++) bass += u[i];
      for (let i = 0; i < n; i++) all += u[i];
      bass /= k * 255;
      all /= n * 255;
      if (all > 0.03) this.soundAt = this.t;
      const rising = bass > this.bassLast;
      this.bassLast = bass;
      const onset = bass > 0.2 && bass > this.bassAvg * 1.25 && rising && this.t - this.beatAt > 0.28;
      this.bassAvg = this.bassAvg * 0.96 + bass * 0.04;
      if (!onset || !this.s.link) return;
      this.beatAt = this.t;
      const s = clamp((bass - this.bassAvg) * 4, 0.2, 1);
      const k2 = this.act && this.act.kind === 'think' ? 0.4 : 1;
      this.a.springs.pitch.v += (0.35 + 0.55 * s) * k2;
      this.a.springs.roll.v += (this.beats++ % 2 ? 1 : -1) * 0.05 * s * k2;
      this.flash({ glow: 0.22 * s, conduitFlash: 0.35 * s }, 0.35);
    }
  }

  // Software GL can be costly. Keep idle cheap and sample blinks and speech more often.
  function softwareGL() {
    try {
      const gl = document.createElement('canvas').getContext('webgl2');
      if (!gl) return false;
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      return /swiftshader|llvmpipe|softpipe|software/i.test(String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)));
    } catch (_) { return false; }
  }

  class DeskCodec extends KaiaCodec {
    async _init() {
      const img = new Image();
      img.src = window.KAIA_PORTRAIT.image;
      await Promise.all([img.decode(), document.fonts ? document.fonts.ready : null]);

      const canvas = document.createElement('canvas');
      canvas.className = 'kaia-codec-canvas';
      this.container.appendChild(canvas);
      try {
        this.renderer = new KaiaRenderer(canvas, { image: img, rig: window.KAIA_PORTRAIT.rig });
      } catch (err) {
        console.warn('[desk] WebGL2 unavailable, showing her still:', err);
        canvas.remove();
        img.className = 'kaia-codec-fallback';
        this.container.appendChild(img);
        return;
      }
      new ResizeObserver(() => this.renderer.resize()).observe(canvas);
      // The director steps with her frames, so it rests when she isn't drawn.
      const director = this.director = new Director(this);
      const step = this.animator.update.bind(this.animator);
      this.animator.update = (dt) => {
        director.tick(Math.max(0, Math.min(0.2, dt)));
        const pose = step(dt);
        if (soft) {
          const a = this.animator;
          const active = !a.speech.done || pose.mouthOpen > 0.12 || a.blink.start >= 0
            || a.blink.next - a.time < 0.20 || Math.abs(a.springs.gazeX.v) > 0.2;
          this.frameInterval = 1000 / (active ? 16 : 6);
        }
        return pose;
      };
      this.animator.boot();
      requestAnimationFrame((t) => this._frame(t));
    }
  }

  // kaia-cava's bars: she nods to whatever plays. Gone or not yet up, it tries again.
  function listen(director) {
    let ws;
    try { ws = new WebSocket('ws://127.0.0.1:47434'); } catch (_) { setTimeout(() => listen(director), 10000); return; }
    ws.binaryType = 'arraybuffer';
    let n = 120;
    ws.onmessage = (m) => {
      if (typeof m.data === 'string') { try { n = JSON.parse(m.data).bars || n; } catch (_) { /* not the hello */ } return; }
      director.hear(new Uint8Array(m.data), n);
    };
    ws.onclose = () => setTimeout(() => listen(director), 5000);
  }

  let codec = null;
  let last = null;

  window.desk = {
    state(s) { last = s; if (codec && codec.director) codec.director.state(s); },
    event(kind, text) { if (codec && codec.director) codec.director.event(kind, text); },
    speak(text) { this.event('said', text); },
    react(kind) { this.event(kind, ''); },
    get director() { return codec && codec.director; },
  };

  const soft = softwareGL();
  const c = new DeskCodec(document.getElementById('stage'), { maxFps: soft ? 6 : 30 });
  c._init()
    .then(() => {
      codec = c;
      if (c.director) {
        if (last) c.director.state(last);
        listen(c.director);
      }
      console.info('[desk] codec running: ' + (c.renderer ? (soft ? 'software GL, 6–16 fps' : 'GPU, 30 fps') : 'no WebGL2, still portrait'));
    })
    .catch((e) => console.error('[desk] codec:', e));
})();
