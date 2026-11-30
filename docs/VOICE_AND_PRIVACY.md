# Voice Interface and Privacy

## Voice-first incident reporting
- The incident interface offers English (`en-IN`), Hindi (`hi-IN`) and Kannada (`kn-IN`) speech input options.
- Start/stop controls manage microphone capture; interim words appear while speaking and final phrases are accumulated in the editable transcript.
- The transcript can be read aloud using the browser speech synthesis engine. The selected language is used for recognition and playback, and a matching installed voice is selected when available.
- A typed transcript remains available when microphone capture is unsupported or denied.
- The transcript is submitted to the FastAPI backend for rule-based extraction. Extracted cause, duration and corrective action are shown for review. A human must correct or confirm the report.
- Browser errors such as denied microphone permission, missing microphone, no speech and blocked speech service are surfaced as actionable status messages. Capture is stopped when the user changes views or signs out.

## Platform requirements and limits
- Speech recognition uses the browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) where available. It is not a server-hosted transcription model. Browser support, recognition quality, regional language availability, accents, background noise, network and OS policy vary.
- Spoken playback uses `SpeechSynthesis`; the device must have a compatible voice installed. Some devices may fall back to another available voice or may not provide Kannada/Hindi playback.
- No real-speaker acceptance tests were run in this build environment. Before operational use, test Kannada/Hindi with the actual driver devices, accents and cab/warehouse noise, and record pass/fail evidence.
- The interface must not be used while the driver is operating a vehicle. Voice reporting should be performed by a parked driver or another authorized operator.
- The application stores transcript text, not raw audio. A production deployment must define consent, role-based access, retention and deletion policies.
- Voice transcription and playback must never be treated as proof of a temperature condition or as food-safety clearance. Sensor evidence and human review remain authoritative.

## Local acceptance checklist
1. Open an incident on the target Android/Windows device and grant microphone permission.
2. Select English, Hindi and Kannada in separate trials.
3. Start capture, speak a short incident statement, stop capture, and verify that interim/final text appears.
4. Edit a deliberately incorrect transcript and verify the edited text is what is processed.
5. Use Read transcript and verify understandable playback in the selected language.
6. Process the report; check missing-field follow-up and confirm/correct controls.
7. Repeat with network unavailable or speech permission denied and verify the typed fallback remains usable.
8. Record device model, OS, browser version, language, environment noise and result.
