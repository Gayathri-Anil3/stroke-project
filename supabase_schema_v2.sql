-- ============================================================
--  Stroke Risk Prediction System – Supabase Schema v2
--  Run this in the Supabase SQL Editor (Database → SQL Editor)
--  This expands the existing schema to include advanced features.
-- ============================================================

-- --------------------------------------------------------
-- 1. ADMIN_USERS table (Replaces 'admin')
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_users (
    id          BIGSERIAL PRIMARY KEY,
    username    TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active',  -- 'active' | 'inactive'
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Seed an initial admin account
-- CHANGE THIS PASSWORD LATER!
INSERT INTO public.admin_users (username, email, password, status)
VALUES ('Super Admin', 'admin@hospital.com', 'Admin@1234', 'active')
ON CONFLICT (email) DO NOTHING;

-- If you ran v1, you might want to drop the old admin table.
-- DROP TABLE IF EXISTS public.admin;

-- --------------------------------------------------------
-- 2. DOCTORS table (from v1)
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.doctors (
    id              BIGSERIAL PRIMARY KEY,
    username        TEXT        NOT NULL,
    specialization  TEXT        NOT NULL,   -- 'cardiology' | 'neurology'
    email           TEXT        NOT NULL UNIQUE,
    phone           TEXT,
    password        TEXT        NOT NULL,
    status          TEXT        NOT NULL DEFAULT 'active',  -- 'active' | 'inactive'
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 3. PATIENTS table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.patients (
    id                  BIGSERIAL PRIMARY KEY,
    name                TEXT        NOT NULL,
    email               TEXT        NOT NULL UNIQUE,
    password            TEXT        NOT NULL,
    phone               TEXT,
    assigned_doctor_id  BIGINT      REFERENCES public.doctors(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 4. PREDICTIONS table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.predictions (
    id                  BIGSERIAL PRIMARY KEY,
    patient_id          BIGINT      NOT NULL REFERENCES public.patients(id) ON DELETE CASCADE,
    age                 INT,
    gender              TEXT,
    hypertension        INT,
    heart_disease       INT,
    ever_married        TEXT,
    work_type           TEXT,
    residence_type      TEXT,
    smoking_status      TEXT,
    height              FLOAT,
    weight              FLOAT,
    bmi                 FLOAT,
    systolic_bp         FLOAT,
    diastolic_bp        FLOAT,
    fasting_glucose     FLOAT,
    hba1c               FLOAT,
    ldl                 FLOAT,
    hdl                 FLOAT,
    triglycerides       FLOAT,
    total_cholesterol   FLOAT,
    family_history      BOOLEAN,
    stress_level        TEXT,
    physical_activity   TEXT,
    probability         FLOAT       NOT NULL,
    risk_level          TEXT        NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 5. Row Level Security (RLS)
--    The Flask backend uses the SERVICE ROLE key which
--    bypasses RLS automatically. We enable RLS on all 
--    tables and deny public access for safety.
-- --------------------------------------------------------
ALTER TABLE public.admin_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctors     ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.patients    ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.predictions ENABLE ROW LEVEL SECURITY;

-- Drop existing policies first (allows re-running this script safely)
DROP POLICY IF EXISTS "No public access - admin_users" ON public.admin_users;
DROP POLICY IF EXISTS "No public access - doctors"     ON public.doctors;
DROP POLICY IF EXISTS "No public access - patients"    ON public.patients;
DROP POLICY IF EXISTS "No public access - predictions" ON public.predictions;

CREATE POLICY "No public access - admin_users" ON public.admin_users FOR ALL USING (false);
CREATE POLICY "No public access - doctors"     ON public.doctors     FOR ALL USING (false);
CREATE POLICY "No public access - patients"    ON public.patients    FOR ALL USING (false);
CREATE POLICY "No public access - predictions" ON public.predictions FOR ALL USING (false);
