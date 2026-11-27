/* Web Audio API 8-bit chiptune synthesizer (Korobeiniki 1861, public domain) + retro SFX. */

(function (global) {
  "use strict";

  const NOTE_FREQS = {
    R: 0,
    A2: 110.0,
    B2: 123.47,
    C3: 130.81,
    D3: 146.83,
    E3: 164.81,
    F3: 174.61,
    G3: 196.0,
    Gs3: 207.65,
    A3: 220.0,
    B3: 246.94,
    C4: 261.63,
    D4: 293.66,
    E4: 329.63,
    F4: 349.23,
    G4: 392.0,
    Gs4: 415.3,
    A4: 440.0,
    B4: 493.88,
    C5: 523.25,
    D5: 587.33,
    E5: 659.25,
    F5: 698.46,
    G5: 783.99,
    Gs5: 830.61,
    A5: 880.0,
    C6: 1046.5,
  };

  const LEAD = [
    ["E5", 1.0], ["B4", 0.5], ["C5", 0.5], ["D5", 1.0], ["C5", 0.5], ["B4", 0.5],
    ["A4", 1.0], ["A4", 0.5], ["C5", 0.5], ["E5", 1.0], ["D5", 0.5], ["C5", 0.5],
    ["B4", 1.5], ["C5", 0.5], ["D5", 1.0], ["E5", 1.0],
    ["C5", 1.0], ["A4", 1.0], ["A4", 1.0], ["R", 1.0],

    ["R", 0.5], ["D5", 1.0], ["F5", 0.5], ["A5", 1.0], ["G5", 0.5], ["F5", 0.5],
    ["E5", 1.5], ["C5", 0.5], ["E5", 1.0], ["D5", 0.5], ["C5", 0.5],
    ["B4", 1.0], ["B4", 0.5], ["C5", 0.5], ["D5", 1.0], ["E5", 1.0],
    ["C5", 1.0], ["A4", 1.0], ["A4", 1.0], ["R", 1.0],

    ["E5", 2.0], ["C5", 2.0],
    ["D5", 2.0], ["B4", 2.0],
    ["C5", 2.0], ["A4", 2.0],
    ["Gs4", 2.0], ["B4", 1.0], ["R", 1.0],
    ["E5", 2.0], ["C5", 2.0],
    ["D5", 2.0], ["B4", 2.0],
    ["C5", 1.0], ["E5", 1.0], ["A5", 2.0],
    ["Gs5", 2.0], ["E5", 1.0], ["B4", 1.0],
  ];

  const BASS = [
    ["E3", 1.0], ["E4", 1.0], ["E3", 1.0], ["E4", 1.0],
    ["A2", 1.0], ["A3", 1.0], ["A2", 1.0], ["A3", 1.0],
    ["Gs3", 1.0], ["E3", 1.0], ["Gs3", 1.0], ["E3", 1.0],
    ["A2", 1.0], ["E3", 1.0], ["A3", 1.0], ["E3", 1.0],

    ["D3", 1.0], ["A3", 1.0], ["D3", 1.0], ["A3", 1.0],
    ["C3", 1.0], ["G3", 1.0], ["C3", 1.0], ["G3", 1.0],
    ["Gs3", 1.0], ["E3", 1.0], ["Gs3", 1.0], ["E3", 1.0],
    ["A2", 1.0], ["E3", 1.0], ["A3", 1.0], ["R", 1.0],

    ["A2", 1.0], ["E3", 1.0], ["A2", 1.0], ["E3", 1.0],
    ["Gs3", 1.0], ["E3", 1.0], ["Gs3", 1.0], ["E3", 1.0],
    ["A2", 1.0], ["E3", 1.0], ["A2", 1.0], ["E3", 1.0],
    ["E3", 1.0], ["B2", 1.0], ["E3", 1.0], ["R", 1.0],
    ["A2", 1.0], ["E3", 1.0], ["A2", 1.0], ["E3", 1.0],
    ["Gs3", 1.0], ["E3", 1.0], ["Gs3", 1.0], ["E3", 1.0],
    ["A2", 1.0], ["C3", 1.0], ["E3", 1.0], ["A3", 1.0],
    ["E3", 1.0], ["B2", 1.0], ["E3", 1.0], ["B2", 1.0],
  ];

  const BPM = 148;
  const BEAT_SEC = 60.0 / BPM;

  class WebAudioEngine {
    constructor() {
      this.ctx = null;
      this.musicGain = null;
      this.sfxGain = null;
      this.musicVolume = 0.5;
      this.sfxVolume = 0.7;
      this.muted = false;
      this.ducked = false;
      this.playing = false;
      this._timer = null;
      this._leadIdx = 0;
      this._bassIdx = 0;
      this._nextLeadTime = 0;
      this._nextBassTime = 0;
    }

    _ensureContext() {
      if (this.ctx) {
        if (this.ctx.state === "suspended") {
          this.ctx.resume().catch(() => {});
        }
        return true;
      }
      const AudioCtx = global.AudioContext || global.webkitAudioContext;
      if (!AudioCtx) return false;
      try {
        this.ctx = new AudioCtx();
        this.musicGain = this.ctx.createGain();
        this.sfxGain = this.ctx.createGain();
        this.musicGain.connect(this.ctx.destination);
        this.sfxGain.connect(this.ctx.destination);
        this._applyVolumes();
        return true;
      } catch (_) {
        return false;
      }
    }

    unlock() {
      if (this._ensureContext() && this.playing && !this._timer) {
        this._startScheduler();
      }
    }

    _applyVolumes() {
      if (!this.ctx || !this.musicGain || !this.sfxGain) return;
      const now = this.ctx.currentTime;
      const mVol = this.muted ? 0 : this.musicVolume * (this.ducked ? 0.35 : 1.0);
      const sVol = this.muted ? 0 : this.sfxVolume;
      this.musicGain.gain.setTargetAtTime(mVol * 0.22, now, 0.02);
      this.sfxGain.gain.setTargetAtTime(sVol * 0.28, now, 0.01);
    }

    applySettings(settings) {
      this.musicVolume = Math.max(0, Math.min(1, Number(settings.musicVolume ?? 0.5)));
      this.sfxVolume = Math.max(0, Math.min(1, Number(settings.sfxVolume ?? 0.7)));
      this.muted = Boolean(settings.muted);
      this._applyVolumes();
    }

    setDucked(ducked) {
      this.ducked = Boolean(ducked);
      this._applyVolumes();
    }

    startMusic() {
      this.playing = true;
      if (!this._ensureContext()) return;
      if (!this._timer) {
        this._startScheduler();
      }
      this._applyVolumes();
    }

    stopMusic() {
      this.playing = false;
      if (this._timer) {
        clearInterval(this._timer);
        this._timer = null;
      }
    }

    _startScheduler() {
      if (!this.ctx) return;
      const now = this.ctx.currentTime + 0.05;
      this._leadIdx = 0;
      this._bassIdx = 0;
      this._nextLeadTime = now;
      this._nextBassTime = now;
      this._timer = setInterval(() => this._schedule(), 40);
    }

    _scheduleNote(freq, startTime, durationSec, type, gainNode, peakGain) {
      if (!this.ctx || freq <= 0) return;
      const osc = this.ctx.createOscillator();
      const env = this.ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, startTime);

      const active = Math.max(0.02, durationSec * 0.86);
      const attack = Math.min(0.008, active * 0.2);
      const release = Math.min(0.02, active * 0.25);

      env.gain.setValueAtTime(0.0001, startTime);
      env.gain.linearRampToValueAtTime(peakGain, startTime + attack);
      env.gain.setValueAtTime(peakGain, startTime + Math.max(attack, active - release));
      env.gain.linearRampToValueAtTime(0.0001, startTime + active);

      osc.connect(env);
      env.connect(gainNode);
      osc.start(startTime);
      osc.stop(startTime + active + 0.01);
    }

    _schedule() {
      if (!this.ctx || !this.playing || this.ctx.state !== "running") return;
      const horizon = this.ctx.currentTime + 0.18;

      while (this._nextLeadTime < horizon) {
        const [note, beats] = LEAD[this._leadIdx];
        const dur = beats * BEAT_SEC;
        this._scheduleNote(
          NOTE_FREQS[note] || 0,
          this._nextLeadTime,
          dur,
          "square",
          this.musicGain,
          0.65
        );
        this._nextLeadTime += dur;
        this._leadIdx = (this._leadIdx + 1) % LEAD.length;
      }

      while (this._nextBassTime < horizon) {
        const [note, beats] = BASS[this._bassIdx];
        const dur = beats * BEAT_SEC;
        this._scheduleNote(
          NOTE_FREQS[note] || 0,
          this._nextBassTime,
          dur,
          "triangle",
          this.musicGain,
          0.9
        );
        this._nextBassTime += dur;
        this._bassIdx = (this._bassIdx + 1) % BASS.length;
      }
    }

    playSfx(name) {
      if (this.muted || this.sfxVolume <= 0) return;
      if (!this._ensureContext() || this.ctx.state !== "running") return;

      const patterns = {
        move: { type: "square", steps: [[320, 0.028]] },
        rotate: { type: "square", steps: [[440, 0.025], [620, 0.03]] },
        hold: { type: "triangle", steps: [[392, 0.03], [523.25, 0.045]] },
        hard_drop: { type: "square", steps: [[240, 0.025], [140, 0.04], [90, 0.04]] },
        line_clear: { type: "square", steps: [[523.25, 0.055], [659.25, 0.055], [783.99, 0.09]] },
        tetris_clear: {
          type: "square",
          steps: [[523.25, 0.05], [659.25, 0.05], [783.99, 0.05], [1046.5, 0.14]],
        },
        level_up: {
          type: "square",
          steps: [[440, 0.05], [554.37, 0.05], [659.25, 0.05], [880, 0.12]],
        },
        game_over: {
          type: "square",
          steps: [[392, 0.11], [349.23, 0.11], [329.63, 0.11], [261.63, 0.22]],
        },
      };

      const spec = patterns[name];
      if (!spec) return;
      let t = this.ctx.currentTime + 0.005;
      for (const [freq, dur] of spec.steps) {
        this._scheduleNote(freq, t, dur, spec.type, this.sfxGain, 0.85);
        t += dur;
      }
    }
  }

  global.WebAudioEngine = WebAudioEngine;
})(window);
