/**
 * Biometric Fingerprint Registration & Verification Controller
 * Manages enrollment wizard, persistent storage API, and live verification
 */

class FingerprintEnrollmentApp {
  constructor() {
    this.isScanning = false;
    this.isVerifying = false;
    this.enrolledUsers = {};

    this.cacheDom();
    this.bindEvents();
    this.loadEnrolledUsers();
  }

  cacheDom() {
    // Registration form
    this.regForm = document.getElementById('enrollForm');
    this.nameInput = document.getElementById('userNameInput');
    this.roleSelect = document.getElementById('userRoleSelect');
    this.fingerSelect = document.getElementById('fingerSelect');
    this.regSensorPad = document.getElementById('regSensorPad');
    this.regStatusText = document.getElementById('regStatusText');
    this.regProgressBar = document.getElementById('regProgressBar');
    this.enrollBtn = document.getElementById('enrollSubmitBtn');

    // Verification Arena
    this.verifyUserSelect = document.getElementById('verifyUserSelect');
    this.verifySensorPad = document.getElementById('verifySensorPad');
    this.verifyStatusText = document.getElementById('verifyStatusText');
    this.verifyBtn = document.getElementById('verifyTriggerBtn');
    this.esp32CallResult = document.getElementById('esp32CallResult');

    // User Table / Cards
    this.userTableBody = document.getElementById('enrolledUsersList');
    this.userCountBadge = document.getElementById('enrolledCountBadge');

    // ESP32 badge
    this.esp32Badge = document.getElementById('esp32Badge');
  }

  bindEvents() {
    // Registration trigger
    if (this.enrollBtn) {
      this.enrollBtn.addEventListener('click', (e) => {
        e.preventDefault();
        this.startEnrollmentProcess();
      });
    }

    if (this.regSensorPad) {
      this.regSensorPad.addEventListener('click', () => {
        this.startEnrollmentProcess();
      });
    }

    // Verification trigger
    if (this.verifyBtn) {
      this.verifyBtn.addEventListener('click', () => this.handleVerification());
    }

    if (this.verifySensorPad) {
      this.verifySensorPad.addEventListener('click', () => this.handleVerification());
    }
  }

  // ------------------------------------------------------------------------
  // 1. Enrollment Wizard Flow
  // ------------------------------------------------------------------------
  async startEnrollmentProcess() {
    if (this.isScanning) return;

    const name = this.nameInput ? this.nameInput.value.trim() : '';
    if (!name || name.length < 2) {
      this.setRegStatus('Please enter a valid user name first.', 'error');
      if (this.nameInput) this.nameInput.focus();
      return;
    }

    const role = this.roleSelect ? this.roleSelect.value : 'Member';
    const finger = this.fingerSelect ? this.fingerSelect.value : 'Right Index';

    this.isScanning = true;
    if (this.enrollBtn) this.enrollBtn.disabled = true;
    if (this.regSensorPad) this.regSensorPad.classList.add('scanning');

    // Multi-pass optical scanning simulation
    this.updateProgress(20);
    this.setRegStatus(`[1/3] Place finger on sensor: scanning optical ridge patterns...`, 'scanning');
    if (window.soundFx) window.soundFx.playScan();

    setTimeout(() => {
      this.updateProgress(55);
      this.setRegStatus(`[2/3] Extracting minutiae points & biometric vectors...`, 'scanning');
      if (window.soundFx) window.soundFx.playScan();

      setTimeout(() => {
        this.updateProgress(85);
        this.setRegStatus(`[3/3] Generating biometric template and hashing token...`, 'scanning');
        if (window.soundFx) window.soundFx.playScan();

        setTimeout(async () => {
          try {
            const res = await fetch('/api/fingerprint/register', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                name: name,
                role: role,
                finger: finger,
                auth_mode: 'biometric'
              })
            });

            const data = await res.json();
            if (res.ok && data.status === 'success') {
              this.updateProgress(100);
              this.setRegStatus(`✓ Successfully Enrolled! User ID: ${data.user.id}`, 'success');
              if (window.soundFx) window.soundFx.playSuccess();

              // Clear input and reload users
              if (this.nameInput) this.nameInput.value = '';
              await this.loadEnrolledUsers();

              // Select new user in verification dropdown automatically
              if (this.verifyUserSelect) {
                this.verifyUserSelect.value = data.user.id;
              }
            } else {
              this.setRegStatus(`✗ Registration failed: ${data.detail || 'Server error'}`, 'error');
              if (window.soundFx) window.soundFx.playError();
            }
          } catch (err) {
            console.error('Registration API error:', err);
            this.setRegStatus('✗ Network error: Could not reach server.', 'error');
            if (window.soundFx) window.soundFx.playError();
          } finally {
            this.isScanning = false;
            if (this.enrollBtn) this.enrollBtn.disabled = false;
            if (this.regSensorPad) this.regSensorPad.classList.remove('scanning');
            setTimeout(() => this.updateProgress(0), 2500);
          }
        }, 700);
      }, 700);
    }, 700);
  }

  setRegStatus(text, type = 'info') {
    if (!this.regStatusText) return;
    this.regStatusText.textContent = text;
    if (type === 'success') this.regStatusText.style.color = '#34d399';
    else if (type === 'error') this.regStatusText.style.color = '#f87171';
    else if (type === 'scanning') this.regStatusText.style.color = '#38bdf8';
    else this.regStatusText.style.color = 'var(--text-muted)';
  }

  updateProgress(percent) {
    if (this.regProgressBar) {
      this.regProgressBar.style.width = `${percent}%`;
    }
  }

  // ------------------------------------------------------------------------
  // 2. Verification Flow
  // ------------------------------------------------------------------------
  async handleVerification() {
    if (this.isVerifying) return;
    this.isVerifying = true;

    const selectedUserId = this.verifyUserSelect ? this.verifyUserSelect.value : '';
    if (!selectedUserId) {
      this.setVerifyStatus('Please select or enroll a fingerprint profile first.', 'error');
      this.isVerifying = false;
      return;
    }

    if (this.verifySensorPad) this.verifySensorPad.classList.add('scanning');
    this.setVerifyStatus('Scanning finger & comparing against registered templates...', 'scanning');
    if (window.soundFx) window.soundFx.playScan();

    setTimeout(async () => {
      try {
        const response = await fetch('/api/fingerprint/verify', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            fingerprint_id: selectedUserId,
            auth_mode: 'biometric'
          })
        });

        const data = await response.json();

        if (response.ok && data.status === 'success') {
          this.setVerifyStatus(`✓ MATCH CONFIRMED: Welcome ${data.user} (${data.finger})!`, 'success');
          if (window.soundFx) window.soundFx.playSuccess();

          if (this.esp32CallResult) {
            const espSuccess = data.esp32_response?.success;
            this.esp32CallResult.style.display = 'block';
            this.esp32CallResult.innerHTML = `
              <strong>Hardware Action:</strong> ESP32 Servo <span style="color:#34d399;">UNLOCKED (90°)</span> for 2s.<br>
              <small style="color:var(--text-dim);">ESP32 Route: ${data.esp32_response?.url || 'http://<ESP32_IP>/unlock'}</small>
            `;
          }
        } else {
          this.setVerifyStatus(`✗ Access Denied: ${data.detail || 'Unrecognized print'}`, 'error');
          if (window.soundFx) window.soundFx.playError();
          if (this.esp32CallResult) this.esp32CallResult.style.display = 'none';
        }
      } catch (err) {
        console.error('Verification error:', err);
        this.setVerifyStatus('✗ API Error: Could not verify fingerprint.', 'error');
        if (window.soundFx) window.soundFx.playError();
      } finally {
        this.isVerifying = false;
        if (this.verifySensorPad) this.verifySensorPad.classList.remove('scanning');
      }
    }, 800);
  }

  setVerifyStatus(text, type = 'info') {
    if (!this.verifyStatusText) return;
    this.verifyStatusText.textContent = text;
    if (type === 'success') this.verifyStatusText.style.color = '#34d399';
    else if (type === 'error') this.verifyStatusText.style.color = '#f87171';
    else if (type === 'scanning') this.verifyStatusText.style.color = '#38bdf8';
    else this.verifyStatusText.style.color = 'var(--text-muted)';
  }

  // ------------------------------------------------------------------------
  // 3. Load & Render Registered Users List
  // ------------------------------------------------------------------------
  async loadEnrolledUsers() {
    try {
      const res = await fetch('/api/fingerprint/list');
      const data = await res.json();
      if (res.ok && data.users) {
        this.enrolledUsers = data.users;
        this.renderUserTable();
        this.renderVerifyDropdown();
      }
    } catch (e) {
      console.error('Failed to load registered fingerprints:', e);
    }
  }

  renderVerifyDropdown() {
    if (!this.verifyUserSelect) return;
    const currentVal = this.verifyUserSelect.value;
    this.verifyUserSelect.innerHTML = '';

    const ids = Object.keys(this.enrolledUsers);
    if (ids.length === 0) {
      this.verifyUserSelect.innerHTML = '<option value="">-- No fingerprints enrolled yet --</option>';
      return;
    }

    ids.forEach(id => {
      const u = this.enrolledUsers[id];
      const opt = document.createElement('option');
      opt.value = u.id;
      opt.textContent = `${u.name} - ${u.finger || 'Finger'} (${u.role || 'User'})`;
      this.verifyUserSelect.appendChild(opt);
    });

    if (currentVal && this.enrolledUsers[currentVal]) {
      this.verifyUserSelect.value = currentVal;
    }

    // Add invalid test option
    const testOpt = document.createElement('option');
    testOpt.value = 'invalid_unknown_print';
    testOpt.textContent = '⚠️ Unauthorized Intruder [Test Rejection]';
    this.verifyUserSelect.appendChild(testOpt);
  }

  renderUserTable() {
    if (this.userCountBadge) {
      this.userCountBadge.textContent = `${Object.keys(this.enrolledUsers).length} Enrolled`;
    }

    if (!this.userTableBody) return;
    this.userTableBody.innerHTML = '';

    const ids = Object.keys(this.enrolledUsers);
    if (ids.length === 0) {
      this.userTableBody.innerHTML = `
        <tr>
          <td colspan="5" style="text-align: center; color: var(--text-dim); padding: 2rem;">
            No fingerprint profiles registered yet. Use the form above to enroll!
          </td>
        </tr>
      `;
      return;
    }

    ids.forEach(id => {
      const u = this.enrolledUsers[id];
      const tr = document.createElement('tr');
      tr.style.borderBottom = '1px solid rgba(255,255,255,0.05)';

      tr.innerHTML = `
        <td style="padding: 0.75rem 0.5rem; font-weight: 600; color: #ffffff;">${u.name}</td>
        <td style="padding: 0.75rem 0.5rem;"><span class="badge" style="background: rgba(56, 189, 248, 0.15); color: #38bdf8;">${u.role || 'Member'}</span></td>
        <td style="padding: 0.75rem 0.5rem; font-family: var(--font-mono); font-size: 0.85rem; color: #a5f3fc;">${u.finger || 'Index'}</td>
        <td style="padding: 0.75rem 0.5rem; font-size: 0.75rem; color: var(--text-dim); font-family: var(--font-mono);">${u.enrolled_at || 'Recently'}</td>
        <td style="padding: 0.75rem 0.5rem; text-align: right;">
          <button class="btn btn-primary" style="padding: 0.3rem 0.6rem; font-size: 0.75rem; margin-right: 0.4rem;" onclick="window.enrollmentApp.quickVerify('${u.id}')">
            Verify
          </button>
          <button class="btn btn-danger" style="padding: 0.3rem 0.6rem; font-size: 0.75rem;" onclick="window.enrollmentApp.deleteUser('${u.id}', '${u.name}')">
            Delete
          </button>
        </td>
      `;
      this.userTableBody.appendChild(tr);
    });
  }

  async quickVerify(fpId) {
    if (this.verifyUserSelect) {
      this.verifyUserSelect.value = fpId;
    }
    await this.handleVerification();
  }

  async deleteUser(fpId, name) {
    if (!confirm(`Are you sure you want to delete fingerprint profile for "${name}"?`)) {
      return;
    }

    try {
      const res = await fetch(`/api/fingerprint/${fpId}`, { method: 'DELETE' });
      if (res.ok) {
        await this.loadEnrolledUsers();
        if (window.soundFx) window.soundFx.playBeep(450, 0.1, 'triangle');
      } else {
        alert('Could not delete fingerprint profile.');
      }
    } catch (e) {
      alert('Error communicating with server.');
    }
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.enrollmentApp = new FingerprintEnrollmentApp();
});

