import os
import pandas as pd
from urllib.parse import quote_plus
from dotenv import load_dotenv
from sqlalchemy import create_engine, types

# 1. Load MySQL credentials safely from .env
load_dotenv()
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASS = os.getenv("MYSQL_PASS")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "pharma_glp1")

if not MYSQL_USER or not MYSQL_PASS:
    raise ValueError("Bhai .env file mein MYSQL_USER ya MYSQL_PASS missing hai!")

# 2. Read both years & add a year tag (original CSVs mein year column nahi hai)
print("Reading 2023 & 2024 CSVs...")
df_2023 = pd.read_csv("data_raw/partd_2023_glp1.csv", low_memory=False)
df_2024 = pd.read_csv("data_raw/partd_2024_glp1.csv", low_memory=False)

df_2023["data_year"] = 2023
df_2024["data_year"] = 2024

df = pd.concat([df_2023, df_2024], ignore_index=True)

# 3. Keep only analysis-relevant columns & rename to clean snake_case
col_map = {
    "Prscrbr_NPI": "npi",
    "Prscrbr_Last_Org_Name": "last_name",
    "Prscrbr_First_Name": "first_name",
    "Prscrbr_City": "city",
    "Prscrbr_State_Abrvtn": "state",
    "Prscrbr_Type": "specialty",
    "Brnd_Name": "brand_name",
    "Gnrc_Name": "generic_name",
    "Tot_Clms": "tot_clms",
    "Tot_30day_Fills": "tot_30day_fills",
    "Tot_Day_Suply": "tot_day_supply",
    "Tot_Drug_Cst": "tot_drug_cost",
    "Tot_Benes": "tot_benes",
    "GE65_Tot_Clms": "ge65_tot_clms",
    "GE65_Tot_Drug_Cst": "ge65_tot_drug_cost",
    "data_year": "data_year",
}
df = df[list(col_map.keys())].rename(columns=col_map)

# 4. Data Cleaning (Types + CMS Privacy Rules)
# WHY CHAR(10) for NPI? Ye ID hai (Aadhaar jaisa), ispe math nahi karna & leading zeros nahi udne chahiye.
df["npi"] = df["npi"].astype(str).str.strip().str.zfill(10)

text_cols = ["last_name", "first_name", "city", "state", "specialty", "brand_name", "generic_name"]
for c in text_cols:
    df[c] = df[c].astype("string").str.strip()
    df.loc[df[c] == "", c] = pd.NA

# WHY coerce -> NaN -> SQL NULL (never 0)?
# CMS 1-10 patient counts ko privacy ke liye blank chhodta hai. 0 bhar diya toh averages jhoote ho jayenge.
num_cols = [
    "tot_clms", "tot_30day_fills", "tot_day_supply", "tot_drug_cost",
    "tot_benes", "ge65_tot_clms", "ge65_tot_drug_cost"
]
for c in num_cols:
    df[c] = pd.to_numeric(df[c], errors="coerce")

# 5. Pre-Load Audit (Load karne se pehle data verify karna = Good Analyst habit)
print("\n=== PRE-LOAD AUDIT ===")
print(f"Total combined rows: {len(df):,}")
print("\nRows by Year & Brand:")
print(df.groupby(["data_year", "brand_name"]).size())
print("\nSuppressed (NULL) values count:")
print(df[["tot_benes", "ge65_tot_clms", "ge65_tot_drug_cost"]].isna().sum())

# 6. Bulk Load into MySQL (`stg_partd_glp1` = Staging Table)
print("\nLoading into MySQL table `stg_partd_glp1` (20-40 seconds lagenge)...")
engine = create_engine(
    f"mysql+pymysql://{MYSQL_USER}:{quote_plus(MYSQL_PASS)}@{MYSQL_HOST}:{MYSQL_PORT}/{DB_NAME}"
)

# WHY DECIMAL for money instead of FLOAT? FLOAT binary rounding error deta hai (e.g. 0.1 + 0.2 = 0.30000000004).
sql_types = {
    "npi": types.CHAR(10),
    "last_name": types.VARCHAR(100),
    "first_name": types.VARCHAR(60),
    "city": types.VARCHAR(60),
    "state": types.CHAR(2),
    "specialty": types.VARCHAR(100),
    "brand_name": types.VARCHAR(30),
    "generic_name": types.VARCHAR(50),
    "tot_clms": types.INTEGER(),
    "tot_30day_fills": types.DECIMAL(12, 2),
    "tot_day_supply": types.INTEGER(),
    "tot_drug_cost": types.DECIMAL(14, 2),
    "tot_benes": types.INTEGER(),
    "ge65_tot_clms": types.INTEGER(),
    "ge65_tot_drug_cost": types.DECIMAL(14, 2),
    "data_year": types.SMALLINT(),
}

df.to_sql(
    name="stg_partd_glp1",
    con=engine,
    if_exists="replace",
    index=False,
    dtype=sql_types,
    chunksize=2000,
    method="multi"
)

print("\n✅ STAGE 1 DONE! Table `pharma_glp1.stg_partd_glp1` is live in MySQL.")