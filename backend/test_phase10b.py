"""
Dedicated Automated Test Suite for Phase 10B:
- Canonical 1,918-Customer Prediction Option (from customer_churn_features)
- Database-level uniqueness protection for imported_customers.organization_id
- Staged Validation TTL expiration, boundary checks, audit trail, and restart behavior
- Source isolation & preservation guarantees
"""
from __future__ import annotations

import concurrent.futures
import csv
import hashlib
import io
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from starlette.testclient import TestClient

sys.path.insert(0, os.path.abspath("backend"))

import app.import_storage as import_storage_mod
from app.config import CSV_ML, CSV_PRIORITIZATION, DUCKDB_PATH, MODEL_PATH
from app.database import get_db
from app.import_storage import ImportStorage
from app.main import app
from app.schemas.imports import ImportConfirmRequest
from app.schemas.predictions import PredictionRunRequest
from app.services.import_service import MODEL_FEATURES, ImportService
from app.services.prediction_service import (
    CANONICAL_BATCH_ID,
    PredictionService,
    classify_risk,
)
from app.services.report_service import ReportService
from app.services.value_service import ValueService

EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "phase10b_isolated.duckdb"
    monkeypatch.setenv("IMPORT_DB_PATH", str(test_db))
    import_storage_mod._default_storage = None
    import_storage_mod._last_env_db_path = ""
    store = import_storage_mod.get_import_storage()
    yield store
    import_storage_mod._default_storage = None
    import_storage_mod._last_env_db_path = ""


def _login_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _build_compatible_csv_bytes(org_ids: list[int]) -> bytes:
    ml_df = pd.read_csv(CSV_ML).head(len(org_ids)).copy()
    ml_df.insert(0, "organization_id", org_ids)
    ml_df["historical_paid_revenue"] = [15000.0 + idx * 1000.0 for idx in range(len(org_ids))]
    cols = ["organization_id"] + MODEL_FEATURES + ["historical_paid_revenue"]
    return ml_df[cols].to_csv(index=False).encode("utf-8")


def _import_batch_via_api(client: TestClient, headers: dict, filename: str, org_ids: list[int]) -> str:
    csv_bytes = _build_compatible_csv_bytes(org_ids)
    val_res = client.post(
        "/api/imports/validate",
        files={"file": (filename, csv_bytes, "text/csv")},
        headers=headers,
    )
    assert val_res.status_code == 200, val_res.text
    conf_res = client.post(
        "/api/imports/confirm",
        json={"validation_id": val_res.json()["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert conf_res.status_code == 200, conf_res.text
    return conf_res.json()["batch_id"]


# ── Tests 1–7: Canonical 1,918-Customer Cohort Prediction ─────────────────────


def test_1_to_7_canonical_cohort_validation_scoring_persistence_history_and_isolation(isolated_db: ImportStorage):
    client = TestClient(app)

    # Unauthenticated canonical endpoints rejected cleanly
    assert client.post("/api/predictions/canonical/validate").status_code == 401
    assert client.post("/api/predictions/canonical/run", json={}).status_code == 401

    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    # Create one imported batch & run so both sources coexist in prediction history
    imp_batch_id = _import_batch_via_api(client, headers, "p10b_imported.csv", [910001, 910002])
    imp_run_res = client.post("/api/predictions/run", json={"batch_id": imp_batch_id}, headers=headers)
    assert imp_run_res.status_code == 200, imp_run_res.text
    imp_run = imp_run_res.json()
    assert imp_run["source_type"] == "imported"

    # 1 & 2. Canonical compatibility verifies exact 25 features & exactly 1,918 records
    v_res = client.post("/api/predictions/canonical/validate", headers=headers)
    assert v_res.status_code == 200, v_res.text
    v_data = v_res.json()
    assert v_data["batch_id"] == CANONICAL_BATCH_ID
    assert v_data["source_type"] == "canonical"
    assert v_data["total_records"] == 1918
    assert v_data["eligible_records"] == 1918
    assert v_data["incompatible_records"] == 0
    assert v_data["is_compatible"] is True
    assert v_data["missing_features"] == []
    assert v_data["required_feature_count"] == 25
    assert v_data["required_features"] == list(get_db().get_model().feature_names_in_)
    assert v_data["model_sha256"] == EXPECTED_CHURN_MODEL_SHA256

    # 3 & 5. Execute full 1,918-cohort prediction & verify risk distribution
    run_res = client.post("/api/predictions/canonical/run", json={}, headers=headers)
    assert run_res.status_code == 200, run_res.text
    run1 = run_res.json()
    run1_id = run1["run_id"]
    assert run1["batch_id"] == CANONICAL_BATCH_ID
    assert run1["source_type"] == "canonical"
    assert run1["total_eligible"] == 1918
    assert run1["success_count"] == 1918
    assert run1["failed_count"] == 0
    assert run1["high_risk_count"] == 449
    assert run1["medium_risk_count"] == 962
    assert run1["low_risk_count"] == 507
    assert run1["high_risk_count"] + run1["medium_risk_count"] + run1["low_risk_count"] == 1918
    assert run1["model_sha256"] == EXPECTED_CHURN_MODEL_SHA256

    # 4. Persistence, stable org IDs, accuracy vs customer_churn_features, & export
    con = isolated_db.connect()
    try:
        stored_rows = con.execute(
            """
            SELECT organization_id, predicted_churn_probability, risk_category, source_type
            FROM prediction_results
            WHERE run_id = ?
            ORDER BY organization_id ASC
            """,
            [run1_id],
        ).fetchall()
    finally:
        con.close()

    assert len(stored_rows) == 1918
    assert all(r[3] == "canonical" for r in stored_rows)

    c_con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        canonical_orgs = [
            int(r[0])
            for r in c_con.execute("SELECT organization_id FROM customer_churn_features ORDER BY organization_id ASC").fetchall()
        ]
    finally:
        c_con.close()
    assert [int(r[0]) for r in stored_rows] == canonical_orgs
    for _org_id, prob, risk_cat, _src in stored_rows:
        assert 0.0 <= float(prob) <= 1.0
        assert risk_cat == classify_risk(float(prob))

    res_page = client.get(f"/api/predictions/{run1_id}/results?page=1&page_size=50", headers=headers)
    assert res_page.status_code == 200, res_page.text
    res_json = res_page.json()
    assert res_json["source_type"] == "canonical"
    assert res_json["total"] == 1918
    assert all(item["source_type"] == "canonical" for item in res_json["items"])

    exp_res = client.get(f"/api/predictions/{run1_id}/export", headers=headers)
    assert exp_res.status_code == 200
    parsed_export = list(csv.DictReader(io.StringIO(exp_res.text)))
    assert len(parsed_export) == 1918
    assert all(r["source_type"] == "canonical" for r in parsed_export)

    # 7. Repeated prediction run guard prevents accidental duplicate execution
    dup_run = client.post("/api/predictions/canonical/run", json={}, headers=headers)
    assert dup_run.status_code == 409

    # Explicit rerun creates a second immutable historical run while preserving first & imported runs
    rerun_res = client.post(
        "/api/predictions/canonical/run",
        json={"allow_rerun": True, "notes": "Confirmed canonical rerun"},
        headers=headers,
    )
    assert rerun_res.status_code == 200, rerun_res.text
    run2_id = rerun_res.json()["run_id"]
    assert run2_id != run1_id

    # 6. Prediction history & source identification + isolation from imported reports/CLV
    hist = client.get("/api/predictions", headers=headers).json()
    assert hist["total_runs"] == 3  # 1 imported + 2 canonical
    assert hist["total_predictions"] == 2 + 1918 + 1918
    by_id = {r["run_id"]: r for r in hist["runs"]}
    assert by_id[imp_run["run_id"]]["source_type"] == "imported"
    assert by_id[run1_id]["source_type"] == "canonical"
    assert by_id[run2_id]["source_type"] == "canonical"

    # Imported Value & Risk reports must stay strictly scoped to imported predictions (2 orgs, not 1918 canonical)
    imp_risk_rep = ReportService.get_risk_report(source_type="imported")
    assert all(row["batch_id"] != CANONICAL_BATCH_ID for row in imp_risk_rep.table_rows)
    assert len(imp_risk_rep.table_rows) == 2

    val_imp = ValueService.get_overview(source_type="imported")
    assert val_imp.kpis.total_customers == 2


# ── Tests 8–9: Database-Level Duplicate Protection & Concurrency ──────────────


def test_8_database_unique_organization_id_constraint_and_safe_migration(isolated_db: ImportStorage, tmp_path: Path):
    assert isolated_db.has_unique_organization_index() is True

    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")
    batch_id = _import_batch_via_api(client, headers, "uniq_base.csv", [920001, 920002])

    # Direct DB insert of an already-existing organization_id must fail at DuckDB index layer
    con = isolated_db.connect()
    try:
        with pytest.raises(duckdb.ConstraintException):
            con.execute(
                """
                INSERT INTO imported_customers (
                    import_record_id, batch_id, organization_id, row_number,
                    warnings_json, raw_payload_json, imported_at
                ) VALUES (?, ?, ?, ?, '[]', '{}', CURRENT_TIMESTAMP)
                """,
                [str(uuid.uuid4()), batch_id, 920001, 99],
            )
    finally:
        con.close()

    # Safe pre-migration inspection: DB with existing duplicate rows raises without deleting records
    legacy_db = tmp_path / "legacy_dups.duckdb"
    lcon = duckdb.connect(str(legacy_db))
    lcon.execute(
        """
        CREATE TABLE imported_customers (
            import_record_id VARCHAR PRIMARY KEY,
            batch_id VARCHAR NOT NULL,
            organization_id BIGINT NOT NULL,
            row_number INTEGER NOT NULL,
            industry VARCHAR, plan_tier VARCHAR, country VARCHAR, employee_band VARCHAR,
            acquisition_channel VARCHAR, historical_paid_revenue DOUBLE,
            customer_tenure_days INTEGER, subscription_age_days INTEGER,
            total_users INTEGER, active_user_ratio DOUBLE,
            warnings_json VARCHAR NOT NULL, raw_payload_json VARCHAR NOT NULL,
            imported_at TIMESTAMP NOT NULL
        )
        """
    )
    lcon.execute(
        """
        INSERT INTO imported_customers VALUES
        ('r1', 'B1', 555001, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, '[]', '{}', CURRENT_TIMESTAMP),
        ('r2', 'B2', 555001, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, '[]', '{}', CURRENT_TIMESTAMP)
        """
    )
    lcon.close()

    with pytest.raises(RuntimeError, match="existing duplicates"):
        ImportStorage(legacy_db)

    # Confirm neither duplicate row was deleted during aborted migration
    check_con = duckdb.connect(str(legacy_db))
    try:
        assert check_con.execute("SELECT COUNT(*) FROM imported_customers").fetchone()[0] == 2
    finally:
        check_con.close()


def test_9_concurrent_duplicate_import_handling(isolated_db: ImportStorage):
    # Stage two separate CSV files that contain overlapping organization_id=930002
    v1 = ImportService.validate_csv(
        "concurrent_a.csv",
        _build_compatible_csv_bytes([930001, 930002]),
        uploaded_by="admin",
        storage=isolated_db,
    )
    v2 = ImportService.validate_csv(
        "concurrent_b.csv",
        _build_compatible_csv_bytes([930002, 930003]),
        uploaded_by="admin",
        storage=isolated_db,
    )

    def _run_confirm(val_id: str, policy: str):
        return ImportService.confirm_import(
            ImportConfirmRequest(validation_id=val_id, duplicate_policy=policy),
            confirmed_by="admin",
            storage=isolated_db,
        )

    # Test fail_on_duplicate under concurrent threads -> exactly 1 succeeds, 1 rejects cleanly with 409
    outcomes = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_run_confirm, v1.validation_id, "fail_on_duplicate")
        f2 = pool.submit(_run_confirm, v2.validation_id, "fail_on_duplicate")
        for fut in (f1, f2):
            try:
                outcomes.append(("ok", fut.result()))
            except Exception as exc:
                outcomes.append(("err", exc))

    ok_runs = [x[1] for x in outcomes if x[0] == "ok"]
    err_runs = [x[1] for x in outcomes if x[0] == "err"]
    assert len(ok_runs) == 1
    assert len(err_runs) == 1
    assert getattr(err_runs[0], "status_code", None) == 409

    # Test concurrent 'skip' policy -> 0 duplicate orgs persisted, no exception or partial batch corruption
    v3 = ImportService.validate_csv(
        "concurrent_c.csv",
        _build_compatible_csv_bytes([940001, 940002]),
        uploaded_by="admin",
        storage=isolated_db,
    )
    v4 = ImportService.validate_csv(
        "concurrent_d.csv",
        _build_compatible_csv_bytes([940002, 940003]),
        uploaded_by="admin",
        storage=isolated_db,
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        r3, r4 = list(pool.map(lambda vid: _run_confirm(vid, "skip"), [v3.validation_id, v4.validation_id]))
    assert r3.imported_rows + r4.imported_rows == 3  # 940001, 940002, 940003 imported once total

    con = isolated_db.connect()
    try:
        dups = con.execute(
            "SELECT organization_id FROM imported_customers GROUP BY organization_id HAVING COUNT(*) > 1"
        ).fetchall()
        assert dups == []
    finally:
        con.close()


# ── Tests 10–12: Staged Validation TTL, Preservation & Restart Behavior ──────


def test_10_and_11_staged_validation_ttl_boundaries_restart_and_preservation(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "ttl_test.duckdb"
    monkeypatch.setenv("IMPORT_DB_PATH", str(db_path))
    monkeypatch.setenv("STAGED_VALIDATION_TTL_HOURS", "24")
    import_storage_mod._default_storage = None
    import_storage_mod._last_env_db_path = ""
    store = import_storage_mod.get_import_storage()

    try:
        # 1. Commit a real import batch + prediction run (must NEVER be deleted by TTL cleanup)
        v_committed = ImportService.validate_csv(
            "committed_batch.csv",
            _build_compatible_csv_bytes([950001, 950002]),
            uploaded_by="admin",
            storage=store,
        )
        batch_summary = ImportService.confirm_import(
            ImportConfirmRequest(validation_id=v_committed.validation_id, duplicate_policy="skip"),
            confirmed_by="admin",
            storage=store,
        )
        pred_run = PredictionService.run_prediction(
            req=PredictionRunRequest(batch_id=batch_summary.batch_id),
            executed_by="admin",
            storage=store,
        )

        # 2. Stage two unconsumed validations: one 25h old (expired), one 23h old (recent boundary)
        v_old = ImportService.validate_csv(
            "expired_unconsumed.csv",
            _build_compatible_csv_bytes([950101]),
            uploaded_by="admin",
            storage=store,
        )
        v_recent = ImportService.validate_csv(
            "recent_unconsumed.csv",
            _build_compatible_csv_bytes([950102]),
            uploaded_by="admin",
            storage=store,
        )

        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        con = store.connect()
        try:
            con.execute(
                "UPDATE staged_validations SET created_at = ? WHERE validation_id = ?",
                [now_utc - timedelta(hours=25), v_old.validation_id],
            )
            con.execute(
                "UPDATE staged_validations SET created_at = ? WHERE validation_id = ?",
                [now_utc - timedelta(hours=23, minutes=50), v_recent.validation_id],
            )
            con.execute(
                "UPDATE staged_validations SET created_at = ? WHERE validation_id = ?",
                [now_utc - timedelta(hours=26), v_committed.validation_id],
            )
        finally:
            con.close()

        # Simulate DB / server restart by instantiating a new ImportStorage on the same DuckDB file
        restarted_store = ImportStorage(db_path)

        con2 = restarted_store.connect()
        try:
            remaining_ids = {
                r[0] for r in con2.execute("SELECT validation_id FROM staged_validations").fetchall()
            }
            assert v_old.validation_id not in remaining_ids
            assert v_committed.validation_id not in remaining_ids
            assert v_recent.validation_id in remaining_ids  # Recent boundary preserved!

            # Committed import batch, customers, prediction runs & results must be 100% preserved
            assert con2.execute("SELECT COUNT(*) FROM import_batches").fetchone()[0] == 1
            assert con2.execute("SELECT COUNT(*) FROM imported_customers").fetchone()[0] == 2
            assert con2.execute("SELECT COUNT(*) FROM prediction_runs").fetchone()[0] == 1
            assert con2.execute("SELECT COUNT(*) FROM prediction_results").fetchone()[0] == 2

            # Cleanup activity recorded in security_audit_logs
            audit_rows = con2.execute(
                "SELECT action, metadata_json FROM security_audit_logs WHERE action = 'STAGED_VALIDATION_TTL_CLEANUP'"
            ).fetchall()
            assert len(audit_rows) >= 1
            assert '"deleted_count": 2' in audit_rows[-1][1]
        finally:
            con2.close()

        # Confirming an expired unconsumed session before cleanup hits 410 GONE cleanly
        v_exp_direct = ImportService.validate_csv(
            "expired_confirm.csv",
            _build_compatible_csv_bytes([950103]),
            uploaded_by="admin",
            storage=restarted_store,
        )
        con3 = restarted_store.connect()
        try:
            con3.execute(
                "UPDATE staged_validations SET created_at = ? WHERE validation_id = ?",
                [datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=30), v_exp_direct.validation_id],
            )
        finally:
            con3.close()

        with pytest.raises(Exception) as exc_info:
            ImportService.confirm_import(
                ImportConfirmRequest(validation_id=v_exp_direct.validation_id, duplicate_policy="skip"),
                confirmed_by="admin",
                storage=restarted_store,
            )
        assert getattr(exc_info.value, "status_code", None) == 410
        assert pred_run.success_count == 2
    finally:
        import_storage_mod._default_storage = None
        import_storage_mod._last_env_db_path = ""


def test_12_canonical_assets_and_checksum_strictly_preserved():
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        assert sum(1 for _ in fh) - 1 == 1918


def test_11b_pre_migration_snapshot_preserves_existing_imported_batches_and_history(tmp_path: Path):
    """Verifies non-destructive Phase 10B migration preserves legacy batches, customers, runs, and results."""
    legacy_db = tmp_path / "legacy_pre10b.duckdb"
    con = duckdb.connect(str(legacy_db))
    con.execute(
        """
        CREATE TABLE staged_validations (
            validation_id VARCHAR PRIMARY KEY, filename VARCHAR NOT NULL, file_hash VARCHAR NOT NULL,
            file_size_bytes BIGINT NOT NULL, uploaded_by VARCHAR NOT NULL, created_at TIMESTAMP NOT NULL,
            total_rows INTEGER NOT NULL, valid_rows INTEGER NOT NULL, invalid_rows INTEGER NOT NULL,
            duplicate_rows INTEGER NOT NULL, warning_count INTEGER NOT NULL, model_ready BOOLEAN NOT NULL,
            summary_json VARCHAR NOT NULL, validated_rows_json VARCHAR NOT NULL, consumed BOOLEAN NOT NULL DEFAULT FALSE
        );
        CREATE TABLE import_batches (
            batch_id VARCHAR PRIMARY KEY, validation_id VARCHAR NOT NULL, filename VARCHAR NOT NULL,
            file_hash VARCHAR NOT NULL, file_size_bytes BIGINT NOT NULL, uploaded_at TIMESTAMP NOT NULL,
            uploaded_by VARCHAR NOT NULL, total_rows INTEGER NOT NULL, valid_rows INTEGER NOT NULL,
            imported_rows INTEGER NOT NULL, skipped_rows INTEGER NOT NULL, invalid_rows INTEGER NOT NULL,
            duplicate_rows INTEGER NOT NULL, warning_count INTEGER NOT NULL, model_ready BOOLEAN NOT NULL,
            missing_model_features_json VARCHAR NOT NULL, unexpected_columns_json VARCHAR NOT NULL,
            status VARCHAR NOT NULL, duplicate_policy VARCHAR NOT NULL, summary_json VARCHAR NOT NULL
        );
        CREATE TABLE imported_customers (
            import_record_id VARCHAR PRIMARY KEY, batch_id VARCHAR NOT NULL, organization_id BIGINT NOT NULL,
            row_number INTEGER NOT NULL, industry VARCHAR, plan_tier VARCHAR, country VARCHAR,
            employee_band VARCHAR, acquisition_channel VARCHAR, historical_paid_revenue DOUBLE,
            customer_tenure_days INTEGER, subscription_age_days INTEGER, total_users INTEGER,
            active_user_ratio DOUBLE, warnings_json VARCHAR NOT NULL, raw_payload_json VARCHAR NOT NULL,
            imported_at TIMESTAMP NOT NULL
        );
        CREATE TABLE prediction_runs (
            run_id VARCHAR PRIMARY KEY, batch_id VARCHAR NOT NULL, model_artifact VARCHAR NOT NULL,
            model_sha256 VARCHAR NOT NULL, executed_at TIMESTAMP NOT NULL, executed_by VARCHAR NOT NULL,
            total_eligible INTEGER NOT NULL, success_count INTEGER NOT NULL, failed_count INTEGER NOT NULL,
            high_risk_count INTEGER NOT NULL, medium_risk_count INTEGER NOT NULL, low_risk_count INTEGER NOT NULL,
            avg_churn_probability DOUBLE NOT NULL, status VARCHAR NOT NULL, notes VARCHAR
        );
        CREATE TABLE prediction_results (
            prediction_id VARCHAR PRIMARY KEY, run_id VARCHAR NOT NULL, batch_id VARCHAR NOT NULL,
            organization_id BIGINT NOT NULL, predicted_churn_probability DOUBLE NOT NULL,
            risk_category VARCHAR NOT NULL, predicted_at TIMESTAMP NOT NULL,
            industry VARCHAR, plan_tier VARCHAR, country VARCHAR, employee_band VARCHAR,
            customer_tenure_days INTEGER, subscription_age_days INTEGER, historical_paid_revenue DOUBLE,
            UNIQUE (run_id, organization_id)
        );
        INSERT INTO import_batches VALUES
        ('IMP-LEGACY-01', 'VAL-LEG-01', 'legacy.csv', 'hash1', 512, CURRENT_TIMESTAMP, 'admin',
         2, 2, 2, 0, 0, 0, 0, TRUE, '[]', '[]', 'Completed', 'skip', '{}');
        INSERT INTO imported_customers VALUES
        ('rec-1', 'IMP-LEGACY-01', 960001, 1, 'software', 'team', 'US', '11-50', 'organic', 12000.0, 200, 100, 10, 0.8, '[]', '{}', CURRENT_TIMESTAMP),
        ('rec-2', 'IMP-LEGACY-01', 960002, 2, 'retail', 'starter', 'GB', '1-10', 'referral', 3000.0, 90, 45, 4, 0.5, '[]', '{}', CURRENT_TIMESTAMP);
        INSERT INTO prediction_runs VALUES
        ('PRED-LEGACY-01', 'IMP-LEGACY-01', 'gradient_boosting_initial.pkl', 'sha', CURRENT_TIMESTAMP, 'admin',
         2, 2, 0, 1, 0, 1, 0.45, 'Completed', NULL);
        INSERT INTO prediction_results VALUES
        ('pr-1', 'PRED-LEGACY-01', 'IMP-LEGACY-01', 960001, 0.72, 'High Risk', CURRENT_TIMESTAMP, 'software', 'team', 'US', '11-50', 200, 100, 12000.0),
        ('pr-2', 'PRED-LEGACY-01', 'IMP-LEGACY-01', 960002, 0.18, 'Low Risk', CURRENT_TIMESTAMP, 'retail', 'starter', 'GB', '1-10', 90, 45, 3000.0);
        """
    )
    con.close()

    migrated = ImportStorage(legacy_db)
    assert migrated.has_unique_organization_index() is True

    batches = PredictionService.list_batches(storage=migrated)
    assert batches.total_batches == 1
    history = PredictionService.list_runs(storage=migrated)
    assert history.total_runs == 1
    assert history.runs[0].source_type == "imported"

    imp_hist = ImportService.list_history(storage=migrated)
    assert imp_hist.total_batches == 1
    assert imp_hist.total_imported_rows == 2
