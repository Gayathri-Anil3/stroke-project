-- ============================================================
--  Stroke Risk Prediction System – Supabase Schema v3
--  Run this AFTER supabase_schema_v2.sql in the Supabase SQL Editor
--  Adds: doctor_availability, appointments, admin_recommendations, prescriptions
-- ============================================================

-- --------------------------------------------------------
-- 1. DOCTOR_AVAILABILITY table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.doctor_availability (
    id                  BIGSERIAL PRIMARY KEY,
    doctor_id           BIGINT NOT NULL REFERENCES public.doctors(id) ON DELETE CASCADE,
    day_of_week         TEXT NOT NULL,  -- 'Monday', 'Tuesday', ... 'Sunday'
    start_time          TIME NOT NULL,
    end_time            TIME NOT NULL,
    slot_duration_mins  INT  NOT NULL DEFAULT 20,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(doctor_id, day_of_week)
);

-- --------------------------------------------------------
-- 2. APPOINTMENTS table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.appointments (
    id              BIGSERIAL PRIMARY KEY,
    patient_id      BIGINT NOT NULL REFERENCES public.patients(id) ON DELETE CASCADE,
    doctor_id       BIGINT NOT NULL REFERENCES public.doctors(id) ON DELETE CASCADE,
    appointment_date DATE NOT NULL,
    time_slot       TIME NOT NULL,
    status          TEXT NOT NULL DEFAULT 'Confirmed',  -- 'Confirmed' | 'Completed' | 'Cancelled'
    booking_ref     TEXT NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 3. ADMIN_RECOMMENDATIONS table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_recommendations (
    id          BIGSERIAL PRIMARY KEY,
    admin_id    BIGINT NOT NULL REFERENCES public.admin_users(id) ON DELETE CASCADE,
    patient_id  BIGINT NOT NULL REFERENCES public.patients(id) ON DELETE CASCADE,
    doctor_id   BIGINT NOT NULL REFERENCES public.doctors(id) ON DELETE CASCADE,
    message     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 4. PRESCRIPTIONS table
-- --------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.prescriptions (
    id          BIGSERIAL PRIMARY KEY,
    doctor_id   BIGINT NOT NULL REFERENCES public.doctors(id) ON DELETE CASCADE,
    patient_id  BIGINT NOT NULL REFERENCES public.patients(id) ON DELETE CASCADE,
    notes       TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- --------------------------------------------------------
-- 5. Update admin seed — correct admin credentials
-- --------------------------------------------------------
-- Remove old admin and insert correct one
DELETE FROM public.admin_users WHERE email = 'admin@hospital.com';

INSERT INTO public.admin_users (username, email, password, status)
VALUES ('Gayathri Anil', 'gaya3anil004@gmail.com', 'admin123', 'active')
ON CONFLICT (email) DO UPDATE SET username='Gayathri Anil', password='admin123', status='active';

-- --------------------------------------------------------
-- 6. Row Level Security
-- --------------------------------------------------------
ALTER TABLE public.doctor_availability    ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.appointments           ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_recommendations  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.prescriptions          ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "No public access - doctor_availability"   ON public.doctor_availability;
DROP POLICY IF EXISTS "No public access - appointments"          ON public.appointments;
DROP POLICY IF EXISTS "No public access - admin_recommendations" ON public.admin_recommendations;
DROP POLICY IF EXISTS "No public access - prescriptions"         ON public.prescriptions;

CREATE POLICY "No public access - doctor_availability"   ON public.doctor_availability   FOR ALL USING (false);
CREATE POLICY "No public access - appointments"          ON public.appointments           FOR ALL USING (false);
CREATE POLICY "No public access - admin_recommendations" ON public.admin_recommendations FOR ALL USING (false);
CREATE POLICY "No public access - prescriptions"         ON public.prescriptions          FOR ALL USING (false);
