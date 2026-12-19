-- پایان مشترک: گزارش، خط‌های ماشینی (##)، و COMMIT فقط در حالت apply بی‌نگهبان
SELECT line FROM qx_rep ORDER BY ord;
SELECT '##VIOL=' || current_setting('qx.viol');
SELECT '##FOUND=' || current_setting('qx.found');
SELECT '##DEL=' || current_setting('qx.del');
SELECT '##ORGS=' || current_setting('qx.orgs');
SELECT '##ADMIN=' || current_setting('qx.admin_state');
DO $$ BEGIN
  IF current_setting('qx.mode') = 'apply' AND current_setting('qx.viol') <> '0' THEN
    RAISE EXCEPTION 'qx: guard tripped — nothing was changed';
  END IF;
END $$;
\if :commit
COMMIT;
\else
ROLLBACK;
\endif
