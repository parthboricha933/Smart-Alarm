// static/js/app.js

// Global state
let map, watchId, userPos, destPos;
let isTracking = false;
let alarmTriggered = false;
let destinationName = '';

// Haversine formula for distance calculation
function getDistanceFromLatLonInKm(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const dLat = deg2rad(lat2 - lat1);
    const dLon = deg2rad(lon2 - lon1);
    const a = 
        Math.sin(dLat/2) * Math.sin(dLat/2) +
        Math.cos(deg2rad(lat1)) * Math.cos(deg2rad(lat2)) * 
        Math.sin(dLon/2) * Math.sin(dLon/2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
}

function deg2rad(deg) {
    return deg * (Math.PI/180);
}

// Initialize map (called after Leaflet loads)
function initMap() {
    map = L.map('map').setView([51.505, -0.09], 13);
    
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap',
        maxZoom: 19
    }).addTo(map);
}

// Enable location tracking
function enableLocation() {
    if (!navigator.geolocation) {
        alert('Geolocation not supported');
        return;
    }

    const btn = document.querySelector('#location-card button');
    btn.innerText = '📍 Locating...';
    btn.disabled = true;

    navigator.geolocation.getCurrentPosition(
        (position) => {
            userPos = [position.coords.latitude, position.coords.longitude];
            map.setView(userPos, 15);
            
            // Add user marker
            L.marker(userPos, {
                icon: L.divIcon({
                    className: 'custom-marker',
                    html: '<div style="background:#00E5FF;width:16px;height:16px;border-radius:50%;border:3px solid white;box-shadow:0 2px 8px rgba(0,0,0,0.4)"></div>',
                    iconSize: [24, 24]
                })
            }).addTo(map).bindPopup('You are here');

            document.getElementById('map-container').style.display = 'block';
            document.getElementById('destination-card').classList.remove('hidden');
            document.getElementById('location-card').classList.add('hidden');
            
            // Initialize routing if destination already set
            if (destPos) calculateRoute(userPos, destPos);
        },
        (error) => {
            alert('Unable to get location. Please enable GPS.');
            btn.innerText = '📍 Retry';
            btn.disabled = false;
        },
        { enableHighAccuracy: true, timeout: 10000 }
    );
}

// Set destination from input or quick select
function setQuickDest(name, lat, lng) {
    document.getElementById('destination-input').value = name;
    destPos = [lat, lng];
    destinationName = name;
    document.getElementById('dest-marker').style.display = 'block';
    
    if (userPos) calculateRoute(userPos, destPos);
}

function setDestination() {
    const input = document.getElementById('destination-input').value.trim();
    if (!input) {
        alert('Please enter a destination');
        return;
    }
    
    destinationName = input;
    // For demo: use London coordinates - in production, use geocoding API
    destPos = [51.5074, -0.1278];
    
    document.getElementById('dest-marker').style.display = 'block';
    document.getElementById('dashboard-card').classList.remove('hidden');
    
    document.getElementById('status-msg').innerText = 
        '✅ Destination set! Now you can sleep 😴\nThe app will wake you before your stop.';
    
    if (userPos) calculateRoute(userPos, destPos);
    
    // Save to history via API
    saveToHistory(destinationName, destPos[0], destPos[1]);
}

// Calculate route (simplified for demo)
function calculateRoute(origin, destination) {
    // Add destination marker
    L.marker(destination, {
        icon: L.divIcon({
            className: 'custom-marker',
            html: '<div style="background:#ff4757;width:16px;height:16px;border-radius:50%;border:3px solid white;box-shadow:0 2px 8px rgba(0,0,0,0.4)"></div>',
            iconSize: [24, 24]
        })
    }).addTo(map).bindPopup(destinationName || 'Destination');
    
    // Draw line between points
    L.polyline([origin, destination], {
        color: '#00E5FF',
        weight: 4,
        opacity: 0.7,
        dashArray: '5, 10'
    }).addTo(map);
    
    // Fit map to show both points
    const bounds = L.latLngBounds([origin, destination]);
    map.fitBounds(bounds, { padding: [50, 50] });
    
    // Start tracking
    startTracking();
}

// Start live GPS tracking
function startTracking() {
    if (watchId) navigator.geolocation.clearWatch(watchId);
    isTracking = true;
    alarmTriggered = false;

    watchId = navigator.geolocation.watchPosition(
        (position) => {
            if (!isTracking || !destPos) return;

            const currentLat = position.coords.latitude;
            const currentLng = position.coords.longitude;
            
            // Calculate distance
            const distanceKm = getDistanceFromLatLonInKm(
                currentLat, currentLng, destPos[0], destPos[1]
            ).toFixed(1);
            
            // Estimate time (using user's avg speed setting)
            const avgSpeed = window.APP_CONFIG?.avgSpeed || 50;
            const timeMinutes = Math.round((distanceKm / avgSpeed) * 60);

            // Update UI
            document.getElementById('dist-display').innerText = distanceKm + ' km';
            document.getElementById('eta-display').innerText = timeMinutes + ' min';

            // Update user marker position
            updateMarkerPosition(currentLat, currentLng);

            // Check alert condition
            const alertTime = window.APP_CONFIG?.alertTime || 5;
            if (timeMinutes <= alertTime && !alarmTriggered && timeMinutes > 0) {
                triggerAlarm();
            }
        },
        (err) => console.error('GPS Error:', err),
        { enableHighAccuracy: true, maximumAge: 5000 }
    );
}

function updateMarkerPosition(lat, lng) {
    // Visual approximation for embedded map
    const marker = document.getElementById('user-marker');
    if (marker) {
        const top = 50 - ((lat - 51.5) * 100);
        const left = 50 + ((lng + 0.13) * 100);
        marker.style.top = Math.max(10, Math.min(90, top)) + '%';
        marker.style.left = Math.max(10, Math.min(90, left)) + '%';
    }
}

// Trigger alarm with user settings
function triggerAlarm() {
    alarmTriggered = true;
    isTracking = false;
    
    // Play alarm
    playAlarm();
    
    // Vibration
    if (window.APP_CONFIG?.vibration && navigator.vibrate) {
        navigator.vibrate([1000, 500, 1000, 500, 2000]);
    }
    
    // Browser notification
    if (Notification.permission === 'granted') {
        new Notification('🚉 Smart Travel Alarm', {
            body: `Your stop "${destinationName}" is arriving!`,
            icon: 'https://cdn-icons-png.flaticon.com/512/684/684908.png'
        });
    }
    
    // Show overlay
    document.getElementById('alert-overlay').style.display = 'flex';
}

function playAlarm() {
    const audio = getAlarmAudio();
    audio.volume = 1.0;
    audio.play().catch(e => console.log('Audio:', e));
}

function getAlarmAudio() {
    const tone = window.APP_CONFIG?.alarmTone || 'default';
    return tone === 'default' 
        ? document.getElementById('alarm-default')
        : document.getElementById('alarm-custom') || document.getElementById('alarm-default');
}

function dismissAlarm() {
    document.getElementById('alert-overlay').style.display = 'none';
    
    const audio = getAlarmAudio();
    audio.pause();
    audio.currentTime = 0;
    
    if (navigator.vibrate) navigator.vibrate(0);
    
    document.getElementById('dashboard-card').classList.add('hidden');
    document.getElementById('status-msg').innerText = '✅ Alarm dismissed. Safe travels!';
}

function stopTracking() {
    isTracking = false;
    if (watchId) navigator.geolocation.clearWatch(watchId);
    document.getElementById('dashboard-card').classList.add('hidden');
    document.getElementById('status-msg').innerText = '⏹️ Tracking stopped.';
}

function wakeNextStop() {
    alert('⏰ Next stop alert enabled! (Demo: alerts in 2 min)');
    setTimeout(() => {
        if (!alarmTriggered) triggerAlarm();
    }, 120000);
}

// Save trip to history
async function saveToHistory(destination, lat, lng, distance = null) {
    try {
        const response = await fetch('/api/history/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                destination,
                lat,
                lng,
                distance
            })
        });
        return await response.json();
    } catch (e) {
        console.error('Failed to save history:', e);
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    // Load user settings
    if (window.APP_CONFIG?.userId) {
        fetch('/api/user-settings')
            .then(r => r.json())
            .then(data => {
                window.APP_CONFIG.alertTime = data.alert_time;
                window.APP_CONFIG.vibration = data.vibration;
                window.APP_CONFIG.alarmTone = data.alarm_tone;
                window.APP_CONFIG.avgSpeed = data.avg_speed;
                
                // Update UI
                document.getElementById('quick-alert-time').value = data.alert_time;
                document.getElementById('quick-vibration').checked = data.vibration;
            });
    }
    
    // Enable audio after first interaction
    document.addEventListener('click', () => {
        ['alarm-default', 'alarm-custom'].forEach(id => {
            const audio = document.getElementById(id);
            if (audio) {
                audio.play().then(() => { audio.pause(); audio.currentTime = 0; }).catch(() => {});
            }
        });
    }, { once: true });
    
    // Request notification permission
    if ('Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission();
    }
});

// Auto-close flash messages
setTimeout(() => {
    document.querySelectorAll('.flash').forEach(flash => {
        flash.style.opacity = '0';
        setTimeout(() => flash.remove(), 300);
    });
}, 5000);