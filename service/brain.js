// On-TV helper ("brain"), run by TizenBrew as this module's service.
// TizenBrew loads it into a Node vm on the TV when the Home module opens
// (package.json "serviceFile"). The TV's Node is old (v4 on 2017-19 sets):
// ES5 only, no arrows / let / template strings / Promises.
//
// Why: an app-module page gets no Tizen API, but this service does. It listens
// on the TV's loopback only and gives the pages:
//   GET /ping            -> { ok, node, tizen, started }
//   GET /launch?id=<app> -> opens an installed app (tizen.application.launch)
// Rough-in 2026-12-05. Later: block count from the DNS filter, opening Home at
// power-on.
var http = require('http');
var url = require('url');

var PORT = 8788;
var started = new Date().toISOString();
var hasTizen = typeof tizen !== 'undefined' && !!tizen.application;

function reply(res, status, obj) {
  var body = JSON.stringify(obj);
  res.writeHead(status, {
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(body),
    'Access-Control-Allow-Origin': '*',
    'Cache-Control': 'no-store'
  });
  res.end(body);
}

var server = http.createServer(function (req, res) {
  var u = url.parse(req.url, true);
  if (u.pathname === '/ping') {
    return reply(res, 200, { ok: true, node: process.version, tizen: hasTizen, started: started });
  }
  if (u.pathname === '/launch') {
    var id = String(u.query.id || '');
    if (!/^[\w.\-]{3,120}$/.test(id)) return reply(res, 400, { ok: false, error: 'bad id' });
    if (!hasTizen) return reply(res, 501, { ok: false, error: 'no tizen api' });
    var done = false;
    function fin(status, obj) { if (!done) { done = true; reply(res, status, obj); } }
    try {
      tizen.application.launch(id,
        function () { fin(200, { ok: true }); },
        function (e) { fin(500, { ok: false, error: String((e && (e.message || e.name)) || e) }); });
    } catch (e) {
      fin(500, { ok: false, error: String((e && e.message) || e) });
    }
    setTimeout(function () { fin(504, { ok: false, error: 'no answer from the TV' }); }, 6000);
    return;
  }
  reply(res, 404, { ok: false, error: 'not found' });
});

// A second start (TizenBrew relaunch) finds the port taken: leave the first one running.
server.on('error', function (e) { console.log('[brain] ' + ((e && e.code) || e)); });
server.listen(PORT, '127.0.0.1');
