new Promise(function (done) {
  function med(cb) { var d = [], last = 0; function f(t) { if (last) d.push(t - last); last = t; if (d.length < 60) requestAnimationFrame(f); else { d.sort(function (a, b) { return a - b; }); cb(d[30].toFixed(0)); } } requestAnimationFrame(f); }
  var steps = [['all on', null], ['-reflect', '.slot .ico'], ['-halo', '.halo'], ['-stars', '#stars'], ['-clouds', '#clouds'], ['-ripple', '#ripple'], ['-orb', '#above'],
    ['-glitter', '#glit,#gcol'], ['-beam', '#beam,#lampglow'], ['-fog/birds', '#fog,#birds'], ['-land', '#land']];
  var out = [], i = 0;
  function next() {
    if (i >= steps.length) return done(out.join('  '));
    var s = steps[i++];
    if (s[1]) [].forEach.call(document.querySelectorAll(s[1]), function (e) { if (s[0] === '-reflect') e.style.webkitBoxReflect = 'none'; else e.style.display = 'none'; });
    setTimeout(function () { med(function (v) { out.push(s[0] + ' ' + v + 'ms'); next(); }); }, 400);
  }
  next();
})
