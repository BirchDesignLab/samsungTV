// Run with Node + Playwright. All network requests are intercepted.
// Screenshots use synthetic data, including the optional short video fixture.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const dir = path.resolve(__dirname, '../build/screens');
const clip = path.resolve(__dirname, '../build/playback-fixture.mp4');
fs.mkdirSync(dir, {recursive:true});
const seq = (n, f) => Array.from({length:n}, (_,i)=>f(i));
const hours = seq(168,i => new Date(Date.UTC(2026,5,10,i)).toISOString().slice(0,16));
const dates = seq(7,i=>hours[24*i].slice(0,10));
const highs = [78,82,84,82,83,87,86], lows = [64,67,65,66,66,68,72], rain = [15,25,65,75,35,10,0];
const forecast = {
  current: {time:hours[8], temperature_2m:72, apparent_temperature:71, weather_code:0, cloud_cover:0,
    wind_speed_10m:8, wind_gusts_10m:10, wind_direction_10m:125},
  daily: {time:dates,weather_code:[2,0,61,95,3,1,0],temperature_2m_max:highs,
    temperature_2m_min:lows,sunrise:dates.map(d=>d+'T06:30'),sunset:dates.map(d=>d+'T18:00'),
    precipitation_probability_max:rain},
  hourly: {time:hours, temperature_2m:seq(168,i=>lows[i/24|0]+(highs[i/24|0]-lows[i/24|0])*(1+Math.cos((i-14)*Math.PI/12))/2),
    weather_code:seq(168,i=>[0,2,61,95,3,1,0][i/24|0]),wind_speed_10m:seq(168,i=>7+4*Math.sin(i/3)),
    wind_direction_10m:seq(168,i=>125+i*1.2),wind_gusts_10m:seq(168,i=>12+5*Math.sin(i/3)),
    precipitation_probability:seq(168,i=>Math.round(rain[i/24|0]*(.55+.45*Math.sin((i%24-12)/2))))}
};
const devices = {samsung:{label:'Samsung RU7100 (2019)'},bravia:{label:'Sony Bravia'}};
const summary = device => ({
  device, label:devices[device].label,today:{queries:2345,blocked:device==='samsung'?1234:0},
  all:{queries:23450,blocked:device==='samsung'?12340:0,since:'2026-06-02',days:8},updated:'2026-06-10T12:00:00Z',
  categories:['Telemetry & logging','Streaming apps','Network & certificates','Samsung services','Ads','Home shell & add-ons','Other']
    .map((label,i)=>({label,id:['telemetry','streaming','network','samsung','ads','shell','other'][i],queries:11200/(i+1)|0,blocked:device==='samsung'?9800/(i+1)|0:0})),
  named:[{name:'example.org',queries:87,blocked:0}]
});
const media = {path:'Short films',dirs:[],files:seq(27,i=>({name:'Tidepool '+(i+1)+'.mp4',size:80232005}))};
async function run() {
  const browser = await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL || 'chrome'});
  try {
    const page = await browser.newPage({ viewport:{width:1920,height:1080} });
    const errors = [], leaks = [];
    let failRadar = true;
    page.on('pageerror', e=>errors.push(String(e)));
    const origin='http://localhost:8787', brew='http://127.0.0.1:8081';
    const modulePath='/module/gh%2Fexample%2Fhome%40test/shell';
    let offline=false, nativeOpens=0, mediaOpens=0, jellyfin=false;
    await page.addInitScript(()=>{
      // No TV service (or real sockets) during these tests.
      window.WebSocket = function(){throw new Error('No live service')};
      if (location.host==='127.0.0.1:8081') localStorage.setItem('brew.autolaunch','0');
    });
    await page.route('**/*',async route=>{
      const url = new URL(route.request().url());
      if(url.origin==='http://127.0.0.1:8001' && url.pathname==='/api/v2/applications/tvplus') {
        nativeOpens++;
        return route.fulfill({status:200,headers:{'Access-Control-Allow-Origin':brew},body:'OK'});
      }
      const proxy=url.origin===brew && url.pathname.startsWith(modulePath+'/');
      const p=proxy?url.pathname.slice(modulePath.length):url.pathname;
      if(url.origin===brew&&p==='/')return route.fulfill({body:'127.0.0.1'});
      if((!proxy&&url.origin!==origin) || /config\.local|latitude|longitude/.test(url.href)) {
        if (!url.host.startsWith('fonts.')) leaks.push(url.host);
        return route.abort();
      }
      if (url.origin===origin && offline) return route.abort();
      if (p==='/config.js') {
        const config=fs.readFileSync(path.join(__dirname,'../shell/config.js'),'utf8');
        return route.fulfill({contentType:'text/javascript',body:config.replace(/brain: '[^']+'/, "brain: '"+origin+"'")});
      }
      if (p==='/api/weather/forecast') return route.fulfill({json:forecast,headers:{'Access-Control-Allow-Origin':brew}});
      if (p==='/api/weather/marine') return route.fulfill({json:{current:{time:hours[8],wave_height:1.5,sea_surface_temperature:67},
        hourly:{time:hours,sea_level_height_msl:seq(hours.length,i=>2*Math.sin(i/2)),
          wave_height:seq(hours.length,i=>1.4+.4*Math.sin(i/3)),sea_surface_temperature:seq(hours.length,i=>68-2*Math.sin(i/4))}}});
      if (p==='/api/weather/alerts') return route.fulfill({json:[]});
      if (p==='/api/weather/radar' && failRadar) { failRadar=false; return route.abort(); }
      if (/^\/api\/weather\/(radar|regional|atlantic-[27])$/.test(p))
        return route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="740"><rect width="900" height="740" fill="#457894"/></svg>'});
      if (p.startsWith('/preview/')) return route.abort();
      if (p==='/api/devices') return route.fulfill({json:devices});
      if (p==='/api/summary') return route.fulfill({headers:{'Access-Control-Allow-Origin':brew},json:summary(url.searchParams.get('device')||'samsung')});
      if (p==='/api/media/launch' && route.request().method()==='POST') {
        mediaOpens++;
        return route.fulfill({headers:{'Access-Control-Allow-Origin':brew},json:{ok:jellyfin}});
      }
      if (p==='/api/media') return route.fulfill({headers:{'Access-Control-Allow-Origin':brew},
        json:url.searchParams.get('path')?media:{path:'',dirs:['Short films'],files:[]}});
      if (p.startsWith('/stream/') && fs.existsSync(clip)) {
        const bytes = fs.readFileSync(clip);
        const m = /bytes=(\d+)-/.exec(route.request().headers().range || '');
        const headers = {'Accept-Ranges':'bytes'};
        if (m) headers['Content-Range'] = 'bytes '+m[1]+'-'+(bytes.length-1)+'/'+bytes.length;
        return route.fulfill({status:m?206:200,contentType:'video/mp4',headers,body:bytes.subarray(m?+m[1]:0)});
      }
      const file = path.join(__dirname,'../shell',p==='/'?'index.html':p);
      if (!fs.existsSync(file)) return route.fulfill({status:404});
      return route.fulfill({path:file,contentType:p.endsWith('.js')?'text/javascript; charset=utf-8':p.endsWith('.html')?'text/html; charset=utf-8':undefined});
    });
    const shot = async name=>page.screenshot({path:path.join(dir,name+'.png')});
    const key = async k=>page.keyboard.press(k);
    const read = id=>page.locator('#'+id).innerText();
    page.setDefaultTimeout(5500);
    for (const [name,h,wx] of [['night',21.75,'clear'],['sunset',17.75,'clear'],['noon',12.1,'partly'],['dusk',18.72,'clear'],['storm',15.73,'storm'],['dawn',6.41,'fog']]) {
      await page.goto(origin+'/index.html?t='+h+'&wx='+wx+'&still=1');
      await page.waitForSelector('#sky[data-scene]');
      await page.waitForSelector('#wx.show');
      await page.waitForTimeout(480);
      assert.match(await read('blk'),/1,234/);
      await shot(name);
    }
    await page.goto(origin+'/index.html?t=22&wx=clear');
    await page.waitForSelector('#sky[data-scene]');
    const perf=fs.readFileSync(path.resolve(__dirname,'../scripts/tv/perf/fps-weather.js'),'utf8');
    if (process.env.PROBE) console.log('Desktop frame intervals', await page.evaluate(perf));
    await key('Escape'); await page.waitForSelector('.z-quiet');
    await key('ArrowRight'); assert.equal(await read('label'),'Samsung TV Plus');
    await key('ArrowUp'); await page.waitForSelector('.z-edit');
    await key('ArrowDown'); await key('ArrowDown');
    await shot('edit');
    await key('Escape');
    for(let i=0;i<7;i++) await key('ArrowRight');
    await page.waitForTimeout(500);
    assert.equal(await read('label'),'Asks');
    await shot('focus');
    await key('Enter');
    await page.waitForSelector('#todayno:visible');
    assert.equal(await read('todayno'),'1,234');
    await key('ArrowRight');
    await page.waitForFunction(()=>document.getElementById('label').textContent==='Sony Bravia');
    assert.equal(await read('todayno'),'0');
    await page.waitForTimeout(1350);
    await shot('bravia');
    await key('Escape');
    await page.waitForSelector('#blk.show');
    assert.equal(await read('label'),'Asks');
    await key('ArrowLeft'); await key('Enter');
    await page.waitForSelector('.it');
    assert.equal(mediaOpens,0); // A browser preview must never launch an app on the TV.
    await key('Enter'); await page.waitForSelector('.it:nth-child(9)');
    await key('ArrowRight');
    assert.equal(await read('name'),'Tidepool 10.mp4');
    await shot('media');
    if (fs.existsSync(clip)) {
      await key('Enter');
      await page.waitForFunction(()=>document.getElementById('v').currentTime > .1);
      await key('Enter');
      assert(await page.locator('video').evaluate(v=>v.paused));
      await key('ArrowRight');
      await page.waitForFunction(()=>document.getElementById('v').currentTime > 10);
      await key('Escape'); await key('Enter');
      await page.waitForFunction(()=>document.getElementById('v').currentTime >= 10);
      await key('Escape');
      console.log('Video playback, pause, seek, resume and stop passed');
    }
    await key('Escape'); await page.waitForSelector('.it');
    await key('Escape'); await page.waitForSelector('#dock');
    assert.equal(await read('label'),'Media');
    await key('ArrowLeft'); await key('Enter');
    await page.waitForSelector('#now .big');
    await page.waitForSelector('#now path.line');
    assert.equal(await page.locator('#week .day').count(),7);
    await shot('weather-now');
    for (let i=0;i<3;i++) await key('ArrowDown');
    await page.waitForSelector('#coast.wet');
    await page.waitForSelector('#now path.line');
    await shot('weather-day');
    await key('Enter'); await key('ArrowUp');
    await page.waitForSelector('#week .day:last-child.selected');
    await page.waitForSelector('#now path.line');
    await key('Enter'); await page.waitForSelector('#week .day:first-child.selected');
    await key('ArrowLeft');
    await page.waitForSelector('#marine path.line');
    await shot('marine');
    const pos=()=>page.locator('#cursor').getAttribute('transform'), first=await pos();
    const stats=await read('seaStats');
    await key('ArrowDown'); assert.notEqual(await pos(),first);
    assert.notEqual(await read('seaStats'),stats);
    for(let i=0;i<8;i++) await key('ArrowDown');
    await page.waitForSelector('#coast.gold');
    await shot('marine-gold');
    for(let i=0;i<4;i++) await key('ArrowDown');
    await page.waitForSelector('#coast.night');
    await shot('marine-night');
    await key('Enter'); assert.equal(await pos(),first);
    assert.equal(await read('seaStats'),stats);
    await key('ArrowRight'); await key('ArrowRight');
    await page.waitForFunction(()=>document.querySelector('#mapStatus').textContent.includes('retry'));
    await key('Enter');
    const mapReady=async route=>{
      await page.waitForSelector('#mapFrame img[src$="/'+route+'"]:visible');
      assert.equal(await page.locator('#mapFrame img').count(),1);
    };
    await mapReady('radar');
    await key('Enter'); await page.waitForSelector('#maps.expanded #mapFrame');
    await key('ArrowDown'); await mapReady('regional');
    await key('Escape'); await page.waitForSelector('#maps:not(.expanded) #mapInfo');
    await key('ArrowRight'); await mapReady('atlantic-7');
    await key('ArrowUp'); await mapReady('atlantic-2');
    await key('ArrowRight'); assert.equal(await page.locator('#mapFrame img').count(),0);
    console.log('Seven days, tide cursor, radar retry, map switching, zoom and cleanup passed');
    await key('Escape'); await page.waitForSelector('#dock');
    assert.equal(await read('label'),'Weather');
    await page.route('**/api/weather/forecast',async route=>route.fulfill({
      status:503,json:{error:'location not configured'}
    }),{times:1});
    await page.route('**/api/weather/marine',async route=>route.fulfill({json:{
      current:{time:hours[8],wave_height:null,sea_surface_temperature:null},
      hourly:{time:hours,sea_level_height_msl:hours.map(()=>null)}
    }}));
    await page.goto(origin+'/weather/index.html?motion=low');
    await page.waitForFunction(()=>document.querySelector('#msg').textContent.includes('local.json'));
    assert.equal(await page.locator('#now .big').count(),0);
    await key('Enter'); await page.waitForSelector('#now path.line');
    await key('ArrowLeft'); await page.waitForSelector('#level .hero');
    assert.match(await read('level'),/unavailable/);
    assert.doesNotMatch(await read('marine'),/NaN|undefined/);
    assert.equal(await page.locator('#cursor').count(),0);
    assert.equal(await page.locator('#shimmer').evaluate(el=>getComputedStyle(el).animationPlayState),'paused');
    console.log('No placeholder location, forecast retry, missing marine data and still mode passed');
    await page.goto(origin+'/index.html?t=22&wx=rain&motion=low');
    await page.waitForSelector('#sky[data-scene]');
    assert.equal(await page.locator('.drops').evaluate(el=>getComputedStyle(el).animationName),'none');
    await key('ArrowUp');
    assert.equal(await page.locator('#source').isVisible(),false);
    // A partial CDN response must still leave the published dock usable.
    await page.route('**/js/source.js',route=>route.abort(),{times:1});
    await page.goto(brew+modulePath+'/index.html');
    await page.waitForSelector('#sky[data-scene]');
    assert.equal(await page.locator('#dock .slot:visible').count(),8);
    await key('ArrowRight');
    assert.equal(await read('label'),'YouTube');
    await key('ArrowUp'); await key('ArrowUp');
    assert.equal(await page.locator('#source').isVisible(),false);
    await key('Escape'); await key('ArrowDown');
    assert.match(await read('toast'),/autolaunch/); // The simulated socket is offline.
    await page.goto(brew+modulePath+'/index.html');
    await page.waitForSelector('#sky[data-scene]');
    await key('ArrowUp');await key('ArrowUp');
    await page.waitForSelector('#source.focus');
    await key('ArrowRight');
    await shot('home-source');
    await key('Escape');await key('Escape');
    // The published dock uses Jellyfin when installed, even on repeated OK.
    jellyfin=true;
    for (let i=0;i<6;i++) await key('ArrowRight');
    assert.equal(await read('label'),'Media');
    await page.evaluate(()=>{
      for(let i=0;i<2;i++) document.dispatchEvent(new KeyboardEvent('keydown',{keyCode:13}));
    });
    await page.waitForTimeout(350);
    assert.equal(mediaOpens,1);
    assert.equal(await read('label'),'Media');
    // An older Companion can still open the original player and restore focus.
    await page.route('**/api/media/launch',route=>route.fulfill({
      status:404,headers:{'Access-Control-Allow-Origin':brew},body:'not found'
    }),{times:1});
    await key('Enter');
    await page.locator('.it').first().waitFor();
    await key('Escape'); await page.waitForSelector('#sky[data-scene]');
    assert.equal(await read('label'),'Media');
    for (let i=0;i<6;i++) await key('ArrowLeft');
    const choice=()=>page.evaluate(()=>localStorage.getItem('home.source'));
    assert.equal(await choice(),null);
    const switchTo=async arrow=>{
      await key('ArrowUp');await key('ArrowUp');await key(arrow);await key('Enter');
    };
    await switchTo('ArrowRight');
    const local=page.frameLocator('#localHome');
    await local.locator('#sky[data-scene]').waitFor();
    assert.equal(await choice(),'local');
    assert.equal(await page.locator('#sky[data-scene]').count(),0);
    assert.equal(await page.locator('#localStatus').isVisible(),false);
    await page.evaluate(()=>{
      // Only the configured frame at the exact Companion origin may send commands.
      const frame=document.getElementById('localHome').contentWindow;
      for(const [source,origin] of [[window,window.SHELL_CONFIG.brain],[frame,'https://example.org']]){
        window.dispatchEvent(new MessageEvent('message',{source,origin,data:{home:'open',value:'tvplus'}}));
      }
    });
    await key('Enter');
    await page.waitForTimeout(200);
    assert.equal(nativeOpens,1);
    for (let i=0;i<5;i++) await key('ArrowRight');
    await key('Enter');
    await local.locator('#now path.line').waitFor();
    await key('Escape');
    await local.locator('#sky[data-scene]').waitFor();
    assert.equal(await local.locator('#label').innerText(),'Weather');
    await key('ArrowRight'); await key('Enter');
    await page.waitForTimeout(350);
    assert.equal(mediaOpens,2);
    assert.equal(await local.locator('#label').innerText(),'Media');
    jellyfin=false;
    await key('ArrowLeft');
    // Exercise the remaining local pages and Back through the host frame.
    for (const selector of ['.it', '#todayno']) {
      await key('ArrowRight'); await key('Enter');
      await local.locator(selector).first().waitFor();
      await key('Escape'); await local.locator('#sky[data-scene]').waitFor();
    }
    assert.equal(mediaOpens,3);
    console.log('Media opened Jellyfin from both docks and recovered on missing client or older Companion');
    const expectFallback=async()=>{
      await page.waitForSelector('#sky[data-scene]',{timeout:9500});
      assert.equal(await page.locator('#localHome').count(),0);
      assert.equal(await page.locator('#localStatus').isVisible(),false);
      assert.equal(await choice(),'local');
      assert.match(await read('toast'),/unavailable/);
    };
    // Existing markup is not enough if the screen's key handler never ran.
    await page.route('**/weather/weather.js',route=>route.abort(),{times:1});
    await key('ArrowLeft'); await key('ArrowLeft'); await key('Enter');
    await local.locator('#tabs').waitFor();
    await expectFallback();
    await page.reload(); await local.locator('#sky[data-scene]').waitFor();
    assert.equal(await local.locator('#label').innerText(),'Weather');
    // Simulate a laptop reboot while opening an app. The next onload never fires.
    let stalled;
    await page.route('**/weather/index.html',route=>{stalled=route;},{times:1});
    await key('Enter');
    await expectFallback();
    assert(stalled);
    await stalled.abort().catch(()=>{}); // The fallback may have disposed of the frame.
    // A broken Local picker must leave a way to switch back to GitHub.
    await page.route(origin+'/js/source.js',route=>route.abort(),{times:1});
    await page.reload();
    await expectFallback();
    await key('ArrowUp'); await key('ArrowUp');
    await page.waitForSelector('#source.focus');
    console.log('Published dock and Local recovered from missing scripts and a stalled navigation');
    offline=true;
    await page.reload();
    await expectFallback();
    offline=false;
    await page.reload();
    await local.locator('#sky[data-scene]').waitFor();
    await switchTo('ArrowLeft');
    await page.waitForSelector('#sky[data-scene]');
    assert.equal(await choice(),'github');
    assert.equal(await page.locator('#localHome').count(),0);
    console.log('TizenBrew simulation passed for source selection, native launch, Weather, Back, outage fallback and recovery');
    assert.deepEqual(errors,[]);
    assert.deepEqual(leaks,[]);
    console.log('Screens and remote navigation passed');
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
