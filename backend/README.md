# BeautyTrend backend

The API can load its normalized data from PostgreSQL for hosting. The original CSV/XLSX files remain the import source. Without `DATABASE_URL`, local development continues to read those files directly.

## PostgreSQL setup

1. Create a PostgreSQL database with your provider (for example, Neon, Supabase, or a local PostgreSQL server).
2. Open PowerShell in this `backend` folder and install the driver:

```powershell
python -m pip install -r requirements.txt
```

3. In the project root, run `neon env pull` if `neon deploy` has not already pulled the variables. The backend and importer read `DATABASE_URL` from the root `.env` or `.env.local` automatically. The API uses the pooled URL; the importer prefers `DATABASE_URL_UNPOOLED` for bulk loading. These files are ignored by Git.

To set the connection manually instead, keep it private and do not put it in frontend code or commit it to Git:

```powershell
$env:DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
```

4. Import or replace the database contents from the project-level `dataset` folder:

```powershell
python import_dataset.py
```

The import creates the `beauty_sales` table and indexes, then replaces its rows with the normalized dataset.

5. Start the API with the same connection variable in that PowerShell session:

```powershell
python server.py
```

Check `http://localhost:8000/api/health`. Existing `/api/...` routes and response shapes remain compatible with the frontend.

## Local CSV fallback

If `DATABASE_URL` is not set, run `python server.py` as before. The API reads the CSV/XLSX files from the project-level `dataset` directory. On hosted deployment, set `DATABASE_URL` in the service's secret/environment settings and install `requirements.txt`; deploy the backend and keep the database connection string private.

## Dataset and API notes

The backend loads normalized rows once when it starts or handles its first dataset request. PostgreSQL replaces the CSV/XLSX files as the hosted data source; the existing Python aggregation code and frontend API contracts are retained. For a larger dataset or heavier traffic, the next optimization would be to move filtering and aggregation into SQL queries rather than loading all rows into application memory.

`DATASET_DIR` can point to another source folder for importing. `PORT` controls the HTTP port. If the frontend uses another origin, set `CORS_ORIGINS` to comma-separated allowed frontend origins.

