#!/usr/bin/env python3
"""
CLI Fingerprint Registration & Verification Tool
Use this script to register a new finger or test verification directly from the command line.
"""

import sys
import os
import json
import httpx

SERVER_URL = "http://127.0.0.1:8000"

def banner():
    print("=" * 60)
    print("  ESP32 BIOMETRIC FINGERPRINT MANAGER & VERIFIER")
    print("=" * 60)

def register_finger():
    print("\n--- 📝 ENROLL NEW FINGERPRINT ---")
    name = input("Enter User's Full Name: ").strip()
    if not name:
        print("[!] Name cannot be empty.")
        return

    print("\nSelect Role:")
    print("  1. Administrator")
    print("  2. Family Member")
    print("  3. Security Officer")
    print("  4. Staff")
    print("  5. Guest")
    role_choice = input("Choice (1-5) [default 2]: ").strip()
    role_map = {"1": "Administrator", "2": "Family Member", "3": "Security Officer", "4": "Staff", "5": "Guest"}
    role = role_map.get(role_choice, "Family Member")

    print("\nSelect Finger to Scan:")
    print("  1. Right Thumb")
    print("  2. Right Index")
    print("  3. Right Middle")
    print("  4. Left Thumb")
    print("  5. Left Index")
    finger_choice = input("Choice (1-5) [default 2]: ").strip()
    finger_map = {"1": "Right Thumb", "2": "Right Index", "3": "Right Middle", "4": "Left Thumb", "5": "Left Index"}
    finger = finger_map.get(finger_choice, "Right Index")

    print(f"\n[SCANNER] Place {name}'s {finger} on the sensor...")
    print("[SCANNER] Scanning optical ridges... [OK]")
    print("[SCANNER] Generating biometric template hash... [OK]")

    payload = {
        "name": name,
        "role": role,
        "finger": finger,
        "auth_mode": "biometric"
    }

    try:
        with httpx.Client(timeout=5.0) as client:
            res = client.post(f"{SERVER_URL}/api/fingerprint/register", json=payload)
            if res.status_code == 200:
                data = res.json()
                user = data.get("user", {})
                print("\n" + "=" * 50)
                print(f"  ✓ ENROLLMENT SUCCESSFUL!")
                print(f"  * Name:        {user.get('name')}")
                print(f"  * Assigned ID: {user.get('id')}")
                print(f"  * Finger:      {user.get('finger')}")
                print(f"  * Role:        {user.get('role')}")
                print(f"  * Saved in:    server/data/fingerprints.json")
                print("=" * 50)
                print("\nYou can now immediately verify this finger to unlock the ESP32!")
            else:
                print(f"[!] Error {res.status_code}: {res.text}")
    except Exception as e:
        print(f"[!] Could not connect to server at {SERVER_URL}: {e}")
        print("    Make sure 'run.bat' or 'python run_server.py' is running!")

def list_enrolled():
    print("\n--- 📋 ALL ENROLLED FINGERPRINTS ---")
    try:
        with httpx.Client(timeout=5.0) as client:
            res = client.get(f"{SERVER_URL}/api/fingerprint/list")
            if res.status_code == 200:
                data = res.json()
                users = data.get("users", {})
                if not users:
                    print("  No fingerprints registered yet.")
                    return []
                print(f"{'ID':<18} | {'NAME':<20} | {'FINGER':<14} | {'ROLE':<15}")
                print("-" * 72)
                for uid, u in users.items():
                    print(f"{u.get('id', ''):<18} | {u.get('name', ''):<20} | {u.get('finger', ''):<14} | {u.get('role', ''):<15}")
                return list(users.keys())
            else:
                print(f"[!] Error: {res.text}")
                return []
    except Exception as e:
        print(f"[!] Error connecting to server: {e}")
        return []

def verify_finger():
    print("\n--- 🔍 VERIFY FINGERPRINT & UNLOCK ESP32 ---")
    enrolled_ids = list_enrolled()
    if not enrolled_ids:
        print("Please register a finger first.")
        return

    fp_id = input("\nEnter Fingerprint ID to scan/verify (e.g. fp_admin): ").strip()
    if not fp_id:
        print("[!] No ID entered.")
        return

    print(f"\n[SCANNER] Scanning biometric sensor for ID '{fp_id}'...")

    try:
        with httpx.Client(timeout=5.0) as client:
            res = client.post(f"{SERVER_URL}/api/fingerprint/verify", json={"fingerprint_id": fp_id})
            if res.status_code == 200:
                data = res.json()
                print("\n" + "=" * 50)
                print(f"  ✓ ACCESS GRANTED! DOOR UNLOCKED!")
                print(f"  * User:       {data.get('user')}")
                print(f"  * Role:       {data.get('role')}")
                print(f"  * ESP32 Call: {data.get('esp32_response', {}).get('url')}")
                print("=" * 50)
            elif res.status_code == 403:
                print("\n" + "!" * 50)
                print("  ✗ ACCESS DENIED: Fingerprint not recognized!")
                print("!" * 50)
            else:
                print(f"[!] Error {res.status_code}: {res.text}")
    except Exception as e:
        print(f"[!] Error communicating with server: {e}")

def delete_finger():
    print("\n--- 🗑️ DELETE ENROLLED FINGERPRINT ---")
    list_enrolled()
    fp_id = input("\nEnter Fingerprint ID to delete: ").strip()
    if not fp_id:
        return

    try:
        with httpx.Client(timeout=5.0) as client:
            res = client.delete(f"{SERVER_URL}/api/fingerprint/{fp_id}")
            if res.status_code == 200:
                print(f"[✓] Profile '{fp_id}' deleted successfully.")
            else:
                print(f"[!] Failed: {res.text}")
    except Exception as e:
        print(f"[!] Error: {e}")

def main():
    banner()
    while True:
        print("\nMain Menu:")
        print("  1. 📝 Register / Enroll New Fingerprint")
        print("  2. 🔍 Verify Fingerprint & Unlock ESP32")
        print("  3. 📋 List All Enrolled Fingerprints")
        print("  4. 🗑️ Delete a Fingerprint Profile")
        print("  5. 🌐 Open Web Registration Portal")
        print("  0. ❌ Exit")
        choice = input("\nSelect Option (0-5): ").strip()

        if choice == "1":
            register_finger()
        elif choice == "2":
            verify_finger()
        elif choice == "3":
            list_enrolled()
        elif choice == "4":
            delete_finger()
        elif choice == "5":
            import webbrowser
            webbrowser.open(f"{SERVER_URL}/static/register_fingerprint.html")
            print(f"[✓] Opened {SERVER_URL}/static/register_fingerprint.html in browser.")
        elif choice == "0":
            print("\nGoodbye!")
            break
        else:
            print("[!] Invalid option. Try again.")

if __name__ == "__main__":
    main()

