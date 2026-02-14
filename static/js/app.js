// AI YouTube Automation - Client-side App

let currentMode = 'auto';
let jobCheckInterval = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadStats();
    loadTodayVideos();
    setupEventListeners();
});

// Event Listeners
function setupEventListeners() {
    // Mode selector
    document.querySelectorAll('.mode-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentMode = btn.dataset.mode;
            
            const manualInput = document.getElementById('manual-input');
            manualInput.style.display = currentMode === 'manual' ? 'block' : 'none';
        });
    });
    
    // Start button
    document.getElementById('start-btn').addEventListener('click', startJob);
    
    // Test button
    document.getElementById('test-btn').addEventListener('click', testConnection);
    
    // Refresh button
    document.getElementById('refresh-btn').addEventListener('click', () => {
        loadStats();
        loadTodayVideos();
        showToast('Yenilendi', 'success');
    });
}

// Load Statistics
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const stats = await response.json();
        
        document.getElementById('total-videos').textContent = stats.total_videos;
        document.getElementById('uploaded-videos').textContent = stats.uploaded_videos;
    } catch (error) {
        console.error('Stats error:', error);
    }
}

// Load Today's Videos
async function loadTodayVideos() {
    try {
        const response = await fetch('/api/videos');
        const videos = await response.json();
        
        const container = document.getElementById('today-list');
        
        if (videos.length === 0) {
            container.innerHTML = '<p class="empty-state">Henüz video yok</p>';
            document.getElementById('today-videos').textContent = '0';
            return;
        }
        
        document.getElementById('today-videos').textContent = videos.length;
        
        container.innerHTML = videos.map(video => `
            <div class="result-item">
                <h4>${video.title}</h4>
                ${video.youtube_url ? `
                    <a href="${video.youtube_url}" target="_blank">
                        🔗 YouTube'da Aç
                    </a>
                ` : '<small>Yükleniyor...</small>'}
                <small>${new Date(video.created_at).toLocaleString('tr-TR')}</small>
            </div>
        `).join('');
    } catch (error) {
        console.error('Videos error:', error);
    }
}

// Start Job
async function startJob() {
    const startBtn = document.getElementById('start-btn');
    const progressSection = document.getElementById('progress-section');
    
    // Validate
    if (currentMode === 'manual') {
        const trends = document.getElementById('custom-trends').value.trim();
        if (!trends) {
            showToast('Lütfen en az bir konu girin', 'error');
            return;
        }
    }
    
    // Disable button
    startBtn.disabled = true;
    startBtn.innerHTML = '<span class="btn-icon spinning">⏳</span><span class="btn-text">Başlatılıyor...</span>';
    
    // Show progress
    progressSection.style.display = 'block';
    
    try {
        const payload = {};
        if (currentMode === 'manual') {
            payload.trends = document.getElementById('custom-trends').value;
        }
        
        const response = await fetch('/api/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        if (!response.ok) {
            throw new Error('İş başlatılamadı');
        }
        
        showToast('İşlem başlatıldı!', 'success');
        
        // Start polling for progress
        jobCheckInterval = setInterval(checkJobStatus, 2000);
        
    } catch (error) {
        console.error('Start error:', error);
        showToast(error.message, 'error');
        startBtn.disabled = false;
        startBtn.innerHTML = '<span class="btn-icon">▶️</span><span class="btn-text">Başlat</span>';
        progressSection.style.display = 'none';
    }
}

// Check Job Status
async function checkJobStatus() {
    try {
        const response = await fetch('/api/status');
        const status = await response.json();
        
        // Update progress
        document.getElementById('progress-fill').style.width = `${status.progress}%`;
        document.getElementById('progress-text').textContent = status.message;
        document.getElementById('progress-percentage').textContent = `${status.progress}%`;
        
        // Check if completed
        if (status.status === 'completed') {
            clearInterval(jobCheckInterval);
            handleJobCompleted(status);
        } else if (status.status === 'error') {
            clearInterval(jobCheckInterval);
            handleJobError(status);
        }
        
    } catch (error) {
        console.error('Status check error:', error);
    }
}

// Handle Job Completed
function handleJobCompleted(status) {
    const startBtn = document.getElementById('start-btn');
    const resultsCard = document.getElementById('results-card');
    const resultsList = document.getElementById('results-list');
    
    // Reset button
    startBtn.disabled = false;
    startBtn.innerHTML = '<span class="btn-icon">▶️</span><span class="btn-text">Başlat</span>';
    
    // Show success
    showToast('✅ Tüm videolar başarıyla oluşturuldu!', 'success');
    
    // Show results
    if (status.videos && status.videos.length > 0) {
        resultsCard.style.display = 'block';
        resultsList.innerHTML = status.videos.map(video => `
            <div class="result-item">
                <h4>${video.script.title}</h4>
                <a href="${video.youtube_url}" target="_blank">
                    🔗 YouTube'da Aç
                </a>
                <small>Süre: ${video.duration.toFixed(1)} saniye</small>
            </div>
        `).join('');
    }
    
    // Refresh stats
    setTimeout(() => {
        loadStats();
        loadTodayVideos();
    }, 1000);
}

// Handle Job Error
function handleJobError(status) {
    const startBtn = document.getElementById('start-btn');
    
    startBtn.disabled = false;
    startBtn.innerHTML = '<span class="btn-icon">▶️</span><span class="btn-text">Başlat</span>';
    
    showToast(`Hata: ${status.message}`, 'error');
    
    document.getElementById('progress-section').style.display = 'none';
}

// Test Connection
async function testConnection() {
    const testBtn = document.getElementById('test-btn');
    testBtn.disabled = true;
    testBtn.textContent = '⏳ Test ediliyor...';
    
    try {
        const response = await fetch('/api/test', { method: 'POST' });
        const result = await response.json();
        
        if (result.status === 'ok') {
            showToast('✅ Tüm bağlantılar çalışıyor', 'success');
        } else {
            showToast(`❌ ${result.message}`, 'error');
        }
    } catch (error) {
        showToast('Bağlantı hatası', 'error');
    } finally {
        testBtn.disabled = false;
        testBtn.textContent = '🔌 Bağlantıları Test Et';
    }
}

// Show Toast Notification
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast ${type}`;
    toast.classList.add('show');
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// Auto-refresh stats every 30 seconds
setInterval(() => {
    loadStats();
}, 30000);
