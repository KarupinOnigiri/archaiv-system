"""Tests for immediate RFID reporting and delayed peak-RSSI aggregation."""

from pi_controller import rfid_listener


def test_first_detection_and_alarm_are_immediate_then_peak_is_reported(monkeypatch):
    sequence = []
    detections = []
    peak_updates = []
    timers = []

    class FakeTimer:
        def __init__(self, interval, function, args=()):
            self.interval = interval
            self.function = function
            self.args = args
            self.daemon = False
            self.cancelled = False
            timers.append(self)

        def start(self):
            sequence.append("cooldown_started")

        def cancel(self):
            self.cancelled = True

        def fire(self):
            if not self.cancelled:
                self.function(*self.args)

    class FakeThread:
        def __init__(self, target, args=(), name=None, daemon=None):
            self.target = target
            self.args = args

        def start(self):
            sequence.append("alarm_timing_queued")

    def record_detection(tag_id, **kwargs):
        sequence.append("detection_sent")
        detections.append((tag_id, kwargs))
        return {
            "id": 71,
            "classification": "unauthorized",
            "alarm_activated": True,
        }

    monkeypatch.setattr(rfid_listener.api_client, "record_detection", record_detection)
    monkeypatch.setattr(
        rfid_listener.api_client,
        "report_rssi_peak",
        lambda event_id, peak: peak_updates.append((event_id, peak)),
    )
    monkeypatch.setattr(
        rfid_listener.api_client, "report_alarm_relay_timing", lambda *_: None
    )
    monkeypatch.setattr(
        rfid_listener.gpio_relay, "activate", lambda: sequence.append("relay_activated")
    )
    monkeypatch.setattr(rfid_listener.config, "DEDUP_COOLDOWN_SECONDS", 5)
    monkeypatch.setattr(rfid_listener.threading, "Timer", FakeTimer)
    monkeypatch.setattr(rfid_listener.threading, "Thread", FakeThread)
    rfid_listener._active_detections.clear()

    try:
        rfid_listener._handle_tag_detected("TAG-PEAK", -60)
        assert sequence[:3] == [
            "detection_sent",
            "relay_activated",
            "alarm_timing_queued",
        ]
        assert sequence[3] == "cooldown_started"
        assert len(detections) == 1
        assert detections[0][0] == "TAG-PEAK"
        assert detections[0][1]["rssi_dbm"] == -60.0
        assert isinstance(detections[0][1]["client_detected_at_ms"], int)

        rfid_listener._handle_tag_detected("TAG-PEAK", -42)
        rfid_listener._handle_tag_detected("TAG-PEAK", -50)
        assert len(detections) == 1
        assert peak_updates == []

        timers[0].fire()
        assert peak_updates == [(71, -42.0)]
    finally:
        rfid_listener._active_detections.clear()
