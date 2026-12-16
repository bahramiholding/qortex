-- کورتکس پلاس — نقش برنامه برای فعال‌شدن واقعی Row Level Security (مهاجرت‌های ۰۲۴ هسته و ۰۲۵ بودجه).
--
-- نقش superuser پستگرس (POSTGRES_USER در Docker) همیشه از RLS عبور می‌کند. برنامه باید با نقشی
-- وصل شود که superuser نیست و BYPASSRLS ندارد؛ مهاجرت‌ها همچنان با نقش مالک اجرا می‌شوند.
--
-- اجرا (یک بار، برای هر پایگاه داده — qortex و qortex_budget):
--   docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec -T db psql -U qortex -d qortex \
--        -v app_password="'<رمز قوی>'" -f - < infra/scripts/db/create_app_role.sql
--   docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec -T db psql -U qortex -d qortex_budget \
--        -v app_password="'<همان رمز>'" -f - < infra/scripts/db/create_app_role.sql
-- سپس DATABASE_URL و BUDGET_DATABASE_URL برنامه را به کاربر qortex_app تغییر دهید (install.sh همین را خودکار می‌کند).

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qortex_app') THEN
    CREATE ROLE qortex_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
  END IF;
END $$;
ALTER ROLE qortex_app WITH PASSWORD :app_password NOSUPERUSER NOBYPASSRLS;

GRANT CONNECT ON DATABASE :"DBNAME" TO qortex_app;
GRANT USAGE ON SCHEMA public TO qortex_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO qortex_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO qortex_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO qortex_app;
-- جدول‌های مهاجرت‌های بعدی هم خودکار در دسترس باشند
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO qortex_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO qortex_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO qortex_app;
