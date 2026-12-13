"""Integration tests for the shared operator Message Box API and sync service."""

import unittest
import uuid
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from config import settings
from core.schema_sync import ensure_schema_columns
from core.security import create_access_token
from core.time_utils import utcnow
from main import app
from models.problem import OperatorMessage


class OperatorMessageBoxTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        ensure_schema_columns()
        cls.client = TestClient(app)
        cls.engine = create_engine(settings.database_url)
        cls.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        cls.sid = uuid.uuid4().hex
        with cls.engine.begin() as conn:
            row = conn.execute(
                text("SELECT id, username, role FROM users WHERE is_active=1 AND role='master_admin' LIMIT 1")
            ).fetchone()
            conn.execute(
                text(
                    "INSERT INTO sessions (sid, user_id, ip_address, expires_at, created_at) "
                    "VALUES (:sid, :uid, '127.0.0.1', :exp, :now)"
                ),
                {"sid": cls.sid, "uid": int(row[0]), "exp": utcnow() + timedelta(hours=1), "now": utcnow()},
            )
        cls.token = create_access_token({"sub": row[1], "role": row[2], "uid": int(row[0]), "jti": cls.sid})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    @classmethod
    def tearDownClass(cls) -> None:
        with cls.engine.begin() as conn:
            conn.execute(text("DELETE FROM operator_messages WHERE dedup_key LIKE 'test_msg:%'"))
            conn.execute(text("DELETE FROM sessions WHERE sid = :sid"), {"sid": cls.sid})

    def test_message_box_lifecycle(self) -> None:
        db = self.SessionLocal()
        try:
            msg = OperatorMessage(
                source_type="early_warning",
                priority="normal",
                asset_type="server",
                asset_id=None,
                asset_name="test-node-01",
                dedup_key=f"test_msg:{uuid.uuid4().hex[:12]}",
                title="CPU approaching warning threshold (76.0% / 80%)",
                summary="Measured CPU load is 76.0%, approaching warning limit.",
                recommendation="Check top CPU processes in Host Workspace.",
                workspace_tab="processes",
                status="active",
                is_read=0,
                is_deleted=0,
            )
            db.add(msg)
            db.commit()
            db.refresh(msg)
            msg_id = msg.id
        finally:
            db.close()

        res = self.client.get("/api/messages", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])
        found = [m for m in data["messages"] if m["id"] == msg_id]
        self.assertEqual(len(found), 1)
        self.assertFalse(found[0]["is_read"])

        read_res = self.client.post(f"/api/messages/{msg_id}/read", headers=self.headers)
        self.assertEqual(read_res.status_code, 200)
        self.assertTrue(read_res.json()["is_read"])

        del_res = self.client.delete(f"/api/messages/{msg_id}", headers=self.headers)
        self.assertEqual(del_res.status_code, 200)

        res_after = self.client.get("/api/messages", headers=self.headers)
        self.assertEqual(res_after.status_code, 200)
        self.assertFalse(any(m["id"] == msg_id for m in res_after.json()["messages"]))


if __name__ == "__main__":
    unittest.main()
