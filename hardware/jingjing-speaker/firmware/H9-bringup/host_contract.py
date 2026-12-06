"""Offline H9 reference model. NOT ESP32 firmware, a driver, or a device test.

No GPIO, network, account, filesystem or clock access. All events are injected.
Hardware loss of power is represented by constructing a fresh session; the MCU
cannot observe CC advertisement, VIN, PG or ILM on H1G.
"""
from dataclasses import dataclass, field
import math
import struct


def cc_bench_oracle(out1: int, out2: int) -> bool:
    """Bench-only expected Buck permission. These are NOT MCU input GPIOs."""
    if out1 not in (0, 1) or out2 not in (0, 1):
        raise ValueError("digital levels required")
    return out1 == 0 and out2 == 0


def adc_dma_to_mmr(raw: bytes) -> bytes:
    """Candidate ES7210 physical DMA order 1,3,2,4 -> AFE M1,M2,R.

    Actual slot identity still requires tone/impulse identification on hardware.
    No AEC/beamforming is implemented here. AFE feed chunk size is runtime queried.
    """
    if not raw or len(raw) % 8:
        raise ValueError("complete four-channel int16 samples required")
    result = bytearray()
    for mic1, reference, mic2, unused in struct.iter_unpack('<hhhh', raw):
        result += struct.pack('<hhh', mic1, mic2, reference)
    return bytes(result)


def playback_lr(raw_mono: bytes, requested_db: float) -> bytes:
    """PCM amplitude ceiling only, NOT a calibrated acoustic/power limiter/HPF."""
    if not raw_mono or len(raw_mono) % 2 or not math.isfinite(requested_db):
        raise ValueError("finite gain and whole mono int16 samples required")
    gain = 10 ** (min(requested_db, -3.0) / 20)
    result = bytearray()
    for (sample,) in struct.iter_unpack('<h', raw_mono):
        value = max(-32768, min(32767, round(sample * gain)))
        result += struct.pack('<hh', value, value)
    return bytes(result)


def validate_frame(raw: bytes, sample_rate: int, channels: int, duration_ms: int):
    if (sample_rate, channels, duration_ms) != (16000, 1, 20) or len(raw) != 640:
        raise ValueError("H9 proposed transport frame is 20 ms mono PCM16LE")
    return True


@dataclass
class Session:
    # A different boot_id must come from the future device implementation.
    boot_id: str
    epoch: int = 0
    pa: bool = False
    mclk: bool = False
    codecs_ready: bool = False
    tx_zero_ready: bool = False
    got_ip: bool = False
    authenticated: bool = False
    user_offline: bool = False
    mic_muted: bool = True
    mic_settle_until_ms: int = 0
    active: tuple | None = None
    expires_ms: int = 0
    next_seq: int = 0
    queued: list = field(default_factory=list)
    capture: bytearray = field(default_factory=bytearray)
    fault: str | None = None
    retry_number: int = 0

    def clocks_started(self):
        if self.fault:
            raise ValueError("explicit restart required")
        self.mclk = True

    def codecs_initialized(self):
        if not self.mclk:
            raise ValueError("shared MCLK must precede codec readiness")
        self.codecs_ready = True

    def zero_tx_primed(self):
        if not self.codecs_ready or not self.mclk:
            raise ValueError("codecs and clocks required")
        self.tx_zero_ready = True

    def ip_acquired(self):
        if not self.user_offline:
            self.got_ip = True
        # No authentication or old playback is restored by an IP event.

    def authenticate(self):
        if not self.got_ip or self.user_offline:
            raise ValueError("new transport after GOT_IP required")
        self.authenticated = True
        self.retry_number = 0

    def begin(self, request_id: str, now_ms: int, ttl_ms: int = 10000):
        if not (request_id and self.authenticated and self.mclk and
                self.codecs_ready and self.tx_zero_ready) or self.fault:
            raise ValueError("playback prerequisites missing")
        if not 1 <= ttl_ms <= 120000:
            raise ValueError("bounded task lifetime required")
        self.cancel()
        self.active = (self.boot_id, self.epoch, request_id)
        self.expires_ms = now_ms + ttl_ms
        return self.active

    def enqueue(self, token, sequence: int, mono: bytes, now_ms: int):
        if token != self.active or self.active is None or now_ms >= self.expires_ms:
            return False
        validate_frame(mono, 16000, 1, 20)
        if sequence != self.next_seq or len(self.queued) >= 10:
            self.trip("sequence_or_overflow")
            return False
        self.queued.append(playback_lr(mono, -3))
        self.next_seq += 1
        return True

    def play_one(self, now_ms: int):
        if not self.active or now_ms >= self.expires_ms or not self.queued:
            self.cancel()
            return None
        if not (self.mclk and self.codecs_ready and self.tx_zero_ready and self.authenticated):
            self.trip("prerequisite_lost")
            return None
        self.pa = True
        result = self.queued.pop(0)
        # Real device must service DMA underrun immediately; this models one frame.
        return result

    def cancel(self):
        self.pa = False
        self.active = None
        self.queued.clear()
        self.next_seq = 0
        self.epoch += 1

    def set_mic_run(self, physical_run: bool, now_ms: int):
        self.capture.clear()
        self.mic_muted = not physical_run
        self.mic_settle_until_ms = now_ms + 100 if physical_run else now_ms
        # Do NOT stop shared MCLK or automatically stop playback on privacy mute.

    def capture_frame(self, raw: bytes, now_ms: int):
        validate_frame(raw, 16000, 1, 20)
        if (self.mic_muted or now_ms < self.mic_settle_until_ms or not self.authenticated
                or not self.mclk or not self.codecs_ready or self.fault):
            return False
        if len(self.capture) + len(raw) > 1920000:
            self.capture.clear()
            return False
        self.capture.extend(raw)
        return True

    def network_lost(self, user_requested=False):
        self.cancel()
        self.capture.clear()
        self.authenticated = False
        self.got_ip = False
        self.user_offline = user_requested

    def retry_delay_s(self):
        if self.user_offline or self.retry_number >= 8:
            return None
        delay = min(30, 2 ** self.retry_number)
        self.retry_number += 1
        return delay

    def trip(self, reason):
        self.cancel()
        self.capture.clear()
        self.fault = reason

    def planned_stop_clocks(self):
        if self.pa or self.active or self.queued:
            raise ValueError("PA off and playback cancelled before shared clock stop")
        self.tx_zero_ready = False
        self.codecs_ready = False
        self.mclk = False

    def invariant(self):
        return not self.pa or (self.mclk and self.codecs_ready and self.tx_zero_ready
                              and self.authenticated and self.active is not None)
