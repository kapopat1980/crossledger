# CrossLedger on your Samsung Galaxy A52s: what to run

All commands are typed inside the Termux app. Total time: about 15 minutes for Part 1, about 40 minutes for Part 2.

## Setup (once)
1. Install **Termux** and **Termux:API** from **F-Droid** (not the Play Store versions; they are outdated).
2. Open Termux and run:
   pkg update -y && pkg upgrade -y
   pkg install -y python python-numpy termux-api
3. In Android Settings > Apps > Termux > Battery, choose **Unrestricted** (so Android does not kill it).
4. Copy this folder (core.py, data.py, device_bench.py, energy_test.py) to the phone, for example to Downloads. In Termux run:
   termux-setup-storage        (tap Allow)
   mkdir -p ~/cl && cp ~/storage/downloads/android_bench/* ~/cl/ && cd ~/cl
   (adjust the source path to wherever you unzipped it)
5. Check it works: python -c "import numpy, core; print('ok')"

## Part 1: timing and memory (no special conditions)
- Plug the charger OUT or in, either is fine. Close other apps, screen on.
- Run:  termux-wake-lock ; python device_bench.py
- It prints a JSON block and saves ~/device_results.json. Send me the whole printed JSON (or the file).

## Part 2: energy proxy (needs unplugged phone)
Conditions: battery 50-90 %, **charger unplugged**, airplane mode ON, Wi-Fi/Bluetooth/NFC off, screen brightness minimum, no other app running, phone at room temperature. Let the phone rest for 5 minutes first.
- Run:  termux-wake-lock ; python energy_test.py 300 10
  (300 s per phase, one battery sample every 10 s, 7 phases = 35 minutes: idle, CrossLedger load, idle, RDP-static load, idle, naive load, idle.)
- You may switch the screen off; do not open other apps. If Android asks about Termux:API battery permission, allow it.
- At the end it prints a summary and saves ~/energy_results.json and ~/energy_summary.json. Send me both printed outputs (or the files).
- If it prints "WARNING: no current reading", tell me; I will then report only battery percentage and mark energy as not measurable on this phone.

## Also tell me
Phone model (A52s 5G), Android and One UI version, whether Power-saving mode was off, and the battery percentage at start and end.

## Honest scope
These are Python-in-Termux measurements, a proxy for an app implementation. I will report them as such.
