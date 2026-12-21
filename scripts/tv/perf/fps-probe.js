new Promise(function (done) {
  function med(cb) { var d = [], last = 0; function f(t) { if (last) d.push(t - last); last = t; if (d.length < 60) requestAnimationFrame(f); else { d.sort(function (a, b) { return a - b; }); cb(d[30].toFixed(0)); } } requestAnimationFrame(f); }
  var steps = [['all on', null], ['-reflect', '.refl'], ['-halo', '.halo'], ['-stars', '#stars,#meteor'], ['-clouds', '#clouds'], ['-rain', '#rain'],
    ['-glitter', '#glit'], ['-beam', '#beam,#lampglow'], ['-wildlife', '#fireflies,#birds,#boat']];
  var out = [], i = 0;
  function next() {
    if (i >= steps.length) return done(out.join('  '));
    var s = steps[i++];
    if (s[1]) [].forEach.call(document.querySelectorAll(s[1]), function (e) { e.style.display = 'none'; });
    setTimeout(function () { med(function (v) { out.push(s[0] + ' ' + v + 'ms'); next(); }); }, 400);
  }
  next();
})
