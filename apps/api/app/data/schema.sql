CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS hospitals (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  source_url TEXT NOT NULL,
  retrieved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  source_sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prices (
  id BIGSERIAL PRIMARY KEY,
  hospital_id TEXT NOT NULL REFERENCES hospitals(id),
  code TEXT NOT NULL,
  code_type TEXT,
  description TEXT,
  setting TEXT,
  payer TEXT,
  plan TEXT,
  gross NUMERIC,
  cash NUMERIC,
  negotiated NUMERIC,
  min_neg NUMERIC,
  max_neg NUMERIC,
  source_file TEXT NOT NULL,
  source_row INTEGER NOT NULL,
  UNIQUE(hospital_id, code, payer, plan, source_file, source_row)
);
CREATE INDEX IF NOT EXISTS prices_hospital_code_idx ON prices(hospital_id, code);

CREATE TABLE IF NOT EXISTS ncci_ptp_edits (
  id BIGSERIAL PRIMARY KEY,
  code_1 TEXT NOT NULL,
  code_2 TEXT NOT NULL,
  modifier_indicator TEXT NOT NULL,
  effective_date DATE,
  deletion_date DATE,
  source_file TEXT NOT NULL,
  source_row INTEGER NOT NULL,
  UNIQUE(code_1, code_2, effective_date, source_file, source_row)
);
CREATE INDEX IF NOT EXISTS ncci_ptp_pair_idx ON ncci_ptp_edits(code_1, code_2);
