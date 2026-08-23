from datetime import datetime, timedelta, timezone
import unittest

from src.legal_object_ttl import retention_key, should_expire


class LegalObjectTtlTest(unittest.TestCase):
    def test_signed_delivery_expires_after_legal_follow_up_ttl(self) -> None:
        created = datetime(2026, 1, 1, tzinfo=timezone.utc)
        follow_up = created + timedelta(days=8)

        self.assertEqual(
            retention_key("matter-1042", "signed-delivery.json"),
            "matters/matter-1042/signed-delivery.json",
        )
        self.assertTrue(should_expire(created, follow_up, timedelta(days=7)))
        self.assertFalse(should_expire(created, created + timedelta(days=6), timedelta(days=7)))
