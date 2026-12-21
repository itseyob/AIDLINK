"""Unit tests for AidLink's additive feature services.

Run from the Aidlink App folder with: python -m unittest discover -s tests
"""
import os
import sqlite3
import tempfile
import unittest

import feature_store


class FeatureStoreTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.old_path = feature_store.DB_FILE
        feature_store.DB_FILE = self.path
        conn = sqlite3.connect(self.path)
        conn.executescript("""
        -- Mirror database.init_db() after its additive user_id migrations.
        CREATE TABLE users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          full_name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('requester','donor','admin')),
          preferred_language TEXT NOT NULL DEFAULT 'English',
          is_active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL
        );
        CREATE TABLE donors (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          organization TEXT,
          location TEXT,
          categories TEXT NOT NULL,
          about TEXT,
          contact TEXT,
          date_added TEXT NOT NULL,
          user_id INTEGER
        );
        CREATE TABLE requests (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          full_name TEXT NOT NULL,
          category TEXT NOT NULL,
          location TEXT NOT NULL,
          description TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'Open',
          date_submitted TEXT NOT NULL,
          ai_summary TEXT,
          ai_category TEXT,
          ai_missing_info TEXT,
          ai_donors TEXT,
          ai_next_steps TEXT,
          user_id INTEGER
        );
        INSERT INTO users
          (id, full_name, email, password_hash, role, created_at)
          VALUES
          (1, 'Requester', 'requester@example.test', 'test-hash', 'requester', 'today'),
          (2, 'Donor', 'donor@example.test', 'test-hash', 'donor', 'today');
        INSERT INTO donors
          (id, name, organization, location, categories, date_added, user_id)
          VALUES (1, 'Donor', '', 'Addis Ababa', 'Food', 'today', 2);
        INSERT INTO requests
          (id, full_name, category, location, description, status, date_submitted, user_id)
          VALUES (1, 'Requester', 'Food', 'Addis Ababa', 'Needs food', 'Open', 'today', 1);
        """)
        conn.commit()
        conn.close()
        feature_store.init_features()

    def tearDown(self):
        feature_store.DB_FILE = self.old_path
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_fixture_matches_production_core_schema(self):
        conn = sqlite3.connect(self.path)
        try:
            expected = {
                "users": {"id", "full_name", "email", "password_hash", "role",
                          "preferred_language", "is_active", "created_at"},
                "donors": {"id", "name", "organization", "location", "categories",
                           "about", "contact", "date_added", "user_id"},
                "requests": {"id", "full_name", "category", "location", "description",
                             "status", "date_submitted", "ai_summary", "ai_category",
                             "ai_missing_info", "ai_donors", "ai_next_steps", "user_id"},
            }
            for table, columns in expected.items():
                actual = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                self.assertEqual(actual, columns, f"{table} fixture differs from production")
        finally:
            conn.close()

    def test_status_change_records_history_and_notification(self):
        feature_store.set_request_status(1, "Under Review", 9)
        self.assertEqual(feature_store.request_history(1)[0]["new_status"], "Under Review")
        self.assertEqual(len(feature_store.notifications_for(1)), 1)

    def test_donor_offer_is_saved_and_notifies_requester(self):
        offer_id = feature_store.add_contribution(2, 1, "Food", "Food parcel")
        self.assertGreater(offer_id, 0)
        self.assertEqual(feature_store.contributions_for(2)[0]["request_id"], 1)
        self.assertEqual(len(feature_store.notifications_for(1)), 1)

    def test_requester_can_review_only_their_own_offer(self):
        offer_id = feature_store.add_contribution(2, 1, "Food", "Food parcel")
        feature_store.review_contribution(offer_id, 1, "Accepted")
        self.assertEqual(feature_store.contributions_for(2)[0]["status"], "Accepted")
        self.assertEqual(len(feature_store.notifications_for(2)), 1)

    def test_other_requester_cannot_review_offer(self):
        offer_id = feature_store.add_contribution(2, 1, "Food", "Food parcel")
        with self.assertRaises(ValueError):
            feature_store.review_contribution(offer_id, 99, "Accepted")

    def test_offer_cannot_be_reviewed_twice(self):
        offer_id = feature_store.add_contribution(2, 1, "Food", "Food parcel")
        feature_store.review_contribution(offer_id, 1, "Declined")
        with self.assertRaises(ValueError):
            feature_store.review_contribution(offer_id, 1, "Accepted")

    def test_campaign_and_analytics(self):
        feature_store.create_campaign("Food drive", "Food", "Addis Ababa",
                                      "Community food support campaign", 100, 9)
        self.assertEqual(feature_store.campaigns(True)[0]["title"], "Food drive")
        self.assertEqual(feature_store.stats()["campaigns"], 1)

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(ValueError):
            feature_store.set_request_status(1, "Unverified")

if __name__ == "__main__":
    unittest.main()
