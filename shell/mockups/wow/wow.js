// Shared bits for the WOW mockups. ES5 (TV is Chromium 63).
// URL params: ?focus=N (0-4) picks the focused app, ?t=19.5 fakes the hour (Living Sky).
var APPS = [
  { name: 'Samsung TV Plus', icon: '../../icons/tvplus.svg', c1: '#7b5cff', c2: '#00c8ff', rgb: '123,92,255' },
  { name: 'YouTube', icon: '../../icons/111299001912.png', c1: '#ff1f3d', c2: '#ff7a3d', rgb: '255,31,61' },
  { name: 'Prime Video', icon: '../../icons/3201512006785.png', c1: '#1a8cff', c2: '#00d4ff', rgb: '26,140,255' },
  { name: 'Netflix', icon: '../../icons/3201907018807.png', c1: '#e50914', c2: '#ff4d2e', rgb: '229,9,20' },
  { name: 'Spotify', icon: '../../icons/3201606009684.png', c1: '#1ed760', c2: '#b6ff3d', rgb: '30,215,96' }
];
function param(k) { var m = new RegExp('[?&]' + k + '=([^&]+)').exec(location.search); return m ? decodeURIComponent(m[1]) : null; }
function $(id) { return document.getElementById(id); }
function fit() {
  var s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080), st = $('stage');
  st.style.transform = 'scale(' + s + ')';
  st.style.left = ((window.innerWidth - 1920 * s) / 2) + 'px';
  st.style.top = ((window.innerHeight - 1080 * s) / 2) + 'px';
}
function clockParts() {
  var d = new Date(), fake = param('t'), h, m;
  if (fake) { h = Math.floor(+fake); m = Math.round((+fake - h) * 60); } else { h = d.getHours(); m = d.getMinutes(); }
  var days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  return {
    hour: h + m / 60,
    time: ((h + 11) % 12 + 1) + ':' + (m < 10 ? '0' : '') + m, ampm: h < 12 ? 'AM' : 'PM',
    day: days[d.getDay()], date: months[d.getMonth()] + ' ' + d.getDate(),
    greeting: h < 5 ? 'Late night' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
  };
}
// Builds the dock into #dock; calls onFocus(i) whenever focus moves.
function dock(onFocus) {
  var el = $('dock'), html = '';
  APPS.forEach(function (a, i) {
    html += '<div class="slot" data-i="' + i + '"><div class="halo" style="background:radial-gradient(closest-side,rgba(' + a.rgb + ',.75),rgba(' + a.rgb + ',0))"></div>' +
      '<div class="ico" style="background-image:url(' + a.icon + ')"></div></div>';
  });
  el.innerHTML = html;
  var slots = el.children, cur = -1;
  function focus(i) {
    i = Math.max(0, Math.min(APPS.length - 1, i));
    if (i === cur) return;
    cur = i;
    for (var k = 0; k < slots.length; k++) slots[k].className = 'slot' + (k === i ? ' on' : '');
    var lab = $('label');
    if (lab) {
      lab.innerHTML = '<span>' + APPS[i].name + '</span>';
      var r = slots[i].offsetLeft + el.offsetLeft + slots[i].offsetWidth / 2;
      lab.style.transform = 'translate3d(' + (r - 960) + 'px,0,0)';
    }
    onFocus(i, APPS[i]);
  }
  document.addEventListener('keydown', function (e) {
    if (e.keyCode === 37) focus(cur - 1);
    if (e.keyCode === 39) focus(cur + 1);
  });
  for (var k = 0; k < slots.length; k++) {
    slots[k].addEventListener('mouseenter', function () { focus(+this.getAttribute('data-i')); });
  }
  focus(+(param('focus') || 3));
}
// Static film grain, drawn once. Cheap richness on flat gradients.
function grain(id, alpha) {
  var c = document.createElement('canvas'); c.width = c.height = 256;
  var x = c.getContext('2d'), img = x.createImageData(256, 256);
  for (var i = 0; i < img.data.length; i += 4) {
    var v = Math.random() * 255; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = alpha;
  }
  x.putImageData(img, 0, 0);
  $(id).style.backgroundImage = 'url(' + c.toDataURL() + ')';
}
window.addEventListener('resize', fit);
