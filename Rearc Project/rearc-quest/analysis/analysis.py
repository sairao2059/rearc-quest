#!/usr/bin/env python3
"""
Part 3: Data Analytics

Loads:
- TIME_SERIES_KEY: CSV in S3 (the time-series from Part 1)
- API_S3_KEY: JSON in S3 (the population API from Part 2)

Produces:
- stats.json: mean and stddev of US population for years 2013-2018 inclusive
- best_years.csv: for each series_id, the best year and summed value
- joined_report.csv: joined rows including population where available

Env vars:
- S3_BUCKET
- TIME_SERIES_KEY (e.g., data/time_series.csv)
- API_S3_KEY (e.g., data/population.json)
- OUTPUT_PREFIX (optional, default: reports/)
"""

import os
import json
import logging
import io
import boto3
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("analysis")

S3_BUCKET = os.environ.get("S3_BUCKET")
TIME_SERIES_KEY = os.environ.get("TIME_SERIES_KEY")
API_S3_KEY = os.environ.get("API_S3_KEY")
OUTPUT_PREFIX = os.environ.get("OUTPUT_PREFIX", "reports/")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

if not S3_BUCKET or not TIME_SERIES_KEY or not API_S3_KEY:
    logger.error("S3_BUCKET, TIME_SERIES_KEY and API_S3_KEY are required.")
    raise SystemExit(1)

s3 = boto3.client("s3", region_name=AWS_REGION)


def read_s3_csv(key):
    obj = s3.get_object(Bucket=S3_BUCKET, Key=key)
    data = obj["Body"].read()
    return pd.read_csv(io.BytesIO(data))


def read_s3_json(key):
    obj = s3.get_object(Bucket=S3_BUCKET, Key=key)
    data = obj["Body"].read()
    return json.loads(data)


def save_df_to_s3(df, key):
    csv = df.to_csv(index=False)
    s3.put_object(Bucket=S3_BUCKET, Key=key, Body=csv.encode("utf-8"))
    logger.info("Saved report to s3://%s/%s", S3_BUCKET, key)


def save_json_to_s3(obj, key):
    s3.put_object(Bucket=S3_BUCKET, Key=key, Body=json.dumps(obj, indent=2).encode("utf-8"))
    logger.info("Saved JSON to s3://%s/%s", S3_BUCKET, key)


def main():
    logger.info("Reading time-series CSV from s3://%s/%s", S3_BUCKET, TIME_SERIES_KEY)
    ts_df = read_s3_csv(TIME_SERIES_KEY)

    # Basic cleaning / trimming
    ts_df.columns = [c.strip() for c in ts_df.columns]
    if "value" in ts_df.columns:
        ts_df["value"] = pd.to_numeric(ts_df["value"], errors="coerce")
    ts_df = ts_df.dropna(subset=["series_id", "year", "period", "value"])

    logger.info("Reading population JSON from s3://%s/%s", S3_BUCKET, API_S3_KEY)
    pop_json = read_s3_json(API_S3_KEY)

    # Attempt to normalize population JSON into a DataFrame.
    pop_records = None
    if isinstance(pop_json, dict):
        for path in [["pr", "data", "0", "Current"], ["data"], ["results"], ["series"]]:
            try:
                node = pop_json
                for p in path:
                    node = node[p]
                if isinstance(node, list):
                    pop_records = node
                    break
            except Exception:
                continue

    # fallback: list
    if pop_records is None:
        if isinstance(pop_json, list):
            pop_records = pop_json
        else:
            pop_records = []
            for k, v in (pop_json.items() if isinstance(pop_json, dict) else []):
                try:
                    int(k)
                    pop_records.append({"year": int(k), "value": v})
                except Exception:
                    continue

    pop_df = pd.DataFrame(pop_records)

    if "year" not in pop_df.columns:
        for col in ["date", "period", "Year"]:
            if col in pop_df.columns:
                pop_df = pop_df.rename(columns={col: "year"})
                break

    if "value" not in pop_df.columns:
        for col in ["value", "population", "pop", "valueId"]:
            if col in pop_df.columns:
                pop_df = pop_df.rename(columns={col: "value"})
                break

    if "year" in pop_df.columns:
        pop_df["year"] = pd.to_numeric(pop_df["year"], errors="coerce").astype('Int64')
    if "value" in pop_df.columns:
        pop_df["value"] = pd.to_numeric(pop_df["value"], errors="coerce")

    years_to_measure = list(range(2013, 2019))
    pop_subset = pop_df[pop_df["year"].isin(years_to_measure)]
    stats = {}

    if not pop_subset.empty and "value" in pop_subset.columns:
        stats["years"] = years_to_measure
        stats["mean"] = float(pop_subset["value"].mean())
        stats["stddev"] = float(pop_subset["value"].std())
    else:
        stats["warning"] = "Population dataframe did not contain required fields or years were missing."

    save_json_to_s3(stats, OUTPUT_PREFIX.rstrip("/") + "/population_stats.json")

    ts_df["year"] = pd.to_numeric(ts_df["year"], errors="coerce").astype('Int64')
    agg = ts_df.groupby(["series_id", "year"], dropna=True)["value"].sum().reset_index()
    idx = agg.groupby("series_id")["value"].idxmax()
    best = agg.loc[idx].reset_index(drop=True).rename(columns={"value": "summed_value"})
    save_df_to_s3(best, OUTPUT_PREFIX.rstrip("/") + "/best_years.csv")

    report = ts_df.merge(
        pop_df[["year", "value"]].rename(columns={"value": "Population"}),
        on="year", how="left"
    )

    cols = ["series_id", "year", "period", "value", "Population"]
    for c in cols:
        if c not in report.columns:
            report[c] = pd.NA

    report = report[cols]
    save_df_to_s3(report, OUTPUT_PREFIX.rstrip("/") + "/joined_report.csv")

    logger.info("Analysis complete. Reports saved under s3://%s/%s", S3_BUCKET, OUTPUT_PREFIX)


if __name__ == "__main__":
    main()