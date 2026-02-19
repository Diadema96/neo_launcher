 J Launcher 🤖

**Voice-activated macOS application launcher with clap gesture control**

Say "J", clap twice, and watch your workspace appear — perfectly positioned, with a personalized voice greeting.

![macOS](https://img.shields.io/badge/macOS-13%2B-blue)
![Python](https://img.shields.io/badge/Python-3.8%2B-green)
![License](https://img.shields.io/badge/license-MIT-orange)

---

 ✨ Features

 🎤 Voice Activation
- Wake word detection using Google Speech Recognition
- Fuzzy matching handles accents and variations ("jay", "jae", "hey j")
- Configurable timeout for privacy

 👏 Gesture Control
- Double-clap detection with adjustable sensitivity
- Real-time audio monitoring for calibration
- Debounce logic prevents false triggers

 🪟 Smart Window Management
- Automatically positions apps on launch
- Customizable layouts (split-screen, custom dimensions)
- Support for any screen resolution

 🗣️ Voice Feedback
- Customizable greeting messages
- Multiple voice options (Alex, Daniel, Samantha, etc.)
- Adjustable speech rate for clarity

🔒 Privacy First
- Auto-deactivates microphone after launching apps
- Configurable listening timeout (default: 30 minutes)
- Runs only when needed, not 24/7

 ⚡ Wake-from-Sleep Integration
- Automatically starts when Mac wakes from sleep
- No manual activation required
- Exits after use to save resources

---

 📋 Requirements

- macOS 13+** (Ventura or later)
- Python 3.8+**
- Microphone access** (built-in or external)
- Accessibility permissions** (for window positioning)

---

 🚀 Quick Start

 1. Clone & Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/j-launcher.git
cd j-launcher

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install pyaudio numpy SpeechRecognition
```

2. Grant Permissions

Microphone Access:**
- System Settings → Privacy & Security → Microphone
- Enable **Terminal** (or **Python**)

Accessibility (for window positioning):**
- System Settings → Privacy & Security → Accessibility
- Click **+** → Add **Terminal**
- Toggle **ON**

 3. Configure Your Setup

Edit `neo_launcher.py`:

```python
# Your wake word
WAKE_WORD = "j"

# Apps to launch
APPS_TO_LAUNCH = [
    {
        "name": "Brave Browser",
        "cmd": ["open", "-a", "Brave Browser"],
        "position": {"x": 0, "y": 23, "width": 720, "height": 877},
    },
    {
        "name": "Visual Studio Code",
        "cmd": ["open", "-a", "Visual Studio Code"],
        "position": {"x": 720, "y": 23, "width": 720, "height": 877},
    },
]

# Voice greeting
GREETING_VOICE = "Daniel"
GREETING_SENTENCES = [
    "Good morning boss",
    "Firing up your workspace",
]
```

 4. Test It

```bash
python neo_launcher.py
```

Say **"J"**, then **clap twice**. Your apps should launch!

---

⚙️ Configuration

 Audio Sensitivity

Tune clap detection for your environment:

```bash
python neo_launcher.py --monitor
```

Watch the live audio levels and adjust `CLAP_THRESHOLD`:

```python
CLAP_THRESHOLD = 350  # Lower = more sensitive
```

 Privacy Settings

Control microphone behavior:

```python
# Exit after launching apps (privacy mode)
AUTO_DEACTIVATE = True

# Listen for 30 minutes after wake, then auto-shutdown
LISTENING_TIMEOUT = 1800  # seconds (0 = no timeout)
```

Window Layouts

Split Screen (50/50):**
```python
# Left app
"position": {"x": 0, "y": 23, "width": 720, "height": 877}

# Right app
"position": {"x": 720, "y": 23, "width": 720, "height": 877}
```

VS Code Large (70%), Browser Small (30%):**
```python
"position": {"x": 0, "y": 23, "width": 432, "height": 877}      # Browser
"position": {"x": 432, "y": 23, "width": 1008, "height": 877}   # VS Code
```

 Voice Customization

Try different voices:

```bash
# List all available voices
say -v ?

# Test a voice
say -v Daniel "Good morning boss"
```

Available voices: `Alex`, `Daniel`, `Samantha`, `Victoria`, `Karen`, `Zarvox`

```python
GREETING_VOICE = "Daniel"
GREETING_SPEECH_RATE = 180  # words per minute
GREETING_PAUSE = 1.8        # seconds between sentences
```

---

 🌙 Wake-from-Sleep Setup

Make J Launcher start automatically when your Mac wakes from sleep:

 Install the Service

```bash
cd setup
bash install-wake.sh
```

 How It Works

1. Mac wakes from sleep → J Launcher starts automatically
2. Listens for wake word for 30 minutes (configurable)
3. You say "J" and clap twice → apps launch
4. Microphone deactivates immediately (privacy mode)
5. Launcher exits to free resources

 Manage the Service

```bash
# Stop the service
launchctl unload ~/Library/LaunchAgents/com.jlauncher.wake.plist

# Start the service
launchctl load ~/Library/LaunchAgents/com.jlauncher.wake.plist

# Check if running
launchctl list | grep jlauncher

# View logs
tail -f ~/neo_launcher/logs/jlauncher.log
```

---

 🛠️ Advanced Usage

 Test Window Positioning

```bash
python neo_launcher.py --test-positioning
```

This opens Brave Browser and tries to position it. Use this to verify Accessibility permissions are working.

 Custom Screen Resolution

Find your resolution:

```bash
system_profiler SPDisplaysDataType | grep Resolution
```

Update window positions accordingly in `APPS_TO_LAUNCH`.

 Multiple Layouts

Create different configurations for different workflows:

```bash
# Morning setup
cp neo_launcher.py morning_setup.py
# Edit morning_setup.py with your morning apps

# Evening setup
cp neo_launcher.py evening_setup.py
# Edit evening_setup.py with different apps
```

---
 📊 File Structure

```
j-launcher/
├── neo_launcher.py          # Main application
├── setup/
│   ├── install-wake.sh      # Wake-from-sleep installer
│   ├── com.jlauncher.wake.plist  # LaunchAgent config
│   └── uninstall.sh         # Service removal script
├── logs/
│   ├── jlauncher.log        # Application logs
│   └── jlauncher.err        # Error logs
├── venv/                    # Virtual environment
└── README.md               # This file
```

---
 🔧 Troubleshooting

 Microphone Not Working

Check permissions:**
```bash
# Verify Terminal has mic access
# System Settings → Privacy & Security → Microphone
```

Reset Core Audio:**
```bash
sudo killall coreaudiod
```

Claps Not Detected

Run the audio monitor:**
```bash
python neo_launcher.py --monitor
```

Clap and watch the peak values. Adjust `CLAP_THRESHOLD` if peaks are consistently above or below 350.

 Wake Word Not Recognized

Check aliases:**
```python
WAKE_WORD_ALIASES = {
    "j", "jay", "jae", "jey", "je", "jee",
    "hey j", "hey jay", "okay j", "ok j",
}
```

Add phonetic variations of how you pronounce "J".

 Windows Not Positioning

Verify Accessibility permissions:**
```bash
python neo_launcher.py --test-positioning
```

If it fails, add Terminal to System Settings → Accessibility.

 Service Won't Start

Check error logs:**
```bash
cat ~/neo_launcher/logs/jlauncher.err
```

**Verify paths in plist file:**
```bash
nano ~/Library/LaunchAgents/com.jlauncher.wake.plist
```

Make sure Python path points to your venv: `/Users/yourusername/neo_launcher/venv/bin/python`

---

🎯 Use Cases

- **Morning Routine**: Wake Mac, say "J", clap — instant workspace setup
- **Focus Mode**: Launch focused work apps with voice + gesture
- **Demo/Presentation**: Impressive hands-free app launching
- **Accessibility**: Alternative to keyboard shortcuts for app launching
- **Productivity**: Eliminate repetitive setup tasks

---

## 🤝 Contributing

Contributions welcome! Here are some ideas:

- [ ] Support for multiple wake words
- [ ] Gesture combinations (triple clap, snap, etc.)
- [ ] Web dashboard for configuration
- [ ] Integration with Shortcuts.app
- [ ] Support for app-specific actions (not just launching)
- [ ] Voice command parsing beyond wake word

**To contribute:**
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📝 License

MIT License - see LICENSE file for details

---

🙏 Acknowledgments

- PyAudio** for audio stream handling
- SpeechRecognition** for voice detection
- Google Speech API** for wake word recognition
- macOS Speech Synthesis** for voice feedback

---

 📮 Support

Having issues? 

1. Check the [Troubleshooting](#-troubleshooting) section
2. Review logs: `tail -f ~/neo_launcher/logs/jlauncher.log`
3. Open an issue on GitHub with:
   - macOS version
   - Python version
   - Error logs
   - Steps to reproduce

---

 🔮 Future Plans

- [ ] Machine learning-based gesture recognition
- [ ] Cloud sync for configurations
- [ ] Mobile app for remote triggering
- [ ] Plugin system for custom actions
- [ ] Multi-language support
- [ ] Visual feedback system

---

Made with ❤️ for productivity enthusiasts

Star ⭐ this repo if you find it useful!

