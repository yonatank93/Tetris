import array
import io
import math
import wave

import pygame

SAMPLE_RATE = 22050

# Standard equal-temperament note frequencies (Hz)
NOTE_FREQS = {
    "R": 0.0,
    "A2": 110.00,
    "B2": 123.47,
    "C3": 130.81,
    "D3": 146.83,
    "E3": 164.81,
    "F3": 174.61,
    "G3": 196.00,
    "Gs3": 207.65,
    "A3": 220.00,
    "B3": 246.94,
    "C4": 261.63,
    "D4": 293.66,
    "E4": 329.63,
    "F4": 349.23,
    "G4": 392.00,
    "Gs4": 415.30,
    "A4": 440.00,
    "B4": 493.88,
    "C5": 523.25,
    "D5": 587.33,
    "E5": 659.25,
    "F5": 698.46,
    "G5": 783.99,
    "Gs5": 830.61,
    "A5": 880.00,
    "C6": 1046.50,
}

# Traditional Russian folk song "Korobeiniki" (1861, public domain)
# Format: (note_name, duration_in_beats) at 148 BPM
_KOROBEINIKI_LEAD = [
    # Phrase A1
    ("E5", 1.0), ("B4", 0.5), ("C5", 0.5), ("D5", 1.0), ("C5", 0.5), ("B4", 0.5),
    ("A4", 1.0), ("A4", 0.5), ("C5", 0.5), ("E5", 1.0), ("D5", 0.5), ("C5", 0.5),
    ("B4", 1.5), ("C5", 0.5), ("D5", 1.0), ("E5", 1.0),
    ("C5", 1.0), ("A4", 1.0), ("A4", 1.0), ("R", 1.0),
    # Phrase A2
    ("R", 0.5), ("D5", 1.0), ("F5", 0.5), ("A5", 1.0), ("G5", 0.5), ("F5", 0.5),
    ("E5", 1.5), ("C5", 0.5), ("E5", 1.0), ("D5", 0.5), ("C5", 0.5),
    ("B4", 1.0), ("B4", 0.5), ("C5", 0.5), ("D5", 1.0), ("E5", 1.0),
    ("C5", 1.0), ("A4", 1.0), ("A4", 1.0), ("R", 1.0),
    # Phrase B
    ("E5", 2.0), ("C5", 2.0),
    ("D5", 2.0), ("B4", 2.0),
    ("C5", 2.0), ("A4", 2.0),
    ("Gs4", 2.0), ("B4", 1.0), ("R", 1.0),
    ("E5", 2.0), ("C5", 2.0),
    ("D5", 2.0), ("B4", 2.0),
    ("C5", 1.0), ("E5", 1.0), ("A5", 2.0),
    ("Gs5", 2.0), ("E5", 1.0), ("B4", 1.0),
]

_KOROBEINIKI_BASS = [
    # Phrase A1
    ("E3", 1.0), ("E4", 1.0), ("E3", 1.0), ("E4", 1.0),
    ("A2", 1.0), ("A3", 1.0), ("A2", 1.0), ("A3", 1.0),
    ("Gs3", 1.0), ("E3", 1.0), ("Gs3", 1.0), ("E3", 1.0),
    ("A2", 1.0), ("E3", 1.0), ("A3", 1.0), ("E3", 1.0),
    # Phrase A2
    ("D3", 1.0), ("A3", 1.0), ("D3", 1.0), ("A3", 1.0),
    ("C3", 1.0), ("G3", 1.0), ("C3", 1.0), ("G3", 1.0),
    ("Gs3", 1.0), ("E3", 1.0), ("Gs3", 1.0), ("E3", 1.0),
    ("A2", 1.0), ("E3", 1.0), ("A3", 1.0), ("R", 1.0),
    # Phrase B
    ("A2", 1.0), ("E3", 1.0), ("A2", 1.0), ("E3", 1.0),
    ("Gs3", 1.0), ("E3", 1.0), ("Gs3", 1.0), ("E3", 1.0),
    ("A2", 1.0), ("E3", 1.0), ("A2", 1.0), ("E3", 1.0),
    ("E3", 1.0), ("B2", 1.0), ("E3", 1.0), ("R", 1.0),
    ("A2", 1.0), ("E3", 1.0), ("A2", 1.0), ("E3", 1.0),
    ("Gs3", 1.0), ("E3", 1.0), ("Gs3", 1.0), ("E3", 1.0),
    ("A2", 1.0), ("C3", 1.0), ("E3", 1.0), ("A3", 1.0),
    ("E3", 1.0), ("B2", 1.0), ("E3", 1.0), ("B2", 1.0),
]


def _make_cycle_samples(freq, waveform, amplitude):
    """Build one single wave cycle as an array('h') for fast note tiling."""
    period = max(2, int(round(SAMPLE_RATE / freq)))
    cycle = array.array("h", [0] * period)
    if waveform == "square":
        half = max(1, period // 2)
        hi = int(amplitude)
        lo = -hi
        for i in range(period):
            cycle[i] = hi if i < half else lo
    elif waveform == "pulse25":
        quarter = max(1, period // 4)
        hi = int(amplitude)
        lo = -hi
        for i in range(period):
            cycle[i] = hi if i < quarter else lo
    else:  # triangle
        for i in range(period):
            phase = i / period
            val = 4.0 * abs(phase - 0.5) - 1.0
            cycle[i] = int(val * amplitude)
    return cycle


def _render_note(freq, duration_sec, waveform="pulse25", amplitude=6000, staccato=0.88):
    n_samples = max(1, int(SAMPLE_RATE * duration_sec))
    out = array.array("h", [0] * n_samples)
    if freq <= 0.0:
        return out

    active_samples = max(1, int(n_samples * staccato))
    cycle = _make_cycle_samples(freq, waveform, amplitude)
    period = len(cycle)
    reps = active_samples // period
    rem = active_samples % period

    buf = cycle * reps
    if rem:
        buf.extend(cycle[:rem])

    # Soft attack/release to prevent audio clicks
    fade = min(140, active_samples // 5)
    for i in range(fade):
        scale = i / fade
        buf[i] = int(buf[i] * scale)
        idx = active_samples - 1 - i
        buf[idx] = int(buf[idx] * scale)

    out[:active_samples] = buf
    return out


def _render_sequence(notes, bpm=148, waveform="pulse25", amplitude=5500, staccato=0.86):
    beat_sec = 60.0 / bpm
    track = array.array("h")
    for note_name, beats in notes:
        freq = NOTE_FREQS.get(note_name, 0.0)
        track.extend(
            _render_note(
                freq,
                beats * beat_sec,
                waveform=waveform,
                amplitude=amplitude,
                staccato=staccato,
            )
        )
    return track


def _samples_to_wav_bytes(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def generate_korobeiniki_wav():
    lead = _render_sequence(
        _KOROBEINIKI_LEAD, bpm=148, waveform="pulse25", amplitude=5200, staccato=0.85
    )
    bass = _render_sequence(
        _KOROBEINIKI_BASS, bpm=148, waveform="triangle", amplitude=4200, staccato=0.78
    )
    length = min(len(lead), len(bass))
    mixed = array.array("h", [0] * length)
    for i in range(length):
        s = lead[i] + bass[i]
        if s > 32767:
            s = 32767
        elif s < -32768:
            s = -32768
        mixed[i] = s
    return _samples_to_wav_bytes(mixed)


def _render_tone_steps(steps, waveform="square", amplitude=6500):
    out = array.array("h")
    for freq, dur in steps:
        out.extend(
            _render_note(freq, dur, waveform=waveform, amplitude=amplitude, staccato=0.92)
        )
    return _samples_to_wav_bytes(out)


def generate_sfx_wavs():
    return {
        "move": _render_tone_steps([(320.0, 0.03)], waveform="pulse25", amplitude=3500),
        "rotate": _render_tone_steps(
            [(440.0, 0.025), (620.0, 0.03)], waveform="pulse25", amplitude=4800
        ),
        "hold": _render_tone_steps(
            [(392.0, 0.03), (523.25, 0.045)], waveform="triangle", amplitude=5500
        ),
        "hard_drop": _render_tone_steps(
            [(240.0, 0.025), (140.0, 0.045), (90.0, 0.04)],
            waveform="square",
            amplitude=6200,
        ),
        "line_clear": _render_tone_steps(
            [(523.25, 0.055), (659.25, 0.055), (783.99, 0.09)],
            waveform="pulse25",
            amplitude=6200,
        ),
        "tetris_clear": _render_tone_steps(
            [(523.25, 0.05), (659.25, 0.05), (783.99, 0.05), (1046.5, 0.14)],
            waveform="pulse25",
            amplitude=7000,
        ),
        "level_up": _render_tone_steps(
            [(440.0, 0.05), (554.37, 0.05), (659.25, 0.05), (880.0, 0.12)],
            waveform="square",
            amplitude=6200,
        ),
        "game_over": _render_tone_steps(
            [(392.0, 0.11), (349.23, 0.11), (329.63, 0.11), (261.63, 0.22)],
            waveform="square",
            amplitude=6000,
        ),
    }


def pre_init_mixer():
    """Pre-configure SDL_mixer before pygame.init() to match our synth format."""
    try:
        pygame.mixer.pre_init(
            frequency=SAMPLE_RATE, size=-16, channels=1, buffer=2048
        )
    except pygame.error:
        pass


class AudioManager:
    def __init__(self, music_volume=0.5, sfx_volume=0.7, muted=False, init_mixer=True):
        self.music_volume = self._clamp(music_volume)
        self.sfx_volume = self._clamp(sfx_volume)
        self.muted = bool(muted)
        self.available = False
        self._music_sound = None
        self._music_channel = None
        self._music_should_play = False
        self._music_paused = False
        self._music_ducked = False
        self._sfx_sounds = {}

        if init_mixer:
            self._init_audio()

    @staticmethod
    def _clamp(value):
        return round(max(0.0, min(1.0, float(value))), 2)

    def _init_audio(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=SAMPLE_RATE, size=-16, channels=1, buffer=2048
                )
            # Reserve Channel(0) exclusively for music; channels 1..15 handle SFX
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self._music_channel = pygame.mixer.Channel(0)

            music_wav = generate_korobeiniki_wav()
            self._music_sound = pygame.mixer.Sound(file=io.BytesIO(music_wav))
            self._music_sound.set_volume(1.0)

            for name, wav_bytes in generate_sfx_wavs().items():
                self._sfx_sounds[name] = pygame.mixer.Sound(file=io.BytesIO(wav_bytes))
            self.available = True
            self._apply_volumes()
        except (pygame.error, OSError):
            self.available = False

    def _effective_music_volume(self):
        if self.muted:
            return 0.0
        vol = self.music_volume
        if self._music_ducked:
            vol *= 0.35
        return round(vol, 3)

    def _apply_volumes(self):
        if not self.available:
            return
        eff_music = self._effective_music_volume()
        eff_sfx = 0.0 if self.muted else self.sfx_volume
        if self._music_channel is not None:
            try:
                self._music_channel.set_volume(eff_music)
            except pygame.error:
                pass
        for snd in self._sfx_sounds.values():
            snd.set_volume(eff_sfx)

    def apply_settings(self, settings):
        self.music_volume = self._clamp(settings.music_volume)
        self.sfx_volume = self._clamp(settings.sfx_volume)
        self.muted = bool(settings.muted)
        self._apply_volumes()

    def set_music_volume(self, value):
        self.music_volume = self._clamp(value)
        self._apply_volumes()
        return self.music_volume

    def set_sfx_volume(self, value):
        self.sfx_volume = self._clamp(value)
        self._apply_volumes()
        return self.sfx_volume

    def adjust_volume(self, delta):
        self.music_volume = self._clamp(self.music_volume + delta)
        self.sfx_volume = self._clamp(self.sfx_volume + delta)
        if delta > 0 and self.muted:
            self.muted = False
        self._apply_volumes()

    def set_muted(self, muted):
        self.muted = bool(muted)
        self._apply_volumes()
        return self.muted

    def toggle_mute(self):
        return self.set_muted(not self.muted)

    def is_music_playing(self):
        if not self.available or self._music_channel is None:
            return False
        try:
            return bool(self._music_channel.get_busy())
        except pygame.error:
            return False

    def start_music(self):
        self._music_should_play = True
        self._music_paused = False
        self._music_ducked = False
        if (
            not self.available
            or self._music_sound is None
            or self._music_channel is None
        ):
            return
        try:
            if not self._music_channel.get_busy():
                self._music_channel.play(self._music_sound, loops=-1)
            self._apply_volumes()
        except pygame.error:
            pass

    def ensure_music_playing(self):
        """Watchdog to guarantee indefinite looping on the reserved music channel."""
        if (
            not self.available
            or not self._music_should_play
            or self._music_paused
            or self._music_sound is None
            or self._music_channel is None
        ):
            return
        try:
            if not self._music_channel.get_busy():
                self._music_channel.play(self._music_sound, loops=-1)
                self._apply_volumes()
        except pygame.error:
            pass

    def stop_music(self):
        self._music_should_play = False
        self._music_paused = False
        self._music_ducked = False
        if not self.available or self._music_channel is None:
            return
        try:
            self._music_channel.stop()
        except pygame.error:
            pass

    def pause_music(self):
        self._music_paused = True
        if not self.available or self._music_channel is None:
            return
        try:
            self._music_channel.pause()
        except pygame.error:
            pass

    def unpause_music(self):
        self._music_paused = False
        self._music_ducked = False
        if not self.available or self._music_channel is None:
            return
        try:
            if self._music_channel.get_busy():
                self._music_channel.unpause()
            elif self._music_should_play:
                self.start_music()
            self._apply_volumes()
        except pygame.error:
            pass

    def set_music_ducked(self, ducked):
        self._music_ducked = bool(ducked)
        self._apply_volumes()

    def play_sfx(self, name):
        if not self.available or self.muted or self.sfx_volume <= 0.0:
            return
        snd = self._sfx_sounds.get(name)
        if snd is not None:
            snd.set_volume(self.sfx_volume)
            snd.play()

    def shutdown(self):
        self.stop_music()
        self._music_sound = None
        self._music_channel = None
        self._sfx_sounds.clear()
        self.available = False
