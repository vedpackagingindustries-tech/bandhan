-- ═══════════════════════════════════════════════════════════
-- BANDHAN — Row Level Security (RLS) Policies for Supabase
-- IDEMPOTENT: safe to re-run on every deploy (run-migrate.mjs)
-- ───────────────────────────────────────────────────────────
-- Strategy: Application-level auth (Bearer token via Next.js
-- API routes) is the PRIMARY defense. RLS is defense-in-depth
-- for DIRECT database access:
--   • postgres / service_role (table owners)  → bypass RLS → app unaffected
--   • anon / authenticated Supabase roles     → policy-controlled
--   • Sensitive tables: NO policy = DENY ALL for anon/authenticated
-- ═══════════════════════════════════════════════════════════

-- ── 1. Enable RLS on EVERY public table (idempotent by nature) ──
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'Role','Permission','RolePermission','User','Gotra','Profile','OtpVerification',
    'Approval','Membership','Media','Notification','ContactRequest','AuditLog',
    'SecurityEvent','LoginHistory','UserSession','Advertisement','AppointmentRequest',
    'MembershipPlan','Location','MatrimonyProfile','Job','JobApplication','Business',
    'Directory','Report','UserBlock','Payment','Favourite','ConnectionRequest',
    'ModuleSubscription','PremiumShowcase','AdCampaign','SystemConfiguration',
    'AIProviderConfig','AIRequest','AIResult','AIRecommendation','MatchScore'
  ]
  LOOP
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'public' AND table_name = t) THEN
      EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    END IF;
  END LOOP;
END $$;

-- ── 2. Public read policies (anon: only genuinely public, active data) ──
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Job' AND policyname='public_read_active_jobs') THEN
    CREATE POLICY "public_read_active_jobs" ON "Job" FOR SELECT USING (status = 'ACTIVE');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Business' AND policyname='public_read_active_businesses') THEN
    CREATE POLICY "public_read_active_businesses" ON "Business" FOR SELECT USING (status = 'ACTIVE');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Directory' AND policyname='public_read_active_directories') THEN
    CREATE POLICY "public_read_active_directories" ON "Directory" FOR SELECT USING (status = 'ACTIVE');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Gotra' AND policyname='public_read_active_gotras') THEN
    CREATE POLICY "public_read_active_gotras" ON "Gotra" FOR SELECT USING ("isActive" = true);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Location' AND policyname='public_read_active_locations') THEN
    CREATE POLICY "public_read_active_locations" ON "Location" FOR SELECT USING ("isActive" = true);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Profile' AND policyname='public_read_visible_profiles') THEN
    CREATE POLICY "public_read_visible_profiles" ON "Profile" FOR SELECT USING ("profileVisible" = true);
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='MembershipPlan' AND policyname='public_read_membership_plans') THEN
    CREATE POLICY "public_read_membership_plans" ON "MembershipPlan" FOR SELECT USING (status = 'ACTIVE');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='PremiumShowcase' AND policyname='public_read_active_showcase') THEN
    CREATE POLICY "public_read_active_showcase" ON "PremiumShowcase" FOR SELECT USING (status = 'ACTIVE');
  END IF;
END $$;

-- ── 3. Owner-row policies (ready for future Supabase Auth JWTs;
--       with custom bearer-token auth they match nothing → deny) ──
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Profile' AND policyname='users_own_profile') THEN
    CREATE POLICY "users_own_profile" ON "Profile" FOR ALL USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='UserSession' AND policyname='users_own_sessions') THEN
    CREATE POLICY "users_own_sessions" ON "UserSession" FOR ALL USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Notification' AND policyname='users_own_notifications') THEN
    CREATE POLICY "users_own_notifications" ON "Notification" FOR ALL USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Media' AND policyname='users_own_media') THEN
    CREATE POLICY "users_own_media" ON "Media" FOR ALL USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Membership' AND policyname='users_own_membership') THEN
    CREATE POLICY "users_own_membership" ON "Membership" FOR SELECT USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='LoginHistory' AND policyname='users_own_login_history') THEN
    CREATE POLICY "users_own_login_history" ON "LoginHistory" FOR SELECT USING (auth.uid()::text = "userId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='ContactRequest' AND policyname='contact_requests_participant') THEN
    CREATE POLICY "contact_requests_participant" ON "ContactRequest" FOR ALL
      USING (auth.uid()::text = "senderId" OR auth.uid()::text = "receiverId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='JobApplication' AND policyname='job_applications_own') THEN
    CREATE POLICY "job_applications_own" ON "JobApplication" FOR ALL USING (auth.uid()::text = "candidateId");
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='Favourite' AND policyname='users_own_favourites') THEN
    CREATE POLICY "users_own_favourites" ON "Favourite" FOR ALL USING (auth.uid()::text = "userId");
  END IF;
END $$;

-- ── 4. Deliberately NO policies (deny-by-default for anon/authenticated):
--       User, OtpVerification, AuditLog, SecurityEvent, Payment, UserSession(own only),
--       Role, Permission, RolePermission, SystemConfiguration, AIProviderConfig,
--       Report, UserBlock, ConnectionRequest (participant-only), Advertisement,
--       AdCampaign, AppointmentRequest, Approval, MatchScore, AIRequest, AIResult,
--       AIRecommendation, ModuleSubscription, UserBlock, Media(own only).
--       Only the table owner (postgres/service-role used by the app) can touch these. ──
-- Note: the earlier "audit_read_authenticated"/"security_events_read_authenticated"
-- policies were REMOVED by design — audit/security data must never be readable by
-- ordinary authenticated roles; admin access flows exclusively through the app API.

-- ═══════════════════════════════════════════════════════════
-- NOTES:
-- - Prisma connects as the table owner (postgres) → RLS bypassed → app unaffected.
-- - RLS protects against direct Supabase anon-key client access.
-- - Application-level auth (Bearer token) remains the primary defense.
-- - This file is idempotent: enable-RLS + IF NOT EXISTS policy guards.
-- ═══════════════════════════════════════════════════════════
