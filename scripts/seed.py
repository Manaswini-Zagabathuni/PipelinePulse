"""Deterministic seed data for local development and demos.

All records are SYNTHETIC demo data (fictional names and example.com endpoints),
not real-world data, and the script needs no internet access.

Running this script clears the tables and re-inserts a fixed scenario, so the
logical content is reproducible across runs (safe to run repeatedly). It
demonstrates:

* three data sources (two external APIs + one internal warehouse);
* a branching dataset-lineage graph
  OrdersAPI -> RawOrders -> CleanOrders -> DailySales -> RevenueSummary,
  with CustomerRevenue depending on *two* upstreams (DailySales + CleanCustomers);
* ordered pipeline steps for every pipeline;
* INPUT/OUTPUT relationships, including the same dataset used as both INPUT and
  OUTPUT by one pipeline (RevenueReconcile <-> RevenueSummary);
* one successful run and one failed run;
* one passing and one failing quality result;
* one incident attached to the failed run.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from pipelinepulse.db import SessionLocal
from pipelinepulse.enums import (
    CheckResultStatus,
    DataRole,
    IncidentStatus,
    PipelineStatus,
    RunStatus,
    Severity,
    SourceStatus,
)
from pipelinepulse.logging_config import configure_logging
from pipelinepulse.models import (
    CheckResult,
    Dataset,
    DatasetDependency,
    DataSource,
    Incident,
    Pipeline,
    PipelineRun,
    PipelineStep,
    QualityCheck,
    UsesData,
)

logger = logging.getLogger("pipelinepulse.seed")

UTC = timezone.utc
# Fixed base timestamp keeps seeded times reproducible.
T0 = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)

# Delete order respects foreign keys (children before parents).
_DELETE_ORDER = (
    Incident,
    CheckResult,
    QualityCheck,
    DatasetDependency,
    UsesData,
    PipelineRun,
    PipelineStep,
    Dataset,
    Pipeline,
    DataSource,
)


def _clear(session: Session) -> None:
    for model in _DELETE_ORDER:
        session.execute(delete(model))


def seed(session: Session) -> None:
    """Populate the database with the deterministic demo scenario."""
    _clear(session)

    # --- Data sources -------------------------------------------------------
    orders_api = DataSource(
        source_name="Orders API",
        source_type="API",
        source_location="https://api.example.com/orders",
        source_status=SourceStatus.ACTIVE,
    )
    customers_api = DataSource(
        source_name="Customers API",
        source_type="API",
        source_location="https://api.example.com/customers",
        source_status=SourceStatus.ACTIVE,
    )
    warehouse = DataSource(
        source_name="Analytics Warehouse",
        source_type="DATABASE",
        source_location="warehouse.internal:5432",
        source_status=SourceStatus.ACTIVE,
    )
    sources = [orders_api, customers_api, warehouse]
    session.add_all(sources)
    session.flush()

    # --- Datasets (each belongs to exactly one source) ----------------------
    raw_orders = Dataset(
        name="RawOrders",
        data_format="JSON",
        storage_location="/data/raw/orders/",
        source=orders_api,
    )
    clean_orders = Dataset(
        name="CleanOrders",
        data_format="PARQUET",
        storage_location="/data/clean/orders/",
        source=warehouse,
    )
    daily_sales = Dataset(
        name="DailySales",
        data_format="PARQUET",
        storage_location="/data/marts/daily_sales/",
        source=warehouse,
    )
    revenue_summary = Dataset(
        name="RevenueSummary",
        data_format="CSV",
        storage_location="/data/marts/revenue_summary/",
        source=warehouse,
    )
    raw_customers = Dataset(
        name="RawCustomers",
        data_format="JSON",
        storage_location="/data/raw/customers/",
        source=customers_api,
    )
    clean_customers = Dataset(
        name="CleanCustomers",
        data_format="PARQUET",
        storage_location="/data/clean/customers/",
        source=warehouse,
    )
    customer_revenue = Dataset(
        name="CustomerRevenue",
        data_format="CSV",
        storage_location="/data/marts/customer_revenue/",
        source=warehouse,
    )
    datasets = [
        raw_orders,
        clean_orders,
        daily_sales,
        revenue_summary,
        raw_customers,
        clean_customers,
        customer_revenue,
    ]
    session.add_all(datasets)
    session.flush()

    # --- Lineage (upstream -> downstream), branching at CustomerRevenue -----
    dependency_pairs = [
        (raw_orders, clean_orders),
        (clean_orders, daily_sales),
        (daily_sales, revenue_summary),
        (raw_customers, clean_customers),
        (clean_customers, customer_revenue),
        (daily_sales, customer_revenue),
    ]
    session.add_all(
        DatasetDependency(upstream_dataset_id=up.dataset_id, downstream_dataset_id=down.dataset_id)
        for up, down in dependency_pairs
    )

    # --- Pipelines ----------------------------------------------------------
    orders_etl = Pipeline(
        name="OrdersETL", status=PipelineStatus.ACTIVE, description="Clean raw orders."
    )
    customer_etl = Pipeline(
        name="CustomerDataETL", status=PipelineStatus.ACTIVE, description="Clean raw customers."
    )
    sales_rollup = Pipeline(
        name="SalesRollup",
        status=PipelineStatus.ACTIVE,
        description="Build daily sales and revenue marts.",
    )
    revenue_reconcile = Pipeline(
        name="RevenueReconcile",
        status=PipelineStatus.PAUSED,
        description="Reconcile the revenue summary in place.",
    )
    pipelines = [orders_etl, customer_etl, sales_rollup, revenue_reconcile]
    session.add_all(pipelines)
    session.flush()

    # --- Pipeline steps (ordered within each pipeline) ----------------------
    step_specs = [
        (
            orders_etl,
            [
                ("extract_orders", "EXTRACT"),
                ("transform_orders", "TRANSFORM"),
                ("load_clean_orders", "LOAD"),
            ],
        ),
        (
            customer_etl,
            [
                ("extract_customers", "EXTRACT"),
                ("transform_customers", "TRANSFORM"),
                ("load_clean_customers", "LOAD"),
            ],
        ),
        (
            sales_rollup,
            [
                ("build_daily_sales", "TRANSFORM"),
                ("build_revenue_summary", "TRANSFORM"),
                ("validate_marts", "VALIDATE"),
            ],
        ),
        (revenue_reconcile, [("reconcile_revenue", "TRANSFORM"), ("validate_revenue", "VALIDATE")]),
    ]
    step_count = 0
    for pipeline, steps in step_specs:
        for order, (step_name, step_type) in enumerate(steps, start=1):
            session.add(
                PipelineStep(
                    pipeline_id=pipeline.pipeline_id,
                    step_name=step_name,
                    step_type=step_type,
                    step_order=order,
                )
            )
            step_count += 1

    # --- UsesData (INPUT/OUTPUT) -------------------------------------------
    uses = [
        (orders_etl, raw_orders, DataRole.INPUT),
        (orders_etl, clean_orders, DataRole.OUTPUT),
        (customer_etl, raw_customers, DataRole.INPUT),
        (customer_etl, clean_customers, DataRole.OUTPUT),
        (sales_rollup, clean_orders, DataRole.INPUT),
        (sales_rollup, clean_customers, DataRole.INPUT),
        (sales_rollup, daily_sales, DataRole.OUTPUT),
        (sales_rollup, revenue_summary, DataRole.OUTPUT),
        (sales_rollup, customer_revenue, DataRole.OUTPUT),
        # Same dataset as both INPUT and OUTPUT of one pipeline (allowed).
        (revenue_reconcile, revenue_summary, DataRole.INPUT),
        (revenue_reconcile, revenue_summary, DataRole.OUTPUT),
    ]
    session.add_all(
        UsesData(pipeline_id=p.pipeline_id, dataset_id=d.dataset_id, data_role=role)
        for p, d, role in uses
    )

    # --- Quality checks -----------------------------------------------------
    chk_customer_null = QualityCheck(
        dataset_id=clean_customers.dataset_id,
        name="customer_id_not_null",
        check_type="NOT_NULL",
        severity=Severity.HIGH,
        description="customer_id must not be NULL.",
    )
    chk_order_unique = QualityCheck(
        dataset_id=clean_orders.dataset_id,
        name="order_id_unique",
        check_type="UNIQUE",
        severity=Severity.MEDIUM,
        description="order_id must be unique.",
    )
    session.add_all([chk_customer_null, chk_order_unique])
    session.flush()

    # --- Runs: one SUCCEEDED, one FAILED -----------------------------------
    ok_run = PipelineRun(
        pipeline_id=orders_etl.pipeline_id,
        run_no=1,
        start_time=T0,
        end_time=T0 + timedelta(minutes=4),
        status=RunStatus.SUCCEEDED,
        rows_processed=48000,
    )
    failed_run = PipelineRun(
        pipeline_id=customer_etl.pipeline_id,
        run_no=1,
        start_time=T0 + timedelta(hours=1),
        end_time=T0 + timedelta(hours=1, minutes=3),
        status=RunStatus.FAILED,
        rows_processed=12050,
    )
    session.add_all([ok_run, failed_run])
    session.flush()

    # --- Check results ------------------------------------------------------
    session.add_all(
        [
            CheckResult(
                check_id=chk_order_unique.check_id,
                run_id=ok_run.run_id,
                status=CheckResultStatus.PASS,
                failed_rows=0,
                observed_value=Decimal("0"),
                checked_at=T0 + timedelta(minutes=3),
            ),
            CheckResult(
                check_id=chk_customer_null.check_id,
                run_id=failed_run.run_id,
                status=CheckResultStatus.FAIL,
                failed_rows=126,
                observed_value=Decimal("126"),
                checked_at=T0 + timedelta(hours=1, minutes=2),
            ),
        ]
    )

    # --- Incident on the failed run ----------------------------------------
    session.add(
        Incident(
            run_id=failed_run.run_id,
            incident_type="DATA_QUALITY_FAILURE",
            severity=Severity.HIGH,
            status=IncidentStatus.OPEN,
            opened_at=T0 + timedelta(hours=1, minutes=5),
            description="CleanCustomers failed null validation (126 rows).",
        )
    )

    session.commit()
    logger.info(
        "seed complete",
        extra={
            "sources": len(sources),
            "datasets": len(datasets),
            "pipelines": len(pipelines),
            "steps": step_count,
            "dependencies": len(dependency_pairs),
        },
    )


_SUMMARY_MODELS = (
    DataSource,
    Dataset,
    Pipeline,
    PipelineStep,
    PipelineRun,
    UsesData,
    DatasetDependency,
    QualityCheck,
    CheckResult,
    Incident,
)


def summarize(session: Session) -> dict[str, int]:
    """Return row counts per table, for post-seed verification."""
    return {
        model.__tablename__: session.scalar(select(func.count()).select_from(model))
        for model in _SUMMARY_MODELS
    }


def main() -> None:
    configure_logging()
    logger.info("seeding synthetic demo data (safe to re-run)")
    with SessionLocal() as session:
        seed(session)
        counts = summarize(session)
    print("PipelinePulse synthetic demo data loaded. Row counts:")
    for table, count in counts.items():
        print(f"  {table:<20} {count}")


if __name__ == "__main__":
    main()
