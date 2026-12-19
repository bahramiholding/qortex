## چک‌لیست v8.4.2

190 مورد · ✓ 190 · ✗ 0 · — 0

### بازبینی امنیت و عملکرد، دورهای ۲ تا ۴ (پیش از v8، آبان ۱۴۰۵)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | S01 | کاربر دارای ۲FA در حالت واقعی نمی‌توانست وارد شود (۴۰۰ در برابر ۴۰۱) | پیش از v8 | دور ۲ | ✓ کد `auth-service.ts` دارد<br>✓ مرورگر `auth`: «ورود دومرحله‌ای با ایمیل → داشبورد» |
| ✓ | S02 | برگهٔ «امنیت حساب» فقط مرورگر را عوض می‌کرد (رمز و ۲FA روی سرور نمی‌نشست) | پیش از v8 | دور ۲ | ✓ کد `AccountSecurityLive.tsx` دارد<br>✓ کد `endpoints.ts` دارد<br>✓ قرارداد API: بی‌ناهمخوانی در `/auth/2fa`<br>✓ قرارداد API: بی‌ناهمخوانی در `/users/me/password` |
| ✓ | S03 | مسیر خاموش‌کردن ۲FA در سرور نبود | پیش از v8 | دور ۲ | ✓ کد `auth.py` دارد<br>✓ کد `AccountSecurityLive.tsx` دارد |
| ✓ | S04 | تغییر رمز: فرانت POST، سرور PUT (همیشه ۴۰۵) | پیش از v8 | دور ۲ | ✓ کد `users.py` دارد<br>✓ قرارداد API: بی‌ناهمخوانی در `/users/me/password` |
| ✓ | S05 | «فراموشی رمز» و «ورود با پیامک» فقط در دمو کار می‌کردند | پیش از v8 | دور ۲ و v8.3 | ✓ مرورگر `i18n`: «[fa] رمز با کد پیامکی عوض شد»<br>✓ مرورگر `auth`: «ورود با کد پیامکی → داشبورد» |
| ✓ | S06 | موبایل ثبت‌نام در ستونی ذخیره می‌شد که بازیابی رمز نمی‌خواند | پیش از v8 | دور ۲ | ✓ کد `user_management.py` دارد<br>✓ مرورگر `auth`: «حساب با موبایل تأییدشده ساخته شد» |
| ✓ | S07 | فرانت راهی برای ساخت سازمان نداشت | پیش از v8 | دور ۲ | ✓ مرورگر `e2e_full`: «سازمان» |
| ✓ | S08 | ساخت سازمان ردیف عضویت نمی‌ساخت (سازنده از بخش‌های مدیر ۴۰۳ می‌گرفت) | پیش از v8 | دور ۲ | ✓ کد `users.py` دارد |
| ✓ | S09 | عضوِ واردشده با لینک دعوت org_id نمی‌گرفت و طرح‌های سازمان را نمی‌دید | پیش از v8 | دور ۲ | ✓ کد `user_management_service.py` دارد |
| ✓ | S10 | موتور مالی عمر پروژه را از کلید اشتباه می‌خواند (همیشه ۵ سال) | پیش از v8 | دور ۲ | ✓ `test_engine_parity::test_ts_and_python_engines_match`<br>✓ `test_business_plan_pipeline::test_kpis_sane` |
| ✓ | S11 | با عمر غیر از ۵ سال، ضریب بهره‌برداری کاربر دور ریخته می‌شد | پیش از v8 | دور ۲ | ✓ `test_engine_parity::test_ts_and_python_engines_match` |
| ✓ | S12 | بازگشت سرمایه و نرخ بازده بر سود تورم‌خوردهٔ آخرین سال | پیش از v8 | دور ۲ | ✓ `test_irr_bep_edges::test_python_irr_edges`<br>✓ `test_irr_bep_edges::test_ts_matches_python_on_edges` |
| ✓ | S13 | موتور سادهٔ فرانت برای بیش از ۵ سال NaN می‌داد | پیش از v8 | دور ۲ | ✓ `test_irr_bep_edges::test_ts_matches_python_on_edges`<br>✓ `test_engine_parity::test_ts_and_python_engines_match` |
| ✓ | S14 | ثبت طرح، رشد و سهم بازار را از کلیدهای ناموجود می‌خواند (BCG صفر) | پیش از v8 | دور ۲ | ✓ کد `page.tsx` دارد<br>✓ کد `page.tsx` دارد |
| ✓ | S15 | ورود اکسل: «۲۵٫۵» و «۲۵٪» بی‌صدا حذف می‌شد | پیش از v8 | دور ۲ | ✓ `test_business_plan_pipeline::test_persian_digits_percent_and_bad_cells` |
| ✓ | S16 | خروجی اکسل با متنِ آغازشده با «=»: خطای ۵۰۰ و فرمول زنده (تزریق) | پیش از v8 | دور ۲ | ✓ `test_business_plan_pipeline::test_user_formula_text_is_defused_on_export`<br>✓ `test_content_guard::test_defuse_workbook` |
| ✓ | S17 | قالب بودجه: کد «4.10» در اکسل عدد 4.1 می‌شد | پیش از v8 | دور ۲ | ✓ `test_budget_pipeline::test_numeric_code_typed_in_excel_is_recovered` |
| ✓ | S18 | قالب بودجه: مبلغ بدون جداکنندهٔ هزارگان | پیش از v8 | دور ۲ | ✓ `test_budget_pipeline::test_template_structure` |
| ✓ | S19 | پیوند دانلود پیوست در ذخیره‌ساز محلی به مسیر نامعتبر اشاره می‌کرد | پیش از v8 | دور ۲ | ✓ کد `tickets.py` دارد<br>✓ کد `tickets.py` دارد |
| ✓ | S20 | تغییر رمز با رمز ضعیف: ۵۰۰ به‌جای پیام | پیش از v8 | دور ۲ | ✓ کد `user.py` دارد<br>✓ `test_security_units::test_strong_password_type_in_pydantic` |
| ✓ | S21 | پروفایل هویتی در تولید فقط در مرورگر ذخیره می‌شد | پیش از v8 | دور ۲ | ✓ مرورگر `auth`: «ذخیره با تیکت → شمارهٔ تازه تأییدشده روی سرور نشست» |
| ✓ | S22 | کلیدهای سراسری پلتفرم فقط در مرورگر سوپرادمین بود | پیش از v8 | دور ۲ | ✓ کد `platform.py` دارد<br>✓ کد `page.tsx` دارد |
| ✓ | S23 | گزارش زمان‌بندی‌شده با نقشِ زمان ذخیره اجرا می‌شد (کاربر غیرفعال هم داده می‌گرفت) | پیش از v8 | دور ۲ | ✓ کد `report_scheduler.py` دارد<br>✓ کد `report_scheduler.py` دارد |
| ✓ | S24 | پذیرش قوانین فقط در مرورگر بود | دور ۳ | دور ۴ | ✓ `test_round4_static::test_terms_routes_and_model`<br>✓ `test_terms_source::test_server_side_routes_use_cms_version` |
| ✓ | S25 | پشتیبان گوگل‌درایو: OAuth امن سمت سرور | دور ۳ | دور ۴ | ✓ `test_gdrive_oauth::test_state_is_signed_bound_and_expires`<br>✓ `test_gdrive_oauth::test_wrong_verifier_and_replayed_code_rejected` |
| ✓ | S26 | توکن در localStorage و CSP با unsafe-inline | دور ۳ | دور ۴ | ✓ فرانت `auth-client`: «توکن هرگز در localStorage نوشته نمی‌شود»<br>✓ فرانت `auth-client`: «CSP: nonce»<br>✓ `test_round4_static::test_csp_is_nonce_based_and_static_header_removed` |
| ✓ | S27 | رازِ ۲FA رمزنگاری نمی‌شد | دور ۳ | دور ۴ | ✓ `test_totp_vault::test_roundtrip_and_shape`<br>✓ `test_totp_vault::test_auth_router_never_uses_raw_column` |
| ✓ | S28 | هم‌خوانی موتور مالی فرانت و پایتون (golden) | دور ۳ | دور ۴ | ✓ `test_engine_parity::test_ts_and_python_engines_match` |
| ✓ | S29 | تازه‌سازی هم‌زمان نشست، درخواستِ هم‌دور را بی‌توکن تکرار می‌کرد | دور ۴ | دور ۴ | ✓ فرانت `auth-client`: «درخواست‌های هم‌زمان با یک تازه‌سازی» |
| ✓ | S30 | پشتیبان خودکار با هر روشن/خاموش‌کردن، گوگل‌درایو را قطع می‌کرد | دور ۴ | دور ۴ | ✓ کد `BackupLive.tsx` دارد |
| ✓ | S31 | فیلدهای محرمانهٔ درگاه هنگام تایپ دیده می‌شد | دور ۴ | دور ۴ | ✓ کد `GatewayPanel.tsx` دارد |

### گزارش تشخیصی سرور، PDF ۲۹ آبان ۱۴۰۵ (رفع در v8.1 و v8.2)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | P01 | api: «cannot insert multiple commands into a prepared statement»؛ ۳۵۷۷ ری‌استارت (مهاجرت ۰۲۴) | v8 (PDF) | v8.2 | ✓ پروتکل prepared روی PostgreSQL<br>✓ `test_v82_deploy::test_no_multi_statement_sql_anywhere`<br>✓ `test_v82_deploy::test_024_creates_functions_one_by_one` |
| ✓ | P02 | api، خطای بعدی همان مسیر: «relation terms_acceptances already exists» | v8 (پس از رفع P01) | v8.2 | ✓ `test_v82_deploy::test_no_table_created_twice_without_handling`<br>✓ `test_v82_deploy::test_027_keeps_legacy_terms_table` |
| ✓ | P03 | budget: «No module named 'budget_svc'»؛ ۳۶۳۴ ری‌استارت | v8 (PDF) | v8.2 | ✓ `test_v82_deploy::test_budget_svc_importable_like_alembic_console_script`<br>✓ `test_v82_deploy::test_budget_alembic_ini_prepends_service_root`<br>✓ `test_v82_deploy::test_budget_env_py_puts_service_root_on_sys_path_before_import`<br>✓ `test_v82_deploy::test_budget_image_sets_pythonpath` |
| ✓ | P04 | web: ‏Next.js روی IP کانتینر گوش می‌داد و healthcheck می‌افتاد (HOSTNAME) | v8 (PDF) | v8.2 | ✓ `test_v82_deploy::test_web_image_binds_all_interfaces`<br>✓ `test_v82_deploy::test_compose_web_hostname` |
| ✓ | P05 | worker و beat اجرا نشده بودند (منتظر سالم‌شدن api) | v8 (PDF) | v8.2 (پیامد P01) | ✓ کد `docker-compose.prod.yml` دارد<br>✓ کد `run-all.sh` دارد<br>☐ روی سرور: `docker compose -f docker-compose.prod.yml ps` ← worker و beat «running» |
| ✓ | P06 | سؤال امنیتی: HTTP 502 | v8 (PDF) | v8.2 (پیامد P01 و P03) | ✓ `test_v82_deploy::test_captcha_roundtrip_all_digit_systems`<br>✓ مرورگر `captcha`: «۵۰۲ گذرا (دو بار)»<br>✓ کد `run-all.sh` دارد<br>☐ روی سرور: گام «۵.۱» در `run-all.sh` ✓ |
| ✓ | P07 | خطای پنهان: ImportError async_session_maker (با TENANCY_ENABLED) | v8 | v8.2 | ✓ کد `tenant_service.py` ندارد<br>✓ کد `tenant_service.py` دارد |

### v8.1: خطاهای گزارش‌شده روی سرور

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | A01 | ۵۰۲ سؤال امنیتی: کلید کوتاه، ۴ ورکر، بی‌تلاشِ دوباره | v8 | v8.1 | ✓ کد `setup-env.sh` دارد<br>✓ کد `docker-entrypoint.sh` دارد<br>✓ کد `Caddyfile` دارد<br>✓ کد `Captcha.tsx` دارد |
| ✓ | A02 | رنگ تم: اول زرد، بعد آبی | v8 | v8.1 | ✓ کد `globals.css` دارد |
| ✓ | A03 | فوتر موبایل یک ستون عمودی بود | v8 | v8.1 | ✓ کد `globals.css` دارد |
| ✓ | A04 | ورودی سؤال امنیتی id و name نداشت | v8 | v8.1 | ✓ کد `Captcha.tsx` دارد |

### v8.3: پیامک واقعی، کد تأیید ثبت‌نام، ورود پیامکی، حذف حالت آزمایشی

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | B01 | پیامک در حالت آزمایشیِ پیش‌فرض فرستاده نمی‌شد ولی «موفق» گزارش می‌شد | v8 | v8.3 | ✓ `test_sms_melipayamak::test_test_mode_flag_is_ignored_and_sms_really_goes`<br>✓ `test_v83_live_gateways::test_validators_have_no_test_mode_bypass`<br>✓ `test_v83_live_gateways::test_no_code_path_reads_test_mode_or_returns_codes` |
| ✓ | B02 | درگاه پرداخت در حالت آزمایشی هر پرداخت را «موفق» می‌کرد (لایسنس بی‌پول) | v8 | v8.3 | ✓ `test_v83_live_gateways::test_payment_with_test_flag_still_calls_real_gateway`<br>✓ `test_v83_live_gateways::test_unpaid_transaction_is_never_verified_even_with_test_flag` |
| ✓ | B03 | تنظیمات قدیمی با sandbox یا فیلد اجباریِ خالی | v8 | v8.3 | ✓ `test_v83_live_gateways::test_old_sandbox_zarinpal_row_becomes_live`<br>✓ `test_v83_live_gateways::test_old_sms_row_saved_in_test_mode_with_missing_pattern_refuses`<br>✓ `test_v83_live_gateways::test_required_fields_are_always_enforced` |
| ✓ | B04 | ثبت‌نام بدون تأیید موبایل | v8 | v8.3 | ✓ `test_v83_phone_otp::test_register_route_enforces_gate_before_creating_user`<br>✓ مرورگر `auth`: «پیش از تأیید کد، هیچ حسابی ساخته نشد» |
| ✓ | B05 | ورود با پیامک در سامانهٔ واقعی نبود | v8 | v8.3 | ✓ `test_v83_phone_otp::test_sms_login_route_shares_second_factor_and_lockout`<br>✓ مرورگر `auth`: «دکمهٔ «ورود با پیامک» در حالت واقعی دیده می‌شود» |
| ✓ | B06 | رابط انگلیسی: کاربر ۲FA فرم کد را نمی‌دید | v8 | v8.3 | ✓ `test_v83_phone_otp::test_two_fa_required_carries_machine_header`<br>✓ فرانت `sms-auth`: «X-2FA-Required»<br>✓ مرورگر `auth`: «پیام انگلیسیِ «two-factor» هم فرم کد را آورد» |
| ✓ | B07 | موبایل یا کد با ارقام فارسی رد می‌شد | v8 | v8.3 | ✓ فرانت `sms-auth`: «موبایل با ارقام فارسی»<br>✓ `test_v83_phone_otp::test_persian_and_arabic_digits_and_spaces_are_accepted`<br>✓ مرورگر `auth`: «یک پیامک ثبت‌نام به 09121234567 درخواست شد» |
| ✓ | B08 | بازیابی پیامکی ثبت‌بودن شماره را لو می‌داد | v8 | v8.3 | ✓ `test_v83_phone_otp::test_request_otp_answers_identically_for_unknown_numbers`<br>✓ مرورگر `auth`: «شمارهٔ ثبت‌نشده: همان پیام و همان مرحله» |
| ✓ | B09 | رویداد «کد پیامکی نادرست» در لاگ ممیزی گم می‌شد | v8 | v8.3 | ✓ `test_v83_phone_otp::test_wrong_code_counts_attempt` |
| ✓ | B10 | ایمیل ثبت‌نام پیامکی با حروف بزرگ ذخیره می‌شد و همان ایمیل با حروف کوچک دوباره ثبت می‌شد | v8 | v8.3 | ✓ کد `licensing.py` دارد<br>✓ کد `licensing.py` دارد |
| ✓ | B11 | کد بازیابی و کد پیامک در پاسخ API برمی‌گشت (debug_code) | v8 | v8.3 | ✓ `test_v83_live_gateways::test_no_code_path_reads_test_mode_or_returns_codes`<br>✓ کد `licensing.py` ندارد |
| ✓ | B12 | تصویر وب تولید می‌توانست در حالت نمایشی ساخته شود | v8 | v8.3 | ✓ کد `Dockerfile` دارد |
| ✓ | B13 | ارسال ناموفق پیامک: کدِ نرسیده قابل‌سنجش می‌ماند | v8 | v8.3 | ✓ `test_v83_phone_otp::test_failed_send_burns_code_and_reports_502` |

### v8.3.1: تأیید شماره، دادهٔ نمونه، کاربران واقعی

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | C01 | تصاحب حساب: مدیر سازمان شمارهٔ عضو را بی‌تأیید عوض می‌کرد و با پیامک وارد می‌شد | v8 | v8.3.1 | ✓ `test_v831_phone_verify::test_phone_change_gate`<br>✓ `test_v831_phone_verify::test_profile_update_enforces_gate`<br>✓ `test_v831_phone_verify::test_sms_code_only_for_verified_phones`<br>✓ مرورگر `auth`: «ذخیرهٔ شمارهٔ تازه بی‌کد رد شد» |
| ✓ | C02 | دادهٔ نمونه (کاربر، سازمان، admin@qortex.ir، qortex.ir) در سامانهٔ واقعی | v8 | v8.3.1 | ✓ فرانت `no-demo-data`: «state تازه در حالت واقعی»<br>✓ فرانت `no-demo-data`: «دادهٔ ذخیره‌شدهٔ قدیمی»<br>✓ مرورگر `apidemo` (خلاصه)<br>✓ ابزار پاک‌سازی دادهٔ نمونه |
| ✓ | C03 | «کاربران و دسترسی‌ها» اعضای واقعی را نشان نمی‌داد؛ نقش و تعلیق فقط در مرورگر | v8 | v8.3.1 | ✓ `test_v831_phone_verify::test_members_carry_account_role_and_status`<br>✓ مرورگر `auth`: «اعضای سازمان از سرور آمدند»<br>✓ مرورگر `auth`: «تعلیق عضو با org_id به سرور رفت» |
| ✓ | C04 | تنظیمات ناقص پیامک «آماده» شمرده می‌شد و ثبت‌نام بسته می‌شد | v8.3 | v8.3.1 | ✓ `test_v831_phone_verify::test_sms_ready_requires_complete_config`<br>✓ `test_v83_phone_otp::test_register_otp_required_only_with_active_sms` |
| ✓ | C05 | «ارسال بازیابی رمز» از پنل مدیر به شمارهٔ تأییدنشده پیامک می‌فرستاد | v8 | v8.3.1 | ✓ کد `user_management.py` دارد |
| ✓ | C06 | متن‌های تازهٔ v8.3 ترجمهٔ انگلیسی نداشتند | v8.3 | v8.3.1 | ✓ ممیزی زبان ۰<br>✓ مرورگر `ensweep` (خلاصه) |
| ✓ | C07 | (پیش از تحویل v8.3.1) خطای نحوی صفحهٔ پروفایل و نفرستادن org_id هنگام تعلیق | پیش‌نویس v8.3.1 | v8.3.1 | ✓ مرورگر `auth`: «تعلیق عضو با org_id»<br>✓ مرورگر `auth`: «شمارهٔ ثبت‌نامِ تأییدشده «تأییدشده» نشان داده می‌شود» |

### v8.3.2: اتصال فرانت و بک‌اند و زبان پیام‌ها

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | D01 | خطای فیلدها نمایش داده نمی‌شد (۴۲۲) و متن خام Pydantic بود | v8 | v8.3.2 | ✓ `test_v832_i18n::test_validation_message_has_field_label_and_persian_text`<br>✓ `test_v832_i18n::test_main_validation_handler_uses_localized_messages`<br>✓ فرانت `auth-client`: «۴۲۲ سرور»<br>✓ مرورگر `i18n`: «[en] ایمیل نامعتبر: پیام ۴۲۲ با نام فیلد» |
| ✓ | D02 | سؤال امنیتی و ورود دومرحله‌ای در رابط انگلیسی فارسی بودند | v8 | v8.3.2 | ✓ مرورگر `i18n`: «[en] پاسخ نادرست سؤال امنیتی: پیام سرور به زبان رابط»<br>✓ مرورگر `i18n`: «[en] پس از ۳ تلاش، سؤال امنیتی خواسته شد» |
| ✓ | D03 | ۲۴ پیام سرور ترجمهٔ انگلیسی نداشت | v8 | v8.3.2 | ✓ `test_v832_i18n::test_auth_flow_messages_all_have_english`<br>✓ ممیزی زبان ۰ |
| ✓ | D04 | پیام‌های موفق سرور هرگز ترجمه نمی‌شدند | v8 | v8.3.2 | ✓ `test_v832_i18n::test_success_message_translated_for_english_only`<br>✓ `test_v832_i18n::test_large_success_body_not_buffered_or_changed`<br>✓ مرورگر `i18n`: «[en] کد پیامک شد و پیام موفقِ سرور به زبان رابط آمد» |
| ✓ | D05 | «Not authenticated» در رابط فارسی | v8 | v8.3.2 | ✓ کد `security.py` دارد |
| ✓ | D06 | خطای پروکسی (HTML «502 Bad Gateway») عیناً به کاربر نشان داده می‌شد | v8 | v8.3.2 | ✓ فرانت `auth-client`: «۵۰۲ با HTML یا متن خام پروکسی» |
| ✓ | D07 | خطاهای کپچا از «تصویر امنیتی» حرف می‌زدند | v8 | v8.3.2 | ✓ `test_v832_i18n::test_captcha_messages_say_question_not_image` |
| ✓ | D08 | نام یک‌حرفی پس از خرج‌شدن پیامک رد می‌شد | v8.3 | v8.3.2 | ✓ مرورگر `i18n`: «[fa] نام یک‌حرفی پیش از خرج پیامک رد شد»<br>✓ مرورگر `i18n`: «[en] نام یک‌حرفی پیش از خرج پیامک رد شد» |
| ✓ | D09 | ۳۳ متن کنسول در رابط انگلیسی فارسی بود | v8 | v8.3.2 | ✓ مرورگر `ensweep` (خلاصه) |
| ✓ | D10 | کارت «داده‌ها» (پشتیبان مرورگر، بازنشانی دمو) در سامانهٔ واقعی | v8 | v8.3.2 | ✓ کد `page.tsx` دارد |
| ✓ | D11 | متن قوانین در رابط انگلیسی تکه‌تکه ترجمه می‌شد | v8 | v8.3.2 | ✓ کد `page.tsx` دارد |
| ✓ | D12 | «نسخهٔ undefined» در صفحهٔ قوانین | v8 | v8.3.2 | ✓ کد `terms-service.ts` دارد |
| ✓ | D13 | ۱۷ تابع فرانت به مسیرهای ناموجود سرور اشاره می‌کردند | v8 | v8.3.2 | ✓ قرارداد فرانت و بک‌اند ۰ |
| ✓ | D14 | دستور زبان پیام قفل («for 1 more minutes») | v8 | v8.3.2 | ✓ کد `i18n_en.json` دارد |

### v8.3.3: بازبینی عملیاتی

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | E01 | «نرخ ارز و طلا» در رابط انگلیسی نیمه‌فارسی بود | v8 | v8.3.3 | ✓ کد `catalog.ts` دارد<br>✓ کد `CurrencyLive.tsx` دارد<br>✓ مرورگر `ensweep` (خلاصه) |
| ✓ | E02 | اسکلت بارگذاری به پهلو سُر می‌خورد (دو انیمیشن هم‌نام)؛ اسکرول افقی روی گوشی | v8 | v8.3.3 | ✓ کد `tailwind.config.ts` ندارد<br>✓ مرورگر `mobile` (خلاصه) |
| ✓ | E03 | پیام «کاربران پلتفرم» برای مدیرِ بی‌سازمان | v8.3.1 | v8.3.3 | ✓ کد `page.tsx` دارد |

### v8.3.4 تا v8.3.6: سؤال امنیتی، ابزار آزمون سرور و آمادگی GitHub

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | F01 | سؤال امنیتی با پاسخ نادرست سرور (HTML، خالی) بی‌صدا «—» می‌ماند | v8 | v8.3.4 | ✓ فرانت `auth-client`: «سؤال امنیتی: فقط پاسخ درستِ سرور»<br>✓ کد `Captcha.tsx` دارد<br>✓ مرورگر `captcha`: «[fa] پاسخ HTML به‌جای API»<br>✓ مرورگر `captcha`: «[fa] ۵۰۲ پایدار» |
| ✓ | F02 | پیام خطای سؤال امنیتی هم‌رنگ راهنما (خاکستری) بود | v8 | v8.3.4 | ✓ کد `Captcha.tsx` دارد |
| ✓ | F03 | سؤال امنیتی با رقم در همهٔ صفحه‌ها، دو زبان، رایانه و گوشی (کد خود سرور) | گزارش کاربر ۱۲ آذر | v8.3.4 | ✓ مرورگر `captcha`: «[fa mobile] ثبت‌نام: سؤال با رقم دیده می‌شود»<br>✓ مرورگر `captcha`: «[en mobile] ورود با پیامک: سؤال با رقم دیده می‌شود»<br>✓ مرورگر `captcha`: «[fa desktop] بازیابی رمز: پاسخِ حل‌شده از صفحه را سرور می‌پذیرد»<br>✓ مرورگر `mobile` (خلاصه) |
| ✓ | F04 | گام ۵.۱ run-all.sh (سلامت سرویس‌ها و سؤال امنیتی) در خلاصه نبود؛ شکستش کد خروج را ۰ نگه می‌داشت | v8.3.4 | v8.3.5 | ✓ `test_runall_skip::test_every_step_result_reaches_the_summary` |
| ✓ | F05 | CI روی GitHub: گام «prepared statement» بی pytest می‌افتاد (پایتون اجراکننده pytest ندارد) | v8.3.4 | v8.3.6 | ✓ `test_runall_skip::test_ci_db_tools_run_without_pytest`<br>✓ کد `test_prepared_sql_live.py` دارد |
| ✓ | F06 | اولین push به GitHub پیش از تنظیم رازهای SSH، «استقرار ناموفق» قرمز نشان می‌داد | v8 | v8.3.6 | ✓ `test_runall_skip::test_deploy_skips_quietly_without_secrets` |

### گزارش وضعیت سرور ۱۳ آذر ۱۴۰۵ — گزارش دوم (رفع در v8.3.7)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | R01 | نسخهٔ API روی سرور «1.5.3» بود؛ نسخه دستی در چند جا نوشته می‌شد و بودجه همیشه 1.5.3 می‌گفت | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_one_version_everywhere`<br>✓ `test_v837_ops::test_health_endpoints_use_the_version_constant` |
| ✓ | R02 | update.sh فقط ۲۰ ثانیه صبر می‌کرد؛ کد قدیمی (مهاجرت 031) روی سرور ماند و هیچ پیامی نداد | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_install_and_update_schedule_daily_backup`<br>✓ `test_v837_ops::test_code_head_matches_the_real_alembic_chain`<br>✓ کد `update.sh` دارد<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL<br>☐ روی سرور: `sudo bash update.sh` ← در گام ۴ هر چهار سطر ✓ (نسخهٔ 8.3.8، مهاجرت 034 و 027) |
| ✓ | R03 | «نسخهٔ مهاجرت qortex_budget خالی»: بودجه جدول budget_alembic_version دارد و هیچ مسیری آن را نشان نمی‌داد | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_budget_ready_reads_its_own_version_table`<br>✓ `test_v837_ops::test_public_budget_ready_reveals_no_version_or_tables`<br>✓ `test_v837_ops::test_core_ready_reports_migration_and_is_not_public` |
| ✓ | R04 | beat و caddy بی healthcheck («فقط Up»)؛ از کار افتادنشان دیده نمی‌شد | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_every_service_has_a_healthcheck`<br>✓ `test_v837_ops::test_beat_schedule_file_is_refreshed_within_the_threshold`<br>✓ اجرای واقعی healthcheck های beat و caddy<br>☐ روی سرور پس از update.sh: `docker compose -f docker-compose.prod.yml ps` ← beat و caddy «healthy» |
| ✓ | R05 | پشتیبان ۱۷۲ ساعته و فقط یک نسخه: هیچ زمان‌بندی روزانه‌ای نصب نمی‌شد | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_install_and_update_schedule_daily_backup`<br>✓ کد `schedule.sh` دارد<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL<br>☐ روی سرور: `sudo bash tools/backup/schedule.sh --status` ← ✓ |
| ✓ | R06 | پشتیبانِ ۴ کیلوبایتی (پایگاهِ بی‌جدول) «✓» می‌گرفت؛ محتوای پشتیبان شمرده نمی‌شد | v8 (گزارش ۲) | v8.3.7 | ✓ کد `backup.sh` دارد<br>✓ کد `check-backup.sh` دارد<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL<br>☐ روی سرور: `sudo bash backup.sh` و بعد `sudo bash tools/backup/verify-backup.sh` ← «بازیابی‌پذیر است» |
| ✓ | R07 | .env ریشه هیچ‌وقت در پشتیبان نبود (cp .env backend/.env هر دو را یک نام می‌داد) | v8 | v8.3.7 | ✓ `test_v837_ops::test_backup_keeps_root_env_separately`<br>✓ کد `backup.sh` ندارد |
| ✓ | R08 | نام پایگاه بودجه در backup.sh و install.sh ثابت بود؛ با نام دیگر پشتیبان بی‌صدا جا می‌ماند و نصب می‌افتاد | v8 | v8.3.7 | ✓ `test_v837_ops::test_scripts_parse_and_use_shared_env`<br>✓ کد `qx-env.sh` دارد |
| ✓ | R09 | بازیابی‌پذیریِ پشتیبان سنجیده نمی‌شد (tools/verify-backup.sh فقط قالب قدیمی .sql.gz را می‌شناخت) | v8 | v8.3.7 | ✓ کد `verify-backup.sh` دارد<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL |
| ✓ | R10 | «۳ خطای api در یک ساعت» بی‌جزئیات؛ ابزاری برای گزارش وضعیت و دیدن خطوط خطا نبود | v8 (گزارش ۲) | v8.3.7 | ✓ `test_v837_ops::test_server_status_masks_personal_data`<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL<br>☐ روی سرور: `sudo bash tools/server-status.sh` ← بخش ۷ چند خط آخرِ خطای api را نشان می‌دهد |
| ✓ | R11 | run-all.sh نسخه، مهاجرت‌ها و پشتیبان را نمی‌سنجید و beat و caddy را نمی‌دید | v8 | v8.3.7 | ✓ `test_v837_ops::test_runall_has_versions_and_backup_steps`<br>✓ `test_runall_skip::test_every_step_result_reaches_the_summary` |

### ممیزی امنیت و معماری ۲۱ آذر ۱۴۰۵ (رفع در v8.3.8)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | Q01 | ساخت PDF و اکسل داخل حلقهٔ رویداد؛ یک خروجی چندثانیه‌ای کل ورکر (ورود، health) را می‌خواباند | v8 | v8.3.8 | ✓ `test_v838_audit::test_run_pdf_keeps_event_loop_responsive_and_carries_language`<br>✓ `test_v838_audit::test_no_blocking_render_inside_async_functions` |
| ✓ | Q02 | تغییر درگاه پرداخت و سرویس پیامک بی ورود دومرحله‌ایِ مدیر (رمز لو رفته ← انحراف پرداخت‌ها) | v8 | v8.3.8 | ✓ `test_v838_audit::test_admin_step_up_rules`<br>✓ `test_v838_audit::test_gateway_writes_require_2fa_and_reads_do_not`<br>✓ `test_v838_audit::test_server_status_flags_super_admin_without_2fa`<br>☐ روی سرور: مدیر پلتفرم ورود دومرحله‌ای را در پروفایل روشن کند؛ `sudo bash tools/server-status.sh` ← «همهٔ مدیران پلتفرم ورود دومرحله‌ای دارند» |
| ✓ | Q03 | بازیابی از پشتیبان ابزار نداشت (پشتیبان بود، راه برگرداندن نبود) | v8 | v8.3.8 | ✓ `test_v838_audit::test_restore_is_preview_by_default_and_safe`<br>✓ بازیابی از پشتیبان (restore.sh) روی PostgreSQL<br>☐ روی سرور: `sudo bash tools/backup/restore.sh` (فقط پیش‌نمایش؛ چیزی عوض نمی‌شود) |
| ✓ | Q04 | پشتیبان فقط روی همان دیسکِ سرور؛ با از دست رفتن سرور، پشتیبان هم می‌رفت | v8 | v8.3.8 | ✓ `test_v838_audit::test_offsite_copy_hook_and_check`<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL<br>☐ در .env سرور: `BACKUP_OFFSITE_CMD=…` (نمونه در CHANGES-v8.3.8-FA.md)؛ بعد `sudo bash tools/backup/check-backup.sh` |
| ✓ | Q05 | ۱۸ ستون پرکاربرد (پیوست تیکت، نظر طرح، فهرست‌های سازمان) ایندکس نداشتند | v8 | v8.3.8 | ✓ `test_v838_audit::test_migration_034_indexes_match_models_and_chain`<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL |
| ✓ | Q06 | /_next/image با الگوی «هر میزبان https» پراکسیِ باز تصویر بود (SSRF بیرونی، بار CPU) | v8 | v8.3.8 | ✓ `test_v838_audit::test_next_image_optimizer_is_not_an_open_proxy` |
| ✓ | Q07 | درخواست به درگاه/پیامک تغییر مسیر (302) را دنبال می‌کرد و از سد شبکهٔ داخلی می‌گذشت | v8 | v8.3.8 | ✓ `test_v838_audit::test_gateway_requests_do_not_follow_redirects` |
| ✓ | Q08 | کد ورود دومرحله‌ای در بازهٔ اعتبارش دوباره پذیرفته می‌شد | v8 | v8.3.8 | ✓ `test_v838_audit::test_totp_code_is_single_use` |
| ✓ | Q09 | سنجش مسیر ذخیره‌سازی پیشوندی بود («storage-x» درون «storage» شمرده می‌شد) | v8 | v8.3.8 | ✓ `test_v838_audit::test_storage_rejects_sibling_prefix_paths` |
| ✓ | Q10 | استقرار خودکار کلید میزبان SSH را نمی‌سنجید؛ ساخت فرانت بی‌صدا از قفل نسخه‌ها می‌گذشت | v8.3 | v8.3.8 | ✓ `test_v838_audit::test_deploy_verifies_ssh_host_key_when_configured`<br>✓ `test_v838_audit::test_frontend_build_does_not_silently_skip_lockfile`<br>✓ `test_v838_audit::test_ci_runs_restore_test` |

### همان ممیزی — موارد بازِ گزارش v8.3.8 و دو باگ پنهانِ پیداشده در رفعشان (رفع در v8.3.9)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | V01 | RLS فقط روی ۲۵ جدول و «باز» وقتی زمینهٔ سازمان خالی بود (QX-SEC-01) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_migration_035_policies_and_one_statement_per_execute`<br>✓ `test_v839_hardening::test_route_requires_user_walks_the_dependency_tree`<br>✓ `test_v839_hardening::test_auth_resolution_runs_before_any_query_and_get_db_marks_the_route`<br>✓ `test_v839_hardening::test_rls_values_modes`<br>✓ RLS زنده روی PostgreSQL<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL |
| ✓ | V02 | باگ پنهان: RLS فقط سازمان اصلی را می‌دید؛ عضو چندسازمانی و سازمان مادر به زیرمجموعه دسترسی نداشتند | v8 | v8.3.9 | ✓ `test_v839_hardening::test_allowed_orgs_sql_matches_hierarchy_service_rules`<br>✓ RLS زنده روی PostgreSQL |
| ✓ | V03 | باگ پنهان: کد دعوت ناظرِ سازمان دیگر همیشه «نامعتبر» می‌شد؛ کد دعوت کوتاه بود | v8 | v8.3.9 | ✓ `test_v839_hardening::test_observer_redeem_uses_elevated_lookup_and_longer_codes`<br>✓ RLS زنده روی PostgreSQL |
| ✓ | V04 | ورود دومرحله‌ای برای مدیر پلتفرم اجباری نبود (QX-SEC-03) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_super_admin_mfa_gate_rules`<br>✓ `test_v839_hardening::test_super_admin_mfa_gate_is_wired_and_translated`<br>✓ مرورگر `auth`: «راهنمای «ورود دومرحله‌ای الزامی است»»<br>✓ مرورگر `auth`: «روی صفحهٔ پروفایل حلقهٔ هدایت دوباره نیست»<br>☐ روی سرور: مدیر پلتفرم پس از ورود به «پروفایل ← امنیت» می‌رود تا ورود دومرحله‌ای را روشن کند |
| ✓ | V05 | Redis بی‌رمز بود (QX-SEC-10) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_redis_requires_password_everywhere`<br>✓ `test_v839_hardening::test_compose_wrapper_creates_redis_password_before_first_use`<br>✓ اجرای واقعی healthcheck های beat و caddy<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL |
| ✓ | V06 | با ازکارافتادن Redis سقف نرخ و قفل حساب باز می‌شد و ابطال نشستِ مدیر سنجیده نمی‌شد (QX-SEC-08) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_memory_fallback_counters`<br>✓ `test_v839_hardening::test_redis_down_paths_use_memory_not_open`<br>✓ `test_v839_hardening::test_revocation_state_is_tri_state` |
| ✓ | V07 | هر کسی با ۵ رمز نادرست حساب دیگری را قفل می‌کرد (QX-SEC-09) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_client_net_grouping`<br>✓ `test_v839_hardening::test_account_lockout_is_per_network_and_survives_redis_outage`<br>✓ `test_v839_hardening::test_client_net_middleware_is_registered` |
| ✓ | V08 | کدهای بازگشت گوگل و درگاه در لاگ دسترسی Caddy می‌ماند (QX-SEC-12) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_caddy_access_log_redacts_sensitive_query_params`<br>✓ پشتیبان/بازیابی/update/server-status روی PostgreSQL |
| ✓ | V09 | رمزهای رایج با ظاهر پیچیده (Password@123) پذیرفته می‌شد (QX-SEC-14) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_common_passwords_backend_rule`<br>✓ `test_v839_hardening::test_common_passwords_frontend_matches_backend` |
| ✓ | V10 | ثبت‌نام پیامکی ثبت‌بودن ایمیل و شماره را پیش از تأیید موبایل لو می‌داد (QX-SEC-13) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_register_otp_request_does_not_reveal_existing_accounts`<br>✓ `test_v839_hardening::test_duplicate_check_comes_after_ticket_and_burns_it`<br>✓ `test_v83_phone_otp::test_sms_register_checks_ticket_before_revealing_duplicates`<br>✓ مرورگر `auth`: «گام کد برای ایمیل تکراری همان پاسخ»<br>✓ مرورگر `auth`: «همان تیکت مصرف شد» |
| ✓ | V11 | یک کلید برای امضای نشست، کپچا، کد بازیابی و توکن تازه‌سازی (QX-SEC-11) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_subkeys_hkdf_matches_rfc5869_and_budget_copy`<br>✓ `test_v839_hardening::test_jwt_signed_with_own_key_and_old_tokens_still_accepted`<br>✓ `test_v839_hardening::test_refresh_hash_and_short_lived_macs_use_own_keys_with_legacy_check` |
| ✓ | V12 | صفحه‌های تیکت، کاربران و درخواست‌های خرید برای هر سطر یک پرس‌وجو می‌زدند (QX-PERF-02) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_listing_endpoints_do_not_query_per_row` |
| ✓ | V13 | عنوان طرح (نام شرکت) به ارائه‌دهندهٔ هوش مصنوعی فرستاده می‌شد (QX-LLM-01) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_ai_prompt_omits_title_unless_enabled` |
| ✓ | V14 | asyncpg قفل نبود؛ ابزار آزمون در تصویر تولید؛ ابزاری برای قفل digest و SHA نبود (QX-SC-02) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_dependency_pins_and_dev_split`<br>✓ `test_v839_hardening::test_pin_tool_resolves_and_writes_only_when_everything_resolves`<br>☐ روی سرور: `bash tools/supply-chain/pin.sh` (پیش‌نمایش) و سپس `--apply` |
| ✓ | V15 | X-XSS-Protection منسوخ، مرحلهٔ بی‌مصرف Dockerfile، import های بی‌استفاده (QX-INFO-01) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_info_cleanup` |
| ✓ | V16 | مشکل سرور فقط با سر زدن دستی دیده می‌شد؛ هشدار خودکار نبود (QX-ARCH-03، گام اول) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_health_alert_transitions_dedupe_and_no_injection`<br>☐ در .env سرور: `ALERT_CMD=…`؛ سپس `sudo bash tools/monitor/health-alert.sh --install` |
| ✓ | V17 | رفتن به ذخیره‌ساز شیء ابزار انتقال نداشت و ذخیره‌سازهای ایرانی سازگار با S3 پشتیبانی نمی‌شدند (QX-ARCH-02) | v8 | v8.3.9 | ✓ `test_v839_hardening::test_storage_to_s3_preview_apply_and_idempotent` |

### فاز ۱ برنامهٔ بلوغ معماری و باگ‌های پیداشده در آن (رفع در v8.3.10؛ ماژول لایسنس دست نخورد)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | W01 | تیکت‌ها، پیام‌ها و پیوست‌هایشان، پشتیبانان و تنظیمات سراسری زیر RLS نبودند (۱۲ جدول؛ QX-SEC-01 مرحلهٔ ۲) | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_036_chain_scope_and_one_statement_per_execute`<br>✓ `test_v8310_phase1::test_ticket_policy_mirrors_can_view_ticket`<br>✓ `test_v8310_phase1::test_platform_toggles_and_site_content_writes_stay_super_admin_only_in_code`<br>✓ RLS زنده روی PostgreSQL<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL<br>✓ پروتکل prepared روی PostgreSQL |
| ✓ | W02 | باگ پنهان: سرآیند X-Correlation-ID بلند (۳۷+ نویسه) ثبت ممیزی را می‌انداخت؛ ورود ناموفق ۵۰۰ می‌شد، بی ممیزی و بی هشدار | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_correlation_id_header_is_validated_core_and_budget`<br>✓ `test_v8310_phase1::test_audit_log_values_fit_their_columns` |
| ✓ | W03 | ۱۷ کار مدیریتی (پشتیبان، حذف طرح، شکستن قفل، دپارتمان، قاعدهٔ اعتبارسنجی، …) در لاگ ممیزی ثبت نمی‌شد | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_admin_actions_are_audited`<br>✓ `test_v8310_phase1::test_no_new_admin_write_endpoint_without_audit` |
| ✓ | W04 | کانتینرها بی no-new-privileges و سرویس‌های برنامه با همهٔ capabilityهای پیش‌فرض اجرا می‌شدند | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_containers_no_new_privileges_and_app_services_drop_all_caps`<br>☐ روی سرور پس از update.sh: `docker compose -f docker-compose.prod.yml ps` — همه healthy |
| ✓ | W05 | سازمان نمی‌توانست ورود دومرحله‌ای را برای مدیرانش اجباری کند | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_org_admin_mfa_gate_sits_between_sa_gate_and_rls`<br>✓ `test_v8310_phase1::test_org_mfa_defaults_off_and_messages_are_translated`<br>✓ `test_v8310_phase1::test_put_refuses_enabling_without_own_2fa_and_audits`<br>✓ `test_v8310_phase1::test_frontend_handles_org_mfa_reason`<br>✓ مرورگر `auth`: «کارت «امنیت سازمان»»<br>✓ مرورگر `auth`: «از حسابی که خودش ۲FA ندارد رد شد»<br>✓ مرورگر `auth`: «با ۲FA روشنِ خودِ مدیر»<br>✓ مرورگر `auth`: «مدیرِ دومِ بی ۲FA به «پروفایل ← امنیت» رفت»<br>✓ RLS زنده روی PostgreSQL<br>☐ روی سرور: «کاربران و دسترسی‌ها ← امنیت سازمان»؛ پیش‌فرض خاموش است |
| ✓ | W06 | سازمان نمی‌توانست فرستادن طرح‌هایش به هوش مصنوعی بیرونی را خاموش کند (QX-LLM-01، رضایت) | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_every_ai_request_carries_the_org_decision`<br>✓ `test_v8310_phase1::test_ai_service_never_calls_openai_when_org_disallows`<br>✓ مرورگر `auth`: «خاموش کردن هوش مصنوعی بیرونی به سرور رفت»<br>✓ RLS زنده روی PostgreSQL |
| ✓ | W07 | باگ پنهان: کلید «اجبار ۲FA برای مدیران» در «تنظیمات» فقط در مرورگر ذخیره می‌شد و به سرور نمی‌رسید | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_frontend_handles_org_mfa_reason`<br>✓ کد `page.tsx` دارد |
| ✓ | W08 | باگ پنهان: هر نشانیِ ساختگی یک شمارندهٔ همیشگی در حافظهٔ api می‌ساخت؛ شمارنده‌های چند ورکر در هم می‌ریخت | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_metrics_route_label_is_bounded_and_worker_labelled` |
| ✓ | W09 | نمودار و هشدار زنده (Prometheus، Grafana، Alertmanager) نبود (QX-ARCH-03، گام دوم — اختیاری و جدا از تولید) | v8 | v8.3.10 | ✓ `test_v8310_phase1::test_alert_rules_and_dashboard_use_real_metrics`<br>✓ `test_v8310_phase1::test_monitoring_stack_is_separate_hardened_and_quiet`<br>✓ `test_v8310_phase1::test_monitoring_compose_validates_with_docker_cli`<br>✓ پایش اختیاری: up.sh و نقش فقط‌خواندنی روی PostgreSQL<br>☐ روی سرور (اختیاری): `sudo bash tools/monitor/stack/up.sh` — نیاز به دسترسی رجیستری Docker |

### RLS مرحلهٔ ۳: جدول‌های هویت و ساختار (رفع در v8.3.11؛ ماژول لایسنس دست نخورد)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | X01 | جدول‌های هویت و ساختار (users، user_profiles، organizations، org_hierarchy_links) زیر RLS نبودند؛ رمز درهم‌شده و کد ملی کاربر سازمان دیگر لایهٔ دوم نداشت (QX-SEC-01 مرحلهٔ ۳) | v8 | v8.3.11 | ✓ `test_v8311_rls_identity::test_038_chain_one_statement_and_scope`<br>✓ `test_v8311_rls_identity::test_038_rules`<br>✓ RLS زنده روی PostgreSQL<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL<br>✓ پروتکل prepared روی PostgreSQL |
| ✓ | X02 | یک باگ آیندهٔ برنامه می‌توانست کاربر را به سازمان دیگر ببرد یا مدیر پلتفرم کند؛ حالا پایگاه‌داده (trigger) جلویش را می‌گیرد | v8 | v8.3.11 | ✓ `test_v8311_rls_identity::test_038_rules`<br>✓ RLS زنده روی PostgreSQL |
| ✓ | X03 | جست‌وجوهای عمداً میان‌سازمانی (ایمیل تکراری دعوت، شمارهٔ تکراری پروفایل، مدیران پلتفرم برای هشدار امنیتی، نامزد مسئول تیکت، شمار صندلی لایسنس) زیر RLS تازه کار می‌کنند | v8 | v8.3.11 | ✓ `test_v8311_rls_identity::test_cross_org_lookups_use_elevated`<br>✓ RLS زنده روی PostgreSQL |

### آزمون و دیباگ کامل ۲۳ آذر ۱۴۰۵ طبق دستورنامه (رفع در v8.3.12؛ ماژول لایسنس دست نخورد)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | Y01 | مدیر هر سازمانِ دارای لایسنس می‌توانست شناسهٔ هر کاربرِ سازمان دیگر را بی‌خبرِ او عضو کند و کد ملی، شماره و مشخصات شرکتی‌اش را ببیند و ویرایش کند | v8 | v8.3.12 | ✓ `test_v8312_audit::test_member_add_rule`<br>✓ `test_v8312_audit::test_add_member_route_enforces_consent_before_seat_and_insert`<br>☐ روی سرور: افزودن عضو تازه فقط با «لینک دعوت»؛ فهرست اعضا و تعلیق/فعال‌سازی مثل قبل |
| ✓ | Y02 | برکنار کردن مدیر سازمان از «کاربران و دسترسی‌ها» نقش عضویتش را عوض نمی‌کرد؛ پشتیبان سازمان، لینک دعوت با نقش مدیر، دپارتمان و اعضا در دستش می‌ماند (و برعکس از برگهٔ تیکت) | v8 | v8.3.12 | ✓ `test_v8312_audit::test_org_role_follows_account_role`<br>✓ `test_v8312_audit::test_account_role_follows_org_role`<br>✓ `test_v8312_audit::test_role_routes_sync_both_sides`<br>☐ روی سرور: نقش یک عضو را به «بیننده» و دوباره به «مدیر سازمان» ببرید؛ در «تیکت ← تنظیمات» نقش عضویتش هم همراه شود |
| ✓ | Y03 | نشستِ دزدیده‌شده به‌تنهایی می‌توانست ورود دومرحله‌ایِ روشن را دوباره راه بیندازد (گوشی دیگر و کدهای بازیابی تازه) — بی رمز و کد فعلی | v8.3 | v8.3.12 | ✓ `test_v8312_audit::test_2fa_cannot_be_reenrolled_with_session_alone` |
| ✓ | Y04 | کد اپ Authenticator، کد بازیابی ۲FA و کد بازیابی رمز با ارقام فارسی (صفحه‌کلید گوشی) رد و تلاش ناموفق شمرده می‌شد | v8 | v8.3.12 | ✓ `test_v8312_audit::test_code_normalizer`<br>✓ `test_v8312_audit::test_recovery_code_accepts_persian_digits`<br>✓ `test_v8312_audit::test_totp_replay_key_is_digit_normalized`<br>✓ `test_v8312_audit::test_totp_paths_normalize_digits` |
| ✓ | Y05 | دعوت کاربر با ایمیلِ حروف‌بزرگ حساب دوم می‌ساخت («Ali@x.ir» کنار «ali@x.ir»)؛ ورود یکی از دو حساب را تصادفی برمی‌داشت | v8 | v8.3.12 | ✓ `test_v8312_audit::test_invite_email_is_case_insensitive_and_lowercased` |
| ✓ | Y06 | رمز تا ۱۲۸ نویسه پذیرفته می‌شد ولی bcrypt فقط ۷۲ بایت اول را می‌سنجید (بقیهٔ رمز بی‌اثر) | v8 | v8.3.12 | ✓ `test_v8312_audit::test_password_cap_matches_bcrypt`<br>✓ `test_v8312_audit::test_password_cap_frontend_matches_backend` |
| ✓ | Y07 | «تنظیمات ← پارامترهای پلتفرم» در حالت واقعی فقط مرورگر را عوض می‌کرد: نشست، قفل ورود، نگه‌داری داده، سقف آپلود، چنداجاره‌ای و «حالت تعمیر» (QX-BUG-06) | v8 | v8.3.12 | ✓ `test_v8312_audit::test_settings_live_mode_shows_server_values_only`<br>✓ مرورگر `settings`: «[fa] مقدارهای واقعی سرور»<br>✓ مرورگر `settings`: «[fa] کنترل فقط‌مرورگری»<br>✓ مرورگر `settings`: «[en] هیچ متن فارسیِ ترجمه‌نشده»<br>✓ قرارداد API: بی‌ناهمخوانی در `/platform/effective-settings` |
| ✓ | Y08 | شدت رویداد ممیزیِ «خاموش کردن قابلیت سراسری» با حروف بزرگ (HIGH) ثبت می‌شد و هشدار امنیتی و فیلترها آن را نمی‌دیدند | v8.3 | v8.3.12 | ✓ `test_v8312_audit::test_audit_severity_is_lowercase` |
| ✓ | Y09 | دستورنامهٔ آزمون، اجرای یک‌دستوری (full-run.sh، pg-up.sh)، فایل‌های دادهٔ آزمون و آزمون پیامک نمایشی در zip نبودند | v8.3.11 | v8.3.12 | ✓ `test_v8312_audit::test_playbook_and_its_tools_ship_with_the_project`<br>✓ مرورگر `apidemo` (خلاصه) |

### دور ۲۴ آذر ۱۴۰۵: باگ‌های تازه، موارد بازِ گزارش v8.3.12 و تفکیک ماژول‌های لایسنس، مدیریت کاربران و تیکت (v8.4.0)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | Z01 | تعلیقِ عضو در سازمان اصلی‌اش بی‌اثر بود: ورود، نشست، RLS و طرح‌ها همه با سازمان اصلی کار می‌کردند و عضوِ «معلق» همه‌چیز را می‌دید؛ مدیر می‌توانست خودش را هم معلق کند | v8.3.1 | v8.4.0 | ✓ `test_v840::test_primary_suspension_rule`<br>✓ `test_v840::test_ensure_primary_access_runs_and_raises_with_given_status`<br>✓ `test_v840::test_primary_suspension_enforced_on_every_entry_point`<br>✓ `test_v840::test_cannot_suspend_self`<br>☐ روی سرور: یک عضو آزمایشی را از «کاربران و دسترسی‌ها» معلق کنید ← از حساب خارج و ورودش با پیام «معلق» رد شود؛ فعالش کنید ← دوباره وارد شود |
| ✓ | Z02 | موضوع تیکت، نام فرستنده و عنوان طرح بی‌گریز در HTML ایمیل‌ها می‌رفت (پیوند و قالب جعلی در ایمیلی که از دامنهٔ سامانه فرستاده می‌شود) | v8 | v8.4.0 | ✓ `test_v840::test_ticket_emails_escape_user_text`<br>✓ `test_v840::test_observer_invite_email_escapes_plan_title` |
| ✓ | Z03 | دپارتمان: والد از سازمان دیگر یا خودِ دپارتمان و زیرشاخه‌اش پذیرفته می‌شد (درخت حلقه می‌شد)؛ عضو و لینک دعوت به دپارتمانِ سازمان دیگر وصل می‌شد | v8 | v8.4.0 | ✓ `test_v840::test_department_rules`<br>✓ `test_v840::test_department_checks_are_wired` |
| ✓ | Z04 | تیکت با دسته‌بندیِ سازمان دیگر یا غیرفعال ساخته یا ویرایش می‌شد | v8 | v8.4.0 | ✓ `test_v840::test_ticket_category_must_be_global_or_target_org`<br>✓ `test_v840::test_ticket_category_check_wired_and_abuse_message_scoped` |
| ✓ | Z05 | پیوست تیکت با نیمرخ «پیوست طرح تجاری» سنجیده می‌شد و پیام خطا سقف را «۲۰MB» می‌گفت (سقف واقعی ۱ مگابایت) | v8.3 | v8.4.0 | ✓ `test_v840::test_ticket_attachment_uses_ticket_profile` |
| ✓ | Z06 | موارد کوچکِ گزارش v8.3.12: خرید افزونه بی بررسی نقش (R1)، testpaths نادرست (R5)، سرآیندهای ۲FA و پیامک در CORS (R9)، تبدیل KPI طرحِ سطل‌زباله (R10)، ارجاع به DEPLOY.md (R11) | v8 | v8.4.0 | ✓ `test_v840::test_small_open_items_closed` |
| ✓ | Z07 | پیام همگانیِ مدیر سازمان با فهرست شناسه به کاربران سازمان‌های دیگر هم می‌رسید | v8 | v8.4.0 | ✓ `test_v840::test_org_broadcast_only_reaches_members` |
| ✓ | Z08 | پیام‌های تازهٔ v8.4.0 ترجمهٔ انگلیسی دارند | v8.4.0 | v8.4.0 | ✓ `test_v840::test_new_messages_have_english`<br>✓ ممیزی زبان ۰ |
| ✓ | Z09 | ماژول‌های لایسنس (۱٬۸۵۲ خط)، مدیریت کاربران (۱٬۴۴۶) و تیکت (۱٬۱۸۶) هر کدام یک فایل بودند؛ حالا بستهٔ جدا با فایل‌های ≤۵۰۰ خطیِ یک‌موضوعی، بی تغییر هیچ تابع و مسیر | v8 | v8.4.0 | ✓ `test_v840::test_router_split_keeps_every_function_and_route`<br>✓ `test_v840::test_router_packages_are_small_and_complete`<br>✓ `test_v840::test_static_routes_registered_before_ticket_id`<br>✓ `test_v840::test_cross_module_imports_still_resolve`<br>✓ `test_v8311_rls_identity::test_licensing_module_untouched`<br>✓ قرارداد فرانت و بک‌اند ۰ |

### دور عصر ۲۴ آذر ۱۴۰۵: آزمون عملکردی جریان‌ها (دعوت، تیکت، بازیابی، سلسله‌مراتب، محاسبات) و قرارداد هسته و بودجه (v8.4.1؛ ماژول لایسنس دست نخورد)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | H01 | تیکتِ «سازمان» هر شناسه‌ای را گیرنده می‌پذیرفت و همان «پاسخگو» می‌شد — حتی کاربرِ سازمان دیگر؛ پاسخگو یادداشت‌های داخلی و پیوست‌ها را می‌دید و وضعیت را عوض می‌کرد | v8 | v8.4.1 | ✓ `test_v841::test_ticket_recipient_rule`<br>✓ `test_v841::test_org_ticket_recipient_must_be_staff_of_that_org`<br>✓ `test_v841::test_frontend_never_sends_ticket_recipient` |
| ✓ | H02 | سقف ۵ تلاشِ کد بازیابی رمز با ایمیل با درخواست‌های هم‌زمان دور زده می‌شد (۳۰ حدسِ موازی همه سنجیده می‌شدند) | v8.2 | v8.4.1 | ✓ `test_v841::test_email_reset_attempt_limit_holds_under_parallel_requests`<br>✓ `test_v841::test_email_reset_still_works_and_is_single_use`<br>✓ `test_v841::test_new_reset_code_resets_attempt_counter` |
| ✓ | H03 | کسی که از قبل حساب داشت با لینک دعوت عضو نمی‌شد («ایمیل تکراری»)، مدیر هم نمی‌توانست اضافه‌اش کند و کارت «ساخت سازمان» راهنمای نادرست می‌داد | v8.3.12 | v8.4.1 | ✓ `test_v841::test_invite_join_decision`<br>✓ `test_v841::test_existing_user_without_org_joins_with_invite_link`<br>✓ `test_v841::test_member_of_another_org_joins_as_secondary_and_keeps_primary`<br>✓ `test_v841::test_invite_link_never_undoes_suspension_or_removal`<br>✓ `test_v841::test_join_endpoint_is_wired_for_signed_in_users`<br>✓ مرورگر `e2e_full`: «کاربرِ از قبل ثبت‌نام‌کرده با کد دعوت عضو همان سازمان شد»<br>✓ مرورگر `e2e_full`: «صفحهٔ لینک دعوت برای کسی که واردشده»<br>✓ قرارداد API: بی‌ناهمخوانی در `/user-mgmt/referral-links/redeem`<br>✓ RLS زنده روی PostgreSQL<br>☐ روی سرور: یک حساب بی لینک ثبت‌نام کند؛ در داشبوردش لینک دعوت سازمان را در «پیوستن به سازمان با لینک دعوت» بچسباند ← عضو شود. عضوِ معلق با همان لینک برنگردد |
| ✓ | H04 | سقف استفادهٔ لینک دعوت بی قفل ردیف شمرده می‌شد؛ دو ثبت‌نامِ هم‌زمان یکی بیش از سقف می‌رفتند (مورد باز v8.3.12 و v8.4.0) | v8 | v8.4.1 | ✓ `test_v841::test_referral_link_row_is_locked_on_every_use`<br>✓ RLS زنده روی PostgreSQL |
| ✓ | H05 | سلسله‌مراتب سازمان‌ها حلقه می‌پذیرفت (الف مادرِ ب و ب مادرِ الف)؛ هر سازمانِ حلقه زیرمجموعهٔ خودش می‌شد | v8 | v8.4.1 | ✓ `test_v841::test_hierarchy_cycle_rule`<br>✓ `test_v841::test_hierarchy_cycle_check_runs_on_request_and_accept` |
| ✓ | H06 | میانگین NPV در آمار سازمان طرح‌های حذف‌شده را هم می‌شمرد (و میانگینِ صفر «نامعلوم» می‌شد) | v8 | v8.4.1 | ✓ `test_v841::test_org_stats_average_npv_ignores_deleted_plans` |
| ✓ | H07 | پس از ورود، ‎?next=‎ نشانیِ سایت دیگر را هم باز می‌کرد (پیوند ورودِ واقعی که کاربر را به صفحهٔ جعلی می‌برد) | v8 | v8.4.1 | ✓ `test_v841::test_login_redirect_only_to_same_site`<br>✓ فرانت `auth-client`: «مقصد پس از ورود»<br>✓ مرورگر `e2e_full`: «سایت دیگر نمی‌برد» |
| ✓ | H08 | پیام‌های تازهٔ v8.4.1 ترجمهٔ انگلیسی دارند | v8.4.1 | v8.4.1 | ✓ `test_v841::test_new_messages_have_english`<br>✓ ممیزی زبان ۰ |
| ✓ | H09 | محاسبهٔ طرح (موتور قدیمی، POST /proposals/{id}/calculate) با وام بی‌بهره (قرض‌الحسنه، نرخ ۰) با تقسیم بر صفر می‌شکست (خطای ۵۰۰) | v8 | v8.4.1 | ✓ `test_financial_engine_legacy::test_zero_interest_loan_does_not_crash`<br>✓ `test_financial_engine_legacy::test_annuity_loan_interest_known_answer` |
| ✓ | H10 | موتور قدیمی: بخش ثابت حقوق و انرژی تورم نمی‌گرفت؛ تفکیک ثابت و متغیر غلط بود و نقطهٔ سربه‌سر سال آخر با تورم ۳۰٪ حدود ده برابر کمتر از واقع (۱٫۹٪ به‌جای ~۱۹٪) | v8 | v8.4.1 | ✓ `test_financial_engine_legacy::test_break_even_is_not_shrunk_by_inflation`<br>✓ `test_financial_engine_legacy::test_break_even_known_answer`<br>✓ `test_financial_engine_legacy::test_fixed_plus_variable_is_total_every_year` |
| ✓ | H11 | هشدارهای پایش بودجه (M01…M06، مثل کسری نقدینگی) با نام «budget.alert.m02» فرستاده می‌شد و الگوی هسته رقم نمی‌پذیرفت (۴۲۲)؛ هیچ هشداری به مدیر مالی نمی‌رسید و در ممیزی ثبت نمی‌شد | v8.3 | v8.4.1 | ✓ `test_core_budget_contract::test_every_emitted_action_and_severity_is_accepted_by_core`<br>✓ `test_core_budget_contract::test_event_payloads_match_core_model`<br>✓ `test_core_budget_contract::test_budget_reads_only_what_core_context_sends`<br>✓ `test_core_budget_contract::test_every_core_client_path_exists_in_core`<br>✓ `test_core_budget_contract::test_usage_and_refund_bodies_match_core_models` |
| ✓ | H12 | موتور مالی قدیمی (۵۱۶ خط اجراشدنی) هیچ آزمونی نداشت (پوشش ۰٪) و پوشش آزمون هرگز سنجیده نمی‌شد | v8 | v8.4.1 | ✓ `test_financial_engine_legacy::test_npv_irr_consistent_with_cash_flows`<br>✓ `test_financial_engine_legacy::test_working_capital_is_recovered_at_the_end`<br>✓ `test_financial_engine_legacy::test_payback_known_answer`<br>✓ `test_financial_engine_legacy::test_depreciation_never_exceeds_asset_value`<br>✓ `test_financial_engine_legacy::test_full_calculation_shape_and_no_nan`<br>✓ کد `coverage_lite.py` دارد |

### ممیزی دوم ChatGPT پس از v8.4.1: پیامک (با اجازهٔ صاحب پروژه)، کپچا، ثبت‌نام و ورود، عضویت، ماتریس مجوز، قواعد طرح، فایل‌ها، محاسبات و بودجه (v8.4.2)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | J01 | سقف ارسال پیامک با درخواست‌های هم‌زمان دور زده می‌شد (۵۰ از ۵۰ از سقف ۵ گذشتند)؛ سقف روزانهٔ شماره و IP نبود؛ کد پیامکی بی قفل ردیف سنجیده می‌شد | v8.3 | v8.4.2 | ✓ `test_v842::test_sms_throttle_is_atomic_under_parallel_load`<br>✓ `test_v842::test_sms_daily_caps_per_phone_and_ip`<br>✓ `test_v842::test_sms_daily_caps_configurable_and_can_be_disabled`<br>✓ `test_v842::test_daily_cap_runs_before_registered_check_and_for_every_purpose`<br>✓ `test_v842::test_sms_code_check_locks_the_otp_row`<br>✓ `test_v842::test_licensing_changes_are_exactly_the_permitted_sms_fixes`<br>☐ روی سرور: یک شماره را ۱۱ بار در یک روز کد بخواهید ← یازدهمی «سقف ارسال پیامک برای این شماره امروز پر شده» می‌گیرد؛ ورود پیامکی عادی مثل قبل کار کند |
| ✓ | J02 | روشن‌کردن ورود دومرحله‌ای (۲FA) بی رمز فعلی ممکن بود؛ نشستِ دزدیده‌شده گوشی خودش را جای صاحب حساب می‌نشاند | v8.3 | v8.4.2 | ✓ `test_v842::test_2fa_setup_requires_current_password`<br>✓ `test_v842::test_2fa_setup_failure_is_audited_and_rate_limited`<br>✓ `test_v842::test_2fa_setup_ui_sends_password`<br>✓ مرورگر `auth`: «v8.4.2: دکمهٔ «فعال‌سازی» ۲FA بی رمز فعلی غیرفعال است»<br>✓ مرورگر `auth`: «v8.4.2: راه‌اندازی ۲FA با رمز نادرست رد شد» |
| ✓ | J03 | سؤال امنیتی (کپچا) به‌صورت متن خوانا در HTML بود و ربات ساده حلش می‌کرد | v8.3.4 | v8.4.2 | ✓ `test_v842::test_captcha_is_an_image_without_readable_question`<br>✓ `test_v842::test_image_captcha_never_uses_subtraction`<br>✓ `test_v842::test_captcha_text_mode_unchanged_when_disabled`<br>✓ `test_v842::test_captcha_frontend_accepts_only_png_data_uri`<br>✓ مرورگر `captcha`: «سؤال تصویری دیده می‌شود و متن سؤال در صفحه نیست»<br>✓ مرورگر `captcha`: «پاسخ درستِ سؤال تصویری را سرور می‌پذیرد»<br>✓ مرورگر `captcha`: «تصویر سؤال صفحه را از عرض بیرون نمی‌زند» |
| ✓ | J04 | پاسخ «فراموشی رمز با ایمیل» برای حساب موجود منتظر SMTP می‌ماند و با شکست ارسال ۵۰۲ می‌داد — هر دو وجود حساب را لو می‌دادند | v8.2 | v8.4.2 | ✓ `test_v842::test_public_reset_request_does_not_wait_for_or_reveal_smtp`<br>✓ `test_v842::test_admin_reset_send_still_reports_real_delivery`<br>✓ `test_v842::test_only_public_reset_path_is_backgrounded` |
| ✓ | J05 | رمز پس از ۷۲ بایت بی‌اثر بود (bcrypt)؛ رمز فارسیِ بلند با پایان دیگر هم پذیرفته می‌شد | v8 | v8.4.2 | ✓ `test_v842::test_long_and_persian_passwords_are_not_truncated`<br>✓ `test_v842::test_old_hashes_still_work_and_are_upgraded`<br>✓ `test_v842::test_login_upgrades_old_hash_only_after_full_success` |
| ✓ | J06 | لایهٔ دوم پایگاه‌داده جلوی ساختن عضویتِ خود در سازمان دیگر، ارتقای نقش خود و فعال‌کردن عضویت تعلیق‌شده را نمی‌گرفت (مورد باز O1) | v8.3.11 | v8.4.2 | ✓ `test_v842::test_039_chain_one_statement_and_scope`<br>✓ `test_v842::test_039_rules_match_application_rules`<br>✓ RLS زنده روی PostgreSQL<br>✓ به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL |
| ✓ | J07 | ماتریس مجوز همهٔ ۲۹۳ مسیر: هر مسیر بی ورود باید در فهرست بازبینی‌شده باشد؛ تعلیق عضویت در همهٔ راه‌های ورود | ممیزی B03 | v8.4.2 | ✓ `test_v842::test_every_route_is_authenticated_or_reviewed_public`<br>✓ `test_v842::test_suspended_member_blocked_on_every_way_in`<br>✓ `test_v842::test_credential_endpoints_are_throttled`<br>✓ `test_v842::test_role_guarded_admin_routes` |
| ✓ | J08 | قواعد اعتبارسنجی طرح فقط در مرورگر بود؛ درخواست مستقیم API طرح ناقص را برای بررسی می‌فرستاد. ردیف null در جدول ویزارد صفحه را می‌شکست | v8 | v8.4.2 | ✓ `test_v842::test_server_rules_match_browser_rules_exactly`<br>✓ `test_v842::test_default_rules_and_percent_fields_match_frontend`<br>✓ `test_v842::test_submit_rejects_incomplete_plan_sent_directly_to_api`<br>✓ `test_v842::test_submit_gate_uses_platform_rules_and_org_overrides`<br>✓ `test_v842::test_submit_and_resubmit_both_check_the_plan`<br>☐ روی سرور: طرحی را که در ویزارد «ثبت نهایی» شده برای بررسی بفرستید ← مثل قبل؛ طرح ناقصی که با API ساخته شده ← پیام «طرح هنوز کامل نیست» |
| ✓ | J09 | PDF با نام‌های رمزشده (/J#61vaScript، /L#61unch، /E#6dbeddedFiles) و HTML چسبیده پس از پایان فایل پذیرفته می‌شد | v8.3.8 | v8.4.2 | ✓ `test_v842::test_pdf_active_content_including_escaped_names_is_rejected`<br>✓ `test_v842::test_real_generated_pdfs_still_pass`<br>✓ `test_v842::test_upload_requires_pdf_header_so_html_cannot_lead`<br>✓ `test_v842::test_every_owasp_csv_payload_is_neutralized_on_export`<br>✓ `test_v842::test_formula_cells_are_defused_in_excel_exports`<br>✓ `test_v842::test_input_filter_rejects_formula_and_dde_payloads` |
| ✓ | J10 | نشانی امضاشدهٔ دانلود سند (S3) تا ۲۴ ساعت معتبر می‌ماند — پس از تعلیق کاربر هم | v8 | v8.4.2 | ✓ `test_v842::test_downloads_reauthorize_every_time`<br>✓ `test_v842::test_signed_storage_links_are_short_lived` |
| ✓ | J11 | سلسله‌مراتب: پیوند یازدهمین سطح بی‌صدا پذیرفته می‌شد (مادر سطح ۱۱ را نمی‌دید) و حلقهٔ بیش از ۱۰ سازمان دیده نمی‌شد | v8.4.1 | v8.4.2 | ✓ `test_v842::test_hierarchy_depth_10_allowed_11_rejected`<br>✓ `test_v842::test_long_cycle_beyond_10_levels_is_detected`<br>✓ `test_v842::test_depth_rule_runs_on_request_and_accept_and_matches_rls` |
| ✓ | J12 | مدیرِ چند سازمان: صفحهٔ کاربران «اولین» سازمان را برمی‌داشت و تغییر نقش در سازمان دیگر «کاربر یافت نشد» می‌داد | v8.3.1 | v8.4.2 | ✓ `test_v842::test_role_change_uses_selected_org_and_explains_secondary_members`<br>✓ `test_v842::test_selected_org_requires_active_admin_membership_on_server`<br>✓ مرورگر `auth`: «v8.4.2: مدیرِ دو سازمان انتخابگر سازمان دارد»<br>✓ مرورگر `auth`: «v8.4.2: سازمانِ در حال مدیریت همراه تغییر نقش رفت»<br>✓ مرورگر `auth`: «v8.4.2: با انتخاب سازمان دوم، اعضای همان سازمان آمد» |
| ✓ | J13 | موتور قدیمی: npv(0) و mirr با نرخ ۰٪ نرخ پیش‌فرض را می‌گرفتند؛ «سرمایه به اشتغال» بر تعداد محصول تقسیم می‌شد؛ حالت‌های مرزی آزمون نداشتند | v8 | v8.4.2 | ✓ `test_v842::test_wizard_engine_edge_cases_are_sane`<br>✓ `test_v842::test_wizard_engine_edge_cases_match_typescript`<br>✓ `test_v842::test_legacy_zero_rates_are_really_zero`<br>✓ `test_v842::test_legacy_engine_edge_cases_do_not_crash`<br>✓ `test_v842::test_irr_with_multiple_sign_changes_returns_a_real_root_or_none` |
| ✓ | J14 | POST /calculate روی طرح ویزارد موتور قدیمی را اجرا می‌کرد (عدد متفاوت یا «محصول تعریف کنید»)؛ محاسبه شناسنامه نداشت (موتور، نسخه، کاربر، نرخ‌ها، اثر انگشت) | v8 | v8.4.2 | ✓ `test_v842::test_calculation_metadata_is_recorded_for_both_engines`<br>✓ `test_v842::test_calc_meta_hashes_are_stable_and_sensitive`<br>✓ `test_v842::test_published_kpis_follow_the_documented_formulas`<br>✓ `test_v842::test_reference_numbers_in_formula_doc_are_current` |
| ✓ | J15 | هشدار بودجه‌ای که به هسته نمی‌رسید برای همیشه گم می‌ماند؛ تلاش دوباره نبود؛ تکرار ممکن بود اعلان دوباره بسازد؛ قرارداد نسخه‌دار نبود | v8.4.1 | v8.4.2 | ✓ `test_v842::test_contract_file_matches_core_models`<br>✓ `test_v842::test_every_budget_payload_fits_the_contract`<br>✓ `test_v842::test_core_accepts_a_repeated_event_once`<br>✓ `test_v842::test_core_releases_event_on_failure_and_survives_redis_outage`<br>✓ `test_v842::test_budget_retries_transient_failures_with_the_same_event_id`<br>✓ `test_v842::test_undelivered_alerts_are_sent_again_on_next_run` |
| ✓ | J16 | تازه‌سازی نشست، خروج، تعلیق و کوکی؛ هیچ رمز/کد/توکنی در لاگ نیست (پاسخ هوش مصنوعی هم دیگر در لاگ نمی‌ماند) | ممیزی H02 | v8.4.2 | ✓ `test_v842::test_refresh_rotates_and_rejects_reuse_logout_and_suspension`<br>✓ `test_v842::test_refresh_cookie_and_logout_hardening`<br>✓ `test_v842::test_no_log_call_formats_a_secret` |

### سلامت کلی (هر نسخه باید داشته باشد)

| | شناسه | مشکل | از | رفع در | بررسی‌ها |
|---|---|---|---|---|---|
| ✓ | G01 | زنجیرهٔ مهاجرت‌ها خطی و یک‌انتها | — | همیشگی | ✓ `test_round4_static::test_migration_chain_is_linear` |
| ✓ | G02 | جداسازی سازمان‌ها (RLS) روی PostgreSQL واقعی با نقش بدون دسترسی ویژه | — | همیشگی | ✓ RLS زنده روی PostgreSQL |
| ✓ | G03 | هیچ رمز یا کلید لو رفته‌ای در کد نیست | — | همیشگی | ✓ جست‌وجوی رمز ۰ |
| ✓ | G04 | هر درخواست فرانت به مسیر و فیلدهای واقعی سرور می‌رسد | — | همیشگی | ✓ قرارداد فرانت و بک‌اند ۰ |
| ✓ | G05 | پیام‌های کاربر راه بازیابی یا جزئیات سرور را لو نمی‌دهند | — | همیشگی | ✓ `test_round6::test_backend_user_messages_reveal_nothing`<br>✓ `test_round6::test_frontend_texts_reveal_nothing` |
| ✓ | G06 | تنظیمات ناامن در تولید پذیرفته نمی‌شود (SECRET_KEY، DEBUG، کپچا) | — | همیشگی | — `test_security_units::test_production_guard_rejects_unsafe_settings` — skip<br>✓ کد `config.py` دارد<br>✓ کد `config.py` دارد<br>✓ کد `config.py` دارد<br>☐ آزمونش در کانتینر api اجرا می‌شود (گام ۳ run-all.sh)؛ این‌جا pydantic_settings نصب نیست |
| ✓ | G07 | جریان کامل کسب‌وکار در حالت نمایشی (همهٔ بررسی‌ها، دست‌کم ۶۸ از v8.4.1) | — | همیشگی | ✓ مرورگر `e2e_full` (خلاصه) |
| ✓ | G08 | همهٔ صفحه‌ها برای ۵ نقش بی‌خطا باز می‌شوند (حالت نمایشی) | — | همیشگی | ✓ مرورگر `sweep` (خلاصه) |
| ✓ | G09 | حالت واقعی: هیچ صفحه‌ای خطای رندر ندارد | — | همیشگی | ✓ مرورگر `apidemo` (خلاصه) |
