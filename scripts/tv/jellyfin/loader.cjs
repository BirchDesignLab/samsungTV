// Integrate with the pinned 12.4 client at build time. Fail on upstream drift.
const fs = require('node:fs');
const path = require('node:path');

function insertOnce(source, anchor, replacement) {
    const start = source.indexOf(anchor);
    if (start === -1 || source.lastIndexOf(anchor) !== start) {
        throw new Error('Unexpected Jellyfin source at ' + anchor);
    }
    return source.slice(0, start) + replacement + source.slice(start + anchor.length);
}

module.exports = function rotationLoader(source) {
    const include = name => {
        const file = path.join(__dirname, name);
        this.addDependency(file);
        return fs.readFileSync(file, 'utf8');
    };
    const file = this.resourcePath.replaceAll('\\', '/');
    if (file.endsWith('/htmlVideoPlayer/style.scss')) return source + '\n' + include('rotation.scss');
    if (file.endsWith('/htmlVideoPlayer/plugin.js')) {
        const anchor = 'const NATIVE_UNSUPPORTED_SUBTITLE_CODECS =';
        source = insertOnce(source, anchor, include('rotation.js') + '\n' + anchor);
        const ready = 'const elem = await this.createMediaElement(options);';
        source = insertOnce(source, ready, ready + '\n        this.videoRotation = createVideoRotation(elem, options);');
        const destroy = 'this.#mediaElement = null;';
        return insertOnce(source, destroy, destroy + '\n            this.videoRotation = null;');
    }
    if (!file.endsWith('/playback/playersettingsmenu.js')) throw new Error('Unexpected module ' + file);
    const rate = "if (supportedCommands.indexOf('PlaybackRate') !== -1) {";
    source = insertOnce(source, rate, `const rotation = player?.videoRotation;
    if (rotation) {
        menuItems.push({ name: 'Rotate video', id: 'rotatevideo', asideText: rotation.label });
    }

    ` + rate);
    const selected = 'return handleSelectedOption(id, options, player);';
    return insertOnce(source, selected, `if (id === 'rotatevideo' && rotation) {
            if (player.videoRotation !== rotation) return;
            return actionsheet.show({
                title: 'Rotate this video',
                positionTo: options.positionTo,
                items: rotation.items
            }).then(function (angle) {
                // Ignore a stale menu if another item has started playing.
                if (player.videoRotation === rotation) rotation.select(angle);
            });
        }
        ` + selected);
};
