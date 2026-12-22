// Embedded into Jellyfin's local HTML video player by loader.cjs.
// Each play call gets a fresh controller, even when Jellyfin reuses its <video>.
function createVideoRotation(video, options) {
    const choices = [
        { id: '0', name: 'Original' },
        { id: '90', name: '90° right' },
        { id: '270', name: '90° left' },
        { id: '180', name: '180°' }
    ];
    const item = options.item;
    let key;
    let angle = '0';
    try {
        if (item?.ServerId && item.Id && item.Type !== 'TvChannel') {
            const viewer = ServerConnections.getApiClient(item.ServerId)?.getCurrentUserId();
            if (viewer) {
                // Never persist a title, filename, stream URL, or login credential.
                key = 'jf.rotation.v1.' + JSON.stringify([item.ServerId, viewer, item.Id, options.mediaSource?.Id || item.Id]);
                const saved = localStorage.getItem(key);
                if (choices.some(choice => choice.id === saved)) angle = saved;
            }
        }
    } catch {
        // Playback and manual rotation still work with storage disabled.
        key = undefined;
    }

    function apply() {
        if (angle === '0') video.removeAttribute('data-jf-rotation');
        else video.setAttribute('data-jf-rotation', angle);
    }
    apply();

    return {
        get label() {
            return choices.find(choice => choice.id === angle).name;
        },
        get items() {
            return choices.map(choice => ({
                id: choice.id, name: choice.name, selected: choice.id === angle
            }));
        },
        select(id) {
            if (!choices.some(choice => choice.id === id)) return;
            angle = id;
            apply();
            if (key) {
                try {
                    if (angle === '0') localStorage.removeItem(key);
                    else localStorage.setItem(key, angle);
                } catch {
                    // The current video can still be corrected if the TV is out of space.
                }
            }
        }
    };
}
