// Run with node tests/desk.test.cjs. No live Plasma or audio required.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const dir = path.join(process.env.KAIACORD || path.resolve(__dirname, '../../../Kaiacord'), 'assets/kaia-avatar');
global.window = global;
for (const name of ['animator', 'renderer', 'codec']) require(path.join(dir, 'js/kaia-' + name + '.js'));
const Director = require('../codec/desk.js');

function setup(id = 't2') {
  const codec = new KaiaCodec(null);
  const rig = require(path.join(dir, 'portraits', id, 'kaia_rig.json'));
  codec.renderer = Object.assign(Object.create(KaiaRenderer.prototype), {
    canvas: {width:480, height:320}, rig, aspect:rig._size[0]/rig._size[1],
  });
  codec.visitor = () => { codec.visits++; };
  codec.visits = 0;
  const d = new Director(codec);
  d.state({link:true});
  d.idleAt = 100;
  d.a.blink.next = 100;
  const step = seconds => {
    for (let i=0; i<Math.round(seconds*30); i++) {
      d.tick(1/30);
      d.pose = d.a.update(1/30);
    }
    return d.pose;
  };
  const point = (key, tap=true) => {
    const [u,v] = rig[key];
    const [x,y,w,h] = codec.renderer._portRect(0);
    d.pointer(x+w*u, y+h*v, tap);
  };
  return {codec, d, step, point};
}

test('Each face has its own tap targets and the same hidden visitor', () => {
  for (const id of ['t1','t2','t3','k28','k59','k60']) {
    const {d, step, point, codec} = setup(id);
    point('nose_tip');
    assert.ok(step(.13).twitch > .85, id);
    point('nose_tip');
    step(.3);
    point('nose_tip');
    assert.equal(codec.visits, 1);
    assert.equal(step(1.45).lidR, 1);
    step(3);
    point('lip_upper_in');
    assert.ok(step(1.6).mouthOpen > .85, id);
    step(2.5);
    point('irisL');
    assert.equal(step(.3).lidR, 1);
  }
});

test('Desktop reactions respect cooldowns, speech, settings and link state', () => {
  const {d, step, point} = setup();
  d.event('left');
  assert.ok(step(.4).gazeX < -.65);
  d.event('window');
  step(2);
  d.event('attention');
  assert.equal(d.log.filter(s => s.includes('desktop')).length, 1);
  step(5);
  d.event('think');
  d.event('right');
  point('nose_tip');
  assert.equal(d.a.gesture, null);
  d.event('said', 'please');
  assert.ok(d.idleAt < d.t+14);
  step(3);
  d.state({link:true, reactions:false});
  point('nose_tip');
  d.event('window');
  assert.equal(d.a.gesture, null);
  assert.equal(d.queue.length, 0);
  d.state({link:false});
  point('lip_upper_in');
  assert.equal(d.a.gesture, null);
  d.state({link:true});
  d.event('right');
  assert.ok(step(.5).gazeX > .65);
});

test('A spike does not count as sustained VRAM pressure', () => {
  const {d, step} = setup();
  for (const vram of [.96, .95, .1, .99, .99, .99]) d.state({link:true, vram});
  assert.equal(d.queue.length, 0);
  d.state({link:true, vram:.94});
  assert.ok(step(.6).squint > .3);
  step(10);
  d.hear(new Uint8Array(60).fill(160), 120);
  assert.equal(d.a.gesture.kind, 'nod');
  assert.ok(Number.isFinite(d.a.springs.pitch.v));
});

test('A timed out boop expires and a new message releases the jaw', () => {
  const {d, step, point, codec} = setup();
  point('nose_tip');
  step(3);
  point('nose_tip');
  point('nose_tip');
  assert.equal(codec.visits, 0);
  step(2);
  point('lip_upper_in');
  assert.ok(step(1.6).mouthOpen > .85);
  d.event('said', 'mmm');
  assert.ok(step(.2).mouthOpen < .06);
  assert.equal(d.a.gesture, null);
  d.event('attention');
  assert.equal(d.act.kind, 'said');
});
