# Voice to MIDI Notes

Convert voice and audio input into MIDI events in real time — or record them to a `.mid` file.  
Includes a **voocoder** for live voice effects and a **drum mode** with per-user voice calibration.

---

## Features

| Feature | Detail |
|---|---|
| **Multiple inputs** | Live mic / USB interface, audio file (.wav .mp3 .flac …), virtual audio cable (VB-Audio, BlackHole, JACK) |
| **Multiple outputs** | Live MIDI virtual port (DAW sync), `.mid` file export, direct audio output (voocoder) |
| **Keyboard mode** | Voice pitch → MIDI note on/off with hysteresis and silence hold |
| **Drum mode** | Percussive voice sounds → Kick / Snare / Hi-Hat / Crash (MIDI ch. 10) |
| **Voice calibration** | Built-in wizard learns *your* voice's frequency ranges for drum mode |
| **Voocoder** | Channel voocoder with sawtooth / square / noise / sine carrier, adjustable bands & formant shift |
| **Effects chain** | Post-voocoder reverb, chorus, distortion, output gain |
| **Dark GUI** | PyQt6 desktop app (shared `qt_ui_kit` theme) with real-time waveform and pitch confidence visualizer |

---

## Project Structure

```
voice-to-midi-notes/
├── config/
│   ├── settings.py                  # Pydantic settings model
│   └── presets/
│       ├── drum_profiles/           # Saved voice calibration profiles (.json)
│       └── voocoder_presets/
├── src/
│   ├── main.py                      # Entry point
│   ├── audio/
│   │   ├── base_input.py            # Abstract audio input
│   │   ├── mic_input.py             # USB / microphone
│   │   ├── file_input.py            # Audio file streaming
│   │   └── software_input.py        # Virtual audio cable
│   ├── processing/
│   │   ├── pitch_detector.py        # CREPE + autocorrelation fallback
│   │   ├── onset_detector.py        # Librosa onset detection
│   │   ├── frequency_analyzer.py    # FFT / spectral utilities
│   │   └── voice_calibrator.py      # Drum voice profile builder
│   ├── modes/
│   │   ├── keyboard_mode.py         # Pitch → MIDI notes
│   │   └── drum_mode.py             # Percussive sounds → drum hits
│   ├── voocoder/
│   │   ├── voocoder_engine.py        # Channel voocoder DSP
│   │   └── effects_chain.py         # Reverb / chorus / distortion
│   ├── output/
│   │   ├── midi_output.py           # rtmidi virtual port
│   │   ├── file_output.py           # mido .mid writer
│   │   └── audio_output.py          # sounddevice playback
│   └── gui/
│       ├── app.py                   # MainWindow
│       ├── components/
│       │   ├── input_panel.py
│       │   ├── output_panel.py
│       │   ├── mode_panel.py
│       │   ├── drum_calibration_panel.py
│       │   ├── voocoder_panel.py
│       │   └── visualizer.py        # Waveform + pitch meter
│       ├── canvas_palette.py        # Painted-view colours from the qt_ui_kit theme
│       └── widgets/                 # Local widgets (toggle group, beat LED)
└── tests/
    ├── test_pitch_detector.py
    ├── test_drum_mode.py
    ├── test_keyboard_mode.py
    └── test_audio_inputs.py
```

---

## Installation

```bash
cd voice-to-midi-notes

# Create a virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # macOS / Linux

pip install -r requirements.txt
```

### UI kit (git submodule)

The GUI is PyQt6 and uses the shared `qt_ui_kit` (theme, app shell, widgets),
vendored as a git submodule in `libs/tkinter-ui-kit`. Fetch it before installing:

```bash
git submodule update --init
pip install -e "./libs/tkinter-ui-kit[qt]"   # also listed in requirements.txt
```

`run.py` adds `libs/tkinter-ui-kit` to `sys.path`, so the app also starts when the
kit is not pip-installed.

> **Windows — no driver required:**  
> The app uses `winmm.dll` directly to output MIDI to any installed device
> (USB MIDI interface, hardware synth, DAW built-in port).  
> If no hardware is connected, run the bundled UDP bridge **once** in a
> separate terminal — it creates a virtual port that any DAW can subscribe to:
>
> ```bash
> python tools/midi_bridge.py
> ```
>
> The app detects the bridge automatically.  Select the output device in the
> **Output → Windows MIDI Device** dropdown, then open your DAW and choose
> `VoiceToMIDI` as a MIDI input.

---

## Quick Start

```bash
python src/main.py
```

1. **Input tab** — select your microphone or audio source.
2. **Output tab** — choose *Live MIDI*, *MIDI File*, or *Audio*.
3. **Mode tab** — pick *Keyboard Notes* or *Drum Mode*, set sensitivity.
4. *(Drum mode only)* **Drum Calibration tab** → run the voice-test wizard and save a profile.
5. *(Optional)* **Voocoder tab** — enable and configure the carrier.
6. Press **▶ Start**.

Your DAW should detect the `VoiceToMIDI` MIDI input automatically.

---

## Drum Mode — Voice Test

| Step | Pronounce | Maps to |
|---|---|---|
| 1 | Deep "boom" or "bd" | Kick (MIDI 36) |
| 2 | Sharp "ka" or "ts" | Snare (MIDI 38) |
| 3 | Short "tss" or "ch" | Hi-Hat (MIDI 42) |
| 4 | Long "tshhh" or "psh" | Crash (MIDI 49) |

The system measures the average frequency of each sample and builds frequency bands tailored to your voice.

---

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

---

## Dependencies

| Package | Purpose |
|---|---|
| `sounddevice` | Audio I/O |
| `soundfile` | Audio file reading |
| `librosa` | Onset detection, spectral analysis |
| `crepe` | Deep-learning pitch detection |
| `scipy` / `numpy` | DSP (filters, FFT) |
| `python-rtmidi` | Live MIDI output |
| `mido` | MIDI file writing |
| `PyQt6` | Desktop GUI |
| `qt_ui_kit` (submodule `libs/tkinter-ui-kit`) | Shared dark theme and widgets |
| `pydantic` | Settings validation |
| `loguru` | Structured logging |

## Add your files

* [Create](https://docs.gitlab.com/user/project/repository/web_editor/#create-a-file) or [upload](https://docs.gitlab.com/user/project/repository/web_editor/#upload-a-file) files
* [Add files using the command line](https://docs.gitlab.com/topics/git/add_files/#add-files-to-a-git-repository) or push an existing Git repository with the following command:

```
cd existing_repo
git remote add origin https://gitlab.com/python930813/voice-to-midi-notes.git
git branch -M main
git push -uf origin main
```

## Integrate with your tools

* [Set up project integrations](https://gitlab.com/python930813/voice-to-midi-notes/-/settings/integrations)

## Collaborate with your team

* [Invite team members and collaborators](https://docs.gitlab.com/user/project/members/)
* [Create a new merge request](https://docs.gitlab.com/user/project/merge_requests/creating_merge_requests/)
* [Automatically close issues from merge requests](https://docs.gitlab.com/user/project/issues/managing_issues/#closing-issues-automatically)
* [Enable merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
* [Set auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)

## Test and Deploy

Use the built-in continuous integration in GitLab.

* [Get started with GitLab CI/CD](https://docs.gitlab.com/ci/quick_start/)
* [Analyze your code for known vulnerabilities with Static Application Security Testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
* [Deploy to Kubernetes, Amazon EC2, or Amazon ECS using Auto Deploy](https://docs.gitlab.com/topics/autodevops/requirements/)
* [Use pull-based deployments for improved Kubernetes management](https://docs.gitlab.com/user/clusters/agent/)
* [Set up protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)

***

# Editing this README

When you're ready to make this README your own, just edit this file and use the handy template below (or feel free to structure it however you want - this is just a starting point!). Thanks to [makeareadme.com](https://www.makeareadme.com/) for this template.

## Suggestions for a good README

Every project is different, so consider which of these sections apply to yours. The sections used in the template are suggestions for most open source projects. Also keep in mind that while a README can be too long and detailed, too long is better than too short. If you think your README is too long, consider utilizing another form of documentation rather than cutting out information.

## Name
Choose a self-explaining name for your project.

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation
Within a particular ecosystem, there may be a common way of installing things, such as using Yarn, NuGet, or Homebrew. However, consider the possibility that whoever is reading your README is a novice and would like more guidance. Listing specific steps helps remove ambiguity and gets people to using your project as quickly as possible. If it only runs in a specific context like a particular programming language version or operating system or has dependencies that have to be installed manually, also add a Requirements subsection.

## Usage
Use examples liberally, and show the expected output if you can. It's helpful to have inline the smallest example of usage that you can demonstrate, while providing links to more sophisticated examples if they are too long to reasonably include in the README.

## Support
Tell people where they can go to for help. It can be any combination of an issue tracker, a chat room, an email address, etc.

## Roadmap
If you have ideas for releases in the future, it is a good idea to list them in the README.

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.
