-- بررسی/پاک‌سازی دادهٔ نمونه و آزمایشی — پایگاه اصلی (qortex) — v8.3.1
-- پیش از این فایل: qx_prelude.sql و qx_engine.sql ؛ پس از آن: qx_finish.sql
-- تنظیم‌ها (از qx_prelude): qx.mode = check|apply ، qx.admin = 0|1 (خنثی‌سازی admin@qortex.ir) ، qx.keep_plans = 0|1
--
-- چه چیزی «نمونه/آزمایشی» شمرده می‌شود (همه از روی کد همین مخزن، نه حدس):
--   seed_dev   (app/tools/seed_dev.py)  : سازمان ermis و کاربران @ermis.ir ، چهار پلن نمونه
--   seed_load  (app/tools/seed_load.py) : پنج سازمان arman-pars … zagros-petro و کاربران @{slug}.ir
--   آزمون زنده (tests_predeploy/live)    : کاربر qxtest…-…@example.com ، سازمان qxtest…-… ، پلن «… پلن آزمون/مشتری» با نوع test
--   ابزار عکس صفحه (tools/predeploy)      : کاربر qxshot-…@example.com
-- حساب admin@qortex.ir هرگز پاک نمی‌شود (ممکن است مالک تنظیمات واقعی باشد)؛ فقط با تأیید صریح غیرفعال و رمزش باطل می‌شود.
-- گزارش ممیزی (audit_logs) دست نمی‌خورد.

DO $main$
DECLARE
  mode text := current_setting('qx.mode');
  want_admin boolean := current_setting('qx.admin') = '1';
  keep_plans boolean := current_setting('qx.keep_plans') = '1';
  safe_user text := $$ AND x.role IS DISTINCT FROM 'super_admin' AND lower(x.email) <> 'admin@qortex.ir'$$;
  u1 bigint; o1 bigint; u2 bigint; o2 bigint; u3 bigint; o3 bigint;
  r record; n bigint; found_ bigint := 0; viol bigint; total bigint; cond text; t text;
  plans_del int := 0; plans_kept text := '';
  adm record; other_sa bigint; admin_act int := 0;
BEGIN
  PERFORM pg_temp.qx_say('بررسی دادهٔ نمونه و آزمایشی — پایگاه اصلی');
  PERFORM pg_temp.qx_say('');

  /* ── ۱) ریشه‌ها: حساب و سازمان ─────────────────────────────── */
  u1 := pg_temp.qx_root('users', $$lower(x.email) ~ '@ermis\.ir$'$$ || safe_user, 'seed_dev');
  o1 := pg_temp.qx_root('organizations', $$x.slug = 'ermis'$$, 'seed_dev');
  u2 := pg_temp.qx_root('users', $$lower(x.email) ~ '^(admin|staff[0-9]+|user[0-9]+)@(arman-pars|diyar-sabz|dadekav|mehregan|zagros-petro)\.ir$'$$ || safe_user, 'seed_load');
  o2 := pg_temp.qx_root('organizations', $$x.slug IN ('arman-pars', 'diyar-sabz', 'dadekav', 'mehregan', 'zagros-petro')$$, 'seed_load');
  u3 := pg_temp.qx_root('users', $$lower(x.email) ~ '^qx(test|shot)[0-9a-z]*-[^@]*@example\.com$'$$ || safe_user, 'live_test');
  o3 := pg_temp.qx_root('organizations', $$lower(x.slug) ~ '^qxtest[0-9a-f]{6}-'$$, 'live_test');

  PERFORM pg_temp.qx_say(format('۱) نمونهٔ توسعه (seed_dev، دامنهٔ ermis.ir): %s حساب، %s سازمان', pg_temp.qx_fa(u1), pg_temp.qx_fa(o1)));
  PERFORM pg_temp.qx_say(format('۲) نمونهٔ آزمون بار (seed_load): %s حساب، %s سازمان', pg_temp.qx_fa(u2), pg_temp.qx_fa(o2)));
  PERFORM pg_temp.qx_say(format('۳) آزمون خودکار روی سرور (qxtest/qxshot): %s حساب، %s سازمان', pg_temp.qx_fa(u3), pg_temp.qx_fa(o3)));
  FOR r IN SELECT x.email, d.why FROM qx_del d JOIN users x ON d.tbl = 'users'::regclass AND x.id::text = d.pk ->> 'id'
            ORDER BY 2, 1 LIMIT 12 LOOP
    PERFORM pg_temp.qx_say('     · ' || r.email);
  END LOOP;
  IF u1 + u2 + u3 > 12 THEN PERFORM pg_temp.qx_say('     · …'); END IF;
  FOR r IN SELECT x.slug, x.name FROM qx_del d JOIN organizations x ON d.tbl = 'organizations'::regclass AND x.id::text = d.pk ->> 'id'
            ORDER BY 1 LOOP
    PERFORM pg_temp.qx_say(format('     · سازمان %s (%s)', r.name, r.slug));
  END LOOP;
  found_ := found_ + u1 + o1 + u2 + o2 + u3 + o3;

  /* ستون‌های org_id/user_id بی‌کلید خارجی (مثل جدول‌هایی که پیوند رسمی ندارند) — به‌جز گزارش ممیزی */
  FOR r IN
    SELECT c.relname, a.attname FROM pg_class c
      JOIN pg_namespace ns ON ns.oid = c.relnamespace AND ns.nspname = 'public'
      JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname IN ('org_id', 'user_id') AND NOT a.attisdropped
     WHERE c.relkind IN ('r', 'p') AND c.relname NOT IN ('audit_logs', 'users', 'organizations')
       AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'f' AND a.attnum = ANY (k.conkey))
  LOOP
    cond := format('x.%I::text IN (SELECT * FROM pg_temp.qx_ids(%L))', r.attname,
                   CASE WHEN r.attname = 'org_id' THEN 'organizations' ELSE 'users' END);
    PERFORM pg_temp.qx_root(r.relname, cond, 'owner:' || r.attname);
  END LOOP;

  PERFORM pg_temp.qx_close();

  /* ── ۲) پلن‌ها: نمونهٔ seed_dev (نام+نوع+قیمت دقیق) و پلن‌های آزمون زنده ─────────────── */
  IF pg_temp.qx_tbl('license_plans') IS NOT NULL THEN
    FOR r IN
      SELECT p.id, p.name FROM license_plans p
       WHERE (regexp_replace(p.name, '[\s‌]', '', 'g'), p.license_type, p.price_rial::numeric) IN (
               ('پایه', 'basic', 180000000), ('حرفهای', 'professional', 520000000),
               ('کورتکسپلاس', 'plus', 780000000), ('سازمانی', 'enterprise', 1450000000))
          OR p.license_type = 'test'
          OR p.name ~ '^qx[a-z]*[0-9a-f]{6} پلن'
          OR coalesce(p.description, '') IN ('ساخته‌شده به‌دست آزمون خودکار — قابل حذف', 'آزمون خودکار — قابل حذف')
       ORDER BY p.name
    LOOP
      n := pg_temp.qx_refs_outside('license_plans'::regclass, jsonb_build_object('id', r.id));
      found_ := found_ + 1;
      IF n = 0 AND NOT keep_plans THEN
        INSERT INTO qx_del VALUES ('license_plans'::regclass, jsonb_build_object('id', r.id), 'root:plan') ON CONFLICT DO NOTHING;
        plans_del := plans_del + 1;
      ELSE
        plans_kept := plans_kept || format(' «%s»%s', r.name, CASE WHEN n > 0 THEN ' (مشتری واقعی دارد)' ELSE '' END);
      END IF;
    END LOOP;
    PERFORM pg_temp.qx_close();
  END IF;
  PERFORM pg_temp.qx_say(format('۴) پلن‌های نمونه/آزمونی: %s پاک می‌شود%s', pg_temp.qx_fa(plans_del),
                                CASE WHEN plans_kept <> '' THEN '، نگه داشته می‌شود:' || plans_kept ELSE '' END));

  /* ── ۳) فقط گزارش (خودکار پاک نمی‌شوند) ─────────────────────────────── */
  IF pg_temp.qx_tbl('payment_transactions') IS NOT NULL THEN
    SELECT count(*) INTO n FROM payment_transactions pt
     WHERE pt.gateway_reference LIKE 'TEST-%'
        OR position('_test_mode' IN coalesce(pt.raw_init_response, '') || coalesce(pt.raw_verify_response, '')) > 0;
    PERFORM pg_temp.qx_say(format('۵) پرداخت‌هایی که در «حالت آزمایشی» نسخه‌های قبل ثبت شده‌اند (پول واقعی نیامده): %s', pg_temp.qx_fa(n)));
    found_ := found_ + n;
    IF pg_temp.qx_has('licenses', 'purchase_request_id') THEN
      FOR r IN
        SELECT l.license_number, l.status, coalesce(o.name, u.email, '—') AS owner
          FROM licenses l
          LEFT JOIN organizations o ON o.id = l.org_id
          LEFT JOIN users u ON u.id = l.user_id
         WHERE l.purchase_request_id IN (
                 SELECT pt.purchase_request_id FROM payment_transactions pt
                  WHERE pt.gateway_reference LIKE 'TEST-%'
                     OR position('_test_mode' IN coalesce(pt.raw_init_response, '') || coalesce(pt.raw_verify_response, '')) > 0)
           AND NOT EXISTS (SELECT 1 FROM qx_del d WHERE d.tbl = 'licenses'::regclass AND d.pk ->> 'id' = l.id::text)
         ORDER BY 1 LIMIT 20
      LOOP
        PERFORM pg_temp.qx_say(format('     ⚠ لایسنس %s (%s) برای «%s» با پرداخت آزمایشی صادر شده — در پنل سوپرادمین بررسی و در صورت لزوم لغو کنید',
                                      r.license_number, r.status, r.owner));
      END LOOP;
    END IF;
  END IF;

  n := 0;
  IF pg_temp.qx_has('payment_gateway_configs', 'test_mode') THEN
    EXECUTE 'SELECT count(*) FROM payment_gateway_configs WHERE test_mode' INTO t; n := n + t::bigint;
  END IF;
  IF pg_temp.qx_has('sms_provider_configs_v2', 'test_mode') THEN
    EXECUTE 'SELECT count(*) FROM sms_provider_configs_v2 WHERE test_mode' INTO t; n := n + t::bigint;
  END IF;
  PERFORM pg_temp.qx_say(format('۶) درگاه پرداخت/پیامکی که هنوز علامت «آزمایشی» دارد: %s%s', pg_temp.qx_fa(n),
                                CASE WHEN n > 0 THEN ' — این علامت دیگر خوانده نمی‌شود؛ با به‌روزرسانی (مهاجرت ۰۳۲) صفر می‌شود' ELSE '' END));
  found_ := found_ + n;

  SELECT count(*) INTO n FROM users x
   WHERE lower(x.email) ~ '@(example\.(com|net|org)|[^@]*\.(test|invalid|example|localhost))$'
     AND NOT EXISTS (SELECT 1 FROM qx_del d WHERE d.tbl = 'users'::regclass AND d.pk ->> 'id' = x.id::text);
  IF n > 0 THEN
    found_ := found_ + n;
    PERFORM pg_temp.qx_say(format('     ⚠ %s حساب دیگر با دامنهٔ ایمیلِ رزروشده (example/test/invalid) — خودکار پاک نمی‌شوند؛ از پنل بررسی کنید:', pg_temp.qx_fa(n)));
    FOR r IN SELECT x.email FROM users x
              WHERE lower(x.email) ~ '@(example\.(com|net|org)|[^@]*\.(test|invalid|example|localhost))$'
                AND NOT EXISTS (SELECT 1 FROM qx_del d WHERE d.tbl = 'users'::regclass AND d.pk ->> 'id' = x.id::text)
              ORDER BY 1 LIMIT 8 LOOP
      PERFORM pg_temp.qx_say('     · ' || r.email);
    END LOOP;
  END IF;

  /* ── ۴) admin@qortex.ir ─────────────────────────────── */
  SELECT x.id, x.is_active, x.role INTO adm FROM users x WHERE lower(x.email) = 'admin@qortex.ir';
  SELECT count(*) INTO other_sa FROM users x WHERE x.role = 'super_admin' AND x.is_active AND lower(x.email) <> 'admin@qortex.ir';
  IF adm.id IS NULL THEN
    PERFORM pg_temp.qx_say('۷) حساب نمونهٔ admin@qortex.ir: وجود ندارد ✓');
    PERFORM set_config('qx.admin_state', 'none', true);
  ELSE
    PERFORM set_config('qx.admin_state', CASE WHEN adm.is_active THEN 'active' ELSE 'inactive' END, true);
    IF adm.is_active THEN found_ := found_ + 1; END IF;
    PERFORM pg_temp.qx_say(format('۷) حساب نمونهٔ admin@qortex.ir: وجود دارد — %s، نقش %s؛ سوپرادمین فعال دیگر: %s',
                                  CASE WHEN adm.is_active THEN 'فعال' ELSE 'غیرفعال' END, adm.role, pg_temp.qx_fa(other_sa)));
    IF adm.is_active THEN PERFORM pg_temp.qx_say('@@PW@@'); END IF;   -- جای نتیجهٔ سنجش رمز پیش‌فرض (demo-data.sh)
    IF want_admin THEN
      IF NOT adm.is_active THEN
        PERFORM pg_temp.qx_say('     این حساب از قبل غیرفعال است.');
      ELSIF other_sa = 0 THEN
        PERFORM pg_temp.qx_say('     ✗ غیرفعال نشد: سوپرادمین دیگری ندارید. اول مدیر خودتان را بسازید (راهنما)، بعد دوباره اجرا کنید.');
      ELSE
        UPDATE users SET is_active = false, hashed_password = '!disabled-sample-account', refresh_token_hash = NULL,
                         totp_secret = NULL, totp_secret_pending = NULL, totp_recovery_codes = NULL
         WHERE id = adm.id;
        admin_act := 1;
        PERFORM pg_temp.qx_say('     ← غیرفعال و رمزش باطل می‌شود (ردیف و تنظیماتی که ساخته می‌مانند).');
      END IF;
    END IF;
  END IF;

  /* ── ۵) نگهبان‌ها: هر نشانه‌ای که پاک‌سازی به دادهٔ واقعی برسد ← هیچ چیز پاک نمی‌شود ───────── */
  -- حساب/سازمان واقعی
  INSERT INTO qx_viol
    SELECT d.tbl::text, count(*), min(coalesce(u.email, o.slug, d.pk::text))
      FROM qx_del d
      LEFT JOIN users u ON d.tbl = 'users'::regclass AND u.id::text = d.pk ->> 'id'
      LEFT JOIN organizations o ON d.tbl = 'organizations'::regclass AND o.id::text = d.pk ->> 'id'
     WHERE d.tbl IN ('users'::regclass, 'organizations'::regclass) AND d.why NOT LIKE 'root:%'
     GROUP BY 1;
  -- ردیفِ سازمان واقعی
  FOR r IN SELECT DISTINCT d.tbl FROM qx_del d
            WHERE EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = d.tbl AND a.attname = 'org_id' AND NOT a.attisdropped) LOOP
    EXECUTE format(
      'SELECT count(*), min(x.org_id::text) FROM %s x JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s '
      'WHERE d.why NOT LIKE ''root:%%'' AND x.org_id IS NOT NULL AND x.org_id::text NOT IN (SELECT * FROM pg_temp.qx_ids(''organizations''))',
      r.tbl, r.tbl, pg_temp.qx_pkx(r.tbl, 'x')) INTO n, t;
    IF n > 0 THEN INSERT INTO qx_viol VALUES (r.tbl::text, n, 'سازمان ' || t); END IF;
  END LOOP;
  -- ردیفِ متعلق به کاربر واقعی (عضویت، لایسنس شخصی، پروفایل…)
  FOREACH t IN ARRAY ARRAY['organization_memberships', 'licenses', 'user_profiles', 'api_keys', 'user_role_assignments',
                           'terms_acceptances', 'saved_reports', 'saved_filters', 'data_erasure_requests', 'user_ticket_access'] LOOP
    IF pg_temp.qx_has(t, 'user_id') THEN
      EXECUTE format(
        'SELECT count(*), min(u.email) FROM %s x JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s '
        'LEFT JOIN users u ON u.id = x.user_id '
        'WHERE x.user_id IS NOT NULL AND x.user_id::text NOT IN (SELECT * FROM pg_temp.qx_ids(''users''))',
        pg_temp.qx_tbl(t), pg_temp.qx_tbl(t), pg_temp.qx_pkx(pg_temp.qx_tbl(t), 'x')) INTO n, cond;
      IF n > 0 THEN INSERT INTO qx_viol VALUES (t, n, cond); END IF;
    END IF;
  END LOOP;
  -- تنظیمات سراسری که فقط وقتی پاک می‌شوند که خودشان نشانهٔ نمونه داشته باشند
  INSERT INTO qx_viol
    SELECT d.tbl::text, count(*), min(d.pk::text) FROM qx_del d
     WHERE d.why NOT LIKE 'root:%'
       AND d.tbl::text IN ('license_plans', 'plan_categories', 'discount_codes', 'payment_gateway_configs', 'sms_provider_configs_v2',
                           'site_contents', 'permissions', 'platform_toggles', 'addon_rates')
     GROUP BY 1;
  FOREACH t IN ARRAY ARRAY['roles', 'ticket_categories', 'validation_rules', 'ticket_roles', 'workspace_docs', 'backup_configs'] LOOP
    IF pg_temp.qx_has(t, 'org_id') THEN
      EXECUTE format(
        'SELECT count(*) FROM %s x JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s WHERE x.org_id IS NULL AND d.why NOT LIKE ''root:%%''',
        pg_temp.qx_tbl(t), pg_temp.qx_tbl(t), pg_temp.qx_pkx(pg_temp.qx_tbl(t), 'x')) INTO n;
      IF n > 0 THEN INSERT INTO qx_viol VALUES (t, n, 'تنظیم سراسری'); END IF;
    END IF;
  END LOOP;

  SELECT count(*) INTO viol FROM qx_viol;
  SELECT count(*) INTO total FROM qx_del;
  PERFORM set_config('qx.del', CASE WHEN viol > 0 THEN 0 ELSE total + admin_act END::text, true);
  PERFORM pg_temp.qx_say('');
  IF viol > 0 THEN
    PERFORM pg_temp.qx_say('✗ پاک‌سازی خودکار انجام نمی‌شود: پاک‌کردن این داده‌ها به دادهٔ واقعی هم می‌رسید:');
    FOR r IN SELECT * FROM qx_viol ORDER BY 1 LOOP
      PERFORM pg_temp.qx_say(format('    %s: %s ردیف (نمونه: %s)', r.tbl, pg_temp.qx_fa(r.n), coalesce(r.sample, '—')));
    END LOOP;
    PERFORM pg_temp.qx_say('    همین گزارش را برای پشتیبان فنی بفرستید؛ هیچ تغییری داده نشد.');
  ELSIF total = 0 THEN
    PERFORM pg_temp.qx_say('ردیفی برای پاک‌کردن نیست.');
  ELSE
    total := pg_temp.qx_exec();   -- در حالت check هم اجرا می‌شود و بعد برگشت می‌خورد؛ پس شمار دقیق و بی‌خطا بودن قطعی است
    PERFORM pg_temp.qx_say(format('%s %s ردیف:', CASE WHEN mode = 'apply' THEN 'پاک شد:' ELSE 'با پاک‌سازی حذف می‌شود:' END, pg_temp.qx_fa(total)));
    PERFORM pg_temp.qx_summary();
  END IF;

  PERFORM set_config('qx.viol', viol::text, true);
  PERFORM set_config('qx.found', found_::text, true);
  PERFORM set_config('qx.orgs', coalesce((SELECT string_agg(pk ->> 'id', ',' ORDER BY pk ->> 'id') FROM qx_del
                                           WHERE tbl = pg_temp.qx_tbl('organizations')), ''), true);
END $main$;
