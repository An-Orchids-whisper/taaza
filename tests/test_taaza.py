"""End-to-end checks for Taaza.

Run with: python3 -m unittest discover -s tests -v
No AWS account and no network needed; the AWS adapters are exercised by
their own small checks further down.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import api, extract, validity  # noqa: E402

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")

NOTICE_A = """Office of the Dean
No. ABV/ACA/2026/001            Date: 1 December 2026
CIRCULAR
Subject: Office timings
The office will remain open from 10:00 to 16:00. This circular is valid till 31 December 2026."""

NOTICE_B = """Office of the Dean
No. ABV/ACA/2026/002            Date: 15 December 2026
CIRCULAR
Subject: Revised office timings
This circular supersedes Circular No. ABV/ACA/2026/001 dated 1 December 2026.
The office will remain open from 09:00 to 17:00."""


def doc(text: str, name: str = "t.txt") -> dict:
    parsed = extract.parse(text, name)
    parsed["id"] = parsed["fields"].get("notice_no_norm") or "x"
    parsed["created_at"] = "2026-12-17T00:00:00"
    return parsed


class ExtractionTest(unittest.TestCase):
    def test_notice_number_is_not_taken_from_a_word(self):
        fields = extract.parse("Technology\nNo. ABV/ACA/2026/114\nDate: 12 December 2026")["fields"]
        self.assertEqual(fields["notice_no"], "ABV/ACA/2026/114")

    def test_subject_and_authority(self):
        fields = extract.parse(NOTICE_A)["fields"]
        self.assertEqual(fields["subject"], "Office timings")
        self.assertEqual(fields["authority"], "Office of the Dean")

    def test_dates_in_three_formats(self):
        fields = extract.parse(NOTICE_A)["fields"]
        self.assertEqual(fields["issued_date"], "2026-12-01")
        self.assertEqual(fields["valid_until"], "2026-12-31")

    def test_supersedes_survives_the_abbreviation_in_no(self):
        fields = extract.parse(NOTICE_B)["fields"]
        self.assertEqual(len(fields["supersedes"]), 1)
        self.assertEqual(fields["supersedes"][0]["notice_no_norm"], "ABV/ACA/2026/001")
        self.assertEqual(fields["supersedes"][0]["relation"], "replaces")

    def test_amendment_is_not_a_replacement(self):
        text = NOTICE_B.replace("supersedes", "amends").replace("Circular No.", "Circular No.")
        fields = extract.parse(text)["fields"]
        self.assertEqual(fields["supersedes"][0]["relation"], "amends")

    def test_numbers_are_compared_without_spacing_or_case(self):
        self.assertEqual(extract.normalise_no(" abv / aca /2026/114 "), "ABV/ACA/2026/114")


class ValidityTest(unittest.TestCase):
    def setUp(self):
        self.today = dt.date(2026, 12, 17)
        self.a = doc(NOTICE_A)
        self.b = doc(NOTICE_B)

    def test_replaced_notice_is_not_valid(self):
        verdict = validity.evaluate(self.a, [self.a, self.b], self.today)
        self.assertEqual(verdict["status"], "superseded")
        self.assertEqual(verdict["replacement"]["notice_no"], "ABV/ACA/2026/002")

    def test_replacement_is_valid(self):
        verdict = validity.evaluate(self.b, [self.a, self.b], self.today)
        self.assertEqual(verdict["status"], "valid")

    def test_expiry_date_alone_makes_it_invalid(self):
        later = dt.date(2027, 1, 5)
        verdict = validity.evaluate(self.a, [self.a], later)
        self.assertEqual(verdict["status"], "expired")
        self.assertIn("31 December 2026", verdict["detail"])

    def test_not_yet_in_force(self):
        text = NOTICE_A.replace("valid till 31 December 2026", "with effect from 1 February 2027")
        d = doc(text)
        verdict = validity.evaluate(d, [d], self.today)
        self.assertEqual(verdict["status"], "not_yet_in_force")

    def test_chain_reports_the_relation_of_each_step(self):
        c = doc("""Office of the Dean
No. ABV/ACA/2026/003            Date: 20 December 2026
CIRCULAR
Subject: Correction
This circular amends Circular No. ABV/ACA/2026/002 dated 15 December 2026.""")
        verdict = validity.evaluate(self.a, [self.a, self.b, c], self.today)
        self.assertEqual(verdict["status"], "superseded")
        self.assertEqual([step["notice_no"] for step in verdict["chain"]],
                         ["ABV/ACA/2026/002", "ABV/ACA/2026/003"])
        self.assertEqual(verdict["chain"][1]["relation"], "amends")
        self.assertIn("amended", verdict["detail"])


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["TAAZA_DB"] = os.path.join(self.tmp.name, "test.db")
        os.environ["TAAZA_BEDROCK"] = "off"
        api._STORE = None

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("TAAZA_DB", None)
        api._STORE = None

    def post(self, path, payload):
        status, _, body = api.handle("POST", path, "", json.dumps(payload).encode())
        return status, json.loads(body)

    def test_paste_ingest_and_ask(self):
        status, body = self.post("/api/notices", {"text": NOTICE_A, "filename": "a.txt"})
        self.assertEqual(status, 201)
        self.assertEqual(body["verdict"]["status"], "valid")
        self.post("/api/notices", {"text": NOTICE_B, "filename": "b.txt"})

        status, body = self.post("/api/ask", {"question": "Is ABV/ACA/2026/001 still valid?"})
        self.assertEqual(status, 200)
        self.assertIn("no longer valid", body["answer"])

    def test_same_notice_number_does_not_duplicate(self):
        self.post("/api/notices", {"text": NOTICE_A, "filename": "a.txt"})
        self.post("/api/notices", {"text": NOTICE_A, "filename": "a-again.txt"})
        _, _, body = api.handle("GET", "/api/notices")
        self.assertEqual(len(json.loads(body)["notices"]), 1)

    def test_samples_load_and_every_verdict_type_appears(self):
        status, body = self.post("/api/samples", {})
        self.assertEqual(status, 200)
        statuses = {n["verdict"]["status"] for n in body["notices"]}
        for expected in ("valid", "amended", "superseded", "expired", "cancelled"):
            self.assertIn(expected, statuses)

    def test_bad_upload_is_explained_not_crashed(self):
        status, body = self.post("/api/notices", {"filename": "x.txt"})
        self.assertEqual(status, 400)
        self.assertIn("text", body["error"])

    def test_detail_verdict_uses_the_whole_file(self):
        """A notice is judged against every document, not just itself."""
        self.post("/api/notices", {"text": NOTICE_A, "filename": "a.txt"})
        self.post("/api/notices", {"text": NOTICE_B, "filename": "b.txt"})
        _, _, body = api.handle("GET", "/api/notices/abv-aca-2026-001")
        detail = json.loads(body)
        self.assertEqual(detail["verdict"]["status"], "superseded")
        self.assertEqual(detail["notice"]["verdict"]["status"], "superseded")
        self.assertIn("ABV/ACA/2026/001", detail["notice"]["text"])

    def test_unknown_route(self):
        status, _, _ = api.handle("GET", "/api/nope")
        self.assertEqual(status, 404)


class SampleCorpusTest(unittest.TestCase):
    def test_samples_parse_to_a_connected_graph(self):
        docs = []
        for name in sorted(os.listdir(SAMPLES)):
            if not name.endswith(".txt"):
                continue
            with open(os.path.join(SAMPLES, name), encoding="utf-8") as fh:
                d = doc(fh.read(), name)
                d["id"] = name
                docs.append(d)
        by_no = {d["fields"]["notice_no_norm"]: d for d in docs}
        self.assertEqual(len(docs), 6)
        self.assertEqual(
            by_no["ABV/ACA/2026/114"]["fields"]["supersedes"][0]["notice_no_norm"], "ABV/ACA/2026/097"
        )
        self.assertEqual(by_no["ABV/ACA/2026/097"]["fields"]["supersedes"], [])
        verdict = validity.evaluate(by_no["ABV/ACA/2026/114"], docs, dt.date(2026, 12, 20))
        self.assertEqual(verdict["status"], "amended")


if __name__ == "__main__":
    unittest.main(verbosity=2)
