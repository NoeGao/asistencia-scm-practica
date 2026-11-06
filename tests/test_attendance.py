from uuid import uuid4
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, time
from pathlib import Path
from zoneinfo import ZoneInfo
from fastapi.testclient import TestClient
from app.application import AttendanceService
from app.config import Settings
from app.domain import Status, DomainError, Duplicate, NotFound, arrival_status, validate_dni
from app.infrastructure import SQLiteRepository
from app.presentation import create_app

class AttendanceTests(unittest.TestCase):
    def setUp(self):
        self.db_path = Path(__file__).resolve().parent / ("test-" + uuid4().hex + ".sqlite3")
        self.settings = Settings(database_url="sqlite:///" + str(self.db_path))
        self.now = datetime(2026, 11, 5, 8, 0, tzinfo=ZoneInfo(self.settings.timezone))
        self.repository = SQLiteRepository(self.settings.database_url)
        self.service = AttendanceService(self.repository, self.settings, lambda: self.now)
        self.service.add_student("40123456", "Ana Perez")
        self.client = TestClient(create_app(self.settings, lambda: self.now))

    def tearDown(self):
        self.client.close()
        self.db_path.unlink(missing_ok=True)

    def test_dni_validation(self):
        for dni in ["123", "123456789", "12.345.678", "abcdefgh", "123456١"]:
            with self.subTest(dni=dni), self.assertRaises(DomainError):
                validate_dni(dni)
        self.assertEqual(validate_dni(" 40123456 "), "40123456")

    def test_boundary_and_late(self):
        self.assertEqual(arrival_status(time(8), time(8)), Status.PRESENTE)
        self.assertEqual(arrival_status(time(8,0,1), time(8)), Status.TARDANZA)
        self.now = self.now.replace(hour=9)
        self.assertEqual(self.service.register("40123456")["status"], "TARDANZA")

    def test_unknown_student(self):
        with self.assertRaises(NotFound):
            self.service.register("40123457")

    def test_duplicate_and_concurrency(self):
        def register(_):
            try:
                self.service.register("40123456")
                return "ok"
            except Duplicate:
                return "duplicate"
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(register, range(4)))
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(results.count("duplicate"), 3)

    def test_report_summary_and_filter(self):
        self.service.register("40123456", absent=True, day=date(2026,11,3))
        self.now = self.now.replace(day=4, hour=9)
        self.service.register("40123456")
        self.now = self.now.replace(day=5, hour=8)
        self.service.register("40123456")
        result = self.service.report("40123456", date(2026,11,1), date(2026,11,5))
        self.assertEqual(result["totals"], {"PRESENTE":1,"TARDANZA":1,"AUSENTE":1})
        self.assertEqual(result["percentage"], 66.7)
        self.assertEqual(self.service.report("40123456", date(2026,11,5), date(2026,11,5))["total"], 1)

    def test_empty_report_and_invalid_dates(self):
        self.assertEqual(self.service.report("40123456", date(2026,11,1), date(2026,11,5))["percentage"], 0)
        for start,end in [(date(2026,11,5),date(2026,11,1)),(date(2026,11,1),date(2026,11,6))]:
            with self.assertRaises(DomainError): self.service.report("40123456",start,end)
        with self.assertRaises(DomainError): self.service.register("40123456",day=date(2026,11,4))

    def test_api_status_codes_csv_and_frontend(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)
        self.assertEqual(self.client.post("/api/attendance", json={"dni":"123"}).status_code,422)
        self.assertEqual(self.client.post("/api/attendance", json={"dni":"40123457"}).status_code,404)
        self.assertEqual(self.client.post("/api/attendance", json={"dni":"40123456"}).status_code,201)
        self.assertEqual(self.client.post("/api/attendance", json={"dni":"40123456"}).status_code,409)
        response = self.client.get("/api/reports/40123456/csv?start=2026-11-01&end=2026-11-05")
        self.assertEqual(response.status_code,200)
        self.assertIn("PRESENTE",response.text)
        self.assertIn("100.0",response.text)
        self.assertEqual(self.client.post("/api/attendance",json={"dni":"40123456","absent":True,"date":"2026-11-04"}).status_code,201)
        self.assertEqual(len(SQLiteRepository(self.settings.database_url).records(date(2026,11,1),date(2026,11,5))),2)

if __name__ == "__main__":
    unittest.main()
