-- بررسی/پاک‌سازی پایگاه بودجه (qortex_budget) برای سازمان‌های نمونه‌ای که پایگاه اصلی پیدا کرد — v8.3.1
-- پایگاه بودجه کلید خارجی به پایگاه اصلی ندارد؛ ردیف‌ها با org_id به سازمان وصل‌اند.
DO $main$
DECLARE
  orgs text[] := string_to_array(nullif(current_setting('qx.orgs'), ''), ',');
  r record; n bigint; t text; found_ bigint := 0; viol bigint := 0; total bigint;
BEGIN
  PERFORM pg_temp.qx_say('بررسی پایگاه بودجه');
  IF orgs IS NULL THEN
    PERFORM pg_temp.qx_say('  سازمان نمونه‌ای در پایگاه اصلی نبود؛ بودجهٔ نمونه‌ای هم نیست.');
    RETURN;
  END IF;
  FOR r IN
    SELECT c.relname FROM pg_class c
      JOIN pg_namespace ns ON ns.oid = c.relnamespace AND ns.nspname = 'public'
      JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'org_id' AND NOT a.attisdropped
     WHERE c.relkind IN ('r', 'p') ORDER BY 1
  LOOP
    found_ := found_ + pg_temp.qx_root(r.relname, format('x.org_id::text = ANY (%L::text[])', orgs), 'org');
  END LOOP;
  PERFORM pg_temp.qx_close();
  FOR r IN SELECT DISTINCT d.tbl FROM qx_del d
            WHERE EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = d.tbl AND a.attname = 'org_id' AND NOT a.attisdropped) LOOP
    EXECUTE format('SELECT count(*), min(x.org_id::text) FROM %s x JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s '
                   'WHERE x.org_id IS NOT NULL AND NOT (x.org_id::text = ANY ($1))',
                   r.tbl, r.tbl, pg_temp.qx_pkx(r.tbl, 'x')) INTO n, t USING orgs;
    IF n > 0 THEN INSERT INTO qx_viol VALUES (r.tbl::text, n, 'سازمان ' || t); viol := viol + 1; END IF;
  END LOOP;
  IF viol > 0 THEN
    PERFORM pg_temp.qx_say('✗ پاک‌سازی بودجه انجام نمی‌شود: به ردیف سازمان واقعی می‌رسید.');
    FOR r IN SELECT * FROM qx_viol ORDER BY 1 LOOP
      PERFORM pg_temp.qx_say(format('    %s: %s ردیف (%s)', r.tbl, pg_temp.qx_fa(r.n), r.sample));
    END LOOP;
  ELSIF found_ = 0 THEN
    PERFORM pg_temp.qx_say('  بودجهٔ نمونه‌ای نیست ✓');
  ELSE
    total := pg_temp.qx_exec();
    PERFORM pg_temp.qx_say(format('  %s %s ردیف بودجهٔ سازمان‌های نمونه:',
                                  CASE WHEN current_setting('qx.mode') = 'apply' THEN 'پاک شد:' ELSE 'با پاک‌سازی حذف می‌شود:' END,
                                  pg_temp.qx_fa(total)));
    PERFORM pg_temp.qx_summary();
  END IF;
  PERFORM set_config('qx.viol', viol::text, true);
  PERFORM set_config('qx.found', found_::text, true);
  PERFORM set_config('qx.del', CASE WHEN viol > 0 THEN 0 ELSE found_ END::text, true);
END $main$;
