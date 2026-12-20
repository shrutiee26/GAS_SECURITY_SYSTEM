/**
 * ESP32 Smart Access & Gas Safety Live Dashboard
 * Real-time WebSocket Client, Audio Synthesizer, & Live UI Controller
 */

// --------------------------------------------------------------------------
// 1. Web Audio API Sound Synthesizer
// --------------------------------------------------------------------------
class SoundFX {
  constructor() {
    this.ctx = null;
    this.enabled = true;
  }

  ensureContext() {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
  }

  playBeep(freq = 880, duration = 0.08, type = 'sine') {
    if (!this.enabled) return;
    try {
      this.ensureContext();
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, this.ctx.currentTime);
      gain.gain.setValueAtTime(0.12, this.ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start();
      osc.stop(this.ctx.currentTime + duration);
    } catch (e) {}
  }

  playKeyPress(key) {
    const freqs = {
      '1': 697, '2': 770, '3': 852, 'A': 941,
      '4': 1209, '5': 1336, '6': 1477, 'B': 1633,
      '7': 700, '8': 780, '9': 860, 'C': 950,
      '*': 600, '0': 800, '#': 1100, 'D': 1200
    };
    this.playBeep(freqs[key] || 900, 0.07, 'triangle');
  }

  playSuccess() {
    if (!this.enabled) return;
    try {
      this.ensureContext();
      const now = this.ctx.currentTime;
      [523.25, 659.25, 783.99, 1046.50].forEach((freq, i) => {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, now + i * 0.08);
        gain.gain.setValueAtTime(0.15, now + i * 0.08);
        gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.08 + 0.18);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now + i * 0.08);
        osc.stop(now + i * 0.08 + 0.2);
      });
    } catch (e) {}
  }

  playError() {
    if (!this.enabled) return;
    try {
      this.ensureContext();
      const now = this.ctx.currentTime;
      [220, 185].forEach((freq, i) => {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(freq, now + i * 0.12);
        gain.gain.setValueAtTime(0.18, now + i * 0.12);
        gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.12 + 0.18);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now + i * 0.12);
        osc.stop(now + i * 0.12 + 0.2);
      });
    } catch (e) {}
  }

  playGasAlarm() {
    if (!this.enabled) return;
    try {
      this.ensureContext();
      this.playBeep(980, 0.2, 'sawtooth');
    } catch (e) {}
  }

  playScan() {
    this.playBeep(1400, 0.15, 'sine');
  }
}

window.soundFx = new SoundFX();

// --------------------------------------------------------------------------
// 2. Main Dashboard Application
// --------------------------------------------------------------------------
class DashboardApp {
  constructor() {
    this.ws = null;
    this.reconnectTimer = null;
    this.pinBuffer = '';
    this.revealPin = false;
    this.weightChart = null;

    this.cacheDom();
    this.bindEvents();
    this.connectWebSocket();
    this.initWeightChart();
    this.loadFingerprintProfiles();
  }

  cacheDom() {
    // Badges & Status
    this.esp32Badge = document.getElementById('esp32Badge');
    this.esp32BadgeText = document.getElementById('esp32BadgeText');
    this.masterPinDisplay = document.getElementById('masterPinDisplay');
    this.togglePinRevealBtn = document.getElementById('togglePinRevealBtn');

    // Keypad LCD
    this.keypadLcd = document.getElementById('keypadLcd');
    this.lastKeyBadge = document.getElementById('lastKeyBadge');
    this.pinStatusLabel = document.getElementById('pinStatusLabel');
    this.keypadButtons = document.querySelectorAll('.key-btn');

    // Servo & Lock
    this.lockVisual = document.getElementById('lockVisual');
    this.lockIcon = document.getElementById('lockIcon');
    this.servoAngleText = document.getElementById('servoAngleText');
    this.servoStatusText = document.getElementById('servoStatusText');
    this.servoPersistenceNote = document.getElementById('servoPersistenceNote');
    this.remoteUnlockBtn = document.getElementById('remoteUnlockBtn');
    this.emergencyLockBtn = document.getElementById('emergencyLockBtn');

    // MQ-2 Gas & Buzzer DOM
    this.gasLevelVal = document.getElementById('gasLevelVal');
    this.gasThresholdVal = document.getElementById('gasThresholdVal');
    this.gasBarFill = document.getElementById('gasBarFill');
    this.gasBarTrack = document.getElementById('gasBarTrack');
    this.gasStatusBadge = document.getElementById('gasStatusBadge');
    this.buzzerBanner = document.getElementById('buzzerBanner');
    this.buzzerIcon = document.getElementById('buzzerIcon');
    this.buzzerText = document.getElementById('buzzerText');
    this.buzzerStatePill = document.getElementById('buzzerStatePill');
    this.testBuzzerBtn = document.getElementById('testBuzzerBtn');
    this.muteBuzzerBtn = document.getElementById('muteBuzzerBtn');

    // Gas Weight DOM
    this.gasWeightVal = document.getElementById('gasWeightVal');
    this.gasPercentVal = document.getElementById('gasPercentVal');
    this.daysLeftVal = document.getElementById('daysLeftVal');
    this.gasWeightBar = document.getElementById('gasWeightBar');
    this.gasWeightBadge = document.getElementById('gasWeightBadge');
    this.leakAlertBanner = document.getElementById('leakAlertBanner');
    this.stoveToggleBtn = document.getElementById('stoveToggleBtn');
    this.stoveStatusText = document.getElementById('stoveStatusText');
    this.refillBtn = document.getElementById('refillBtn');
    this.consumeBtn = document.getElementById('consumeBtn');
    this.leakTestBtn = document.getElementById('leakTestBtn');

    // Activity Logs
    this.logContainer = document.getElementById('logContainer');
    this.clearLogsBtn = document.getElementById('clearLogsBtn');
    this.exportCsvBtn = document.getElementById('exportCsvBtn');

    // PIN Update Modal
    this.updatePinForm = document.getElementById('updatePinForm');
    this.newPinInput = document.getElementById('newPinInput');

    // Audio Mute Toggle
    this.soundToggleBtn = document.getElementById('soundToggleBtn');

    // Fingerprint Select
    this.fingerprintUserSelect = document.getElementById('fingerprintUserSelect');
  }

  bindEvents() {
    // Virtual Keypad Clicks
    this.keypadButtons.forEach(btn => {
      btn.addEventListener('click', (e) => {
        const key = btn.getAttribute('data-key');
        if (key) this.handleVirtualKeyPress(key);
      });
    });

    // Remote Servo Controls (PERSISTENT: Stays until explicitly locked/unlocked)
    if (this.remoteUnlockBtn) {
      this.remoteUnlockBtn.addEventListener('click', () => this.remoteUnlock());
    }
    if (this.emergencyLockBtn) {
      this.emergencyLockBtn.addEventListener('click', () => this.emergencyLock());
    }

    // MQ-2 Buzzer Controls
    if (this.testBuzzerBtn) {
      this.testBuzzerBtn.addEventListener('click', () => this.testBuzzer());
    }
    if (this.muteBuzzerBtn) {
      this.muteBuzzerBtn.addEventListener('click', () => this.toggleBuzzerMute());
    }

    // Toggle reveal master PIN
    if (this.togglePinRevealBtn) {
      this.togglePinRevealBtn.addEventListener('click', () => {
        this.revealPin = !this.revealPin;
        this.renderMasterPin();
      });
    }

    // Clear logs
    if (this.clearLogsBtn) {
      this.clearLogsBtn.addEventListener('click', () => this.clearLogs());
    }

    // Export Alerts to Excel / CSV
    if (this.exportCsvBtn) {
      this.exportCsvBtn.addEventListener('click', () => this.exportCsv());
    }

    // Update PIN Form
    if (this.updatePinForm) {
      this.updatePinForm.addEventListener('submit', (e) => {
        e.preventDefault();
        this.submitPinUpdate();
      });
    }

    // Sound toggle
    if (this.soundToggleBtn) {
      this.soundToggleBtn.addEventListener('click', () => {
        window.soundFx.enabled = !window.soundFx.enabled;
        this.soundToggleBtn.textContent = window.soundFx.enabled ? '🔊 Audio On' : '🔇 Audio Muted';
      });
    }

    // Gas Weight Controls
    if (this.stoveToggleBtn) {
      this.stoveToggleBtn.addEventListener('click', () => this.toggleStove());
    }
    if (this.refillBtn) {
      this.refillBtn.addEventListener('click', () => this.refillCylinder());
    }
    if (this.consumeBtn) {
      this.consumeBtn.addEventListener('click', () => this.consumeOneHour());
    }
    if (this.leakTestBtn) {
      this.leakTestBtn.addEventListener('click', () => this.simulateLeak());
    }
  }

  // ------------------------------------------------------------------------
  // Weight Chart Initialization (Chart.js)
  // ------------------------------------------------------------------------
  initWeightChart() {
    const canvas = document.getElementById('weightChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    this.weightChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: [],
        datasets: [{
          label: 'Weight (kg)',
          data: [],
          borderColor: '#a78bfa',
          backgroundColor: 'rgba(167, 139, 250, 0.12)',
          borderWidth: 2.5,
          pointBackgroundColor: '#a78bfa',
          pointRadius: 4,
          tension: 0.4,
          fill: true
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: ctx => ` ${ctx.parsed.y.toFixed(2)} kg`
            }
          }
        },
        scales: {
          y: {
            min: 0,
            max: 16,
            ticks: {
              color: '#94a3b8',
              callback: v => v + ' kg'
            },
            grid: { color: 'rgba(255,255,255,0.06)' }
          },
          x: {
            ticks: { color: '#94a3b8', maxRotation: 30 },
            grid: { color: 'rgba(255,255,255,0.04)' }
          }
        }
      }
    });
  }

  updateWeightChart(history) {
    if (!this.weightChart || !history) return;
    this.weightChart.data.labels = history.map(h => h.date);
    this.weightChart.data.datasets[0].data = history.map(h => h.weight);
    this.weightChart.update('active');
  }

  // ------------------------------------------------------------------------
  // Gas Weight UI Updates
  // ------------------------------------------------------------------------
  updateWeightUI(data) {
    const weight = data.gas_weight ?? 15.3;
    const pct = data.gas_percent ?? 100;
    const days = data.days_left ?? 34;
    const stoveOn = data.stove_active ?? false;
    const leakAlert = data.weight_leak_alert ?? false;

    if (this.gasWeightVal) this.gasWeightVal.textContent = weight.toFixed(2);
    if (this.gasPercentVal) this.gasPercentVal.textContent = pct.toFixed(1);
    if (this.daysLeftVal) this.daysLeftVal.textContent = `${days.toFixed(0)} days`;

    // 1. Dynamic SVG LPG Cylinder Liquid Level Animation
    const cylinderLiquidFill = document.getElementById('cylinderLiquidFill');
    const liquidSurfaceLine = document.getElementById('liquidSurfaceLine');
    const gasLevelTag = document.getElementById('gasLevelTag');
    const cylinderCapacityText = document.getElementById('cylinderCapacityText');

    if (cylinderCapacityText) {
      cylinderCapacityText.textContent = `${weight.toFixed(1)} kg`;
    }

    if (cylinderLiquidFill) {
      // The liquid cutout window spans y: 28 to y: 86 (total height = 58px)
      const maxH = 58;
      const fillFraction = Math.max(0, Math.min(1, pct / 100));
      const currentH = Math.round(maxH * fillFraction);
      const currentY = 28 + (maxH - currentH);

      cylinderLiquidFill.setAttribute('y', currentY);
      cylinderLiquidFill.setAttribute('height', currentH);

      if (liquidSurfaceLine) {
        if (currentH > 2) {
          liquidSurfaceLine.setAttribute('y1', currentY);
          liquidSurfaceLine.setAttribute('y2', currentY);
          liquidSurfaceLine.style.display = 'block';
        } else {
          liquidSurfaceLine.style.display = 'none';
        }
      }

      // Dynamic color depending on fill percentage
      if (leakAlert) {
        cylinderLiquidFill.setAttribute('fill', '#ef4444');
      } else if (pct > 50) {
        cylinderLiquidFill.setAttribute('fill', 'url(#gasLiquidGrad)');
      } else if (pct > 20) {
        cylinderLiquidFill.setAttribute('fill', '#f59e0b');
      } else {
        cylinderLiquidFill.setAttribute('fill', '#ef4444');
      }
    }

    // Status tag above cylinder
    if (gasLevelTag) {
      if (leakAlert) {
        gasLevelTag.textContent = '🚨 LEAK!';
        gasLevelTag.style.color = '#f87171';
        gasLevelTag.style.background = 'rgba(239, 68, 68, 0.2)';
      } else if (pct >= 95) {
        gasLevelTag.textContent = 'FULL (15.3kg)';
        gasLevelTag.style.color = '#34d399';
        gasLevelTag.style.background = 'rgba(52, 211, 153, 0.15)';
      } else if (pct > 40) {
        gasLevelTag.textContent = 'GOOD LEVEL';
        gasLevelTag.style.color = '#38bdf8';
        gasLevelTag.style.background = 'rgba(56, 189, 248, 0.15)';
      } else if (pct > 15) {
        gasLevelTag.textContent = 'REFILL SOON';
        gasLevelTag.style.color = '#fbbf24';
        gasLevelTag.style.background = 'rgba(251, 191, 36, 0.15)';
      } else {
        gasLevelTag.textContent = 'CRITICAL LOW';
        gasLevelTag.style.color = '#f87171';
        gasLevelTag.style.background = 'rgba(239, 68, 68, 0.2)';
      }
    }

    // Progress bar
    if (this.gasWeightBar) {
      const barPct = Math.max(2, Math.min(100, pct));
      this.gasWeightBar.style.width = `${barPct}%`;
      // Color coding: green > 50%, yellow > 20%, red otherwise
      if (pct > 50) {
        this.gasWeightBar.style.background = 'linear-gradient(90deg, #38bdf8, #34d399)';
      } else if (pct > 20) {
        this.gasWeightBar.style.background = 'linear-gradient(90deg, #f59e0b, #fbbf24)';
      } else {
        this.gasWeightBar.style.background = 'linear-gradient(90deg, #ef4444, #f87171)';
      }
    }

    // Badge
    if (this.gasWeightBadge) {
      if (leakAlert) {
        this.gasWeightBadge.textContent = '⚠ LEAK!';
        this.gasWeightBadge.style.background = 'rgba(239,68,68,0.25)';
        this.gasWeightBadge.style.color = '#f87171';
      } else if (pct < 20) {
        this.gasWeightBadge.textContent = '⚠ LOW GAS';
        this.gasWeightBadge.style.background = 'rgba(245,158,11,0.25)';
        this.gasWeightBadge.style.color = '#fbbf24';
      } else {
        this.gasWeightBadge.textContent = 'TRACKING';
        this.gasWeightBadge.style.background = 'rgba(167,139,250,0.15)';
        this.gasWeightBadge.style.color = '#a78bfa';
      }
    }

    // Leak banner
    if (this.leakAlertBanner) {
      this.leakAlertBanner.style.display = leakAlert ? 'flex' : 'none';
    }

    // Stove button
    if (this.stoveToggleBtn) {
      this.stoveToggleBtn.textContent = stoveOn ? 'Turn OFF' : 'Turn ON';
      this.stoveToggleBtn.style.background = stoveOn
        ? 'rgba(239,68,68,0.18)' : 'rgba(245,158,11,0.15)';
      this.stoveToggleBtn.style.borderColor = stoveOn
        ? 'rgba(239,68,68,0.45)' : 'rgba(245,158,11,0.35)';
      this.stoveToggleBtn.style.color = stoveOn ? '#f87171' : '#fbbf24';
    }
    if (this.stoveStatusText) {
      this.stoveStatusText.textContent = stoveOn
        ? '🔥 ON — Gas consuming at 0.35 kg/h'
        : 'OFF — Gas not burning';
      this.stoveStatusText.style.color = stoveOn ? '#fbbf24' : 'var(--text-dim)';
    }

    // Update chart
    if (data.history) this.updateWeightChart(data.history);
  }

  // ------------------------------------------------------------------------
  // Gas Weight API Actions
  // ------------------------------------------------------------------------
  async toggleStove() {
    try {
      const res = await fetch('/api/stove/toggle', { method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'Dashboard' }) });
      const d = await res.json();
      // UI update will come via WebSocket weight_update
    } catch (e) { console.error('Stove toggle error:', e); }
  }

  async refillCylinder() {
    if (!confirm('Simulate a cylinder refill? Weight will reset to 15.3 kg.')) return;
    try {
      await fetch('/api/gas/refill', { method: 'POST' });
    } catch (e) { console.error('Refill error:', e); }
  }

  async consumeOneHour() {
    try {
      await fetch('/api/gas/consume?hours=1', { method: 'POST' });
    } catch (e) { console.error('Consume error:', e); }
  }

  async simulateLeak() {
    if (!confirm('Simulate a gas leak (drops weight by 1.2 kg)? This is for testing only.')) return;
    try {
      await fetch('/api/gas/leak_test', { method: 'POST' });
    } catch (e) { console.error('Leak test error:', e); }
  }

  // ------------------------------------------------------------------------
  // Load Fingerprint Profiles into Dropdown (dynamic, from API)
  // ------------------------------------------------------------------------
  async loadFingerprintProfiles() {
    try {
      const res = await fetch('/api/fingerprint/list');
      const data = await res.json();
      const users = data.users || {};
      if (!this.fingerprintUserSelect) return;

      this.fingerprintUserSelect.innerHTML = '';
      const userList = Object.values(users);
      if (userList.length > 0) {
        userList.forEach(u => {
          const opt = document.createElement('option');
          opt.value = u.id;
          opt.textContent = `✅ ${u.name} — ${u.finger || 'Finger'} [${u.role || 'Authorized'}]`;
          this.fingerprintUserSelect.appendChild(opt);
        });
      }

      // Add wrong/unregistered test options
      const wrongOpt = document.createElement('option');
      wrongOpt.value = 'wrong_unregistered_finger';
      wrongOpt.textContent = '❌ Wrong / Unknown Finger [Unregistered]';
      this.fingerprintUserSelect.appendChild(wrongOpt);

      const denyOpt = document.createElement('option');
      denyOpt.value = 'invalid_intruder_xyz';
      denyOpt.textContent = '🚨 Unauthorized Intruder [Access Denied Test]';
      this.fingerprintUserSelect.appendChild(denyOpt);
    } catch (e) {
      console.warn('Could not load fingerprint profiles:', e);
    }
  }

  // ------------------------------------------------------------------------
  // WebSocket Connection
  // ------------------------------------------------------------------------
  connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/client`;

    this.ws = new WebSocket(wsUrl);

    this.ws.onopen = () => {
      console.log('Connected to WebSocket server');
      if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    };

    this.ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this.handleWsMessage(data);
      } catch (err) {
        console.error('Error parsing WS message:', err);
      }
    };

    this.ws.onclose = () => {
      this.reconnectTimer = setTimeout(() => this.connectWebSocket(), 2000);
    };
  }

  handleWsMessage(data) {
    switch (data.type) {
      case 'state_snapshot':
        this.applyStateSnapshot(data);
        break;

      case 'key_press':
        this.onKeyPress(data.key, data.entered_length, data.entered_pin);
        if (data.log) this.appendLog(data.log);
        break;

      case 'pin_result':
        this.onPinResult(data.status, data.message);
        if (data.log) this.appendLog(data.log);
        break;

      case 'pin_clear':
        this.onPinClear();
        if (data.log) this.appendLog(data.log);
        break;

      case 'lock_status':
        this.updateLockUI(data.state, data.angle, data.source);
        if (data.log) this.appendLog(data.log);
        break;

      case 'gas_reading':
        this.updateGasUI(data.gas_level, data.gas_alert, data.threshold, data.buzzer, data.buzzer_muted);
        if (data.log) this.appendLog(data.log);
        break;

      case 'buzzer_mute_changed':
        this.updateBuzzerMuteUI(data.buzzer_muted);
        if (data.log) this.appendLog(data.log);
        break;

      case 'esp32_status':
        this.updateEsp32Badge(data.connected, data.ip);
        if (data.log) this.appendLog(data.log);
        break;

      case 'pin_updated':
        this.masterPin = data.new_pin;
        this.renderMasterPin();
        if (data.log) this.appendLog(data.log);
        break;

      case 'fingerprint_result':
        if (data.log) this.appendLog(data.log);
        // Refresh dropdown after any fingerprint activity
        if (data.status === 'success') this.loadFingerprintProfiles();
        break;

      case 'fingerprint_list_updated':
        // Refresh dropdown when new fingerprints are added/deleted
        this.loadFingerprintProfiles();
        if (data.log) this.appendLog(data.log);
        break;

      case 'weight_update':
        this.updateWeightUI(data);
        if (data.log) this.appendLog(data.log);
        break;

      case 'logs_cleared':
        this.logContainer.innerHTML = '';
        if (data.recent_logs) data.recent_logs.forEach(l => this.appendLog(l));
        break;

      default:
        if (data.log) this.appendLog(data.log);
    }
  }

  applyStateSnapshot(snap) {
    this.updateEsp32Badge(snap.esp32_connected, snap.esp32_ip);
    this.masterPin = snap.current_pin;
    this.renderMasterPin();
    this.updateLockUI(snap.servo_state, snap.servo_angle);
    this.updateGasUI(snap.gas_level, snap.gas_alert, snap.gas_threshold, snap.buzzer_active, snap.buzzer_muted);

    // Gas weight from snapshot
    this.updateWeightUI({
      gas_weight: snap.gas_weight,
      gas_percent: snap.gas_percent,
      days_left: snap.days_left,
      stove_active: snap.stove_active,
      weight_leak_alert: snap.weight_leak_alert,
      history: snap.gas_weight_history
    });

    this.pinBuffer = snap.masked_pin ? '*'.repeat(snap.pin_buffer_len) : '';
    this.renderKeypadLcd();

    if (snap.recent_logs && this.logContainer) {
      this.logContainer.innerHTML = '';
      [...snap.recent_logs].reverse().forEach(entry => this.appendLog(entry));
    }
  }

  // ------------------------------------------------------------------------
  // MQ-2 Gas & Buzzer UI Updates
  // ------------------------------------------------------------------------
  updateGasUI(gasLevel = 0, isAlert = false, threshold = 1400, buzzerActive = false, buzzerMuted = false) {
    if (this.gasLevelVal) this.gasLevelVal.textContent = gasLevel;
    if (this.gasThresholdVal) this.gasThresholdVal.textContent = threshold;

    const dangerActive = isAlert || (gasLevel >= threshold);
    this.isGasAlert = dangerActive;

    // Calculate percentage fill (0 to 4095 ADC)
    const pct = Math.min(Math.max((gasLevel / 4095) * 100, 4), 100);
    if (this.gasBarFill) {
      this.gasBarFill.style.width = `${pct}%`;
    }

    if (dangerActive) {
      // Danger Alert State: Immediately force Lock visual if not already locked
      if (this.servoStatusText && this.servoStatusText.textContent !== 'LOCKED') {
        this.updateLockUI('LOCKED', 0, 'Auto Gas Shutoff');
      }

      if (this.gasBarTrack) this.gasBarTrack.classList.add('gas-bar-danger');
      if (this.gasStatusBadge) {
        this.gasStatusBadge.textContent = 'DANGER: GAS DETECTED!';
        this.gasStatusBadge.style.background = 'rgba(239, 68, 68, 0.25)';
        this.gasStatusBadge.style.color = '#f87171';
      }
      if (this.buzzerBanner) {
        this.buzzerBanner.className = 'buzzer-alert-banner buzzer-banner-danger';
        if (this.buzzerIcon) this.buzzerIcon.textContent = '🚨';
        if (this.buzzerText) this.buzzerText.textContent = `ALARM SOUNDING: Gas Level ${gasLevel} >= ${threshold} ADC! Servo Motor Turned OFF`;
        if (this.buzzerStatePill) {
          this.buzzerStatePill.textContent = buzzerMuted ? 'MUTED' : 'ALARM ACTIVE';
          this.buzzerStatePill.style.background = buzzerMuted ? 'rgba(245, 158, 11, 0.4)' : '#ef4444';
          this.buzzerStatePill.style.color = '#ffffff';
        }
      }
      window.soundFx.playGasAlarm();
    } else {
      // Safe Normal State
      if (this.gasBarTrack) this.gasBarTrack.classList.remove('gas-bar-danger');
      if (this.gasStatusBadge) {
        this.gasStatusBadge.textContent = 'NORMAL - SAFE';
        this.gasStatusBadge.style.background = 'rgba(16, 185, 129, 0.15)';
        this.gasStatusBadge.style.color = '#34d399';
      }
      if (this.buzzerBanner) {
        this.buzzerBanner.className = 'buzzer-alert-banner buzzer-banner-safe';
        if (this.buzzerIcon) this.buzzerIcon.textContent = '🔔';
        if (this.buzzerText) this.buzzerText.textContent = buzzerMuted ? 'Buzzer Muted' : 'Buzzer Status: SILENT (Air Safe)';
        if (this.buzzerStatePill) {
          this.buzzerStatePill.textContent = buzzerMuted ? 'MUTED' : 'OFF';
          this.buzzerStatePill.style.background = 'rgba(255,255,255,0.08)';
          this.buzzerStatePill.style.color = 'var(--text-muted)';
        }
      }
    }
  }

  updateBuzzerMuteUI(isMuted) {
    if (this.muteBuzzerBtn) {
      this.muteBuzzerBtn.textContent = isMuted ? '🔔 Unmute Buzzer' : '🔕 Toggle Mute';
    }
  }

  async testBuzzer() {
    try {
      await fetch('/api/buzzer/test', { method: 'POST' });
      window.soundFx.playBeep(950, 0.25, 'square');
    } catch (e) {
      console.error('Buzzer test failed:', e);
    }
  }

  async toggleBuzzerMute() {
    try {
      const res = await fetch('/api/buzzer/mute', { method: 'POST' });
      const data = await res.json();
      this.updateBuzzerMuteUI(data.buzzer_muted);
    } catch (e) {
      console.error('Mute toggle error:', e);
    }
  }

  // ------------------------------------------------------------------------
  // Keypad Live Display
  // ------------------------------------------------------------------------
  onKeyPress(key, length, enteredPin) {
    this.flashVirtualKey(key);
    window.soundFx.playKeyPress(key);

    if (enteredPin !== undefined) {
      this.pinBuffer = enteredPin;
    } else {
      if (key !== '#' && key !== '*' && key !== 'D') {
        if (this.pinBuffer.length < 4) this.pinBuffer += key;
      }
    }

    if (this.lastKeyBadge) this.lastKeyBadge.textContent = key;
    if (this.pinStatusLabel) {
      this.pinStatusLabel.textContent = `Entering PIN (${this.pinBuffer.length}/4)...`;
      this.pinStatusLabel.style.color = '#38bdf8';
    }

    this.renderKeypadLcd();
  }

  flashVirtualKey(key) {
    const btn = document.querySelector(`.key-btn[data-key="${key}"]`);
    if (btn) {
      btn.classList.add('active-flash');
      setTimeout(() => btn.classList.remove('active-flash'), 220);
    }
  }

  renderKeypadLcd() {
    if (!this.keypadLcd) return;
    const len = this.pinBuffer.length;
    let dots = '';
    for (let i = 0; i < 4; i++) {
      dots += i < len ? '● ' : '○ ';
    }
    this.keypadLcd.textContent = dots.trim();
  }

  onPinResult(status, message) {
    if (status === 'success') {
      window.soundFx.playSuccess();
      if (this.pinStatusLabel) {
        this.pinStatusLabel.textContent = '✓ Correct PIN - Unlocked!';
        this.pinStatusLabel.style.color = '#34d399';
      }
      if (this.keypadLcd) {
        this.keypadLcd.textContent = 'OPEN';
        this.keypadLcd.style.color = '#34d399';
      }
    } else {
      window.soundFx.playError();
      if (this.pinStatusLabel) {
        this.pinStatusLabel.textContent = '✗ Wrong PIN!';
        this.pinStatusLabel.style.color = '#f87171';
      }
      if (this.keypadLcd) {
        this.keypadLcd.textContent = 'ERR';
        this.keypadLcd.style.color = '#f87171';
      }
    }

    setTimeout(() => {
      this.pinBuffer = '';
      if (this.keypadLcd) {
        this.keypadLcd.style.color = 'var(--primary)';
        this.renderKeypadLcd();
      }
      if (this.pinStatusLabel) {
        this.pinStatusLabel.textContent = 'Ready for input';
        this.pinStatusLabel.style.color = 'var(--text-muted)';
      }
    }, 1500);
  }

  onPinClear() {
    this.pinBuffer = '';
    window.soundFx.playBeep(400, 0.08, 'square');
    if (this.pinStatusLabel) {
      this.pinStatusLabel.textContent = 'PIN buffer cleared';
      this.pinStatusLabel.style.color = 'var(--text-muted)';
    }
    this.renderKeypadLcd();
  }

  // ------------------------------------------------------------------------
  // Lock & Servo UI updates (PERSISTENT: Stays until explicitly toggled)
  // ------------------------------------------------------------------------
  updateLockUI(state, angle = 0, source = '') {
    const isUnlocked = state === 'UNLOCKED';

    if (this.lockVisual) {
      this.lockVisual.className = `lock-visual-container ${isUnlocked ? 'lock-visual-unlocked' : 'lock-visual-locked'}`;
    }

    if (this.lockIcon) {
      if (isUnlocked) {
        this.lockIcon.innerHTML = `
          <path d="M7 11V7a5 5 0 0 1 9.9-1"></path>
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" fill="currentColor"></rect>
        `;
      } else {
        this.lockIcon.innerHTML = `
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" fill="currentColor"></rect>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
        `;
      }
    }

    if (this.servoAngleText) {
      this.servoAngleText.textContent = `${angle}°`;
    }

    if (this.servoStatusText) {
      this.servoStatusText.textContent = isUnlocked ? 'UNLOCKED' : 'LOCKED';
      this.servoStatusText.className = `servo-status-text ${isUnlocked ? 'status-unlocked-text' : 'status-locked-text'}`;
    }

    if (this.servoPersistenceNote) {
      if (isUnlocked) {
        this.servoPersistenceNote.textContent = '🔓 Door is UNLOCKED (90°). Stays open until you click Lock.';
        this.servoPersistenceNote.style.color = '#34d399';
      } else {
        this.servoPersistenceNote.textContent = '🔒 Door is LOCKED (0°). Secure.';
        this.servoPersistenceNote.style.color = 'var(--text-muted)';
      }
    }

    // Highlight active control button
    if (this.remoteUnlockBtn) {
      if (isUnlocked) {
        this.remoteUnlockBtn.classList.add('active-unlocked');
      } else {
        this.remoteUnlockBtn.classList.remove('active-unlocked');
      }
    }

    if (this.emergencyLockBtn) {
      if (!isUnlocked) {
        this.emergencyLockBtn.classList.add('active-locked');
      } else {
        this.emergencyLockBtn.classList.remove('active-locked');
      }
    }
  }

  // ------------------------------------------------------------------------
  // Actions
  // ------------------------------------------------------------------------
  async remoteUnlock() {
    if (this.isGasAlert) {
      alert("🚨 CANNOT UNLOCK: Gas leak detected! Servo shutoff is enforced until gas is cleared.");
      return;
    }
    try {
      const res = await fetch('/api/servo/unlock', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'Dashboard Button' })
      });
      if (!res.ok) {
        const err = await res.json();
        alert(err.detail || 'Unlock failed');
      }
    } catch (e) {
      console.error('Remote unlock error:', e);
    }
  }

  async emergencyLock() {
    try {
      await fetch('/api/servo/lock', { method: 'POST' });
    } catch (e) {
      console.error('Lock error:', e);
    }
  }

  async handleVirtualKeyPress(key) {
    try {
      await fetch('/api/keypad/press', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key: key })
      });
    } catch (e) {
      console.error('Failed to simulate key press:', e);
    }
  }

  updateEsp32Badge(connected, ip = '') {
    if (!this.esp32Badge || !this.esp32BadgeText) return;
    if (connected) {
      this.esp32Badge.className = 'badge badge-connected';
      this.esp32BadgeText.textContent = `ESP32 ONLINE ${ip ? '(' + ip + ')' : ''}`;
    } else {
      this.esp32Badge.className = 'badge badge-disconnected';
      this.esp32BadgeText.textContent = 'ESP32 OFFLINE';
    }
  }

  renderMasterPin() {
    if (!this.masterPinDisplay) return;
    if (this.revealPin) {
      this.masterPinDisplay.textContent = this.masterPin || '1234';
      if (this.togglePinRevealBtn) this.togglePinRevealBtn.textContent = 'Hide';
    } else {
      this.masterPinDisplay.textContent = '••••';
      if (this.togglePinRevealBtn) this.togglePinRevealBtn.textContent = 'Show';
    }
  }

  async submitPinUpdate() {
    const newPin = this.newPinInput.value.trim();
    if (!newPin || newPin.length < 4) {
      alert('PIN must be at least 4 digits!');
      return;
    }

    try {
      const res = await fetch('/api/pin/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_pin: newPin })
      });
      const data = await res.json();
      if (res.ok) {
        alert(`Master PIN successfully updated to: ${data.new_pin}`);
        this.newPinInput.value = '';
      }
    } catch (e) {
      alert('Error updating PIN');
    }
  }

  appendLog(entry) {
    if (!this.logContainer || !entry) return;

    const row = document.createElement('div');
    row.className = 'log-entry';

    const statusBadgeClass = {
      'success': 'log-badge-success',
      'error': 'log-badge-error',
      'warning': 'log-badge-warning',
      'info': 'log-badge-info'
    }[entry.status] || 'log-badge-info';

    row.innerHTML = `
      <span class="log-time">${entry.timestamp || ''}</span>
      <span class="log-badge ${statusBadgeClass}">${entry.type || 'INFO'}</span>
      <span class="log-msg">${entry.message || ''}</span>
      <span class="log-source">${entry.source || ''}</span>
    `;

    this.logContainer.prepend(row);

    while (this.logContainer.children.length > 80) {
      this.logContainer.removeChild(this.logContainer.lastChild);
    }
  }

  async clearLogs() {
    try {
      await fetch('/api/logs', { method: 'DELETE' });
    } catch (e) {}
  }

  exportCsv() {
    // Download the Excel-ready CSV from the API
    window.location.href = '/api/logs/export-csv';
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.app = new DashboardApp();
});
