"""The six-bucket taxonomy landing in the product (docs/2026-07-26-bucket-taxonomy.md).

A bucket says WHICH PART of the request a requirement rewrites; scope says when
it applies; status says whether it still counts. The controlled top level is
what the free-form `key` never gave us: `email.length` and `mail.length` were
invented per entry by the model and never bucketed together for dedup.
"""
import json

import memtranslator.llm as llm
from memtranslator.extraction import parse_ops
from memtranslator.schema import Requirement
from memtranslator.store import Store


# ---------- schema ----------

def test_new_fields_default_and_roundtrip(tmp_path):
    s = Store(tmp_path / "s.jsonl")
    r = s.add("邮件不超过120词")
    assert (r.bucket, r.confidence, r.evidence_id, r.sources) == (
        "", 0, "", [])
    assert Requirement.from_dict(r.to_dict()).to_dict() == r.to_dict()


def test_v1_records_load_without_migration():
    """Records written before the taxonomy must load untouched — the store is
    append-only and there is no rewrite pass."""
    v1 = {"id": "req-old", "text": "旧条目", "status": "active",
          "kind": "requirement", "key": "email.length", "scope": {},
          "strength": 2, "salience": 4, "supersedes": None,
          "source": "learned", "created_at": 1.0, "updated_at": 2.0}
    r = Requirement.from_dict(v1)
    assert r.bucket == "" and r.confidence == 8
    assert r.key == "email.length" and r.strength == 2   # untouched


def test_bucket_is_validated(tmp_path):
    s = Store(tmp_path / "s.jsonl")
    s.add("x", bucket="output_contract")
    try:
        s.add("y", bucket="domain_criteria")     # deleted on 2026-07-26
        raise AssertionError("retired bucket must be rejected")
    except ValueError:
        pass


# ---------- extraction output ----------

def test_bucket_survives_parsing():
    ops, flags = parse_ops(json.dumps([
        {"op": "new", "text": "调研结论先行", "bucket": "output_contract",
         "key": "research.order", "salience": 4},
    ]), [])
    assert ops[0]["bucket"] == "output_contract"
    assert flags == []


def test_unknown_bucket_is_dropped_not_guessed():
    ops, flags = parse_ops(json.dumps([
        {"op": "new", "text": "x", "bucket": "vibes", "salience": 4},
    ]), [])
    assert ops == [] and flags


def test_ops_land_in_the_store_with_their_bucket(tmp_path):
    s = Store(tmp_path / "s.jsonl")
    s.apply_ops([{"kind": "new", "text": "结论先行",
                  "bucket": "output_contract",
                  "evidence_id": "ev-9", "confidence": 8,
                  "sources": ["结论先写"]}])
    r = s.active()[0]
    assert r.bucket == "output_contract" and r.confidence == 8
    assert r.evidence_id == "ev-9" and r.source == "learned"
    assert r.sources == ["结论先写"]


def test_prompt_describes_task_goal_for_vague_requests():
    from memtranslator.translate import TRANSLATOR_SYSTEM
    low = TRANSLATOR_SYSTEM.lower()
    assert "task_goal" in low
    assert "vague" in low
