-- ============================================================
--  Stroke Risk Prediction System – Supabase Schema
--  Run this in the Supabase SQL Editor (Database → SQL Editor)
-- ============================================================

-- --------------------------------------------------------
-- 1. ADMIN table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin (
    id          BIGSERIAL PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active'  -- 'active' | 'inactive'
);

-- Optional: seed an initial admin account
-- Change the email and password before running!
INSERT INTO public.admin (email, password, status)
VALUES ('admin@hospital.com', 'Admin@1234', 'active');

-- --------------------------------------------------------
-- 2. DOCTORS table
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
-- 3. Row Level Security (RLS) – keep tables private
--    The Flask backend uses the SERVICE ROLE key which
--    bypasses RLS, so we just enable it for safety.
-- --------------------------------------------------------
ALTER TABLE public.admin   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctors ENABLE ROW LEVEL SECURITY;

-- Deny all access by default for anonymous / non-service roles
CREATE POLICY "No public access – admin"
    ON public.admin
    FOR ALL
    USING (false);

CREATE POLICY "No public access – doctors"
    ON public.doctors
    FOR ALL
    USING (false);
