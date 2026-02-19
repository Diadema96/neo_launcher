
import pyaudio
import numpy as np
import speech_recognition as sr
import subprocess
import time
import threading
import os
import sys

# ─────────────────────────────────────────────
#  CONFIGURATION
# ─────────────────────────────────────────────

WAKE_WORD             = "j"
CLAP_THRESHOLD        = 350
DOUBLE_CLAP_WINDOW    = 0.5
MIN_GAP_BETWEEN_CLAPS = 0.15
CLAP_WAIT_AFTER_WORD  = 8

# ── Auto-deactivate after launch ─────────────
# If True, the launcher will exit after successfully launching apps
# This means mic stops listening (privacy mode)
AUTO_DEACTIVATE = True

# How long to keep listening on startup (seconds)
# Set to 0 to listen indefinitely until first launch
LISTENING_TIMEOUT =1800  # 5 minutes after wake from sleep

# ── Voice Greeting ────────────────────────────
# The launcher will say these sentences out loud when you double-clap
# Add as many as you want, each on a new line
GREETING_SENTENCES = [
    "Good morning boss",
    "Firing up your workspace",
    "Brave Browser and VS Code are starting",
    "Let's get to work",
]

# Voice to use (try: Alex, Samantha, Victoria, Daniel, Karen, Zarvox)
# Run `say -v ?` in Terminal to see all available voices
GREETING_VOICE = "Daniel"

# Speech rate in words per minute
# Default macOS is ~200. Try:
#   150 = very slow and clear
#   160 = slower, more natural (recommended for Alex)
#   175 = moderate
#   200 = normal speed
GREETING_SPEECH_RATE = 180

# Pause between sentences in seconds
GREETING_PAUSE = 1.8

WAKE_WORD_ALIASES = {
    "j", "jay", "jae", "jey", "je", "jee",
    "hey j", "hey jay", "okay j", "ok j",
    "ja", "jah",
}

APPS_TO_LAUNCH = [
    {
        "name": "Brave Browser",
        "cmd": ["open", "-a", "Brave Browser"],
        "position": {"x": 0, "y": 23, "width": 720, "height": 877},  # Left half (1440x900)
    },
    {
        "name": "Visual Studio Code",
        "cmd": ["open", "-a", "Visual Studio Code"],
        "position": {"x": 720, "y": 23, "width": 720, "height": 877},  # Right half (1440x900)
    },
]

# Set to True to enable window positioning (requires Accessibility permissions)
ENABLE_WINDOW_POSITIONING = True

# ─────────────────────────────────────────────
#  AUDIO CONSTANTS
# ─────────────────────────────────────────────

CHUNK_SIZE = 1024
FORMAT     = pyaudio.paInt16
CHANNELS   = 1

# ─────────────────────────────────────────────
#  SHARED STATE
# ─────────────────────────────────────────────

class State:
    IDLE       = "idle"
    ARMED      = "armed"
    PROCESSING = "processing"
    SHUTDOWN   = "shutdown"

_state       = State.IDLE
_state_lock  = threading.Lock()
_armed_until = 0

_last_clap_time     = 0
_first_clap_time    = 0
_waiting_for_second = False

_pa_clap      = None
_pa_voice     = None
_device_index = None
_sample_rate  = None
_stop_event   = threading.Event()
_launch_completed = False
_start_time   = None


def get_state():
    with _state_lock:
        return _state

def set_state(s):
    global _state
    with _state_lock:
        _state = s


# ─────────────────────────────────────────────
#  VOICE GREETING
# ─────────────────────────────────────────────

def speak(text, voice="Samantha", rate=175):
    """
    Use macOS `say` command for text-to-speech
    
    Args:
        text: What to say
        voice: Voice name (Alex, Samantha, etc.)
        rate: Words per minute (default 175, normal is ~200, slower is ~150)
    
    Available voices (try them out in Terminal: say -v VoiceName "test"):
    - Samantha (default female, clear)
    - Alex (male, natural)
    - Victoria (female, British)
    - Daniel (male, British)
    - Karen (female, Australian)
    - Moira (female, Irish)
    - Fiona (female, Scottish)
    - Zarvox (robot voice)
    - Whisper (whisper voice)
    
    Full list: run `say -v ?` in Terminal
    """
    subprocess.Popen(["say", "-v", voice, "-r", str(rate), text])


# ─────────────────────────────────────────────
#  AUDIO INIT
# ─────────────────────────────────────────────

def init_audio():
    global _pa_clap, _pa_voice, _device_index, _sample_rate

    pa_probe = pyaudio.PyAudio()
    device_index = None

    for i in range(pa_probe.get_device_count()):
        info = pa_probe.get_device_info_by_index(i)
        if info["maxInputChannels"] > 0:
            try:
                device_index = pa_probe.get_default_input_device_info()["index"]
            except OSError:
                device_index = i
            break

    if device_index is None:
        pa_probe.terminate()
        raise RuntimeError(
            "No input audio device found.\n"
            "  • Check System Settings → Privacy & Security → Microphone"
        )

    info = pa_probe.get_device_info_by_index(device_index)
    print(f"  Audio device : [{device_index}] {info['name']}")

    negotiated = None
    for rate in [48000, 44100, 16000]:
        try:
            s = pa_probe.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=rate,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=CHUNK_SIZE,
            )
            s.stop_stream()
            s.close()
            negotiated = rate
            break
        except Exception:
            continue

    pa_probe.terminate()

    if negotiated is None:
        raise RuntimeError("Device rejected all sample rates. Try: sudo killall coreaudiod")

    _sample_rate  = negotiated
    _device_index = device_index
    _pa_clap      = pyaudio.PyAudio()
    _pa_voice     = pyaudio.PyAudio()

    print(f"  Sample rate  : {_sample_rate} Hz\n")


# ─────────────────────────────────────────────
#  WAKE WORD MATCHING
# ─────────────────────────────────────────────

def _edit_distance(a, b):
    m, n = len(a), len(b)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, n + 1):
            temp = dp[j]
            dp[j] = prev if a[i-1] == b[j-1] else 1 + min(prev, dp[j], dp[j-1])
            prev = temp
    return dp[n]


def is_wake_word(text):
    text = text.lower().strip()
    if text in WAKE_WORD_ALIASES:
        return True
    for alias in WAKE_WORD_ALIASES:
        if alias in text:
            return True
    if WAKE_WORD in text.split():
        return True
    for word in text.split():
        if _edit_distance(word, WAKE_WORD) <= 1:
            return True
    return False


# ─────────────────────────────────────────────
#  WINDOW POSITIONING
# ─────────────────────────────────────────────

def position_window(app_name, x, y, width, height):
    """
    Position and resize an app window using AppleScript.
    
    Args:
        app_name: Application name (e.g., "Brave Browser")
        x, y: Top-left corner position in pixels
        width, height: Window size in pixels
    
    Coordinates start from top-left of screen (0, 0).
    """
    applescript = f'''
    tell application "{app_name}"
        activate
        delay 0.8
    end tell
    
    tell application "System Events"
        tell process "{app_name}"
            set frontmost to true
            try
                tell window 1
                    set position to {{{x}, {y}}}
                    set size to {{{width}, {height}}}
                end tell
            on error errMsg
                return "ERROR: " & errMsg
            end try
        end tell
    end tell
    
    return "SUCCESS"
    '''
    
    try:
        result = subprocess.run(
            ["osascript", "-e", applescript],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            print(f"    ✗  {app_name} positioning failed: {result.stderr.strip()}")
            return False
        elif "ERROR:" in result.stdout:
            print(f"    ✗  {app_name}: {result.stdout.strip()}")
            return False
        else:
            return True
            
    except subprocess.TimeoutExpired:
        print(f"    ✗  {app_name} positioning timed out")
        return False
    except Exception as e:
        print(f"    ✗  {app_name} error: {e}")
        return False


# ─────────────────────────────────────────────
#  LAUNCH APPS
# ─────────────────────────────────────────────

def launch_all_apps():
    global _launch_completed
    
    print("\n  Launching your apps...\n")
    
    # Speak all greeting sentences with configured rate and pauses
    for sentence in GREETING_SENTENCES:
        speak(sentence, voice=GREETING_VOICE, rate=GREETING_SPEECH_RATE)
        time.sleep(GREETING_PAUSE)
    
    # Launch all apps
    for app in APPS_TO_LAUNCH:
        try:
            subprocess.Popen(app["cmd"])
            print(f"    ✓  {app['name']} opened")
        except FileNotFoundError:
            print(f"    ✗  {app['name']} not found")
        except Exception as e:
            print(f"    ✗  {app['name']} error: {e}")
    
    # Position windows if enabled
    if ENABLE_WINDOW_POSITIONING:
        # Wait longer for apps to fully launch and create windows
        print("\n  Waiting for apps to load...")
        time.sleep(3.5)
        print("  Positioning windows...\n")
        
        positioned_count = 0
        for app in APPS_TO_LAUNCH:
            if "position" in app:
                pos = app["position"]
                success = position_window(
                    app["name"],
                    pos["x"],
                    pos["y"],
                    pos["width"],
                    pos["height"]
                )
                if success:
                    print(f"    ✓  {app['name']} positioned at x={pos['x']}, y={pos['y']}, {pos['width']}x{pos['height']}")
                    positioned_count += 1
        
        if positioned_count == 0:
            print("\n    ⚠  No windows positioned. Check Accessibility permissions:")
            print("       System Settings → Privacy & Security → Accessibility")
            print("       Make sure Terminal (or Python) is enabled.\n")
    
    _launch_completed = True
    
    # Auto-deactivate if enabled
    if AUTO_DEACTIVATE:
        print("\n  ✅ Apps launched successfully!")
        print("  🔇 Microphone deactivated for privacy.")
        print("  Shutting down launcher...\n")
        set_state(State.SHUTDOWN)
        _stop_event.set()
    else:
        print()
        print_idle()


def print_idle():
    print('  Say "J" then clap twice to launch apps...\n')


# ─────────────────────────────────────────────
#  REAL-TIME AUDIO LEVEL MONITOR
#  Run this in a separate terminal to tune CLAP_THRESHOLD
# ─────────────────────────────────────────────

def audio_monitor():
    """
    Standalone monitoring mode — shows live audio levels.
    Usage: python neo_launcher.py --monitor
    """
    print("\n" + "=" * 60)
    print("   AUDIO LEVEL MONITOR — Clap Threshold Tuner")
    print("=" * 60)
    print("  This shows real-time audio peaks to help you tune clap detection.")
    print("  Clap near your mic and watch the peak values.")
    print(f"  Current threshold: {CLAP_THRESHOLD}")
    print("  Press Ctrl+C to exit.\n")
    
    try:
        init_audio()
    except RuntimeError as e:
        print(f"\n  ✗  {e}\n")
        return
    
    stream = _pa_clap.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=_sample_rate,
        input=True,
        input_device_index=_device_index,
        frames_per_buffer=CHUNK_SIZE,
    )
    
    max_peak = 0
    counter  = 0
    
    try:
        while True:
            raw = stream.read(CHUNK_SIZE, exception_on_overflow=False)
            samples = np.frombuffer(raw, dtype=np.int16)
            peak = int(np.max(np.abs(samples)))
            
            max_peak = max(max_peak, peak)
            counter += 1
            
            # Update display every ~0.2s
            if counter >= 8:
                # Visual bar (scales to 60 chars max)
                bar_len = min(60, max_peak // 100)
                bar = "█" * bar_len
                
                # Color code based on threshold
                if max_peak > CLAP_THRESHOLD:
                    status = "🔴 CLAP DETECTED"
                elif max_peak > CLAP_THRESHOLD * 0.7:
                    status = "🟡 CLOSE"
                else:
                    status = "🟢 listening..."
                
                # Clear line and print
                print(f"\r  Peak: {max_peak:5d}  {bar:<60} {status}  ", end="", flush=True)
                
                max_peak = 0
                counter  = 0
                
    except KeyboardInterrupt:
        print("\n\n  Monitor stopped.\n")
    finally:
        stream.stop_stream()
        stream.close()
        _pa_clap.terminate()


# ─────────────────────────────────────────────
#  CLAP DETECTOR
# ─────────────────────────────────────────────

def clap_detector():
    global _last_clap_time, _first_clap_time, _waiting_for_second

    stream = None
    for attempt in range(10):
        try:
            stream = _pa_clap.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=_sample_rate,
                input=True,
                input_device_index=_device_index,
                frames_per_buffer=CHUNK_SIZE,
            )
            print("  Clap detector : online")
            break
        except Exception as e:
            print(f"  Clap stream attempt {attempt + 1} failed: {e}")
            time.sleep(0.5)

    if stream is None:
        print("  ✗  Clap detector failed to start.")
        return

    while not _stop_event.is_set():
        try:
            raw = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        except Exception:
            time.sleep(0.05)
            continue

        samples = np.frombuffer(raw, dtype=np.int16)
        peak    = int(np.max(np.abs(samples)))

        current_state = get_state()
        now           = time.time()

        # Expire armed window
        if current_state == State.ARMED and now > _armed_until:
            print("  ⏰ Clap window expired. Say J again.\n")
            _waiting_for_second = False
            set_state(State.IDLE)
            print_idle()
            continue

        if current_state != State.ARMED:
            continue

        # Clap detection
        if peak <= CLAP_THRESHOLD:
            continue

        if (now - _last_clap_time) < MIN_GAP_BETWEEN_CLAPS:
            continue

        _last_clap_time = now

        if not _waiting_for_second:
            _first_clap_time    = now
            _waiting_for_second = True
            print(f"  👏 Clap 1!  (peak={peak})  — clap again within {DOUBLE_CLAP_WINDOW}s")

            def reset_if_no_second():
                global _waiting_for_second
                time.sleep(DOUBLE_CLAP_WINDOW + 0.1)
                if _waiting_for_second:
                    print("  No second clap — try again.\n")
                    _waiting_for_second = False

            threading.Thread(target=reset_if_no_second, daemon=True).start()

        else:
            gap = now - _first_clap_time
            if gap <= DOUBLE_CLAP_WINDOW:
                _waiting_for_second = False
                print(f"  👏 Clap 2!  (peak={peak}, gap={gap:.2f}s) — LAUNCHING!\n")
                set_state(State.PROCESSING)

                def do_launch():
                    launch_all_apps()
                    if not AUTO_DEACTIVATE:
                        set_state(State.IDLE)

                threading.Thread(target=do_launch, daemon=True).start()

    stream.stop_stream()
    stream.close()


# ─────────────────────────────────────────────
#  VOICE LISTENER
# ─────────────────────────────────────────────

def voice_listener():
    global _armed_until

    time.sleep(1.0)

    rec = sr.Recognizer()
    rec.pause_threshold          = 0.5
    rec.dynamic_energy_threshold = True

    mic = None
    for attempt in range(8):
        try:
            mic = sr.Microphone(device_index=_device_index, sample_rate=_sample_rate)
            break
        except OSError as e:
            print(f"  Voice mic attempt {attempt + 1} failed ({e}), retrying...")
            time.sleep(1.0)

    if mic is None:
        print("  ✗  Could not open voice microphone.")
        return

    with mic as source:
        rec.adjust_for_ambient_noise(source, duration=1)
        print("  Voice listener : online\n")
        print_idle()
        
        # Show timeout info if enabled
        if LISTENING_TIMEOUT > 0:
            timeout_at = _start_time + LISTENING_TIMEOUT
            print(f"  ⏱  Will auto-shutdown in {LISTENING_TIMEOUT // 60} minutes if unused\n")

        while not _stop_event.is_set():
            # Auto-timeout check
            if LISTENING_TIMEOUT > 0 and time.time() > timeout_at and not _launch_completed:
                print("\n  ⏰ Listening timeout reached. No command received.")
                print("  Shutting down to save resources...\n")
                _stop_event.set()
                break
            
            if get_state() != State.IDLE:
                time.sleep(0.1)
                continue

            try:
                audio = rec.listen(source, timeout=5, phrase_time_limit=3)
            except sr.WaitTimeoutError:
                continue
            except OSError:
                time.sleep(0.5)
                continue

            set_state(State.PROCESSING)

            try:
                text = rec.recognize_google(audio, language="en-US").lower().strip()
                print(f"  Heard: \"{text}\"")
            except (sr.UnknownValueError, sr.RequestError):
                set_state(State.IDLE)
                continue

            if is_wake_word(text):
                print(f'\n  ✅ Wake word: "{text}"')
                print(f"  ARMED — clap twice within {CLAP_WAIT_AFTER_WORD}s!\n")
                _armed_until = time.time() + CLAP_WAIT_AFTER_WORD
                set_state(State.ARMED)
            else:
                set_state(State.IDLE)


# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────

def main():
    global _start_time
    _start_time = time.time()
    
    # Check for monitor mode flag
    if len(os.sys.argv) > 1 and os.sys.argv[1] == "--monitor":
        audio_monitor()
        return
    
    # Check for positioning test mode
    if len(os.sys.argv) > 1 and os.sys.argv[1] == "--test-positioning":
        print("\n" + "=" * 60)
        print("   WINDOW POSITIONING TEST")
        print("=" * 60)
        print("  This will open Brave Browser and try to position it.")
        print("  Watch for permission prompts.\n")
        
        # Open Brave
        subprocess.Popen(["open", "-a", "Brave Browser"])
        print("  Opening Brave Browser...")
        time.sleep(3)
        
        # Try to position it
        print("  Attempting to position window...\n")
        success = position_window("Brave Browser", 100, 100, 800, 600)
        
        if success:
            print("\n  ✅ SUCCESS! Window positioning works.")
            print("     Your launcher should work correctly now.\n")
        else:
            print("\n  ❌ FAILED. Check the error above.")
            print("\n  Fix:")
            print("  1. Go to: System Settings → Privacy & Security → Accessibility")
            print("  2. Click the '+' button")
            print("  3. Add 'Terminal' (or your Python app)")
            print("  4. Make sure it's toggled ON")
            print("  5. Run this test again: python neo_launcher.py --test-positioning\n")
        
        return
    
    print("\n" + "=" * 48)
    print("   J Launcher  🤖  macOS")
    print("=" * 48)
    print('  Wake word    : "J"')
    print("  Launches     : Brave Browser + VS Code")
    print(f"  Clap window  : {DOUBLE_CLAP_WINDOW}s between claps")
    print(f"  Clap threshold: {CLAP_THRESHOLD}  (tuned for MacBook Air)")
    print(f"  Auto-shutdown: {'Yes (after launch)' if AUTO_DEACTIVATE else 'No'}")
    print("=" * 48)
    print("  💡 Run 'python neo_launcher.py --monitor' to tune threshold")
    print("=" * 48 + "\n")
    print("  Initializing audio...\n")

    try:
        init_audio()
    except RuntimeError as e:
        print(f"\n  ✗  {e}\n")
        return

    threading.Thread(target=clap_detector,  daemon=True).start()
    threading.Thread(target=voice_listener, daemon=True).start()

    try:
        while not _stop_event.is_set():
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n  Goodbye, J.\n")
    
    _stop_event.set()
    time.sleep(0.5)
    if _pa_clap:
        _pa_clap.terminate()
    if _pa_voice:
        _pa_voice.terminate()


if __name__ == "__main__":
    main() 
