# 🚀 Rearc Data Engineering Quest – Complete Solution (Parts 1–4)

This repository contains my complete implementation of the **Rearc Data Engineering Quest**, covering all four required parts:  
data ingestion, API collection, analytics, and AWS infrastructure deployment using CDK.

---

# 📁 Project Structure

```
rearc-quest/
│
├── scripts/
│   ├── sync_s3.py          # Part 1 – Sync dataset to S3 (manifest-based)
│   └── fetch_api.py        # Part 2 – Fetch API + store JSON into S3
│
├── analysis/
│   ├── analysis.py         # Part 3 – Analytics pipeline (pandas)
│   └── analysis.ipynb      # Jupyter notebook version of analysis
│
├── lambda/
│   └── lambda_handler.py   # Lambda that runs Part 1 + Part 2
│
├── cdk/
│   ├── app.py              # CDK App entrypoint
│   └── stack.py            # CDK Stack (S3, SQS, Lambda, EventRule)
│
├── requirements.txt        # Project dependencies
└── README.md               # This file
```

---

# 🧩 Part 1 — Sync Remote Dataset into S3  
**File:** `scripts/sync_s3.py`

This script downloads files from a remote dataset index and syncs them into an S3 bucket.

### ✔ Features:
- Supports **JSON index** or **HTML index**  
- Parses `<a href>` tags using BeautifulSoup  
- Maintains a **manifest.json** in S3  
- Uploads **new or changed files only**  
- Detects **deletions** and removes them from S3  
- Uses ETag, Content-Length, and MD5 checksum to detect changes

### 🔧 Required Environment Variables:
```
SOURCE_INDEX_URL
S3_BUCKET
MANIFEST_KEY (optional, default: manifest.json)
S3_PREFIX (optional)
AWS_REGION (optional)
```

Run locally:

```
export S3_BUCKET=your-bucket
export SOURCE_INDEX_URL=https://example.com/index.json
python scripts/sync_s3.py
```

---

# 🌎 Part 2 — Fetch API and Store JSON in S3  
**File:** `scripts/fetch_api.py`

This script calls a REST API, retrieves JSON, and saves the response to S3.

### ✔ Features:
- Supports GET/POST (configurable)
- Optional custom headers + query params
- Handles both JSON and plain text responses

### 🔧 Environment Variables:
```
API_URL
S3_BUCKET
API_S3_KEY
METHOD (optional, default: GET)
HEADERS_JSON (optional)
PARAMS_JSON (optional)
AWS_REGION
```

Run locally:

```
export API_URL=https://example.com/api
export API_S3_KEY=data/population.json
python scripts/fetch_api.py
```

---

# 📊 Part 3 — Analysis with Pandas  
**Files:**
- `analysis/analysis.py`
- `analysis/analysis.ipynb`

### ✔ Outputs generated:
| File | Description |
|------|-------------|
| `population_stats.json` | Mean & StdDev for population (2013–2018) |
| `best_years.csv`        | Best year per `series_id` |
| `joined_report.csv`     | Time series joined with population data |

### 🔧 Env Variables:
```
S3_BUCKET
TIME_SERIES_KEY
API_S3_KEY
OUTPUT_PREFIX (optional, default: reports/)
AWS_REGION
```

Run:

```
python analysis/analysis.py
```

---

# 🏗️ Part 4 — AWS Infrastructure (CDK)

**Files:**
- `cdk/app.py`
- `cdk/stack.py`

This deploys the full pipeline in AWS:

### 🧱 Resources created:
- **S3 Bucket** – stores datasets + API JSON  
- **SQS Queue** – receives notifications when JSON files are created  
- **Lambda Function** – runs Part 1 + Part 2  
- **EventBridge Rule** – triggers Lambda every 24 hours  
- **S3 → SQS Notification** – for JSON creates under `/data/`

### ⬇️ Deploy Steps

```
cd cdk
pip install -r ../requirements.txt
cdk bootstrap
cdk synth
cdk deploy
```

---

# 📦 Local Setup

### Install dependencies
```
pip install -r requirements.txt
```

### Configure AWS credentials
Use any of the following:
- `aws configure`
- Environment variables
- Instance/role-based credentials

---

# 🙌 Thank You

Thank you for reviewing my solution!  
If you have any questions or want clarifications, feel free to reach out.
