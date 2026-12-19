-- آغاز مشترک — متغیرهای psql: mode, commit, admin, keep_plans, orgs
\set ON_ERROR_STOP 1
\set QUIET 1
\pset pager off
\pset tuples_only on
\pset format unaligned
SET client_min_messages = warning;
BEGIN;
SET LOCAL lock_timeout = '15s';
SET LOCAL statement_timeout = '15min';
\o /dev/null
SELECT set_config('qx.mode', :'mode', true), set_config('qx.admin', :'admin', true),
       set_config('qx.keep_plans', :'keep_plans', true), set_config('qx.orgs', :'orgs', true),
       set_config('qx.viol', '0', true), set_config('qx.found', '0', true), set_config('qx.del', '0', true), set_config('qx.admin_state', '', true);
\o
DO $$ BEGIN
  IF current_setting('qx.mode') NOT IN ('check', 'apply') THEN RAISE EXCEPTION 'qx: mode must be check or apply'; END IF;
  /* کاربر برنامه (qortex_app) زیر RLS است و بخشی از ردیف‌ها را نمی‌بیند — گزارش ناقص گمراه‌کننده است */
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = current_user AND (rolsuper OR rolbypassrls)) THEN
    RAISE EXCEPTION 'qx: run as the database owner (POSTGRES_USER), not the application role';
  END IF;
END $$;
