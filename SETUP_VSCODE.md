# Run this project on your PC in VS Code

Muse cannot open or run code directly on your PC — you have to run these
5 steps yourself in VS Code. They take about 10 minutes the first time.

## Requirements — install these first

| What | Why | Link / check |
|---|---|---|
| Python 3.12 (or 3.11+) | The ETL is Python | `python --version` should print 3.11 or higher |
| VS Code | Editor | code.visualstudio.com |
| VS Code extension: Python (Microsoft) | Run + debug Python in VS Code | Extensions tab, search "Python" |
| Git | To download the repo | `git --version` |
| Docker Desktop (optional, only for MySQL) | Runs MySQL in a container | docker.com/products/docker-desktop |

**Without Docker also works** — the SQLite fallback runs the same ETL code
and is how the project was verified. MySQL is only needed if you want the
real MySQL + Power BI path.

## Steps

### 1. Clone the repo

```bash
git clone https://github.com/aftab8099/food-order-etl-pipeline.git
cd food-order-etl-pipeline
code .
```

### 2. Create a virtual environment (in VS Code terminal: Ctrl + `)

```bash
python -m venv .venv
.venv\Scripts\activate
```

VS Code will usually ask "Select interpreter" — pick `.venv`.

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

This installs `pandas`, `mysql-connector-python`, `matplotlib`, `pytest`.

### 4. Generate data + run the ETL (SQLite — no Docker needed)

```bash
python etl/generate_data.py
python etl/run_sqlite.py --fresh
```

You should see: **5,350 rows read, 5,200 loaded, 150 rejected**.
The database is created at `data/food_orders.db`.

### 5. Run the tests

```bash
python -m pytest tests/ -q
```

You should see: **18 passed**.

## MySQL path (only if Docker Desktop is installed)

```bash
copy .env.example .env
docker compose up -d
python -m etl.run --mysql --fresh
```

Then connect Power BI Desktop to `localhost:3306`, database `food_orders`
— full steps are in `powerbi/README-POWERBI.md`.

## If something fails

| Error | Fix |
|---|---|
| `python is not recognized` | Reinstall Python and tick "Add Python to PATH" |
| `pip install` fails | `python -m pip install --upgrade pip`, then retry |
| `docker: command not found` | Install Docker Desktop, or use the SQLite steps above |
| `ModuleNotFoundError: pandas` | You forgot step 2/3 — activate `.venv` first, then `pip install -r requirements.txt` |

## Running on GitHub

Every push to `main` runs the same steps automatically via GitHub Actions
(`.github/workflows/ci.yml`): generate data → ETL → pytest. Check it under
the repo's **Actions** tab — a green tick means the code runs on GitHub too.
