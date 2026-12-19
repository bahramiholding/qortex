-- موتور مشترک بررسی/پاک‌سازی دادهٔ نمونه — v8.3.1
-- فقط تابع و جدول موقت (pg_temp) می‌سازد؛ با پایان تراکنش همه از بین می‌روند و چیزی در پایگاه نمی‌ماند.
--
-- qx_del  : ردیف‌هایی که پاک می‌شوند (جدول + کلید اصلی به‌صورت jsonb + دلیل)
-- qx_nul  : ستون‌هایی که باید NULL شوند تا ردیف واقعی بماند و فقط پیوندش به دادهٔ نمونه قطع شود
-- qx_rep  : خط‌های گزارش فارسی
-- qx_viol : مواردی که نشان می‌دهد پاک‌سازی به دادهٔ واقعی دست می‌زند ← پاک‌سازی انجام نمی‌شود

CREATE TEMP TABLE qx_del (tbl regclass NOT NULL, pk jsonb NOT NULL, why text NOT NULL, PRIMARY KEY (tbl, pk)) ON COMMIT DROP;
CREATE TEMP TABLE qx_nul (tbl regclass NOT NULL, col name NOT NULL, pk jsonb NOT NULL, PRIMARY KEY (tbl, col, pk)) ON COMMIT DROP;
CREATE TEMP TABLE qx_rep (ord serial, line text) ON COMMIT DROP;
CREATE TEMP TABLE qx_viol (tbl text, n bigint, sample text) ON COMMIT DROP;

/* عبارت کلید اصلی یک جدول برای نام مستعار a — مثلاً jsonb_build_object('id', a.id) */
CREATE FUNCTION pg_temp.qx_pkx(t regclass, a text) RETURNS text LANGUAGE sql STABLE AS $$
  SELECT coalesce(
    (SELECT 'jsonb_build_object(' || string_agg(format('%L, %s.%I', att.attname, a, att.attname), ', ' ORDER BY k.ord) || ')'
       FROM pg_index i
       CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, ord)
       JOIN pg_attribute att ON att.attrelid = i.indrelid AND att.attnum = k.attnum
      WHERE i.indrelid = t AND i.indisprimary),
    format('jsonb_build_object(''ctid'', %s.ctid::text)', a))
$$;

CREATE FUNCTION pg_temp.qx_tbl(t text) RETURNS regclass LANGUAGE sql STABLE AS $$
  SELECT to_regclass(format('public.%I', t))
$$;

CREATE FUNCTION pg_temp.qx_has(t text, c text) RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = pg_temp.qx_tbl(t) AND attname = c AND NOT attisdropped AND attnum > 0)
$$;

CREATE FUNCTION pg_temp.qx_say(l text) RETURNS void LANGUAGE sql AS $$ INSERT INTO qx_rep(line) VALUES (l) $$;

CREATE FUNCTION pg_temp.qx_fa(n bigint) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT translate(n::text, '0123456789', '۰۱۲۳۴۵۶۷۸۹')
$$;

/* ریشه: ردیف‌هایی از جدول t که شرط cond (روی نام مستعار x) را دارند */
CREATE FUNCTION pg_temp.qx_root(t text, cond text, why text) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE r regclass := pg_temp.qx_tbl(t); n bigint;
BEGIN
  IF r IS NULL THEN RETURN 0; END IF;
  EXECUTE format('INSERT INTO qx_del SELECT %L::regclass, %s, %L FROM %s x WHERE %s ON CONFLICT DO NOTHING',
                 r, pg_temp.qx_pkx(r, 'x'), 'root:' || why, r, cond);
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

/* شناسه‌های ریشهٔ یک جدول (برای شرط‌ها) */
CREATE FUNCTION pg_temp.qx_ids(t text) RETURNS SETOF text LANGUAGE sql STABLE AS $$
  SELECT pk ->> 'id' FROM qx_del WHERE tbl = pg_temp.qx_tbl(t)
$$;

/* بستار کلیدهای خارجی:
   - CASCADE ← فرزند هم پاک می‌شود (صریح، تا نوه‌هایش هم دیده شوند)
   - NO ACTION/RESTRICT با ستون NOT NULL ← فرزند نمی‌تواند بماند، پاک می‌شود
   - NO ACTION/RESTRICT با ستون nullable ← فرزند می‌ماند و فقط پیوندش NULL می‌شود
   - SET NULL/SET DEFAULT ← خود پایگاه انجام می‌دهد */
CREATE FUNCTION pg_temp.qx_close() RETURNS void LANGUAGE plpgsql AS $$
DECLARE fk record; n bigint; changed boolean; ccols text; pcols text; anynn boolean; col name;
BEGIN
  LOOP
    changed := false;
    FOR fk IN
      SELECT c.conname, c.conrelid::regclass AS child, c.confrelid::regclass AS parent, c.confdeltype AS act, c.conkey, c.confkey
        FROM pg_constraint c JOIN pg_namespace ns ON ns.oid = c.connamespace
       WHERE c.contype = 'f' AND ns.nspname = 'public'
         AND EXISTS (SELECT 1 FROM qx_del d WHERE d.tbl = c.confrelid)
       ORDER BY c.conname
    LOOP
      SELECT string_agg(format('ch.%I', a.attname), ', ' ORDER BY k.o), bool_or(a.attnotnull)
        INTO ccols, anynn
        FROM unnest(fk.conkey) WITH ORDINALITY AS k(n, o) JOIN pg_attribute a ON a.attrelid = fk.child AND a.attnum = k.n;
      SELECT string_agg(format('p.%I', a.attname), ', ' ORDER BY k.o)
        INTO pcols
        FROM unnest(fk.confkey) WITH ORDINALITY AS k(n, o) JOIN pg_attribute a ON a.attrelid = fk.parent AND a.attnum = k.n;
      IF fk.act = 'c' OR (fk.act IN ('a', 'r') AND anynn) THEN
        EXECUTE format(
          'INSERT INTO qx_del SELECT %L::regclass, %s, %L FROM %s ch WHERE (%s) IN '
          '(SELECT %s FROM %s p JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s) ON CONFLICT DO NOTHING',
          fk.child, pg_temp.qx_pkx(fk.child, 'ch'), 'fk:' || fk.conname, fk.child, ccols,
          pcols, fk.parent, fk.parent, pg_temp.qx_pkx(fk.parent, 'p'));
        GET DIAGNOSTICS n = ROW_COUNT;
        IF n > 0 THEN changed := true; END IF;
      ELSIF fk.act IN ('a', 'r') THEN
        FOR col IN SELECT a.attname FROM unnest(fk.conkey) AS k(n) JOIN pg_attribute a ON a.attrelid = fk.child AND a.attnum = k.n LOOP
          EXECUTE format(
            'INSERT INTO qx_nul SELECT %L::regclass, %L, %s FROM %s ch WHERE (%s) IN '
            '(SELECT %s FROM %s p JOIN qx_del d ON d.tbl = %L::regclass AND d.pk = %s) ON CONFLICT DO NOTHING',
            fk.child, col, pg_temp.qx_pkx(fk.child, 'ch'), fk.child, ccols,
            pcols, fk.parent, fk.parent, pg_temp.qx_pkx(fk.parent, 'p'));
        END LOOP;
      END IF;
    END LOOP;
    EXIT WHEN NOT changed;
  END LOOP;
  DELETE FROM qx_nul n USING qx_del d WHERE d.tbl = n.tbl AND d.pk = n.pk;
END $$;

/* چند ردیفِ بیرون از qx_del به ردیف (t, pk) اشاره می‌کنند؟ (برای پلن نمونه‌ای که شاید مشتری واقعی دارد) */
CREATE FUNCTION pg_temp.qx_refs_outside(t regclass, key jsonb) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE fk record; n bigint; total bigint := 0; ccols text; pcols text;
BEGIN
  FOR fk IN SELECT c.conrelid::regclass AS child, c.conkey, c.confkey FROM pg_constraint c
             WHERE c.contype = 'f' AND c.confrelid = t LOOP
    SELECT string_agg(format('ch.%I', a.attname), ', ' ORDER BY k.o) INTO ccols
      FROM unnest(fk.conkey) WITH ORDINALITY AS k(n, o) JOIN pg_attribute a ON a.attrelid = fk.child AND a.attnum = k.n;
    SELECT string_agg(format('p.%I', a.attname), ', ' ORDER BY k.o) INTO pcols
      FROM unnest(fk.confkey) WITH ORDINALITY AS k(n, o) JOIN pg_attribute a ON a.attrelid = t AND a.attnum = k.n;
    EXECUTE format(
      'SELECT count(*) FROM %s ch WHERE (%s) IN (SELECT %s FROM %s p WHERE %s = $1) '
      'AND NOT EXISTS (SELECT 1 FROM qx_del d WHERE d.tbl = %L::regclass AND d.pk = %s)',
      fk.child, ccols, pcols, t, pg_temp.qx_pkx(t, 'p'), fk.child, pg_temp.qx_pkx(fk.child, 'ch'))
      INTO n USING key;
    total := total + n;
  END LOOP;
  RETURN total;
END $$;

/* اجرای واقعی: اول NULL کردن پیوندها، بعد حذف به ترتیبی که کلیدهای خارجی اجازه می‌دهند.
   هر حذف در زیرتراکنش؛ اگر جدولی هنوز فرزند دارد، دور بعد دوباره امتحان می‌شود. */
CREATE FUNCTION pg_temp.qx_exec() RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE r record; n bigint; total bigint := 0; progress boolean; left_ bigint; lasterr text := '';
BEGIN
  FOR r IN SELECT DISTINCT tbl, col FROM qx_nul LOOP
    EXECUTE format('UPDATE %s ch SET %I = NULL WHERE %s IN (SELECT pk FROM qx_nul WHERE tbl = %L::regclass AND col = %L)',
                   r.tbl, r.col, pg_temp.qx_pkx(r.tbl, 'ch'), r.tbl, r.col);
  END LOOP;
  FOR i IN 1..60 LOOP
    progress := false;
    FOR r IN SELECT DISTINCT tbl FROM qx_del ORDER BY 1 LOOP
      BEGIN
        EXECUTE format('DELETE FROM %s ch WHERE %s IN (SELECT pk FROM qx_del WHERE tbl = %L::regclass)',
                       r.tbl, pg_temp.qx_pkx(r.tbl, 'ch'), r.tbl);
        GET DIAGNOSTICS n = ROW_COUNT;
        IF n > 0 THEN progress := true; total := total + n; END IF;
      EXCEPTION WHEN foreign_key_violation OR not_null_violation THEN
        lasterr := r.tbl::text || ': ' || SQLERRM;
      END;
    END LOOP;
    EXIT WHEN NOT progress;
  END LOOP;
  left_ := 0;
  FOR r IN SELECT DISTINCT tbl FROM qx_del LOOP
    EXECUTE format('SELECT count(*) FROM %s ch WHERE %s IN (SELECT pk FROM qx_del WHERE tbl = %L::regclass)',
                   r.tbl, pg_temp.qx_pkx(r.tbl, 'ch'), r.tbl) INTO n;
    left_ := left_ + n;
  END LOOP;
  IF left_ > 0 THEN
    RAISE EXCEPTION 'پاک‌سازی ناقص ماند (% ردیف) — هیچ تغییری ذخیره نشد. آخرین خطا: %', left_, lasterr;
  END IF;
  RETURN total;
END $$;

/* خلاصهٔ شمار ردیف‌ها به تفکیک جدول */
CREATE FUNCTION pg_temp.qx_summary() RETURNS void LANGUAGE plpgsql AS $$
DECLARE r record;
BEGIN
  FOR r IN SELECT tbl::text AS t, count(*) AS n FROM qx_del GROUP BY 1 ORDER BY 2 DESC, 1 LOOP
    PERFORM pg_temp.qx_say(format('    %s  %s', rpad(r.t, 30), pg_temp.qx_fa(r.n)));
  END LOOP;
  FOR r IN SELECT tbl::text || '.' || col AS t, count(*) AS n FROM qx_nul GROUP BY 1 ORDER BY 1 LOOP
    PERFORM pg_temp.qx_say(format('    %s  %s (فقط پیوند قطع می‌شود؛ ردیف می‌ماند)', rpad(r.t, 30), pg_temp.qx_fa(r.n)));
  END LOOP;
END $$;
