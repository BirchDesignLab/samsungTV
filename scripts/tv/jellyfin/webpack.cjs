const path = require('node:path');
// Run webpack from the prepared Jellyfin Web source tree. Keep the upstream
// distribution and the signed widget separate from this optional TV build.
const web = process.cwd();
const pkg = require(path.join(web, 'package.json'));
if (pkg.name !== 'jellyfin-web' || pkg.version !== '12.4.0') {
    throw new Error('Run this build from Jellyfin Web 12.4.0');
}
const config = require(path.join(web, 'webpack.prod.js'));
config.output.path = path.resolve(__dirname, '../../../build/jellyfin-rotation/web');
config.module.rules.push({
    test: /[\\/]src[\\/](?:plugins[\\/]htmlVideoPlayer[\\/](?:plugin\.js|style\.scss)|components[\\/]playback[\\/]playersettingsmenu\.js)$/,
    enforce: 'pre',
    use: [path.join(__dirname, 'loader.cjs')]
});
module.exports = config;
