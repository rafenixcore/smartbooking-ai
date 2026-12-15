"""T011: historical time mapping is proof-driven and reversible."""

from datetime import datetime, timezone

import pytest

from app.services.historical_time_mapping import (
    HistoricalInterval,
    TimeEvidence,
    plan_historical_intervals,
)


def utc(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def test_unknown_appointment_preserves_stored_value_and_blocks_conversion():
    stored = utc("2026-08-12T09:00:00+00:00")
    report = plan_historical_intervals([
        HistoricalInterval("appointment", 4, stored, None, "America/Santo_Domingo", None, None)
    ])
    assert report.counts == {"appointment": {"total": 1, "verified": 0, "ambiguous": 1}}
    assert report.rows[0].stored_start == stored
    assert report.rows[0].mapped_start is None
    assert report.rows[0].reason == "missing_individual_evidence"
    assert report.ready is False


def test_verified_wall_clock_maps_to_utc_and_preserves_original_for_rollback():
    stored = utc("2026-08-12T09:00:00+00:00")
    evidence = TimeEvidence("local_wall", "owner_record_42", "2026-08-12T09:00:00",
                            "America/Santo_Domingo")
    report = plan_historical_intervals([
        HistoricalInterval("appointment", 7, stored, None, "America/Santo_Domingo", evidence, None)
    ])
    assert report.ready is True
    assert report.rows[0].mapped_start == utc("2026-08-12T13:00:00+00:00")
    assert report.rows[0].stored_start == stored
    assert report.rows[0].visible_before == "2026-08-12 05:00"
    assert report.rows[0].visible_after == "2026-08-12 09:00"


def test_verified_instant_does_not_shift_and_block_requires_both_endpoints():
    start = utc("2026-08-12T13:00:00+00:00")
    end = utc("2026-08-12T14:00:00+00:00")
    known = TimeEvidence("stored_instant", "provider_log_8")
    report = plan_historical_intervals([
        HistoricalInterval("block", 2, start, end, "America/Santo_Domingo", known, None)
    ])
    assert report.ready is False
    assert report.rows[0].mapped_start is None
    assert report.rows[0].reason == "missing_individual_evidence"
    complete = plan_historical_intervals([
        HistoricalInterval("block", 2, start, end, "America/Santo_Domingo", known, known)
    ])
    assert complete.ready is True
    assert complete.rows[0].mapped_start == start
    assert complete.rows[0].mapped_end == end
    assert complete.rows[0].visible_before == complete.rows[0].visible_after


@pytest.mark.parametrize("wall", ["2026-03-08T02:30:00", "2026-11-01T01:30:00"])
def test_dst_gap_or_fold_requires_explicit_offset_evidence(wall: str):
    report = plan_historical_intervals([
        HistoricalInterval(
            "appointment", 9, utc("2026-03-08T02:30:00+00:00"), None,
            "America/New_York", TimeEvidence("local_wall", "owner_record_9", wall,
                                               "America/New_York"), None,
        )
    ])
    assert report.ready is False
    assert report.rows[0].mapped_start is None
    assert report.rows[0].reason == "ambiguous_or_nonexistent_local_time"


def test_bad_or_unattributed_evidence_cannot_authorize_mapping():
    stored = utc("2026-08-12T09:00:00+00:00")
    report = plan_historical_intervals([
        HistoricalInterval("appointment", 1, stored, None, "America/Santo_Domingo",
                           TimeEvidence("local_wall", "", "2026-08-12T09:00:00",
                                        "America/Santo_Domingo"), None)
    ])
    assert report.ready is False
    assert report.rows[0].reason == "invalid_evidence"


def test_local_wall_evidence_must_name_the_original_zone():
    stored = utc("2026-08-12T09:00:00+00:00")
    report = plan_historical_intervals([
        HistoricalInterval("appointment", 1, stored, None, "America/Santo_Domingo",
                           TimeEvidence("local_wall", "owner_record_1", "2026-08-12T09:00:00"),
                           None)
    ])
    assert report.ready is False
    assert report.rows[0].reason == "invalid_evidence"
