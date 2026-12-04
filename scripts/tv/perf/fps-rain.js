new Promise(function (done) {
  function med(cb) { var d = [], last = 0; function f(t) { if (last) d.push(t - last); last = t; if (d.length < 90) requestAnimationFrame(f); else { d.sort(function (a, b) { return a - b; }); cb(d[45].toFixed(0) + '/' + d[81].toFixed(0)); } } requestAnimationFrame(f); }
  var w = JSON.parse(localStorage.getItem('sky.weather')); var x = JSON.parse(JSON.stringify(w)); x.kind = 'rain'; x.cloud = 100; x.heavy = false;
  Sky.render(13, x);
  var far = {style:{}}, near = document.querySelector('.near'), rip = document.getElementById('ripple');
  var steps = [['rain as is', function () {}], ['far still', function () { far.style.animation = 'none'; }], ['no ripple anim', function () { rip.style.animation = 'none'; }],
    ['near only (far hidden)', function () { far.style.display = 'none'; }], ['all still', function () { near.style.animation = 'none'; }], ['no rain', function () { near.style.display = 'none'; }]];
  var out = [], i = 0;
  function next() {
    if (i >= steps.length) { location.reload(); return done(out.join('  ')); }
    var s = steps[i++]; s[1]();
    setTimeout(function () { med(function (v) { out.push(s[0] + ' ' + v + 'ms'); next(); }); }, 600);
  }
  next();
})
