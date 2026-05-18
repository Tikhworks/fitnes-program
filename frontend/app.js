// Global Application State
let activityId = null;
let activityStats = null;
let decimatedPath = [];
let duration = 0;
let currentTime = 0;
let syncOffset = 0;
let activeTheme = 'cyberpunk';
let activeLayout = 'horizontal_bar';
let opacity = 0.6;
let activeJobId = null;

let speedUnit = 'kmh'; // 'kmh' or 'minkm'

const customLabels = {
    hr: 'HEART RATE',
    speed: 'SPEED',
    distance: 'DISTANCE',
    cadence: 'CADENCE',
    altitude: 'ELEVATION',
    elapsed: 'ELAPSED TIME',
    clock: 'CLOCK'
};

const widgetCoords = {
    hr_x: 50,
    hr_y: 50,
    speed_x: 50,
    speed_y: 850,
    map_x: 1530,
    map_y: 50,
    time_x: 1570,
    time_y: 930
};

const visibleMetrics = {
    hr: true,
    speed: true,
    distance: true,
    cadence: true,
    altitude: true,
    map: true,
    elapsed: true,
    time: true,
    ms: true
};

// Map elements
let leafletMap = null;
let mapRouteLine = null;
let mapProgressLine = null;
let mapMarker = null;

// Debounce timer for preview updates
let previewDebounceTimer = null;

// Theme HEX mapping for Leaflet matching
function getThemeHex(theme) {
    switch (theme) {
        case 'cyberpunk': return '#00f0ff';
        case 'minimal': return '#ffffff';
        case 'garmin': return '#ff3b30';
        case 'stealth': return '#39ff14';
        default: return '#00f0ff';
    }
}

// Format Seconds to HH:MM:SS
function formatTime(sec) {
    const s = parseInt(sec);
    const hrs = Math.floor(s / 3600);
    const mins = Math.floor((s % 3600) / 60);
    const secs = s % 60;
    return hrs > 0 
        ? `${hrs.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
        : `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

// DOM Elements
const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('file-input');
const fileInfo = document.getElementById('file-info');
const filenameSpan = document.getElementById('info-filename');
const btnRemoveFile = document.getElementById('btn-remove-file');

const statDuration = document.getElementById('stat-duration');
const statDistance = document.getElementById('stat-distance');
const statHr = document.getElementById('stat-hr');
const statSpeed = document.getElementById('stat-speed');

const timelineSlider = document.getElementById('timeline-slider');
const timelineValue = document.getElementById('timeline-value');
const timelineWatchTime = document.getElementById('timeline-watch-time');

const syncSlider = document.getElementById('sync-slider');
const syncValue = document.getElementById('sync-value');
const btnSyncSub10 = document.getElementById('btn-sync-sub-10');
const btnSyncSub1 = document.getElementById('btn-sync-sub-1');
const btnSyncReset = document.getElementById('btn-sync-reset');
const btnSyncAdd1 = document.getElementById('btn-sync-add-1');
const btnSyncAdd10 = document.getElementById('btn-sync-add-10');

const opacitySlider = document.getElementById('opacity-slider');
const opacityValue = document.getElementById('opacity-value');

const btnExport = document.getElementById('btn-export');
const selectFormat = document.getElementById('select-format');
const selectRes = document.getElementById('select-res');
const selectFps = document.getElementById('select-fps');

const exportProgress = document.getElementById('export-progress');
const progressStatus = document.getElementById('progress-status');
const progressText = document.getElementById('progress-text');
const progressFill = document.getElementById('progress-fill');

const downloadCard = document.getElementById('download-card');
const btnDownload = document.getElementById('btn-download');

const previewImg = document.getElementById('preview-image');
const previewLoading = document.getElementById('preview-loading');
const mapStatusText = document.getElementById('map-status-text');

// Initialize Icons
lucide.createIcons();

// Initialize empty map
function initLeafletMap() {
    if (leafletMap) return;
    
    // Create Leaflet map centered on world
    leafletMap = L.map('map', {
        zoomControl: true,
        fadeAnimation: true
    }).setView([20, 0], 2);
    
    // Add beautiful dark-styled cartridge tile layer
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20
    }).addTo(leafletMap);
}

initLeafletMap();

// Drag & Drop Handlers
dropzone.addEventListener('click', () => fileInput.click());

dropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzone.classList.add('dragover');
});

dropzone.addEventListener('dragleave', () => {
    dropzone.classList.remove('dragover');
});

dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    
    if (e.dataTransfer.files.length > 0) {
        handleTelemetryUpload(e.dataTransfer.files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleTelemetryUpload(e.target.files[0]);
    }
});

btnRemoveFile.addEventListener('click', resetApplicationState);

// Reset UI
function resetApplicationState() {
    activityId = null;
    activityStats = null;
    decimatedPath = [];
    duration = 0;
    currentTime = 0;
    
    fileInput.value = '';
    fileInfo.classList.add('hidden');
    dropzone.classList.remove('hidden');
    
    // Disable sections
    document.getElementById('sec-sync').classList.add('disabled');
    document.getElementById('sec-custom').classList.add('disabled');
    document.getElementById('sec-export').classList.add('disabled');
    document.querySelectorAll('.control-section').forEach(sec => {
        if (sec.id !== 'sec-upload') {
            sec.classList.remove('active');
        }
    });
    
    // Reset preview
    previewImg.classList.add('hidden');
    previewImg.src = '';
    document.getElementById('preview-placeholder-text').classList.remove('hidden');
    
    // Reset map
    if (mapRouteLine) { leafletMap.removeLayer(mapRouteLine); mapRouteLine = null; }
    if (mapProgressLine) { leafletMap.removeLayer(mapProgressLine); mapProgressLine = null; }
    if (mapMarker) { leafletMap.removeLayer(mapMarker); mapMarker = null; }
    leafletMap.setView([20, 0], 2);
    mapStatusText.textContent = "No route loaded";
    
    // Hide progress and downloads
    exportProgress.classList.add('hidden');
    downloadCard.classList.add('hidden');
}

// Upload processing
function handleTelemetryUpload(file) {
    const formData = new FormData();
    formData.append('file', file);
    
    previewLoading.classList.remove('hidden');
    
    fetch('/api/upload', {
        method: 'POST',
        body: formData
    })
    .then(res => {
        if (!res.ok) throw new Error("Upload parsing failed.");
        return res.json();
    })
    .then(data => {
        previewLoading.classList.add('hidden');
        if (data.success) {
            activityId = data.activity_id;
            activityStats = data.stats;
            decimatedPath = data.decimated_path;
            duration = activityStats.duration_seconds;
            
            // Update stats
            statDuration.textContent = formatTime(duration);
            statDistance.textContent = `${(activityStats.distance_meters / 1000).toFixed(2)} km`;
            statHr.textContent = `${activityStats.avg_hr} / ${activityStats.max_hr} bpm`;
            statSpeed.textContent = `${activityStats.avg_speed.toFixed(1)} km/h`;
            
            filenameSpan.textContent = data.filename;
            dropzone.classList.add('hidden');
            fileInfo.classList.remove('hidden');
            
            // Enable next control sections
            document.getElementById('sec-sync').classList.remove('disabled');
            document.getElementById('sec-sync').classList.add('active');
            document.getElementById('sec-custom').classList.remove('disabled');
            document.getElementById('sec-custom').classList.add('active');
            document.getElementById('sec-export').classList.remove('disabled');
            document.getElementById('sec-export').classList.add('active');
            
            // Set timeline slider range
            timelineSlider.min = 0;
            timelineSlider.max = duration;
            timelineSlider.value = 0;
            currentTime = 0;
            timelineValue.textContent = formatTime(0);
            
            // Draw Route Map
            drawRouteOnMap();
            
            // Fetch initial preview frame
            updatePreview();
        }
    })
    .catch(err => {
        previewLoading.classList.add('hidden');
        alert("Failed to upload and parse telemetry file. Please make sure it's a valid FIT, GPX, or TCX track from Garmin, Suunto, Wahoo, Polar, etc.");
        console.error(err);
    });
}

// Draw route path on Leaflet map
function drawRouteOnMap() {
    if (!leafletMap) return;
    
    // Clear previous
    if (mapRouteLine) leafletMap.removeLayer(mapRouteLine);
    if (mapProgressLine) leafletMap.removeLayer(mapProgressLine);
    if (mapMarker) leafletMap.removeLayer(mapMarker);
    
    if (!decimatedPath || decimatedPath.length === 0) {
        mapStatusText.textContent = "No GPS route in this activity";
        return;
    }
    
    mapStatusText.textContent = "GPS route loaded successfully";
    
    // Draw base background route in semi-transparent light gray
    mapRouteLine = L.polyline(decimatedPath, {
        color: 'rgba(255, 255, 255, 0.25)',
        weight: 4,
        lineCap: 'round',
        lineJoin: 'round'
    }).addTo(leafletMap);
    
    // Draw completed route path segment (starts empty)
    mapProgressLine = L.polyline([], {
        color: getThemeHex(activeTheme),
        weight: 5,
        lineCap: 'round',
        lineJoin: 'round'
    }).addTo(leafletMap);
    
    // Zoom/pan map to fit complete path bounds
    leafletMap.fitBounds(mapRouteLine.getBounds(), { padding: [20, 20] });
    
    // Custom beautiful pulse dot marker
    const themeColor = getThemeHex(activeTheme);
    const pulseIcon = L.divIcon({
        className: 'map-pulse-marker',
        html: `<div style="background-color: ${themeColor}; width: 14px; height: 14px; border-radius: 50%; border: 2.5px solid #ffffff; box-shadow: 0 0 10px ${themeColor}; transition: all 0.1s linear;"></div>`,
        iconSize: [14, 14],
        iconAnchor: [7, 7]
    });
    
    mapMarker = L.marker(decimatedPath[0], { icon: pulseIcon }).addTo(leafletMap);
}

// Updates Leaflet Marker Position and Redraws progress path segment
function updateMapTracker() {
    if (!decimatedPath || decimatedPath.length === 0 || !mapMarker) return;
    
    // Estimate index corresponding to currentTime
    const pct = currentTime / duration;
    const index = Math.min(Math.floor(pct * decimatedPath.length), decimatedPath.length - 1);
    const pt = decimatedPath[index];
    
    if (pt) {
        // Shift marker location
        mapMarker.setLatLng(pt);
        
        // Redraw active completed path segment
        const completedSegment = decimatedPath.slice(0, index + 1);
        mapProgressLine.setLatLngs(completedSegment);
    }
}

// Real-time Preview frame downloader & compositor
function updatePreview() {
    if (!activityId) return;
    
    updateCustomizationStatus();
    toggleDragOverlay();
    
    // Offscreen buffering to avoid flickers
    const url = `/api/preview?activity_id=${activityId}` +
        `&t=${currentTime.toFixed(1)}` +
        `&theme=${activeTheme}` +
        `&layout=${activeLayout}` +
        `&bg_opacity=${opacity.toFixed(2)}` +
        `&show_hr=${visibleMetrics.hr}` +
        `&show_speed=${visibleMetrics.speed}` +
        `&show_distance=${visibleMetrics.distance}` +
        `&show_cadence=${visibleMetrics.cadence}` +
        `&show_altitude=${visibleMetrics.altitude}` +
        `&show_map=${visibleMetrics.map}` +
        `&show_time=${visibleMetrics.time}` +
        `&show_elapsed=${visibleMetrics.elapsed}` +
        `&show_ms=${visibleMetrics.ms}` +
        `&sync_offset=${syncOffset.toFixed(1)}` +
        `&speed_unit=${speedUnit}` +
        `&label_hr=${encodeURIComponent(customLabels.hr)}` +
        `&label_speed=${encodeURIComponent(customLabels.speed)}` +
        `&label_distance=${encodeURIComponent(customLabels.distance)}` +
        `&label_cadence=${encodeURIComponent(customLabels.cadence)}` +
        `&label_altitude=${encodeURIComponent(customLabels.altitude)}` +
        `&label_elapsed=${encodeURIComponent(customLabels.elapsed)}` +
        `&label_clock=${encodeURIComponent(customLabels.clock)}` +
        `&pos_hr_x=${widgetCoords.hr_x}` +
        `&pos_hr_y=${widgetCoords.hr_y}` +
        `&pos_speed_x=${widgetCoords.speed_x}` +
        `&pos_speed_y=${widgetCoords.speed_y}` +
        `&pos_map_x=${widgetCoords.map_x}` +
        `&pos_map_y=${widgetCoords.map_y}` +
        `&pos_time_x=${widgetCoords.time_x}` +
        `&pos_time_y=${widgetCoords.time_y}`;
        
    previewLoading.classList.remove('hidden');
    
    const tempImg = new Image();
    tempImg.onload = () => {
        previewImg.src = url;
        previewImg.classList.remove('hidden');
        previewLoading.classList.add('hidden');
        document.getElementById('preview-placeholder-text').classList.add('hidden');
    };
    tempImg.onerror = () => {
        previewLoading.classList.add('hidden');
        console.error("Frame render error");
    };
    tempImg.src = url;
    
    // Calculate and update current watch time subtext in panel
    if (activityStats && activityStats.start_time) {
        const startMs = new Date(activityStats.start_time).getTime();
        const currentMs = startMs + (currentTime + syncOffset) * 1000;
        const watchDate = new Date(currentMs);
        
        const pad = (n) => n.toString().padStart(2, '0');
        let watchStr = `${pad(watchDate.getHours())}:${pad(watchDate.getMinutes())}:${pad(watchDate.getSeconds())}`;
        if (visibleMetrics.ms) {
            watchStr += `.${watchDate.getMilliseconds().toString().padStart(3, '0')}`;
        }
        timelineWatchTime.textContent = `Watch Time: ${watchStr}`;
    }
    
    // Update marker on Leaflet map
    updateMapTracker();
}

// Debounce preview update while sliding timeline (to keep UI snappy)
function queuePreviewUpdate() {
    if (previewDebounceTimer) clearTimeout(previewDebounceTimer);
    
    // Update map marker instantly for immediate feel
    updateMapTracker();
    
    previewDebounceTimer = setTimeout(() => {
        updatePreview();
    }, 100); // 100ms debounce
}

// Timeline Slider events
timelineSlider.addEventListener('input', (e) => {
    currentTime = parseFloat(e.target.value);
    timelineValue.textContent = formatTime(currentTime);
    queuePreviewUpdate();
});

// Sync Offset Slider events
syncSlider.addEventListener('input', (e) => {
    syncOffset = parseFloat(e.target.value);
    syncValue.textContent = `${syncOffset > 0 ? '+' : ''}${syncOffset.toFixed(1)}s`;
    queuePreviewUpdate();
});

// Sync Increment Button actions
function adjustSyncOffset(delta) {
    syncOffset = Math.min(300, Math.max(-300, syncOffset + delta));
    syncSlider.value = syncOffset;
    syncValue.textContent = `${syncOffset > 0 ? '+' : ''}${syncOffset.toFixed(1)}s`;
    updatePreview();
}

btnSyncSub10.addEventListener('click', () => adjustSyncOffset(-10));
btnSyncSub1.addEventListener('click', () => adjustSyncOffset(-1));
btnSyncAdd1.addEventListener('click', () => adjustSyncOffset(1));
btnSyncAdd10.addEventListener('click', () => adjustSyncOffset(10));
btnSyncReset.addEventListener('click', () => {
    syncOffset = 0;
    syncSlider.value = 0;
    syncValue.textContent = '0.0s';
    updatePreview();
});

// Style Panel events (Themes & Layouts)
document.querySelectorAll('.theme-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        document.querySelectorAll('.theme-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeTheme = btn.getAttribute('data-theme');
        
        // Redraw map progress line with matching theme accent color
        if (mapProgressLine) {
            mapProgressLine.setStyle({ color: getThemeHex(activeTheme) });
        }
        
        // Update Leaflet marker color
        if (mapMarker) {
            const themeColor = getThemeHex(activeTheme);
            const pulseIcon = L.divIcon({
                className: 'map-pulse-marker',
                html: `<div style="background-color: ${themeColor}; width: 14px; height: 14px; border-radius: 50%; border: 2.5px solid #ffffff; box-shadow: 0 0 10px ${themeColor}; transition: all 0.1s linear;"></div>`,
                iconSize: [14, 14],
                iconAnchor: [7, 7]
            });
            mapMarker.setIcon(pulseIcon);
        }
        
        updatePreview();
    });
});

document.querySelectorAll('.layout-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
        document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeLayout = btn.getAttribute('data-layout');
        updatePreview();
    });
});

opacitySlider.addEventListener('input', (e) => {
    opacity = parseFloat(e.target.value) / 100;
    opacityValue.textContent = `${e.target.value}%`;
    queuePreviewUpdate();
});

// Metric toggles listener hooks
const toggles = {
    hr: document.getElementById('toggle-hr'),
    speed: document.getElementById('toggle-speed'),
    distance: document.getElementById('toggle-distance'),
    cadence: document.getElementById('toggle-cadence'),
    altitude: document.getElementById('toggle-altitude'),
    map: document.getElementById('toggle-map'),
    elapsed: document.getElementById('toggle-elapsed'),
    time: document.getElementById('toggle-time'),
    ms: document.getElementById('toggle-ms')
};

Object.entries(toggles).forEach(([key, element]) => {
    element.addEventListener('change', (e) => {
        visibleMetrics[key] = e.target.checked;
        updatePreview();
    });
});

// Background Overlay Video Generation & Export
let exportPollInterval = null;

btnExport.addEventListener('click', () => {
    if (!activityId) return;
    
    // Hide download card if previously finished
    downloadCard.classList.add('hidden');
    exportProgress.classList.remove('hidden');
    btnExport.disabled = true;
    
    const [resW, resH] = selectRes.value.split('x').map(x => parseInt(x));
    const fps = parseInt(selectFps.value);
    const format = selectFormat.value;
    
    const exportConfig = {
        activity_id: activityId,
        theme: activeTheme,
        layout: activeLayout,
        bg_opacity: opacity,
        show_hr: visibleMetrics.hr,
        show_speed: visibleMetrics.speed,
        show_distance: visibleMetrics.distance,
        show_cadence: visibleMetrics.cadence,
        show_altitude: visibleMetrics.altitude,
        show_map: visibleMetrics.map,
        show_time: visibleMetrics.time,
        show_elapsed: visibleMetrics.elapsed,
        show_ms: visibleMetrics.ms,
        sync_offset: syncOffset,
        width: resW,
        height: resH,
        fps: fps,
        export_format: format,
        speed_unit: speedUnit,
        label_hr: customLabels.hr,
        label_speed: customLabels.speed,
        label_distance: customLabels.distance,
        label_cadence: customLabels.cadence,
        label_altitude: customLabels.altitude,
        label_elapsed: customLabels.elapsed,
        label_clock: customLabels.clock,
        pos_hr_x: widgetCoords.hr_x,
        pos_hr_y: widgetCoords.hr_y,
        pos_speed_x: widgetCoords.speed_x,
        pos_speed_y: widgetCoords.speed_y,
        pos_map_x: widgetCoords.map_x,
        pos_map_y: widgetCoords.map_y,
        pos_time_x: widgetCoords.time_x,
        pos_time_y: widgetCoords.time_y
    };
    
    progressStatus.textContent = "Requesting export job...";
    progressText.textContent = "0%";
    progressFill.style.width = "0%";
    progressFill.style.backgroundColor = "var(--accent-cyan)";
    
    fetch('/api/export', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(exportConfig)
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            activeJobId = data.job_id;
            progressStatus.textContent = "Rendering overlay video frames...";
            
            // Poll progress
            exportPollInterval = setInterval(() => {
                checkExportStatus(activeJobId);
            }, 800);
        } else {
            throw new Error("API rejected export job request.");
        }
    })
    .catch(err => {
        btnExport.disabled = false;
        exportProgress.classList.add('hidden');
        alert("Failed to start export job. Check server connection.");
        console.error(err);
    });
});

// Bind Cancel button click event
document.getElementById('btn-cancel-export').addEventListener('click', () => {
    if (!activeJobId) return;
    
    if (confirm("Are you sure you want to cancel the active overlay rendering?")) {
        progressStatus.textContent = "Cancelling render...";
        
        fetch(`/api/export/cancel/${activeJobId}`, {
            method: 'POST'
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                clearInterval(exportPollInterval);
                exportProgress.classList.add('hidden');
                btnExport.disabled = false;
                activeJobId = null;
                alert("Rendering has been successfully cancelled and cleaned up.");
            }
        })
        .catch(err => {
            alert("Failed to cancel export on the server.");
            console.error(err);
        });
    }
});

function checkExportStatus(jobId) {
    fetch(`/api/export/status/${jobId}`)
    .then(res => res.json())
    .then(data => {
        if (data.status === 'running') {
            const pct = data.progress;
            progressText.textContent = `${pct}%`;
            progressFill.style.width = `${pct}%`;
        } else if (data.status === 'cancelled') {
            clearInterval(exportPollInterval);
            exportProgress.classList.add('hidden');
            btnExport.disabled = false;
            activeJobId = null;
        } else if (data.status === 'done') {
            clearInterval(exportPollInterval);
            exportProgress.classList.add('hidden');
            btnExport.disabled = false;
            activeJobId = null;
            
            // Configure download link
            btnDownload.href = `/api/download/${jobId}`;
            downloadCard.classList.remove('hidden');
            
            // Play a soft hover scroll to download card for user visibility
            downloadCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } else if (data.status === 'error') {
            clearInterval(exportPollInterval);
            btnExport.disabled = false;
            activeJobId = null;
            progressStatus.textContent = "Export Failed!";
            progressText.textContent = "ERROR";
            progressFill.style.backgroundColor = "var(--accent-pink)";
            alert(`Overlay export rendering failed: ${data.error}`);
        }
    })
    .catch(err => {
        console.error("Error polling export status: ", err);
    });
}

// ----------------------------------------------------
// DRAG & DROP WIDGETS & CUSTOM CUSTOMIZATIONS
// ----------------------------------------------------

// Enable/Disable Section 3b based on active upload
function updateCustomizationStatus() {
    const sec3b = document.getElementById('sec-text-settings');
    if (activityId) {
        sec3b.classList.remove('disabled');
        sec3b.classList.add('active');
    } else {
        sec3b.classList.add('disabled');
        sec3b.classList.remove('active');
    }
}

// Override original toggle layout handlers to also toggle drag overlay and reposition
document.querySelectorAll('.layout-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        // Yield to let layout state change
        setTimeout(() => {
            toggleDragOverlay();
        }, 50);
    });
});

function toggleDragOverlay() {
    const dragOverlay = document.getElementById('drag-overlay');
    const coordsGroup = document.getElementById('coords-settings-group');
    if (activeLayout === 'widgets' && activityId) {
        dragOverlay.classList.remove('hidden');
        coordsGroup.style.display = 'block';
        positionDragWidgets();
    } else {
        dragOverlay.classList.add('hidden');
        coordsGroup.style.display = 'none';
    }
}

function positionDragWidgets() {
    const frame = document.querySelector('.video-preview-frame');
    if (!frame || !activityId || activeLayout !== 'widgets') return;
    
    // Scale is relative to 1920x1080 canvas
    const scale = frame.clientWidth / 1920;
    
    const setCoords = (widgetId, x, y) => {
        const el = document.getElementById(widgetId);
        if (!el) return;
        el.style.left = `${x * scale}px`;
        el.style.top = `${y * scale}px`;
        el.style.transform = `scale(${scale})`;
        el.style.transformOrigin = `top left`;
    };
    
    setCoords('drag-widget-hr', widgetCoords.hr_x, widgetCoords.hr_y);
    setCoords('drag-widget-speed', widgetCoords.speed_x, widgetCoords.speed_y);
    setCoords('drag-widget-map', widgetCoords.map_x, widgetCoords.map_y);
    setCoords('drag-widget-time', widgetCoords.time_x, widgetCoords.time_y);
}

function initDraggableWidgets() {
    const frame = document.querySelector('.video-preview-frame');
    const widgets = [
        { id: 'drag-widget-hr', xKey: 'hr_x', yKey: 'hr_y', w: 240, h: 80 },
        { id: 'drag-widget-speed', xKey: 'speed_x', yKey: 'speed_y', w: 280, h: 160 },
        { id: 'drag-widget-map', xKey: 'map_x', yKey: 'map_y', w: 300, h: 300 },
        { id: 'drag-widget-time', xKey: 'time_x', yKey: 'time_y', w: 280, h: 120 }
    ];

    widgets.forEach(widgetInfo => {
        const el = document.getElementById(widgetInfo.id);
        if (!el) return;

        el.addEventListener('pointerdown', (e) => {
            if (activeLayout !== 'widgets') return;
            e.preventDefault();
            el.classList.add('dragging');
            el.setPointerCapture(e.pointerId);

            const scale = frame.clientWidth / 1920;
            const startX = e.clientX;
            const startY = e.clientY;
            const startWidgetX = widgetCoords[widgetInfo.xKey];
            const startWidgetY = widgetCoords[widgetInfo.yKey];

            const onPointerMove = (moveEvent) => {
                const dx = (moveEvent.clientX - startX) / scale;
                const dy = (moveEvent.clientY - startY) / scale;

                let newX = Math.round(startWidgetX + dx);
                let newY = Math.round(startWidgetY + dy);

                // Boundary constraints
                newX = Math.max(0, Math.min(1920 - widgetInfo.w, newX));
                newY = Math.max(0, Math.min(1080 - widgetInfo.h, newY));

                widgetCoords[widgetInfo.xKey] = newX;
                widgetCoords[widgetInfo.yKey] = newY;

                // Sync inputs instantly
                document.getElementById(`pos-${widgetInfo.id.replace('drag-widget-', '')}-x`).value = newX;
                document.getElementById(`pos-${widgetInfo.id.replace('drag-widget-', '')}-y`).value = newY;

                positionDragWidgets();
            };

            const onPointerUp = (upEvent) => {
                el.classList.remove('dragging');
                el.releasePointerCapture(upEvent.pointerId);
                el.removeEventListener('pointermove', onPointerMove);
                el.removeEventListener('pointerup', onPointerUp);
                updatePreview();
            };

            el.addEventListener('pointermove', onPointerMove);
            el.addEventListener('pointerup', onPointerUp);
        });
    });
}

// Sync inputs manual change handlers
function bindManualCoordInputs() {
    const bindCoord = (idPrefix, xKey, yKey) => {
        const inputX = document.getElementById(`pos-${idPrefix}-x`);
        const inputY = document.getElementById(`pos-${idPrefix}-y`);
        
        const updateCoords = () => {
            widgetCoords[xKey] = Math.max(0, Math.min(1920, parseInt(inputX.value) || 0));
            widgetCoords[yKey] = Math.max(0, Math.min(1080, parseInt(inputY.value) || 0));
            positionDragWidgets();
            queuePreviewUpdate();
        };
        
        inputX.addEventListener('input', updateCoords);
        inputY.addEventListener('input', updateCoords);
    };
    
    bindCoord('hr', 'hr_x', 'hr_y');
    bindCoord('speed', 'speed_x', 'speed_y');
    bindCoord('map', 'map_x', 'map_y');
    bindCoord('time', 'time_x', 'time_y');
}

// Bind custom label rename fields
function bindMetricRenames() {
    const bindLabel = (inputId, key) => {
        const el = document.getElementById(inputId);
        el.addEventListener('input', (e) => {
            customLabels[key] = e.target.value.trim().toUpperCase();
            
            // Sync text label displayed on draggable box handle
            const labelSpan = document.getElementById(`drag-label-${key}-text`);
            if (labelSpan) {
                labelSpan.textContent = e.target.value.trim();
            }
            
            queuePreviewUpdate();
        });
    };
    
    bindLabel('label-hr-input', 'hr');
    bindLabel('label-speed-input', 'speed');
    bindLabel('label-distance-input', 'distance');
    bindLabel('label-cadence-input', 'cadence');
    bindLabel('label-altitude-input', 'altitude');
    bindLabel('label-elapsed-input', 'elapsed');
    bindLabel('label-clock-input', 'clock');
}

// Speed unit change selector
const speedUnitSelect = document.getElementById('speed-unit-select');
speedUnitSelect.addEventListener('change', (e) => {
    speedUnit = e.target.value;
    
    // Update default rename speed text label if untouched
    const labelSpeedInput = document.getElementById('label-speed-input');
    if (speedUnit === 'minkm') {
        if (labelSpeedInput.value === 'SPEED') {
            labelSpeedInput.value = 'PACE';
            customLabels.speed = 'PACE';
            const dragLabel = document.getElementById('drag-label-speed-text');
            if (dragLabel) dragLabel.textContent = 'PACE';
        }
    } else {
        if (labelSpeedInput.value === 'PACE') {
            labelSpeedInput.value = 'SPEED';
            customLabels.speed = 'SPEED';
            const dragLabel = document.getElementById('drag-label-speed-text');
            if (dragLabel) dragLabel.textContent = 'SPEED';
        }
    }
    
    updatePreview();
});

const originalResetApplicationState = resetApplicationState;
resetApplicationState = function() {
    originalResetApplicationState();
    updateCustomizationStatus();
    toggleDragOverlay();
};

// Initialize Custom Handlers on startup
window.addEventListener('resize', positionDragWidgets);
initDraggableWidgets();
bindManualCoordInputs();
bindMetricRenames();
toggleDragOverlay();
