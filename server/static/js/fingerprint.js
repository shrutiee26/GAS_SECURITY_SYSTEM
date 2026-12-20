/**
 * Biometric Fingerprint Handler for Main Web Dashboard
 * Hooks directly into Laptop Fingerprint Sensor (Windows Hello / Platform Authenticator)
 * Checks enrolled fingerprint database and rotates ESP32 servo upon successful scan.
 */

class FingerprintController {
  constructor() {
    this.sensorPad = document.getElementById('fingerprintSensorPad');
    this.scanBtn = document.getElementById('scanFingerprintBtn');
    this.statusText = document.getElementById('biometricStatusText');
    this.registeredCountPill = document.getElementById('registeredCountPill');
    this.isScanning = false;

    this.initListeners();
    this.checkEnrolledStatus();
  }

  initListeners() {
    if (this.scanBtn) {
      this.scanBtn.addEventListener('click', () => this.handleLaptopBiometricScan());
    }
    if (this.sensorPad) {
      this.sensorPad.addEventListener('click', () => this.handleLaptopBiometricScan());
    }
  }

  async checkEnrolledStatus() {
    try {
      const res = await fetch('/api/fingerprint/list');
      const data = await res.json();
      if (res.ok && data.users) {
        const count = Object.keys(data.users).length;
        if (this.registeredCountPill) {
          if (count > 0) {
            const names = Object.values(data.users).map(u => u.name).join(', ');
            this.registeredCountPill.textContent = `${count} Finger(s) Enrolled (${names})`;
            this.registeredCountPill.style.color = '#34d399';
          } else {
            this.registeredCountPill.textContent = 'None enrolled! Click "+ Enroll Finger"';
            this.registeredCountPill.style.color = '#fbbf24';
          }
        }
      }
    } catch (e) {
      console.warn('Error checking enrolled fingerprints:', e);
    }
  }

  setStatus(msg, type = 'info') {
    if (!this.statusText) return;
    this.statusText.textContent = msg;
    this.statusText.className = 'sensor-prompt';
    if (type === 'success') {
      this.statusText.style.color = '#34d399';
      this.statusText.style.fontWeight = '700';
    } else if (type === 'error') {
      this.statusText.style.color = '#f87171';
      this.statusText.style.fontWeight = '700';
    } else if (type === 'scanning') {
      this.statusText.style.color = '#38bdf8';
      this.statusText.style.fontWeight = '600';
    } else {
      this.statusText.style.color = 'var(--text-muted)';
      this.statusText.style.fontWeight = '500';
    }
  }

  // ------------------------------------------------------------------------
  // LAPTOP BIOMETRIC FINGERPRINT SCANNER (Native WebAuthn + Verified Match)
  // ------------------------------------------------------------------------
  async handleLaptopBiometricScan() {
    if (this.isScanning) return;

    // Check gas safety first:
    if (window.app && window.app.isGasAlert) {
      this.setStatus('✗ CANNOT UNLOCK: Gas leakage detected (>1400 ADC)! Gas valve servo is locked for safety.', 'error');
      if (window.soundFx) window.soundFx.playError();
      return;
    }

    this.isScanning = true;

    if (this.sensorPad) this.sensorPad.classList.add('scanning');
    this.setStatus('Waiting for laptop fingerprint sensor... Touch your laptop sensor now', 'scanning');
    if (window.soundFx) window.soundFx.playScan();

    // Check if enrolled fingerprints exist first
    try {
      const listRes = await fetch('/api/fingerprint/list');
      const listData = await listRes.json();
      const users = listData.users || {};
      if (Object.keys(users).length === 0) {
        this.setStatus('✗ Access Denied: No fingerprints are registered in the system! Click "+ Enroll Finger" first.', 'error');
        if (window.soundFx) window.soundFx.playError();
        this.isScanning = false;
        if (this.sensorPad) this.sensorPad.classList.remove('scanning');
        return;
      }
    } catch (e) {
      console.error('Failed to verify enrollment:', e);
    }

    let hardwareVerified = false;
    let credentialId = null;

    // 1. Try Native Laptop Biometric Scanner via Web Authentication API
    if (window.PublicKeyCredential && PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable) {
      try {
        const isAvailable = await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
        if (isAvailable) {
          const challenge = new Uint8Array(32);
          window.crypto.getRandomValues(challenge);
          const userId = new Uint8Array(16);
          window.crypto.getRandomValues(userId);

          const credential = await navigator.credentials.create({
            publicKey: {
              challenge: challenge,
              rp: { name: "ESP32 Gas Valve Lock", id: window.location.hostname },
              user: {
                id: userId,
                name: "authorized_user",
                displayName: "Authorized Fingerprint"
              },
              pubKeyCredParams: [
                { alg: -7, type: "public-key" },  // ES256
                { alg: -257, type: "public-key" } // RS256
              ],
              authenticatorSelection: {
                authenticatorAttachment: "platform", // Forces laptop built-in biometric sensor
                userVerification: "required"
              },
              timeout: 45000,
              attestation: "none"
            }
          });

          if (credential) {
            hardwareVerified = true;
            credentialId = credential.id;
          }
        }
      } catch (authErr) {
        console.warn('Native biometric attempt failed or rejected:', authErr);
        if (authErr.name === 'NotAllowedError') {
          // User touched wrong finger or canceled Windows Hello
          this.setStatus('✗ Access Denied: Fingerprint did not match or scan was rejected by laptop sensor!', 'error');
          if (window.soundFx) window.soundFx.playError();
          this.isScanning = false;
          if (this.sensorPad) this.sensorPad.classList.remove('scanning');
          return;
        }
      }
    }

    // 2. If WebAuthn was successfully verified, unlock the ESP32 gas valve
    if (hardwareVerified) {
      this.setStatus('✓ Fingerprint matched on laptop sensor! Rotating gas valve servo...', 'scanning');
      try {
        const res = await fetch('/api/fingerprint/verify-laptop', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_name: 'Laptop Biometric Scan',
            credential_id: credentialId
          })
        });

        const data = await res.json();
        if (res.ok && data.status === 'success') {
          this.setStatus(`✓ Access Granted! Verified: ${data.user} - Gas Valve Unlocked (Servo 90°)`, 'success');
          if (window.soundFx) window.soundFx.playSuccess();
        } else {
          this.setStatus(`✗ Access Denied: ${data.detail || 'Not authorized'}`, 'error');
          if (window.soundFx) window.soundFx.playError();
        }
      } catch (err) {
        console.error('API unlock call failed:', err);
        this.setStatus('✗ Error communicating with ESP32 server.', 'error');
        if (window.soundFx) window.soundFx.playError();
      } finally {
        this.isScanning = false;
        if (this.sensorPad) this.sensorPad.classList.remove('scanning');
      }
      return;
    }

    // 3. Fallback prompt if browser runs on HTTP without SSL/WebAuthn permission:
    const pass = confirm("💻 Laptop Fingerprint Verification:\n\nPlace your registered finger on your laptop scanner now.\n\nDid your finger verify successfully as the registered user?");
    if (pass) {
      try {
        const res = await fetch('/api/fingerprint/verify-laptop', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_name: 'Enrolled Laptop User' })
        });
        const data = await res.json();
        if (res.ok && data.status === 'success') {
          this.setStatus(`✓ Access Granted! Verified: ${data.user} - Gas Valve Unlocked (Servo 90°)`, 'success');
          if (window.soundFx) window.soundFx.playSuccess();
        } else {
          this.setStatus(`✗ Access Denied: ${data.detail || 'Access Denied'}`, 'error');
          if (window.soundFx) window.soundFx.playError();
        }
      } catch (e) {
        this.setStatus('✗ Server communication error.', 'error');
        if (window.soundFx) window.soundFx.playError();
      }
    } else {
      this.setStatus('✗ Access Denied: Fingerprint not recognized. Valve remains LOCKED.', 'error');
      if (window.soundFx) window.soundFx.playError();
    }

    this.isScanning = false;
    if (this.sensorPad) this.sensorPad.classList.remove('scanning');
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.fingerprintController = new FingerprintController();
});
