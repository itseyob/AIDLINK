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
        CREATE TABLE users (id INTEGER PRIMARY KEY, full_name TEXT, role TEXT);
        CREATE TABLE donors (id INTEGER PRIMARY KEY, name TEXT, categories TEXT);
        CREATE TABLE requests (
          id INTEGER PRIMARY KEY, user_id INTEGER, status TEXT,
          category TEXT, location TEXT, description TEXT, date_submitted TEXT
        );
        INSERT INTO users VALUES (1, 'Requester');
        INSERT INTO users VALUES (2, 'Donor');
        INSERT INTO requests VALUES (1, 1, 'Open', 'Food', 'Addis Ababa', 'Needs food', 'today');
        """)
        conn.commit()
        conn.close()
        feature_store.init_features()

    def tearDown(self):
        feature_store.DB_FILE = self.old_path
        if os.path.exists(self.path):
            os.remove(self.path)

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
