// Run after the optional Jellyfin Web build. No actual media, accounts or LAN.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');
const { PNG } = require('pngjs');
const loader = require('../scripts/tv/jellyfin/loader.cjs');
const src = path.resolve(process.argv[2] || 'build/jellyfin-tizen-12.4/jellyfin-web', 'src');
const dist = path.resolve(__dirname, '../build/jellyfin-rotation/web');
// Four different corners make the direction and any accidental crop observable.
const fixture = execFileSync('ffmpeg', [
    '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:size=360x640:rate=24:duration=7',
    '-vf', ['red','lime','blue','yellow'].map((color,i) =>
        'drawbox=x=' + (i%2)*180 + ':y=' + (i>>1)*320 + ':w=180:h=320:color=' + color + ':t=fill').join(','),
    '-an', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
    '-f', 'mp4', '-movflags', 'frag_keyframe+empty_moov', 'pipe:1'
]);
function patched(relative) {
    const resourcePath = path.join(src, relative);
    const content = fs.readFileSync(resourcePath, 'utf8');
    return loader.call({ resourcePath, addDependency() {} }, content)
        .replace(/^import [^]*? from '[^']+';\s*$/gm, '')
        .replace(/^export default [^]*?;$/gm, '').replace(/^export /gm, '');
}
const css = fs.readdirSync(dist).filter(name => name.endsWith('.css'))
    .map(name => fs.readFileSync(path.join(dist, name), 'utf8')).find(s => s.includes('data-jf-rotation'));
assert.ok(css, 'Rotation CSS missing from production build');
const app = patched('plugins/htmlVideoPlayer/plugin.js');
const menu = patched('components/playback/playersettingsmenu.js');

// Use Jellyfin's patched player and settings handlers. Stub the server, TV
// dialogue renderer and stream selection, leaving real playback and CSS intact.
function mockEnvironment() {
    window.mockViewer = 'sample-user';
    window.PluginType = { MediaPlayer: 'video' };
    window.browser = {};
    window.debounce = fn => fn;
    window.appSettings = { get() {}, aspectRatio() { return 'auto'; } };
    window.ServerConnections = { getApiClient: () => ({
        getCurrentUserId: () => window.mockViewer, getCurrentUser: async () => ({Id: window.mockViewer})
    }) };
    window.playbackManager = {
        currentItem: () => window.mockItem, getSupportedCommands: () => ['SetAspectRatio'],
        getAspectRatio: () => 'auto', getSupportedAspectRatios: () => [{id:'auto',name:'Auto'}],
        getRepeatMode: () => 'none'
    };
    window.globalize = { translate: id => id };
    window.actionsheet = {show: async options => {
        if (!options.title) {
            window.settings = options.items;
            return 'rotatevideo';
        }
        window.submenu = options.items;
        if (window.race) await window.startVideo('next');
        return window.choice;
    }};
}
function usePlayer() {
    const player = new HtmlVideoPlayer();
    player.updateVideoUrl = async () => {};
    player.setCurrentSrc = async video => {
        if (!video.src) video.src = '/portrait.mp4';
        await video.play();
    };
    window.startVideo = (id, sourceId, server='local-sample') => {
        window.mockItem = {Id: id, ServerId: server, Type: 'Video'};
        return player.play({item:window.mockItem, mediaSource:{Id:sourceId || id}, aspectRatio:'auto', resetSubtitleOffset:false});
    };
    window.rotate = async (value, race=false) => {
        window.choice = value;
        window.race = race;
        await show({player});
        return {settings:window.settings, choices:window.submenu};
    };
}

async function test() {
    const browser = await chromium.launch({headless:true, channel:process.env.BROWSER_CHANNEL || 'chrome'});
    try {
        const page = await browser.newPage({viewport:{width:1280,height:720}});
        const errors = [];
        page.on('pageerror', e => errors.push(e.message));
        await page.route('**/*', async route => {
            const url = new URL(route.request().url());
            if (url.origin !== 'http://localhost:3838') return route.abort();
            if (url.pathname === '/portrait.mp4') return route.fulfill({body:fixture,contentType:'video/mp4'});
            if (url.pathname !== '/') return route.abort();
            return route.fulfill({contentType:'text/html', body:
                '<!DOCTYPE html><div class="videoPlayerContainer"><video muted loop playsinline class="htmlvideoplayer"></video></div><div id="osd" style="position:fixed;top:5px;left:12px">Settings</div>'});
        });
        const load = async () => {
            await page.goto('http://localhost:3838/');
            await page.addStyleTag({content:css});
            await page.addScriptTag({content:'(' + mockEnvironment + ')();\n' + app + '\n' + menu + '\n(' + usePlayer + ')();'});
            assert.deepEqual(errors, []);
        };
        const begin = async (id='sideways', source, server) => {
            await page.evaluate(([i,s,h]) => startVideo(i,s,h), [id,source,server]);
            await page.waitForFunction(() => document.querySelector('video').currentTime > 0.07);
        };
        const select = id => page.evaluate(value => rotate(value),id);
        const check = async (angle, order) => {
            const value = await page.locator('video').getAttribute('data-jf-rotation');
            assert.equal(value, angle === '0' ? null : angle);
            assert.equal((await page.locator('#osd').boundingBox()).x, 12);
            const video = await page.locator('video').evaluate(v => ({paused:v.paused, src:v.src, dims:[v.videoWidth,v.videoHeight]}));
            assert.deepEqual(video,{paused:false,src:'http://localhost:3838/portrait.mp4',dims:[360,640]});
            const capture = PNG.sync.read(await page.screenshot());
            const {width:w,height:h} = capture;
            function sample(x,y) {
                const i = (Math.floor(y*h)*w + Math.floor(x*w))*4;
                const [r,g,b] = capture.data.subarray(i, i+3);
                return (r>160 ? (g>160?'Y':'R') : g>160?'G':b>160?'B':'K');
            }
            const quarter = angle==='90'||angle==='270';
            const xs = quarter ? [0.024,0.976] : [0.4,0.6];
            const corners = [0.04,0.96].flatMap(y => xs.map(x => sample(x,y))).join('');
            assert.equal(corners, order, 'colors in frame at ' + angle);
            if (!quarter) assert.equal(sample(.1,.5),'K');
        };

        await load();
        await begin();
        await check('0','RGBY');
        assert.equal(await page.evaluate(() => localStorage.length),0);
        const menuResult = await select('90');
        assert.deepEqual(menuResult.settings.map(i => i.id), ['aspectratio','rotatevideo']);
        assert.deepEqual(menuResult.choices.map(i => i.id), ['0','90','270','180']);
        assert.equal(menuResult.choices.find(i=>i.selected).id,'0');
        await check('90','BRYG');
        const changed = await select('270');
        assert.equal(changed.settings[1].asideText,'90° right');
        await check('270','GYRB');
        await select('180');
        await check('180','YBGR');
        await select('90');
        await page.setViewportSize({width:1920,height:1080});
        await check('90','BRYG');
        console.log('Real H.264 playback and all rotation directions passed at 720p, right turn also passed at 1080p');
        await begin('portrait');
        await check('0','RGBY');
        await begin('sideways','alternate');
        await check('0','RGBY');
        await begin('sideways',undefined,'other-server');
        await check('0','RGBY');
        await page.evaluate(() => {window.mockViewer='other-viewer';});
        await begin();
        await check('0','RGBY');
        await load();
        await begin();
        await check('90','BRYG');
        await select('bad');
        await check('90','BRYG');
        await select('0');
        await check('0','RGBY');
        assert.equal(await page.evaluate(()=>localStorage.length),0);
        await page.evaluate(()=>rotate('90',true));
        await check('0','RGBY');
        assert.equal(await page.evaluate(()=>localStorage.length),0);
        await page.evaluate(()=>{Object.defineProperty(window,'localStorage',{get(){throw Error('disabled');}});});
        await begin();
        await select('270');
        await check('270','GYRB');
        await begin('portrait');
        await check('0','RGBY');
        assert.deepEqual(errors,[]);
        console.log('Per-item restore, clean reset, viewer, server and source isolation, stale menu, blocked storage and reuse passed');
    } finally { await browser.close(); }
}
test().catch(e=>{ console.error(e);process.exitCode=1; });
