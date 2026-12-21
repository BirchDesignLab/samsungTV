new Promise(function (done) {
  function med(cb) { var d = [], last = 0; function f(t) { if (last) d.push(t - last); last = t; if (d.length < 90) requestAnimationFrame(f); else { d.sort(function (a, b) { return a - b; }); cb(d[45].toFixed(0) + '/' + d[81].toFixed(0)); } } requestAnimationFrame(f); }
  var w = JSON.parse(localStorage.getItem('sky.weather')) || {}, H = new Date().getHours() + new Date().getMinutes() / 60;
  function as(kind, heavy, hour) { var x = JSON.parse(JSON.stringify(w)); x.kind = kind; x.heavy = heavy; x.cloud = kind === 'clear' ? 0 : kind === 'partly' ? 50 : 100; Sky.render(hour, x); }
  var steps = [['night clear', 'clear', false, 23], ['night rain', 'rain', false, 23], ['night storm', 'storm', true, 23], ['day partly', 'partly', false, 12], ['sunset clear', 'clear', false, (w.sunset || 18) - .4], ['day rain', 'rain', false, 13]];
  var out = [], i = 0;
  function next() {
    if (i >= steps.length) { Sky.render(H, w); return done(out.join('  ')); }
    var s = steps[i++]; as(s[1], s[2], s[3]);
    setTimeout(function () { med(function (v) { out.push(s[0] + ' ' + v + 'ms'); next(); }); }, 600);
  }
  next();
})
