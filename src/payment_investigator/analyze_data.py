"""Load, validate, and summarize the synthetic transaction CSV with pandas."""

from pathlib import Path

import pandas as pd


DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "synthetic"
    / "transactions.csv"
)
REQUIRED_COLUMNS = {
    "transaction_id",
    "created_at",
    "amount",
    "currency",
    "status",
    "payment_method",
    "processor",
    "attempt_number",
    "error_code",
}
VALID_STATUSES = {"succeeded", "failed", "pending"}


def load_transactions(path: Path = DATA_PATH) -> pd.DataFrame:
    """Read CSV and normalize columns that need numeric or datetime types."""
    frame = pd.read_csv(path)
    missing_columns = REQUIRED_COLUMNS - set(frame.columns)
    if missing_columns:
        raise ValueError(f"CSV is missing required columns: {sorted(missing_columns)}")

    frame["created_at"] = pd.to_datetime(frame["created_at"], utc=True, errors="coerce")
    frame["amount"] = pd.to_numeric(frame["amount"], errors="coerce")
    frame["attempt_number"] = pd.to_numeric(
        frame["attempt_number"], errors="coerce", downcast="integer"
    )
    for column in ("currency", "status", "payment_method", "processor", "error_code"):
        frame[column] = frame[column].fillna("").astype("string").str.strip()

    return frame


def validate_transactions(frame: pd.DataFrame) -> dict[str, int]:
    """Count data-quality issues without silently dropping any source rows."""
    return {
        "rows": len(frame),
        "missing_transaction_ids": int(
            frame["transaction_id"].isna().sum()
            + frame["transaction_id"].astype("string").str.strip().eq("").sum()
        ),
        "duplicate_transaction_ids": int(
            frame["transaction_id"].duplicated(keep=False).sum()
        ),
        "invalid_timestamps": int(frame["created_at"].isna().sum()),
        "invalid_or_nonpositive_amounts": int(
            (frame["amount"].isna() | (frame["amount"] <= 0)).sum()
        ),
        "invalid_statuses": int((~frame["status"].isin(VALID_STATUSES)).sum()),
        "failed_rows_without_error_code": int(
            ((frame["status"] == "failed") & frame["error_code"].eq("")).sum()
        ),
    }


def print_summary(frame: pd.DataFrame) -> None:
    """Print basic volume, status, and error-code summaries."""
    print(f"\nLoaded {len(frame)} rows from {DATA_PATH.name}")
    print("\nData quality:")
    for issue, count in validate_transactions(frame).items():
        print(f"  {issue}: {count}")

    print("\nTransactions by status:")
    print(frame["status"].value_counts(dropna=False).to_string())

    failures = frame.loc[frame["status"] == "failed"]
    print("\nFailures by processor and error code:")
    if failures.empty:
        print("  No failed transactions found")
    else:
        grouped = (
            failures.groupby(["processor", "error_code"], dropna=False)
            .size()
            .sort_values(ascending=False)
        )
        print(grouped.to_string())


def main() -> None:
    transactions = load_transactions()
    print_summary(transactions)


if __name__ == "__main__":
    main()
