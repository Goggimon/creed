# macOS Permissions & Privacy Guide (CREED V7)

CREED respects macOS TCC (Transparency, Consent, and Control) and never attempts to bypass system security. Permissions are requested only when you use the feature that needs them.

| Permission | Why CREED Needs It | Required? | System Settings Pane |
| :--- | :--- | :--- | :--- |
| **Files & Folders** | Read study PDFs, notes, and code projects strictly inside folders you select (`~/Documents`, `~/Downloads`). | Only for file/study features | `Privacy & Security → Files and Folders` |
| **Microphone** | Optional push-to-talk and local Whisper speech recognition. | Optional (text works without it) | `Privacy & Security → Microphone` |
| **Automation (Apple Events)** | Read upcoming Apple Calendar events or open selected apps when requested. | Optional | `Privacy & Security → Automation` |
| **Accessibility** | Optional global spotlight hotkey and structured UI inspection when no app API exists. | Optional | `Privacy & Security → Accessibility` |
| **Notifications** | Study reminders, deadline alerts, and completed background task notices. | Optional | `Notifications` |

## Secret Storage (macOS Keychain)

Instead of storing API keys in plaintext `.env`, CREED V7 includes `core/macos_native.py` (`KeychainStore`) using macOS's native `/usr/bin/security` utility under service `com.creed.assistant`.

- Local-only mode (`CREED_LOCAL_ONLY=true`) requires **zero** API keys.
- `.env`, SQLite databases (`creed.db`, `data/creed_v4.db`), `data/`, `backups/`, and `logs/` are excluded from Git via `.gitignore`.
