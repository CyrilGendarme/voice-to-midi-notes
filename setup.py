from setuptools import setup, find_packages
import sys

_install_requires = [
    "sounddevice>=0.4.6",
    "soundfile>=0.12.1",
    "librosa>=0.10.1",
    "crepe>=0.0.14",
    "numpy>=1.24.0",
    "scipy>=1.11.0",
    "python-rtmidi>=1.5.8",
    "mido>=1.3.0",
    "pyWorld>=0.3.4",
    "pedalboard>=0.8.0",
    "PyQt6>=6.6.0",
    "pydantic>=2.0.0",
    "loguru>=0.7.0",
]

# pyaudio needs PortAudio — include on all platforms but document the system dep
_install_requires.append("pyaudio>=0.2.14")

setup(
    name="voice-to-midi-notes",
    version="0.1.0",
    description="Convert voice/audio input to MIDI notes in real time",
    author="",
    python_requires=">=3.11",
    platforms=["Windows", "Linux", "macOS"],
    packages=find_packages(),
    install_requires=_install_requires,
    extras_require={
        # pip install -e .[dev]
        "dev": [
            "pytest>=7.0.0",
            "pyinstaller>=5.0",
        ],
        # pip install -e .[linux]
        # These are Python wrappers — the C libraries must be installed via apt
        "linux": [],
        # pip install -e .[macos]
        "macos": [],
    },
    entry_points={
        "console_scripts": [
            "voice-to-midi=src.main:main",
        ],
    },
)
