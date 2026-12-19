/* ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
   منبع: apps/budget/tools/make_frontend_fixture.py (اجرای واقعی سرویس بودجه)
   (Restructure 2026-12-17: that generator was removed - it imported the budget service's old tests/ folder, merged
   into apps/api/tests_predeploy, so it could no longer run. This fixture is kept as is.)
   کاربرد: حالت mock فرانت و پیش‌نمایش. */
/* eslint-disable */
export const BUDGET_FIXTURE: any = {
 "generated_from": "services/budget — اجرای واقعی مثال بخش ۱۴٫۱ سند",
 "me": {
  "admin": {
   "user_id": "93ff2925-8d77-4859-a05a-d47bc4cb8a92",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "مریم احمدی",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "org_admin",
   "budget_role": null,
   "unit_id": null,
   "capabilities": {
    "budget.manage": true,
    "budget.view": true
   },
   "read_only_support": false
  },
  "finance": {
   "user_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "رضا کریمی",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "analyst",
   "budget_role": "finance_manager",
   "unit_id": null,
   "capabilities": {
    "budget.edit_draft": true,
    "budget.submit": true,
    "budget.change_request": true,
    "budget.record_actual": true,
    "budget.view": true,
    "budget.manage": true,
    "budget.approve_transfer": true
   },
   "read_only_support": false
  },
  "expert": {
   "user_id": "85a1fa46-b44a-4829-9206-3abd59cc9aa9",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "سارا نوری",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "analyst",
   "budget_role": "budget_expert",
   "unit_id": null,
   "capabilities": {
    "budget.edit_draft": true,
    "budget.change_request": true,
    "budget.record_actual": true,
    "budget.view": true
   },
   "read_only_support": false
  },
  "council": {
   "user_id": "d8d95961-a448-42be-a569-d277661d5aa9",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "دکتر حسین مرادی",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "viewer",
   "budget_role": "council_member",
   "unit_id": null,
   "capabilities": {
    "budget.review": true,
    "budget.approve": true,
    "budget.view": true,
    "budget.approve_transfer": true
   },
   "read_only_support": false
  },
  "unit": {
   "user_id": "6aff3202-7d95-4215-a4fb-29f011be1aac",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "علی صالحی",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "analyst",
   "budget_role": "unit_owner",
   "unit_id": "6d866618-6598-4850-a586-e1a4a14e9fd0",
   "capabilities": {
    "budget.edit_draft": "unit",
    "budget.change_request": true,
    "budget.view": "unit"
   },
   "read_only_support": false
  },
  "viewer": {
   "user_id": "e946dcb0-9d58-4cbe-bc92-eaf7b0e49294",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "full_name": "نگار رستمی",
   "org_name": "شرکت خدماتی شهرک صنعتی نمونه",
   "core_role": "viewer",
   "budget_role": "viewer",
   "unit_id": null,
   "capabilities": {
    "budget.view": true
   },
   "read_only_support": false
  }
 },
 "profile": {
  "id": "e3b03552-2214-4978-86cc-57c6a108c890",
  "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
  "kind": "estate_service",
  "name": "شرکت خدماتی شهرک و ناحیهٔ صنعتی",
  "fiscal_year_start": 1,
  "calendar": {
   "charge_rate": {
    "day": null,
    "label": "تصویب نرخ هزینه‌های مشترک (حق شارژ)",
    "month": null,
    "authority": "مجمع عمومی شرکت خدماتی",
    "legal_ref": "قانون نحوهٔ واگذاری مالکیت و ادارهٔ امور شهرک‌های صنعتی",
    "year_offset": -1
   }
  },
  "rules": [
   {
    "code": "B01",
    "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
    "scope": "budget",
    "title": "توازن منابع و مصارف نقدی",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B02",
    "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
    "scope": "budget",
    "title": "توازن ردیف‌های غیرنقدی",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B03",
    "expr": "sum(class=capex) / sum(kind=use) >= 0.40",
    "scope": "budget",
    "title": "حداقل سهم عمرانی",
    "enabled": false,
    "severity": "off",
    "legal_ref": "قانون شهرداری، مقررات مالی",
    "threshold": "0.40"
   },
   {
    "code": "B04",
    "expr": "sum(class=opex) <= sustainable_revenue",
    "scope": "budget",
    "title": "جاری از محل درآمد پایدار",
    "enabled": true,
    "severity": "warning",
    "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
    "threshold": null
   },
   {
    "code": "B05",
    "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
    "scope": "budget",
    "title": "فروش دارایی و وام فقط برای عمرانی",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B06",
    "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
    "scope": "budget",
    "title": "سقف سهم حقوق از جاری",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": "0.60"
   },
   {
    "code": "B07",
    "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
    "scope": "budget",
    "title": "سقف خدمت بدهی",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": "0.15"
   },
   {
    "code": "B08",
    "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
    "scope": "budget",
    "title": "پوشش هزینهٔ مشترک با شارژ",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B09",
    "expr": "builtin:continuing_projects_first",
    "scope": "budget",
    "title": "اولویت پروژه‌های ادامه‌دار",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B10",
    "expr": "builtin:project_complete",
    "scope": "budget",
    "title": "پروژهٔ کامل",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B11",
    "expr": "builtin:collection_rate_set",
    "scope": "budget",
    "title": "نرخ وصول وارد شده",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B12",
    "expr": "builtin:optimistic_estimate",
    "scope": "budget",
    "title": "برآورد خوش‌بینانه",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "B13",
    "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
    "scope": "budget",
    "title": "سقف اعتبار پیش‌بینی‌نشده",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": "0.03"
   },
   {
    "code": "E01",
    "expr": "commitment <= available",
    "scope": "execution",
    "title": "تعهد بیش از مانده",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   },
   {
    "code": "E02",
    "expr": "transfer_ytd <= 0.10 * approved",
    "scope": "change",
    "title": "سقف جابه‌جایی بدون تصویب",
    "enabled": true,
    "severity": "warning",
    "legal_ref": null,
    "threshold": "0.10"
   },
   {
    "code": "E03",
    "expr": "delta_uses = delta_sources",
    "scope": "change",
    "title": "متمم بدون منبع",
    "enabled": true,
    "severity": "error",
    "legal_ref": null,
    "threshold": null
   }
  ],
  "assumptions": {
   "insurance": "0.23",
   "contingency": "0.05",
   "bonus_months": "2",
   "asphalt_density": "2.35",
   "inflation_goods": null,
   "salary_increase": null,
   "realism_max_over": "0.15",
   "maintenance_rates": {
    "asphalt": "0.03",
    "building": "0.015",
    "machinery": "0.08",
    "water_sewer": "0.02"
   },
   "design_supervision": "0.06",
   "contract_adjustment": null,
   "contractor_inflation": null,
   "energy_tariff_growth": null,
   "index_adjustment_factor": "0.95",
   "realism_min_realization": "0.80"
  },
  "alert_thresholds": {},
  "approval_body": "مجمع عمومی / هیئت‌مدیرهٔ شرکت خدماتی",
  "settings": {
   "transfer_cap": "0.10",
   "alert_lead_days": 30,
   "closing_entry_deadline": null,
   "closing_deviation_limit": "0.10"
  }
 },
 "chart": [
  {
   "id": "de1415e8-9d75-4834-939a-cec6a19de837",
   "code": "1",
   "parent_code": null,
   "title": "منابع عمومی (درآمدها)",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "7edb4d03-2d05-4af6-9abe-118c06db8168",
   "code": "1.01",
   "parent_code": "1",
   "title": "حق شارژ",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "74ff69bd-bd8e-4739-ab59-9b6370cc0f85",
   "code": "1.01.01",
   "parent_code": "1.01",
   "title": "حق شارژ",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": false,
   "level": 3
  },
  {
   "id": "b5a6b219-fa13-4609-ae9b-bf1bab9e5247",
   "code": "1.01.09",
   "parent_code": "1.01",
   "title": "وصول معوقات شارژ",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": false,
   "level": 3
  },
  {
   "id": "ed9ee016-93b2-45c8-ac55-daced870fa0a",
   "code": "1.02",
   "parent_code": "1",
   "title": "حق عضویت",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "66e9c1b1-9cb8-42e2-8dc3-d7e54afda22d",
   "code": "1.03",
   "parent_code": "1",
   "title": "بهای آب و فاضلاب",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "eff5b40a-736b-4288-96d9-114fc17453a4",
   "code": "1.04",
   "parent_code": "1",
   "title": "بهای پسماند",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "2f19ece9-ed57-4647-b8b1-e709053bed8e",
   "code": "1.05",
   "parent_code": "1",
   "title": "سایر خدمات",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": true,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "f9c459ff-e7c6-4498-8493-636655ed7220",
   "code": "1.06",
   "parent_code": "1",
   "title": "اجاره و درآمد دارایی",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "8da3ab9a-8363-41d3-bff7-1c55a4f52521",
   "code": "1.07",
   "parent_code": "1",
   "title": "کمک شرکت استانی",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "5aef4a4b-c596-4d91-b313-0d0be6239776",
   "code": "2",
   "parent_code": null,
   "title": "واگذاری دارایی‌های سرمایه‌ای",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "f21b007a-dffe-42d4-90db-9bfed803e167",
   "code": "2.01",
   "parent_code": "2",
   "title": "فروش زمین و ساختمان",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "c14e7114-31a8-4167-b327-0f7543356771",
   "code": "2.02",
   "parent_code": "2",
   "title": "فروش ماشین‌آلات و تجهیزات",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "bc796fcb-42f0-48e9-9dd1-1529a9b57131",
   "code": "3",
   "parent_code": null,
   "title": "واگذاری دارایی‌های مالی (وام، اوراق، ماندهٔ سال قبل)",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "14d0aec6-cf5e-48ff-95ee-7efc267f0de8",
   "code": "3.01",
   "parent_code": "3",
   "title": "تسهیلات و وام",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "5b8a3bf8-3fe7-4196-aee1-9bafd78794ae",
   "code": "3.02",
   "parent_code": "3",
   "title": "اوراق مشارکت و صکوک",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "68f1866e-ecd5-45fc-b22c-62de846a00c0",
   "code": "3.03",
   "parent_code": "3",
   "title": "ماندهٔ نقد از سال قبل",
   "tree": "economic",
   "kind": "source",
   "class": null,
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "585e3255-21c9-49a5-9edf-4d6fc3794418",
   "code": "4",
   "parent_code": null,
   "title": "هزینه‌های جاری",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "cf3e23e2-60f5-464b-8904-5af828dee9d5",
   "code": "4.01",
   "parent_code": "4",
   "title": "حقوق و دستمزد",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "969abade-2f6f-48e0-84e8-b80722d26575",
   "code": "4.01.01",
   "parent_code": "4.01",
   "title": "حقوق اداری",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": false,
   "level": 3
  },
  {
   "id": "85ec6a1d-24b0-438a-9508-34cd27940724",
   "code": "4.01.02",
   "parent_code": "4.01",
   "title": "حقوق خدماتی و نگهبانی",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": false,
   "level": 3
  },
  {
   "id": "10ed567c-62dc-4e68-94b0-49d0a7dd64b9",
   "code": "4.02",
   "parent_code": "4",
   "title": "انرژی و آب مصرفی",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "ea50ba7c-61e0-40d5-9d02-64928b4bdf36",
   "code": "4.03",
   "parent_code": "4",
   "title": "نگهداری و تعمیرات",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "37b203c9-0190-45ce-abf0-1756fabc4b98",
   "code": "4.04",
   "parent_code": "4",
   "title": "قراردادهای خدماتی",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "f2cc0246-31dc-472f-aeb4-422ec0abc0d9",
   "code": "4.05",
   "parent_code": "4",
   "title": "اداری و سایر",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "1eb3adbb-be17-4fa5-b368-beda12400944",
   "code": "4.99",
   "parent_code": "4",
   "title": "اعتبار پیش‌بینی‌نشده",
   "tree": "economic",
   "kind": "use",
   "class": "opex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "dd32c655-e2b5-4e9a-9730-c5dc698aa793",
   "code": "5",
   "parent_code": null,
   "title": "تملک دارایی‌های سرمایه‌ای (عمرانی)",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "2ee236f9-a418-4734-908d-7e132f1d4fc0",
   "code": "5.01",
   "parent_code": "5",
   "title": "آسفالت و معابر",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "83a40851-6022-42ec-8f5f-b9aadde98d55",
   "code": "5.02",
   "parent_code": "5",
   "title": "دیوار و حصار",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "b041cce8-34f7-4b8e-9a20-3a59803068b3",
   "code": "5.03",
   "parent_code": "5",
   "title": "شبکهٔ آب، فاضلاب و برق",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "ce73b3b4-5ea2-45ba-a6ad-d3cf7837311b",
   "code": "5.04",
   "parent_code": "5",
   "title": "تصفیه‌خانه",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "78c12b08-e998-4b7d-82a8-b22b0455f25a",
   "code": "5.05",
   "parent_code": "5",
   "title": "ساختمان اداری",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "a0f853a7-f933-4ab6-bb8b-f98f495c24c5",
   "code": "5.06",
   "parent_code": "5",
   "title": "تجهیزات",
   "tree": "economic",
   "kind": "use",
   "class": "capex",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "32a36c66-c62f-4fc1-844d-2fc2f1f50ad5",
   "code": "6",
   "parent_code": null,
   "title": "تملک دارایی‌های مالی (بازپرداخت اصل وام، سپرده)",
   "tree": "economic",
   "kind": "use",
   "class": "financial",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 1
  },
  {
   "id": "520a1955-be86-44b8-9101-91ad3eb804d0",
   "code": "6.01",
   "parent_code": "6",
   "title": "بازپرداخت اصل وام",
   "tree": "economic",
   "kind": "use",
   "class": "financial",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  },
  {
   "id": "4e841180-e54c-4b40-8af2-c33cde094fc9",
   "code": "6.02",
   "parent_code": "6",
   "title": "سپرده و تضمین",
   "tree": "economic",
   "kind": "use",
   "class": "financial",
   "is_sustainable": false,
   "is_cash": true,
   "is_locked": true,
   "level": 2
  }
 ],
 "activities": [
  {
   "id": "017538ff-464f-4986-a1bf-d2edbb2b8b41",
   "program": "خدمات شهرک",
   "title": "نگهداری زیرساخت",
   "owner_unit_id": "6d866618-6598-4850-a586-e1a4a14e9fd0",
   "kpi_name": "کیلومتر معبر نگهداری‌شده",
   "kpi_target": null
  }
 ],
 "members": [
  {
   "id": "d890e3b2-7eb2-4662-b75f-3f1e6c5089c4",
   "user_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
   "role": "finance_manager",
   "display_name": "رضا کریمی",
   "unit_id": null,
   "capabilities": [
    "budget.edit_draft",
    "budget.submit",
    "budget.change_request",
    "budget.record_actual",
    "budget.view",
    "budget.manage",
    "budget.approve_transfer"
   ]
  },
  {
   "id": "36f0a7c1-4585-4f73-9769-d369a5a75ca4",
   "user_id": "85a1fa46-b44a-4829-9206-3abd59cc9aa9",
   "role": "budget_expert",
   "display_name": "سارا نوری",
   "unit_id": null,
   "capabilities": [
    "budget.edit_draft",
    "budget.change_request",
    "budget.record_actual",
    "budget.view"
   ]
  },
  {
   "id": "2cdc73f4-6b8f-429a-a078-d2194487b535",
   "user_id": "d8d95961-a448-42be-a569-d277661d5aa9",
   "role": "council_member",
   "display_name": "دکتر حسین مرادی",
   "unit_id": null,
   "capabilities": [
    "budget.review",
    "budget.approve",
    "budget.view",
    "budget.approve_transfer"
   ]
  },
  {
   "id": "30183aa5-9461-4388-8837-8c35100b1476",
   "user_id": "e946dcb0-9d58-4cbe-bc92-eaf7b0e49294",
   "role": "viewer",
   "display_name": "نگار رستمی",
   "unit_id": null,
   "capabilities": [
    "budget.view"
   ]
  },
  {
   "id": "bc85ee62-08c5-4a46-8978-5673ae3d1cb3",
   "user_id": "6aff3202-7d95-4215-a4fb-29f011be1aac",
   "role": "unit_owner",
   "display_name": "علی صالحی",
   "unit_id": "6d866618-6598-4850-a586-e1a4a14e9fd0",
   "capabilities": [
    "budget.edit_draft",
    "budget.change_request",
    "budget.view"
   ]
  }
 ],
 "departments": [
  {
   "id": "6d866618-6598-4850-a586-e1a4a14e9fd0",
   "name": "واحد فنی",
   "parent_id": null
  },
  {
   "id": "9f2c2da7-0014-405c-8a25-c71329721f38",
   "name": "واحد مالی",
   "parent_id": null
  }
 ],
 "org_users": [
  {
   "id": "93ff2925-8d77-4859-a05a-d47bc4cb8a92",
   "email": "93ff2925@t.ir",
   "full_name": "مریم احمدی",
   "role": "org_admin",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  },
  {
   "id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
   "email": "c0b7b3f7@t.ir",
   "full_name": "رضا کریمی",
   "role": "analyst",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  },
  {
   "id": "85a1fa46-b44a-4829-9206-3abd59cc9aa9",
   "email": "85a1fa46@t.ir",
   "full_name": "سارا نوری",
   "role": "analyst",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  },
  {
   "id": "d8d95961-a448-42be-a569-d277661d5aa9",
   "email": "d8d95961@t.ir",
   "full_name": "دکتر حسین مرادی",
   "role": "viewer",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  },
  {
   "id": "6aff3202-7d95-4215-a4fb-29f011be1aac",
   "email": "6aff3202@t.ir",
   "full_name": "علی صالحی",
   "role": "analyst",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  },
  {
   "id": "e946dcb0-9d58-4cbe-bc92-eaf7b0e49294",
   "email": "e946dcb0@t.ir",
   "full_name": "نگار رستمی",
   "role": "viewer",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "is_active": true
  }
 ],
 "arrears": [
  {
   "id": "90a54f56-ca5e-49cc-a13a-b86760788cdb",
   "chart_code": "1.01.09",
   "origin_year": 1404,
   "amount_open": "30000000000",
   "written_off": "0",
   "expected_collection_pct": "0.400000",
   "subscriber_ref": null,
   "since_period": null
  }
 ],
 "budgets": [
  {
   "id": "35f29100-0806-4178-b551-59122dea35c9",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "fiscal_year": 1406,
   "version_no": 1,
   "title": "بودجهٔ سال ۱۴۰۶",
   "status": "draft",
   "origin": "copy_approved",
   "is_locked": false,
   "base_budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
   "assumptions": {
    "insurance": "0.23",
    "bonus_months": "2",
    "salary_increase": "0.20",
    "contract_adjustment": "0.25",
    "contractor_inflation": "0.35",
    "energy_tariff_growth": "0.30"
   },
   "approved_at": null,
   "approved_by_body": null,
   "approval_ref": null,
   "submitted_at": null,
   "closed_at": null,
   "row_version": 16,
   "review_log": [],
   "last_validation": {
    "at": "2026-10-27T07:29:53.336182+00:00",
    "totals": {
     "total_uses": "261917141817",
     "shared_opex": "167897760000",
     "debt_service": "0",
     "total_sources": "261917141817",
     "sustainable_revenue": "217117141817"
    },
    "results": [
     {
      "code": "B01",
      "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
      "sides": {
       "left": "261917141817.000000",
       "right": "261917141817.000000"
      },
      "title": "توازن منابع و مصارف نقدی",
      "trace": [
       {
        "term": "sum(kind=source, cash=true)",
        "value": "261917141817"
       },
       {
        "term": "sum(kind=use, cash=true)",
        "value": "261917141817"
       }
      ],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B02",
      "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
      "sides": {
       "left": "0.000000",
       "right": "0.000000"
      },
      "title": "توازن ردیف‌های غیرنقدی",
      "trace": [
       {
        "term": "sum(kind=source, cash=false)",
        "value": "0"
       },
       {
        "term": "sum(kind=use, cash=false)",
        "value": "0"
       }
      ],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B04",
      "expr": "sum(class=opex) <= sustainable_revenue",
      "sides": {
       "left": "167897760000.000000",
       "right": "217117141817.000000"
      },
      "title": "جاری از محل درآمد پایدار",
      "trace": [
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       },
       {
        "term": "sustainable_revenue",
        "value": "217117141817"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
      "offenders": []
     },
     {
      "code": "B05",
      "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
      "sides": {
       "left": "0.000000",
       "right": "94019381817.000000"
      },
      "title": "فروش دارایی و وام فقط برای عمرانی",
      "trace": [
       {
        "term": "sum(kind=source, code=2*,3*)",
        "value": "0"
       },
       {
        "term": "sum(class=capex)",
        "value": "94019381817"
       },
       {
        "term": "sum(kind=use, code=6*)",
        "value": "0"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B06",
      "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
      "sides": {
       "left": "0.633706",
       "right": "0.600000"
      },
      "title": "سقف سهم حقوق از جاری",
      "trace": [
       {
        "term": "sum(kind=use, code=4.01*)",
        "value": "106397760000"
       },
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       }
      ],
      "status": "fail",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B07",
      "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
      "sides": {
       "left": "0.000000",
       "right": "0.150000"
      },
      "title": "سقف خدمت بدهی",
      "trace": [
       {
        "term": "debt_service",
        "value": "0"
       },
       {
        "term": "sum(kind=source, code=1*)",
        "value": "261917141817"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B08",
      "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
      "sides": {
       "left": "1.144489",
       "right": "1.000000"
      },
      "title": "پوشش هزینهٔ مشترک با شارژ",
      "trace": [
       {
        "term": "sum(kind=source, code=1.01*)",
        "value": "192157141817"
       },
       {
        "term": "shared_opex",
        "value": "167897760000"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B09",
      "expr": "builtin:continuing_projects_first",
      "sides": {},
      "title": "اولویت پروژه‌های ادامه‌دار",
      "trace": [],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B10",
      "expr": "builtin:project_complete",
      "sides": {},
      "title": "پروژهٔ کامل",
      "trace": [],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B11",
      "expr": "builtin:collection_rate_set",
      "sides": {},
      "title": "نرخ وصول وارد شده",
      "trace": [],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B12",
      "expr": "builtin:optimistic_estimate",
      "sides": {},
      "title": "برآورد خوش‌بینانه",
      "trace": [],
      "status": "fail",
      "severity": "warning",
      "legal_ref": null,
      "offenders": [
       {
        "code": "1.06",
        "line_id": "138de7da-b159-4b7f-9f97-7f387d6c1241",
        "message": "برآورد خوش‌بینانه: نسبت تحقق تاریخی این ردیف پایین است"
       }
      ]
     },
     {
      "code": "B13",
      "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
      "sides": {
       "left": "0.000000",
       "right": "0.030000"
      },
      "title": "سقف اعتبار پیش‌بینی‌نشده",
      "trace": [
       {
        "term": "sum(kind=use, code=4.99*)",
        "value": "0"
       },
       {
        "term": "sum(kind=use)",
        "value": "261917141817"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     }
    ],
    "blocking": [],
    "can_submit": true,
    "balance_gap": "0",
    "row_version": 16
   },
   "created_at": "2026-10-27T07:29:52.848003+00:00"
  },
  {
   "id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "fiscal_year": 1405,
   "version_no": 1,
   "title": "بودجهٔ سال 1405",
   "status": "in_execution",
   "origin": "empty",
   "is_locked": true,
   "base_budget_id": null,
   "assumptions": {
    "insurance": "0.23",
    "bonus_months": "2",
    "salary_increase": "0.20",
    "contract_adjustment": "0.25",
    "contractor_inflation": "0.35",
    "energy_tariff_growth": "0.30"
   },
   "approved_at": "2026-10-27T07:29:50.036663+00:00",
   "approved_by_body": "مجمع عمومی / هیئت‌مدیرهٔ شرکت خدماتی",
   "approval_ref": {
    "date": "1404/12/20",
    "note": "",
    "number": "۱۴۰۴/۱۲۷",
    "file_ref": "مصوبه-مجمع.pdf"
   },
   "submitted_at": "2026-10-27T07:29:49.770130+00:00",
   "closed_at": null,
   "row_version": 45,
   "review_log": [
    {
     "at": "2026-10-27T07:29:49.770146+00:00",
     "by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "action": "submit",
     "by_name": "رضا کریمی",
     "comment": null
    },
    {
     "at": "2026-10-27T07:29:49.901673+00:00",
     "by": "d8d95961-a448-42be-a569-d277661d5aa9",
     "action": "review",
     "by_name": "دکتر حسین مرادی",
     "comment": "در کمیسیون بودجه بررسی شد"
    },
    {
     "at": "2026-10-27T07:29:50.036687+00:00",
     "by": "d8d95961-a448-42be-a569-d277661d5aa9",
     "diffs": [],
     "action": "approve",
     "by_name": "دکتر حسین مرادی",
     "comment": null,
     "approval_ref": {
      "date": "1404/12/20",
      "note": "",
      "number": "۱۴۰۴/۱۲۷",
      "file_ref": "مصوبه-مجمع.pdf"
     }
    },
    {
     "at": "2026-10-27T07:29:50.216663+00:00",
     "by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "action": "execute",
     "by_name": "رضا کریمی",
     "comment": null
    }
   ],
   "last_validation": {
    "at": "2026-10-27T07:29:51.757111+00:00",
    "totals": {
     "total_uses": "584600946081",
     "shared_opex": "167897760000",
     "debt_service": "0",
     "total_sources": "584600946081",
     "sustainable_revenue": "539800946081"
    },
    "results": [
     {
      "code": "B01",
      "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
      "sides": {
       "left": "584600946081.000000",
       "right": "584600946081.000000"
      },
      "title": "توازن منابع و مصارف نقدی",
      "trace": [
       {
        "term": "sum(kind=source, cash=true)",
        "value": "584600946081"
       },
       {
        "term": "sum(kind=use, cash=true)",
        "value": "584600946081"
       }
      ],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B02",
      "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
      "sides": {
       "left": "0.000000",
       "right": "0.000000"
      },
      "title": "توازن ردیف‌های غیرنقدی",
      "trace": [
       {
        "term": "sum(kind=source, cash=false)",
        "value": "0"
       },
       {
        "term": "sum(kind=use, cash=false)",
        "value": "0"
       }
      ],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B04",
      "expr": "sum(class=opex) <= sustainable_revenue",
      "sides": {
       "left": "167897760000.000000",
       "right": "539800946081.000000"
      },
      "title": "جاری از محل درآمد پایدار",
      "trace": [
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       },
       {
        "term": "sustainable_revenue",
        "value": "539800946081"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
      "offenders": []
     },
     {
      "code": "B05",
      "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
      "sides": {
       "left": "0.000000",
       "right": "416703186081.000000"
      },
      "title": "فروش دارایی و وام فقط برای عمرانی",
      "trace": [
       {
        "term": "sum(kind=source, code=2*,3*)",
        "value": "0"
       },
       {
        "term": "sum(class=capex)",
        "value": "416703186081"
       },
       {
        "term": "sum(kind=use, code=6*)",
        "value": "0"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B06",
      "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
      "sides": {
       "left": "0.633706",
       "right": "0.600000"
      },
      "title": "سقف سهم حقوق از جاری",
      "trace": [
       {
        "term": "sum(kind=use, code=4.01*)",
        "value": "106397760000"
       },
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       }
      ],
      "status": "fail",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B07",
      "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
      "sides": {
       "left": "0.000000",
       "right": "0.150000"
      },
      "title": "سقف خدمت بدهی",
      "trace": [
       {
        "term": "debt_service",
        "value": "0"
       },
       {
        "term": "sum(kind=source, code=1*)",
        "value": "584600946081"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B08",
      "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
      "sides": {
       "left": "3.066396",
       "right": "1.000000"
      },
      "title": "پوشش هزینهٔ مشترک با شارژ",
      "trace": [
       {
        "term": "sum(kind=source, code=1.01*)",
        "value": "514840946081"
       },
       {
        "term": "shared_opex",
        "value": "167897760000"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B09",
      "expr": "builtin:continuing_projects_first",
      "sides": {},
      "title": "اولویت پروژه‌های ادامه‌دار",
      "trace": [],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B10",
      "expr": "builtin:project_complete",
      "sides": {},
      "title": "پروژهٔ کامل",
      "trace": [],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B11",
      "expr": "builtin:collection_rate_set",
      "sides": {},
      "title": "نرخ وصول وارد شده",
      "trace": [],
      "status": "pass",
      "severity": "error",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B12",
      "expr": "builtin:optimistic_estimate",
      "sides": {},
      "title": "برآورد خوش‌بینانه",
      "trace": [],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     },
     {
      "code": "B13",
      "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
      "sides": {
       "left": "0.000000",
       "right": "0.030000"
      },
      "title": "سقف اعتبار پیش‌بینی‌نشده",
      "trace": [
       {
        "term": "sum(kind=use, code=4.99*)",
        "value": "0"
       },
       {
        "term": "sum(kind=use)",
        "value": "584600946081"
       }
      ],
      "status": "pass",
      "severity": "warning",
      "legal_ref": null,
      "offenders": []
     }
    ],
    "blocking": [],
    "can_submit": true,
    "balance_gap": "0",
    "row_version": 45
   },
   "created_at": "2026-10-27T07:29:45.952420+00:00"
  }
 ],
 "snapshots": {
  "6678e8c8-39ad-4a3f-963e-d4409cb922f3": {
   "budget": {
    "id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
    "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
    "fiscal_year": 1405,
    "version_no": 1,
    "title": "بودجهٔ سال 1405",
    "status": "in_execution",
    "origin": "empty",
    "is_locked": true,
    "base_budget_id": null,
    "assumptions": {
     "insurance": "0.23",
     "bonus_months": "2",
     "salary_increase": "0.20",
     "contract_adjustment": "0.25",
     "contractor_inflation": "0.35",
     "energy_tariff_growth": "0.30"
    },
    "approved_at": "2026-10-27T07:29:50.036663+00:00",
    "approved_by_body": "مجمع عمومی / هیئت‌مدیرهٔ شرکت خدماتی",
    "approval_ref": {
     "date": "1404/12/20",
     "note": "",
     "number": "۱۴۰۴/۱۲۷",
     "file_ref": "مصوبه-مجمع.pdf"
    },
    "submitted_at": "2026-10-27T07:29:49.770130+00:00",
    "closed_at": null,
    "row_version": 45,
    "review_log": [
     {
      "at": "2026-10-27T07:29:49.770146+00:00",
      "by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
      "action": "submit",
      "by_name": "رضا کریمی",
      "comment": null
     },
     {
      "at": "2026-10-27T07:29:49.901673+00:00",
      "by": "d8d95961-a448-42be-a569-d277661d5aa9",
      "action": "review",
      "by_name": "دکتر حسین مرادی",
      "comment": "در کمیسیون بودجه بررسی شد"
     },
     {
      "at": "2026-10-27T07:29:50.036687+00:00",
      "by": "d8d95961-a448-42be-a569-d277661d5aa9",
      "diffs": [],
      "action": "approve",
      "by_name": "دکتر حسین مرادی",
      "comment": null,
      "approval_ref": {
       "date": "1404/12/20",
       "note": "",
       "number": "۱۴۰۴/۱۲۷",
       "file_ref": "مصوبه-مجمع.pdf"
      }
     },
     {
      "at": "2026-10-27T07:29:50.216663+00:00",
      "by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
      "action": "execute",
      "by_name": "رضا کریمی",
      "comment": null
     }
    ],
    "last_validation": {
     "at": "2026-10-27T07:29:49.766868+00:00",
     "totals": {
      "total_uses": "584600946081",
      "shared_opex": "167897760000",
      "debt_service": "0",
      "total_sources": "584600946081",
      "sustainable_revenue": "539800946081"
     },
     "results": [
      {
       "code": "B01",
       "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
       "sides": {
        "left": "584600946081.000000",
        "right": "584600946081.000000"
       },
       "title": "توازن منابع و مصارف نقدی",
       "trace": [
        {
         "term": "sum(kind=source, cash=true)",
         "value": "584600946081"
        },
        {
         "term": "sum(kind=use, cash=true)",
         "value": "584600946081"
        }
       ],
       "status": "pass",
       "severity": "error",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B02",
       "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
       "sides": {
        "left": "0.000000",
        "right": "0.000000"
       },
       "title": "توازن ردیف‌های غیرنقدی",
       "trace": [
        {
         "term": "sum(kind=source, cash=false)",
         "value": "0"
        },
        {
         "term": "sum(kind=use, cash=false)",
         "value": "0"
        }
       ],
       "status": "pass",
       "severity": "error",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B04",
       "expr": "sum(class=opex) <= sustainable_revenue",
       "sides": {
        "left": "167897760000.000000",
        "right": "539800946081.000000"
       },
       "title": "جاری از محل درآمد پایدار",
       "trace": [
        {
         "term": "sum(class=opex)",
         "value": "167897760000"
        },
        {
         "term": "sustainable_revenue",
         "value": "539800946081"
        }
       ],
       "status": "pass",
       "severity": "warning",
       "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
       "offenders": []
      },
      {
       "code": "B05",
       "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
       "sides": {
        "left": "0.000000",
        "right": "416703186081.000000"
       },
       "title": "فروش دارایی و وام فقط برای عمرانی",
       "trace": [
        {
         "term": "sum(kind=source, code=2*,3*)",
         "value": "0"
        },
        {
         "term": "sum(class=capex)",
         "value": "416703186081"
        },
        {
         "term": "sum(kind=use, code=6*)",
         "value": "0"
        }
       ],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B06",
       "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
       "sides": {
        "left": "0.633706",
        "right": "0.600000"
       },
       "title": "سقف سهم حقوق از جاری",
       "trace": [
        {
         "term": "sum(kind=use, code=4.01*)",
         "value": "106397760000"
        },
        {
         "term": "sum(class=opex)",
         "value": "167897760000"
        }
       ],
       "status": "fail",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B07",
       "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
       "sides": {
        "left": "0.000000",
        "right": "0.150000"
       },
       "title": "سقف خدمت بدهی",
       "trace": [
        {
         "term": "debt_service",
         "value": "0"
        },
        {
         "term": "sum(kind=source, code=1*)",
         "value": "584600946081"
        }
       ],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B08",
       "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
       "sides": {
        "left": "3.066396",
        "right": "1.000000"
       },
       "title": "پوشش هزینهٔ مشترک با شارژ",
       "trace": [
        {
         "term": "sum(kind=source, code=1.01*)",
         "value": "514840946081"
        },
        {
         "term": "shared_opex",
         "value": "167897760000"
        }
       ],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B09",
       "expr": "builtin:continuing_projects_first",
       "sides": {},
       "title": "اولویت پروژه‌های ادامه‌دار",
       "trace": [],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B10",
       "expr": "builtin:project_complete",
       "sides": {},
       "title": "پروژهٔ کامل",
       "trace": [],
       "status": "pass",
       "severity": "error",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B11",
       "expr": "builtin:collection_rate_set",
       "sides": {},
       "title": "نرخ وصول وارد شده",
       "trace": [],
       "status": "pass",
       "severity": "error",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B12",
       "expr": "builtin:optimistic_estimate",
       "sides": {},
       "title": "برآورد خوش‌بینانه",
       "trace": [],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      },
      {
       "code": "B13",
       "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
       "sides": {
        "left": "0.000000",
        "right": "0.030000"
       },
       "title": "سقف اعتبار پیش‌بینی‌نشده",
       "trace": [
        {
         "term": "sum(kind=use, code=4.99*)",
         "value": "0"
        },
        {
         "term": "sum(kind=use)",
         "value": "584600946081"
        }
       ],
       "status": "pass",
       "severity": "warning",
       "legal_ref": null,
       "offenders": []
      }
     ],
     "blocking": [],
     "can_submit": true,
     "balance_gap": "0",
     "row_version": 34
    },
    "created_at": "2026-10-27T07:29:45.952420+00:00",
    "lines": [
     {
      "id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
      "chart_code": "1.01.01",
      "title": "حق شارژ",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "502840946081",
      "amount_approved": "502840946081",
      "amount_current": "502840946081",
      "amount_collectible": "628551182601",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "cost_recovery",
       "params": {
        "classes": [
         {
          "area": 400000,
          "name": "صنعتی",
          "weight": 1,
          "occupancy": "0.85"
         },
         {
          "area": 20000,
          "name": "تجاری",
          "weight": "1.5",
          "occupancy": "0.90"
         },
         {
          "area": 180000,
          "name": "زمین خالی",
          "weight": "0.3",
          "occupancy": 1
         }
        ],
        "current_rate": 100000,
        "collection_rate": "0.80"
       },
       "result": {
        "cash": "502840946081",
        "extra": {
         "by_class": [
          {
           "name": "صنعتی",
           "monthly_now": "40000000000",
           "monthly_proposed": "49766522771"
          },
          {
           "name": "تجاری",
           "monthly_now": "3000000000",
           "monthly_proposed": "3732489208"
          },
          {
           "name": "زمین خالی",
           "monthly_now": "5400000000",
           "monthly_proposed": "6718480574"
          }
         ],
         "current_rate": "100000",
         "proposed_rate": "124416",
         "weighted_area": "421000",
         "rate_change_pct": "0.244163",
         "proposed_rate_exact": "124416.3069281967537608867775138558986540"
        },
        "steps": [
         {
          "label": "هزینهٔ مشترک قابل‌جبران (C)",
          "value": "584600946081",
          "formula": "از بودجه"
         },
         {
          "label": "سایر منابع نقدی (O)",
          "value": "81760000000",
          "formula": "از بودجه"
         },
         {
          "label": "متراژ وزنی فعال",
          "value": "421000",
          "formula": "Σ A·w·u"
         },
         {
          "label": "نرخ پیشنهادی r*",
          "value": "124416.3069281967537608867775138558986540",
          "formula": "(584600946081 − 81760000000) / (12 × 0.80 × 421000.000)"
         },
         {
          "label": "شارژ قابل‌وصول",
          "value": "628551182601.2500000000000000000000000000",
          "formula": "12 × r* × ΣAwu"
         },
         {
          "label": "نقدی بودجه",
          "value": "502840946081",
          "formula": "c × R = 0.80 × R"
         }
        ],
        "method": "cost_recovery",
        "warnings": [],
        "collectible": "628551182601.2500000000000000000000000000",
        "collection_rate": "0.80"
       },
       "computed_at": "2026-10-27T07:29:49.356729+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "c2671b05-e2d4-42f8-914e-1b519180a138",
      "chart_code": "1.01.09",
      "title": "وصول معوقات شارژ",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "12000000000",
      "amount_approved": "12000000000",
      "amount_current": "12000000000",
      "amount_collectible": "12000000000",
      "collection_rate": "1",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "arrears",
       "params": {},
       "result": {
        "cash": "12000000000",
        "extra": {},
        "steps": [
         {
          "label": "وصول معوقات",
          "value": "12000000000",
          "formula": "Σ c_j·D_j"
         },
         {
          "label": "نقدی بودجه",
          "value": "12000000000",
          "formula": "c × R = 1 × R"
         }
        ],
        "method": "arrears",
        "warnings": [],
        "collectible": "12000000000",
        "collection_rate": "1"
       },
       "computed_at": "2026-10-27T07:29:49.206371+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "8962974a-7829-4845-9855-6534603e704c",
      "chart_code": "1.02",
      "title": "حق عضویت",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "5760000000",
      "amount_approved": "5760000000",
      "amount_current": "5760000000",
      "amount_collectible": "7200000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "count_x_fee",
       "params": {
        "fee": 30000000,
        "count": 240
       },
       "result": {
        "cash": "5760000000",
        "extra": {},
        "steps": [
         {
          "label": "تعداد × مبلغ",
          "value": "7200000000",
          "formula": "240 × 30000000"
         },
         {
          "label": "نقدی بودجه",
          "value": "5760000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "count_x_fee",
        "warnings": [],
        "collectible": "7200000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:49.222267+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
      "chart_code": "1.03",
      "title": "بهای آب و فاضلاب",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "19200000000",
      "amount_approved": "19200000000",
      "amount_current": "19200000000",
      "amount_collectible": "24000000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "metered",
       "params": {
        "price": 20000,
        "volume": 1200000
       },
       "result": {
        "cash": "19200000000",
        "extra": {},
        "steps": [
         {
          "label": "جمع قبوض پلکانی",
          "value": "24000000000",
          "formula": "Σ Σ p_i·max(0, min(Q,q_i) − q_{i−1})"
         },
         {
          "label": "نقدی بودجه",
          "value": "19200000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "metered",
        "warnings": [],
        "collectible": "24000000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:49.234545+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
      "chart_code": "1.06",
      "title": "اجاره و درآمد دارایی",
      "kind": "source",
      "class": null,
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "4800000000",
      "amount_approved": "4800000000",
      "amount_current": "4800000000",
      "amount_collectible": "6000000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "growth",
       "params": {
        "growth": 0,
        "actual_prev": 6000000000
       },
       "result": {
        "cash": "4800000000",
        "extra": {
         "realism": {
          "reasons": [],
          "optimistic": false,
          "historical_realization": null
         }
        },
        "steps": [
         {
          "label": "رشد ساده",
          "value": "6000000000",
          "formula": "6000000000 × (1 + 0)"
         },
         {
          "label": "نقدی بودجه",
          "value": "4800000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "growth",
        "warnings": [],
        "collectible": "6000000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:49.247309+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "6b94679e-66a7-4a58-9070-94c4b3272098",
      "chart_code": "1.07",
      "title": "کمک شرکت استانی",
      "kind": "source",
      "class": null,
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "40000000000",
      "amount_approved": "40000000000",
      "amount_current": "40000000000",
      "amount_collectible": "40000000000",
      "collection_rate": "1",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "fixed",
       "params": {
        "amount": 40000000000
       },
       "result": {
        "cash": "40000000000",
        "extra": {},
        "steps": [
         {
          "label": "مبلغ ثابت",
          "value": "40000000000",
          "formula": "ورودی"
         },
         {
          "label": "نقدی بودجه",
          "value": "40000000000",
          "formula": "c × R = 1 × R"
         }
        ],
        "method": "fixed",
        "warnings": [],
        "collectible": "40000000000",
        "collection_rate": "1"
       },
       "computed_at": "2026-10-27T07:29:49.260360+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
      "chart_code": "4.01.01",
      "title": "حقوق اداری",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "42235200000",
      "amount_approved": "42235200000",
      "amount_current": "42235200000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "payroll",
       "params": {
        "groups": [
         {
          "headcount": 6,
          "monthly_salary": 350000000
         }
        ]
       },
       "result": {
        "cash": "42235200000",
        "extra": {},
        "steps": [
         {
          "label": "گروه شغلی",
          "value": "42235200000",
          "formula": "6×(1+0)×350000000×(1+0.20)×[12(1+0.23+0)+2]"
         }
        ],
        "method": "payroll",
        "warnings": [],
        "collectible": "42235200000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.271444+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
      "chart_code": "4.01.02",
      "title": "حقوق خدماتی و نگهبانی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "64162560000",
      "amount_approved": "64162560000",
      "amount_current": "64162560000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "payroll",
       "params": {
        "groups": [
         {
          "overtime": "0.05",
          "headcount": 14,
          "monthly_salary": 220000000
         }
        ]
       },
       "result": {
        "cash": "64162560000",
        "extra": {},
        "steps": [
         {
          "label": "گروه شغلی",
          "value": "64162560000",
          "formula": "14×(1+0)×220000000×(1+0.20)×[12(1+0.23+0.05)+2]"
         }
        ],
        "method": "payroll",
        "warnings": [],
        "collectible": "64162560000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.281770+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
      "chart_code": "4.02",
      "title": "انرژی و آب مصرفی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "11700000000",
      "amount_approved": "11700000000",
      "amount_current": "12600000000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "energy",
       "params": {
        "items": [
         {
          "consumption": 9000000000
         }
        ]
       },
       "result": {
        "cash": "11700000000",
        "extra": {},
        "steps": [
         {
          "label": "حامل",
          "value": "11700000000",
          "formula": "9000000000×1×(1+0.30)"
         }
        ],
        "method": "energy",
        "warnings": [],
        "collectible": "11700000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.290855+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.903185+00:00"
     },
     {
      "id": "275db7f1-feed-44d4-8656-8057523986f2",
      "chart_code": "4.03",
      "title": "نگهداری و تعمیرات",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "22100000000",
      "amount_approved": "22100000000",
      "amount_current": "21200000000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "maintenance",
       "params": {
        "assets": [
         {
          "type": "asphalt",
          "replacement_value": 400000000000
         },
         {
          "type": "water_sewer",
          "replacement_value": 300000000000
         },
         {
          "type": "building",
          "replacement_value": 60000000000
         },
         {
          "type": "machinery",
          "replacement_value": 40000000000
         }
        ]
       },
       "result": {
        "cash": "22100000000",
        "extra": {},
        "steps": [
         {
          "label": "معابر آسفالتی",
          "value": "12000000000",
          "formula": "400000000000×0.03"
         },
         {
          "label": "شبکهٔ آب و فاضلاب",
          "value": "6000000000",
          "formula": "300000000000×0.02"
         },
         {
          "label": "ساختمان",
          "value": "900000000",
          "formula": "60000000000×0.015"
         },
         {
          "label": "ماشین‌آلات",
          "value": "3200000000",
          "formula": "40000000000×0.08"
         }
        ],
        "method": "maintenance",
        "warnings": [],
        "collectible": "22100000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.299302+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.903185+00:00"
     },
     {
      "id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
      "chart_code": "4.04",
      "title": "قراردادهای خدماتی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "22500000000",
      "amount_approved": "22500000000",
      "amount_current": "22500000000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "service_contract",
       "params": {
        "current_amount": 18000000000
       },
       "result": {
        "cash": "22500000000",
        "extra": {},
        "steps": [
         {
          "label": "قرارداد جاری",
          "value": "22500000000",
          "formula": "18000000000×(1+0.25)×12/12"
         },
         {
          "label": "قرارداد جدید",
          "value": "0",
          "formula": "0×12/12"
         }
        ],
        "method": "service_contract",
        "warnings": [],
        "collectible": "22500000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.309109+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
      "chart_code": "4.05",
      "title": "اداری و سایر",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "5200000000",
      "amount_approved": "5200000000",
      "amount_current": "5200000000",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "growth",
       "params": {
        "growth": "0.30",
        "actual_prev": 4000000000
       },
       "result": {
        "cash": "5200000000",
        "extra": {},
        "steps": [
         {
          "label": "رشد",
          "value": "5200000000",
          "formula": "4000000000×(1+0.30)"
         }
        ],
        "method": "growth",
        "warnings": [],
        "collectible": "5200000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.319658+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "8eff4198-b316-4b6c-8080-dd108561561b",
      "chart_code": "5.01",
      "title": "آسفالت و معابر",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "242980130788",
      "amount_approved": "242980130788",
      "amount_current": "242980130788",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "242980130788",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "242980130788",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "242980130788",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.333760+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
      "chart_code": "5.02",
      "title": "دیوار و حصار",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "104079068761",
      "amount_approved": "104079068761",
      "amount_current": "104079068761",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "104079068761",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "104079068761",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "104079068761",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.342898+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     },
     {
      "id": "3c81be76-7081-44b1-a424-a9765bc625e4",
      "chart_code": "5.05",
      "title": "ساختمان اداری",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "69643986532",
      "amount_approved": "69643986532",
      "amount_current": "69643986532",
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": null,
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "69643986532",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "69643986532",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "69643986532",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:49.350863+00:00"
      },
      "updated_at": "2026-10-27T07:29:50.002913+00:00"
     }
    ],
    "totals": {
     "1": "584600946081",
     "1.01": "514840946081",
     "kind:source": "584600946081",
     "1.02": "5760000000",
     "1.03": "19200000000",
     "1.06": "4800000000",
     "1.07": "40000000000",
     "4": "167897760000",
     "4.01": "106397760000",
     "kind:use": "584600946081",
     "class:opex": "167897760000",
     "4.02": "12600000000",
     "4.03": "21200000000",
     "4.04": "22500000000",
     "4.05": "5200000000",
     "5": "416703186081",
     "5.01": "242980130788",
     "class:capex": "416703186081",
     "5.02": "104079068761",
     "5.05": "69643986532"
    }
   },
   "validation": {
    "at": "2026-10-27T07:29:51.757111+00:00",
    "row_version": 45,
    "totals": {
     "total_sources": "584600946081",
     "total_uses": "584600946081",
     "sustainable_revenue": "539800946081",
     "debt_service": "0",
     "shared_opex": "167897760000"
    },
    "results": [
     {
      "code": "B01",
      "title": "توازن منابع و مصارف نقدی",
      "severity": "error",
      "legal_ref": null,
      "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, cash=true)",
        "value": "584600946081"
       },
       {
        "term": "sum(kind=use, cash=true)",
        "value": "584600946081"
       }
      ],
      "sides": {
       "left": "584600946081.000000",
       "right": "584600946081.000000"
      },
      "offenders": []
     },
     {
      "code": "B02",
      "title": "توازن ردیف‌های غیرنقدی",
      "severity": "error",
      "legal_ref": null,
      "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, cash=false)",
        "value": "0"
       },
       {
        "term": "sum(kind=use, cash=false)",
        "value": "0"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.000000"
      },
      "offenders": []
     },
     {
      "code": "B04",
      "title": "جاری از محل درآمد پایدار",
      "severity": "warning",
      "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
      "expr": "sum(class=opex) <= sustainable_revenue",
      "status": "pass",
      "trace": [
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       },
       {
        "term": "sustainable_revenue",
        "value": "539800946081"
       }
      ],
      "sides": {
       "left": "167897760000.000000",
       "right": "539800946081.000000"
      },
      "offenders": []
     },
     {
      "code": "B05",
      "title": "فروش دارایی و وام فقط برای عمرانی",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, code=2*,3*)",
        "value": "0"
       },
       {
        "term": "sum(class=capex)",
        "value": "416703186081"
       },
       {
        "term": "sum(kind=use, code=6*)",
        "value": "0"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "416703186081.000000"
      },
      "offenders": []
     },
     {
      "code": "B06",
      "title": "سقف سهم حقوق از جاری",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
      "status": "fail",
      "trace": [
       {
        "term": "sum(kind=use, code=4.01*)",
        "value": "106397760000"
       },
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       }
      ],
      "sides": {
       "left": "0.633706",
       "right": "0.600000"
      },
      "offenders": []
     },
     {
      "code": "B07",
      "title": "سقف خدمت بدهی",
      "severity": "warning",
      "legal_ref": null,
      "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
      "status": "pass",
      "trace": [
       {
        "term": "debt_service",
        "value": "0"
       },
       {
        "term": "sum(kind=source, code=1*)",
        "value": "584600946081"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.150000"
      },
      "offenders": []
     },
     {
      "code": "B08",
      "title": "پوشش هزینهٔ مشترک با شارژ",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, code=1.01*)",
        "value": "514840946081"
       },
       {
        "term": "shared_opex",
        "value": "167897760000"
       }
      ],
      "sides": {
       "left": "3.066396",
       "right": "1.000000"
      },
      "offenders": []
     },
     {
      "code": "B09",
      "title": "اولویت پروژه‌های ادامه‌دار",
      "severity": "warning",
      "legal_ref": null,
      "expr": "builtin:continuing_projects_first",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B10",
      "title": "پروژهٔ کامل",
      "severity": "error",
      "legal_ref": null,
      "expr": "builtin:project_complete",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B11",
      "title": "نرخ وصول وارد شده",
      "severity": "error",
      "legal_ref": null,
      "expr": "builtin:collection_rate_set",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B12",
      "title": "برآورد خوش‌بینانه",
      "severity": "warning",
      "legal_ref": null,
      "expr": "builtin:optimistic_estimate",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B13",
      "title": "سقف اعتبار پیش‌بینی‌نشده",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=use, code=4.99*)",
        "value": "0"
       },
       {
        "term": "sum(kind=use)",
        "value": "584600946081"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.030000"
      },
      "offenders": []
     }
    ],
    "can_submit": true,
    "blocking": [],
    "balance_gap": "0"
   },
   "projects": [
    {
     "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "title": "روکش آسفالت ۲ کیلومتر",
     "location": {
      "text": "شهرک صنعتی — فاز ۲"
     },
     "pattern": "overlay",
     "inputs": {
      "width": 12,
      "length": 2000,
      "thickness": "0.05",
      "milling_price": "800000",
      "price_per_ton": 60000000
     },
     "start_year": 1405,
     "start_month": 1,
     "duration_months": 12,
     "base_year": 1405,
     "curve": "linear",
     "contingency": null,
     "design": null,
     "site_cost": "0",
     "inflation": null,
     "k0": "209124000000",
     "total_cost": "242980130788",
     "cost_by_year": {
      "1405": "242980130788"
     },
     "boq": [
      {
       "qty": "2820.0000",
       "unit": "تن",
       "price": "60000000",
       "title": "آسفالت",
       "amount": "169200000000"
      },
      {
       "qty": "24000",
       "unit": "مترمربع",
       "price": "800000",
       "title": "تراش",
       "amount": "19200000000"
      }
     ],
     "progress_pct": "0.420000",
     "is_continuing": false,
     "priority": 100,
     "owner_unit_id": null
    },
    {
     "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "title": "دیوار بلوکی ۳ کیلومتر",
     "location": {
      "text": "شهرک صنعتی — فاز ۲"
     },
     "pattern": "wall",
     "inputs": {
      "doors": 4,
      "height": "2.5",
      "length": 3000,
      "door_price": 300000000,
      "price_per_m2": 9000000,
      "footing_price": 4000000
     },
     "start_year": 1405,
     "start_month": 1,
     "duration_months": 12,
     "base_year": 1405,
     "curve": "linear",
     "contingency": null,
     "design": null,
     "site_cost": "0",
     "inflation": null,
     "k0": "89577000000",
     "total_cost": "104079068761",
     "cost_by_year": {
      "1405": "104079068761"
     },
     "boq": [
      {
       "qty": "7500.0",
       "unit": "مترمربع",
       "price": "9000000",
       "title": "دیوار (بلوکی)",
       "amount": "67500000000"
      },
      {
       "qty": "3000",
       "unit": "متر",
       "price": "4000000",
       "title": "پی",
       "amount": "12000000000"
      },
      {
       "qty": "4",
       "unit": "عدد",
       "price": "300000000",
       "title": "درب",
       "amount": "1200000000"
      }
     ],
     "progress_pct": "0.180000",
     "is_continuing": false,
     "priority": 100,
     "owner_unit_id": null
    },
    {
     "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "title": "ساختمان اداری ۶۰۰ مترمربع",
     "location": {
      "text": "شهرک صنعتی — فاز ۲"
     },
     "pattern": "building",
     "inputs": {
      "area": 600,
      "price_per_m2": 180000000
     },
     "start_year": 1405,
     "start_month": 1,
     "duration_months": 24,
     "base_year": 1405,
     "curve": "linear",
     "contingency": null,
     "design": null,
     "site_cost": "0",
     "inflation": null,
     "k0": "119880000000",
     "total_cost": "163663368349",
     "cost_by_year": {
      "1405": "69643986532",
      "1406": "94019381817"
     },
     "boq": [
      {
       "qty": "600",
       "unit": "مترمربع",
       "price": "180000000",
       "title": "ساختمان ()",
       "amount": "108000000000"
      }
     ],
     "progress_pct": "0.300000",
     "is_continuing": false,
     "priority": 100,
     "owner_unit_id": null
    }
   ],
   "changes": [
    {
     "id": "5f738ed6-8635-4d47-bc7a-9a5495119494",
     "budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
     "number": 1,
     "kind": "transfer",
     "status": "approved",
     "reason": "افزایش مصرف برق ایستگاه پمپاژ",
     "approval_ref": null,
     "needs_body_approval": false,
     "created_by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "decided_by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "decided_at": "2026-10-27T07:29:50.956223+00:00",
     "created_at": "2026-10-27T07:29:50.679072+00:00",
     "checks": [
      {
       "code": "SUM0",
       "title": "جمع دلتاها = صفر",
       "detail": "Δمنابع=0 Δمصارف=0",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "E02",
       "title": "سقف جابه‌جایی بدون تصویب",
       "detail": "",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "NOTE",
       "title": "نظر تأییدکننده",
       "detail": "تأیید مدیر مالی"
      }
     ],
     "items": [
      {
       "id": "90ea0479-81e6-4423-a382-73f7e68b9ffb",
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "new_chart_code": null,
       "new_title": null,
       "delta": "-900000000"
      },
      {
       "id": "30af9100-81c0-497e-be52-903edfe3c663",
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "new_chart_code": null,
       "new_title": null,
       "delta": "900000000"
      }
     ]
    },
    {
     "id": "b35b31f1-ad03-4205-be28-d8bb93054482",
     "budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
     "number": 2,
     "kind": "supplement",
     "status": "pending",
     "reason": "کمک تازهٔ شرکت استانی برای تصفیه‌خانه",
     "approval_ref": null,
     "needs_body_approval": true,
     "created_by": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "decided_by": null,
     "decided_at": null,
     "created_at": "2026-10-27T07:29:51.111799+00:00",
     "checks": [
      {
       "code": "E03",
       "title": "متمم بدون منبع",
       "detail": "Δمصارف=15000000000 Δمنابع=15000000000",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "B01",
       "sides": {
        "left": "599600946081.000000",
        "right": "599600946081.000000"
       },
       "title": "توازن منابع و مصارف نقدی",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "B02",
       "sides": {
        "left": "0.000000",
        "right": "0.000000"
       },
       "title": "توازن ردیف‌های غیرنقدی",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "B04",
       "sides": {
        "left": "167897760000.000000",
        "right": "539800946081.000000"
       },
       "title": "جاری از محل درآمد پایدار",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B05",
       "sides": {
        "left": "0.000000",
        "right": "431703186081.000000"
       },
       "title": "فروش دارایی و وام فقط برای عمرانی",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B06",
       "sides": {
        "left": "0.633706",
        "right": "0.600000"
       },
       "title": "سقف سهم حقوق از جاری",
       "status": "fail",
       "severity": "warning"
      },
      {
       "code": "B07",
       "sides": {
        "left": "0.000000",
        "right": "0.150000"
       },
       "title": "سقف خدمت بدهی",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B08",
       "sides": {
        "left": "3.066396",
        "right": "1.000000"
       },
       "title": "پوشش هزینهٔ مشترک با شارژ",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B09",
       "sides": {},
       "title": "اولویت پروژه‌های ادامه‌دار",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B10",
       "sides": {},
       "title": "پروژهٔ کامل",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "B11",
       "sides": {},
       "title": "نرخ وصول وارد شده",
       "status": "pass",
       "severity": "error"
      },
      {
       "code": "B12",
       "sides": {},
       "title": "برآورد خوش‌بینانه",
       "status": "pass",
       "severity": "warning"
      },
      {
       "code": "B13",
       "sides": {
        "left": "0.000000",
        "right": "0.030000"
       },
       "title": "سقف اعتبار پیش‌بینی‌نشده",
       "status": "pass",
       "severity": "warning"
      }
     ],
     "items": [
      {
       "id": "8cc01d8b-39e2-4247-ba7c-cb7b379ba195",
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "new_chart_code": null,
       "new_title": null,
       "delta": "15000000000"
      },
      {
       "id": "3467a264-bd8b-4ebe-8e10-1b594d3634fa",
       "line_id": null,
       "new_chart_code": "5.04",
       "new_title": "بهسازی تصفیه‌خانه",
       "delta": "15000000000"
      }
     ]
    }
   ],
   "history": [
    {
     "at": "2026-10-27T07:29:51.613637+00:00",
     "entity": "project",
     "entity_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
     "action": "progress",
     "field": "progress_pct",
     "old": "0",
     "new": "0.30",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:51.490155+00:00",
     "entity": "project",
     "entity_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
     "action": "progress",
     "field": "progress_pct",
     "old": "0",
     "new": "0.18",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:51.360009+00:00",
     "entity": "project",
     "entity_id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
     "action": "progress",
     "field": "progress_pct",
     "old": "0",
     "new": "0.42",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:51.111799+00:00",
     "entity": "change",
     "entity_id": "None",
     "action": "create",
     "field": "kind",
     "old": null,
     "new": "supplement",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:50.903185+00:00",
     "entity": "line",
     "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "action": "change_transfer",
     "field": "amount_current",
     "old": "22100000000",
     "new": "21200000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:50.903185+00:00",
     "entity": "line",
     "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "action": "change_transfer",
     "field": "amount_current",
     "old": "11700000000",
     "new": "12600000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:50.679072+00:00",
     "entity": "change",
     "entity_id": "None",
     "action": "create",
     "field": "kind",
     "old": null,
     "new": "transfer",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:50.358088+00:00",
     "entity": "actual",
     "entity_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
     "action": "import_api",
     "field": "rows",
     "old": null,
     "new": "105",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:50.002913+00:00",
     "entity": "budget",
     "entity_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
     "action": "approve",
     "field": "status",
     "old": "in_review",
     "new": "approved",
     "actor_id": "d8d95961-a448-42be-a569-d277661d5aa9",
     "actor_name": "دکتر حسین مرادی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "4800000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "8962974a-7829-4845-9855-6534603e704c",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "5760000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "12000000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "19200000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "502840946081",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "5200000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "22500000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "22100000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "11700000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "64162560000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "42235200000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:49.162123+00:00",
     "entity": "line",
     "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "40000000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.947714+00:00",
     "entity": "driver",
     "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'cost_recovery', 'params': {'classes': [{'name': 'صنعتی', 'area': 400000, 'weight': 1, 'occupancy': '0.85'}, {'name': 'تجاری', 'area': 20000, 'weight': '1.5', 'occupancy': '0.90'}, {'name': 'زمین خالی', 'area': 180000, 'weight': '0.3', 'occupancy': 1}], 'collection_rate': '0.80', 'current_rate': 100000}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.947714+00:00",
     "entity": "line",
     "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.01.01",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.947714+00:00",
     "entity": "line",
     "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.765842+00:00",
     "entity": "line",
     "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.765842+00:00",
     "entity": "line",
     "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.01.09",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.765842+00:00",
     "entity": "driver",
     "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'arrears', 'params': {}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.548471+00:00",
     "entity": "line",
     "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.07",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.548471+00:00",
     "entity": "line",
     "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.548471+00:00",
     "entity": "driver",
     "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'fixed', 'params': {'amount': 40000000000}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.353868+00:00",
     "entity": "line",
     "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.06",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.353868+00:00",
     "entity": "line",
     "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.353868+00:00",
     "entity": "driver",
     "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'growth', 'params': {'actual_prev': 6000000000, 'growth': 0}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.209072+00:00",
     "entity": "driver",
     "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'metered', 'params': {'volume': 1200000, 'price': 20000}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.209072+00:00",
     "entity": "line",
     "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.03",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.209072+00:00",
     "entity": "line",
     "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.029651+00:00",
     "entity": "line",
     "entity_id": "8962974a-7829-4845-9855-6534603e704c",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "1.02",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.029651+00:00",
     "entity": "driver",
     "entity_id": "8962974a-7829-4845-9855-6534603e704c",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'count_x_fee', 'params': {'count': 240, 'fee': 30000000}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:48.029651+00:00",
     "entity": "line",
     "entity_id": "8962974a-7829-4845-9855-6534603e704c",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.909464+00:00",
     "entity": "project",
     "entity_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
     "action": "save",
     "field": "total_cost",
     "old": null,
     "new": "163663368349",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.909464+00:00",
     "entity": "line",
     "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "69643986532",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.909464+00:00",
     "entity": "driver",
     "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'projects', 'params': {}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.759274+00:00",
     "entity": "driver",
     "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'projects', 'params': {}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.759274+00:00",
     "entity": "project",
     "entity_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
     "action": "save",
     "field": "total_cost",
     "old": null,
     "new": "104079068761",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.759274+00:00",
     "entity": "line",
     "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "104079068761",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.579042+00:00",
     "entity": "line",
     "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "action": "compute",
     "field": "amount_proposed",
     "old": "0",
     "new": "242980130788",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.579042+00:00",
     "entity": "project",
     "entity_id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
     "action": "save",
     "field": "total_cost",
     "old": null,
     "new": "242980130788",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.579042+00:00",
     "entity": "driver",
     "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'projects', 'params': {}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.409004+00:00",
     "entity": "line",
     "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.409004+00:00",
     "entity": "line",
     "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "5.05",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.247953+00:00",
     "entity": "line",
     "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.247953+00:00",
     "entity": "line",
     "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "5.02",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.084782+00:00",
     "entity": "line",
     "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:47.084782+00:00",
     "entity": "line",
     "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "5.01",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.958873+00:00",
     "entity": "line",
     "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "4.05",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.958873+00:00",
     "entity": "line",
     "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.958873+00:00",
     "entity": "driver",
     "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'growth', 'params': {'actual_prev': 4000000000, 'growth': '0.30'}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.811255+00:00",
     "entity": "line",
     "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "action": "create",
     "field": "chart_code",
     "old": null,
     "new": "4.04",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.811255+00:00",
     "entity": "line",
     "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "action": "create",
     "field": "amount_proposed",
     "old": null,
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:46.811255+00:00",
     "entity": "driver",
     "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "action": "set",
     "field": "driver",
     "old": null,
     "new": "{'method': 'service_contract', 'params': {'current_amount': 18000000000}}",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    }
   ],
   "monitor": {
    "1": {
     "month": 1,
     "period": "1405-01",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.839506",
      "uses_absorption": "0.061187",
      "forecast_balance": "9829231693"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "48716745506",
       "A": "40897994413",
       "F": "569615006483"
      },
      "use": {
       "B": "584600946081",
       "E": "48716745506",
       "A": "35769699616",
       "F": "559785774790"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "41903412173",
       "actual_to_date": "35299434414",
       "open_commitment": "0",
       "available": "467541511667",
       "forecast": "490183322042",
       "realization": "0.842400",
       "absorption": "0.070200",
       "deviation": "-6603977759"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "1000000000",
       "actual_to_date": "540000000",
       "open_commitment": "0",
       "available": "11460000000",
       "forecast": "11118333333",
       "realization": "0.540000",
       "absorption": "0.045000",
       "deviation": "-460000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "480000000",
       "actual_to_date": "437759999",
       "open_commitment": "0",
       "available": "5322240001",
       "forecast": "5679039998",
       "realization": "0.912000",
       "absorption": "0.076000",
       "deviation": "-42240001"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "1600000000",
       "actual_to_date": "1075200000",
       "open_commitment": "0",
       "available": "18124800000",
       "forecast": "18194133333",
       "realization": "0.672000",
       "absorption": "0.056000",
       "deviation": "-524800000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "400000000",
       "actual_to_date": "345600000",
       "open_commitment": "0",
       "available": "4454400000",
       "forecast": "4695733333",
       "realization": "0.864000",
       "absorption": "0.072000",
       "deviation": "-54400000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "3333333333",
       "actual_to_date": "3200000000",
       "open_commitment": "0",
       "available": "36800000000",
       "forecast": "39744444444",
       "realization": "0.960000",
       "absorption": "0.080000",
       "deviation": "-133333333"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "3519600000",
       "actual_to_date": "3801168000",
       "open_commitment": "380116800",
       "available": "38053915200",
       "forecast": "42774872000",
       "realization": "1.080000",
       "absorption": "0.090000",
       "deviation": "281568000"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "5346880000",
       "actual_to_date": "5890123008",
       "open_commitment": "589012300",
       "available": "57683424692",
       "forecast": "65203775765",
       "realization": "1.101600",
       "absorption": "0.091800",
       "deviation": "543243008"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "1050000000",
       "actual_to_date": "1170000000",
       "open_commitment": "117000000",
       "available": "11313000000",
       "forecast": "12830000000",
       "realization": "1.114286",
       "absorption": "0.092857",
       "deviation": "120000000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "1766666667",
       "actual_to_date": "1060800000",
       "open_commitment": "106080000",
       "available": "20033120000",
       "forecast": "19847088889",
       "realization": "0.600453",
       "absorption": "0.050038",
       "deviation": "-705866667"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "1875000000",
       "actual_to_date": "1800000000",
       "open_commitment": "180000000",
       "available": "20520000000",
       "forecast": "22356250000",
       "realization": "0.960000",
       "absorption": "0.080000",
       "deviation": "-75000000"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "433333333",
       "actual_to_date": "374400000",
       "open_commitment": "37440000",
       "available": "4788160000",
       "forecast": "5087044444",
       "realization": "0.864000",
       "absorption": "0.072000",
       "deviation": "-58933333"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "20248344232",
       "actual_to_date": "13606887324",
       "open_commitment": "1360688732",
       "available": "228012554732",
       "forecast": "230250671714",
       "realization": "0.672000",
       "absorption": "0.056000",
       "deviation": "-6641456908"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "8673255730",
       "actual_to_date": "3330530200",
       "open_commitment": "333053020",
       "available": "100415485541",
       "forecast": "93838844828",
       "realization": "0.384000",
       "absorption": "0.032000",
       "deviation": "-5342725530"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "5803665544",
       "actual_to_date": "4735791084",
       "open_commitment": "473579108",
       "available": "64434616340",
       "forecast": "67597227150",
       "realization": "0.816000",
       "absorption": "0.068000",
       "deviation": "-1067874460"
      }
     ],
     "top_deviations": [
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "20248344232",
       "actual_to_date": "13606887324",
       "open_commitment": "1360688732",
       "available": "228012554732",
       "forecast": "230250671714",
       "realization": "0.672000",
       "absorption": "0.056000",
       "deviation": "-6641456908"
      },
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "41903412173",
       "actual_to_date": "35299434414",
       "open_commitment": "0",
       "available": "467541511667",
       "forecast": "490183322042",
       "realization": "0.842400",
       "absorption": "0.070200",
       "deviation": "-6603977759"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "8673255730",
       "actual_to_date": "3330530200",
       "open_commitment": "333053020",
       "available": "100415485541",
       "forecast": "93838844828",
       "realization": "0.384000",
       "absorption": "0.032000",
       "deviation": "-5342725530"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "5803665544",
       "actual_to_date": "4735791084",
       "open_commitment": "473579108",
       "available": "64434616340",
       "forecast": "67597227150",
       "realization": "0.816000",
       "absorption": "0.068000",
       "deviation": "-1067874460"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "1766666667",
       "actual_to_date": "1060800000",
       "open_commitment": "106080000",
       "available": "20033120000",
       "forecast": "19847088889",
       "realization": "0.600453",
       "absorption": "0.050038",
       "deviation": "-705866667"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "20248344232",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "5.040000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "8673255730",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "2.160000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "5803665544",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "3.600000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "2": {
     "month": 2,
     "period": "1405-02",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.802962",
      "uses_absorption": "0.124248",
      "forecast_balance": "10265908174"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "97433491014",
       "A": "78235376114",
       "F": "549404402098"
      },
      "use": {
       "B": "584600946081",
       "E": "97433491014",
       "A": "72635789837",
       "F": "539138493924"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "83806824347",
       "actual_to_date": "66676709449",
       "open_commitment": "0",
       "available": "436164236632",
       "forecast": "471435735435",
       "realization": "0.795600",
       "absorption": "0.132600",
       "deviation": "-17130114898"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "2000000000",
       "actual_to_date": "1020000000",
       "open_commitment": "0",
       "available": "10980000000",
       "forecast": "10203333333",
       "realization": "0.510000",
       "absorption": "0.085000",
       "deviation": "-980000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "960000000",
       "actual_to_date": "911999999",
       "open_commitment": "0",
       "available": "4848000001",
       "forecast": "5671999998",
       "realization": "0.950000",
       "absorption": "0.158333",
       "deviation": "-48000001"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "3200000000",
       "actual_to_date": "2240000000",
       "open_commitment": "0",
       "available": "16960000000",
       "forecast": "17440000000",
       "realization": "0.700000",
       "absorption": "0.116667",
       "deviation": "-960000000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "800000000",
       "actual_to_date": "720000000",
       "open_commitment": "0",
       "available": "4080000000",
       "forecast": "4653333333",
       "realization": "0.900000",
       "absorption": "0.150000",
       "deviation": "-80000000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "6666666667",
       "actual_to_date": "6666666666",
       "open_commitment": "0",
       "available": "33333333334",
       "forecast": "39999999999",
       "realization": "1",
       "absorption": "0.166667",
       "deviation": "-1"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "7039200000",
       "actual_to_date": "7179984000",
       "open_commitment": "717998400",
       "available": "34337217600",
       "forecast": "42493304000",
       "realization": "1.020000",
       "absorption": "0.170000",
       "deviation": "140784000"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "10693760000",
       "actual_to_date": "11125787904",
       "open_commitment": "1112578789",
       "available": "51924193307",
       "forecast": "64954611157",
       "realization": "1.040400",
       "absorption": "0.173400",
       "deviation": "432027904"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "2100000000",
       "actual_to_date": "2437500000",
       "open_commitment": "243750000",
       "available": "9918750000",
       "forecast": "13218750000",
       "realization": "1.160714",
       "absorption": "0.193452",
       "deviation": "337500000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "3533333333",
       "actual_to_date": "2210000000",
       "open_commitment": "221000000",
       "available": "18769000000",
       "forecast": "18773888889",
       "realization": "0.625472",
       "absorption": "0.104245",
       "deviation": "-1323333333"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "3750000000",
       "actual_to_date": "3750000000",
       "open_commitment": "375000000",
       "available": "18375000000",
       "forecast": "22500000000",
       "realization": "1",
       "absorption": "0.166667",
       "deviation": "0"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "866666667",
       "actual_to_date": "780000000",
       "open_commitment": "78000000",
       "available": "4342000000",
       "forecast": "5041111111",
       "realization": "0.900000",
       "absorption": "0.150000",
       "deviation": "-86666667"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "40496688465",
       "actual_to_date": "28347681925",
       "open_commitment": "2834768192",
       "available": "211797680671",
       "forecast": "220706952132",
       "realization": "0.700000",
       "absorption": "0.116667",
       "deviation": "-12149006540"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "17346511460",
       "actual_to_date": "6938604583",
       "open_commitment": "693860458",
       "available": "96446603720",
       "forecast": "84997906153",
       "realization": "0.400000",
       "absorption": "0.066667",
       "deviation": "-10407906877"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "11607331089",
       "actual_to_date": "9866231425",
       "open_commitment": "986623142",
       "available": "58791131965",
       "forecast": "66451970482",
       "realization": "0.850000",
       "absorption": "0.141667",
       "deviation": "-1741099664"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "83806824347",
       "actual_to_date": "66676709449",
       "open_commitment": "0",
       "available": "436164236632",
       "forecast": "471435735435",
       "realization": "0.795600",
       "absorption": "0.132600",
       "deviation": "-17130114898"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "40496688465",
       "actual_to_date": "28347681925",
       "open_commitment": "2834768192",
       "available": "211797680671",
       "forecast": "220706952132",
       "realization": "0.700000",
       "absorption": "0.116667",
       "deviation": "-12149006540"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "17346511460",
       "actual_to_date": "6938604583",
       "open_commitment": "693860458",
       "available": "96446603720",
       "forecast": "84997906153",
       "realization": "0.400000",
       "absorption": "0.066667",
       "deviation": "-10407906877"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "11607331089",
       "actual_to_date": "9866231425",
       "open_commitment": "986623142",
       "available": "58791131965",
       "forecast": "66451970482",
       "realization": "0.850000",
       "absorption": "0.141667",
       "deviation": "-1741099664"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "3533333333",
       "actual_to_date": "2210000000",
       "open_commitment": "221000000",
       "available": "18769000000",
       "forecast": "18773888889",
       "realization": "0.625472",
       "absorption": "0.104245",
       "deviation": "-1323333333"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "40496688465",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "2.520000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "17346511460",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "1.080000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "11607331089",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "1.800000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "3": {
     "month": 3,
     "period": "1405-03",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.804619",
      "uses_absorption": "0.182962",
      "forecast_balance": "18611702106"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "146150236520",
       "A": "117595210735",
       "F": "534629650957"
      },
      "use": {
       "B": "584600946081",
       "E": "146150236520",
       "A": "106959952389",
       "F": "516017948851"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "125710236520",
       "actual_to_date": "100668757404",
       "open_commitment": "0",
       "available": "402172188677",
       "forecast": "459018357628",
       "realization": "0.800800",
       "absorption": "0.200200",
       "deviation": "-25041479116"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "3000000000",
       "actual_to_date": "1540000000",
       "open_commitment": "0",
       "available": "10460000000",
       "forecast": "9445000000",
       "realization": "0.513333",
       "absorption": "0.128333",
       "deviation": "-1460000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "1440000000",
       "actual_to_date": "1331519999",
       "open_commitment": "0",
       "available": "4428480001",
       "forecast": "5570159998",
       "realization": "0.924667",
       "absorption": "0.231167",
       "deviation": "-108480001"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "4800000000",
       "actual_to_date": "3270400000",
       "open_commitment": "0",
       "available": "15929600000",
       "forecast": "16523200000",
       "realization": "0.681333",
       "absorption": "0.170333",
       "deviation": "-1529600000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "1200000000",
       "actual_to_date": "1051200000",
       "open_commitment": "0",
       "available": "3748800000",
       "forecast": "4539600000",
       "realization": "0.876000",
       "absorption": "0.219000",
       "deviation": "-148800000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "10000000000",
       "actual_to_date": "9733333332",
       "open_commitment": "0",
       "available": "30266666668",
       "forecast": "39533333331",
       "realization": "0.973333",
       "absorption": "0.243333",
       "deviation": "-266666668"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "10558800000",
       "actual_to_date": "10840368000",
       "open_commitment": "1084036800",
       "available": "30310795200",
       "forecast": "42727944000",
       "realization": "1.026667",
       "absorption": "0.256667",
       "deviation": "281568000"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "16040640000",
       "actual_to_date": "16797758208",
       "open_commitment": "1679775819",
       "available": "45685025973",
       "forecast": "65487516864",
       "realization": "1.047200",
       "absorption": "0.261800",
       "deviation": "757118208"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "3150000000",
       "actual_to_date": "3558750000",
       "open_commitment": "355875000",
       "available": "8685375000",
       "forecast": "13315312500",
       "realization": "1.129762",
       "absorption": "0.282440",
       "deviation": "408750000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "5300000000",
       "actual_to_date": "3226600000",
       "open_commitment": "322660000",
       "available": "17650740000",
       "forecast": "17571550000",
       "realization": "0.608792",
       "absorption": "0.152198",
       "deviation": "-2073400000"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "5625000000",
       "actual_to_date": "5475000000",
       "open_commitment": "547500000",
       "available": "16477500000",
       "forecast": "22237500000",
       "realization": "0.973333",
       "absorption": "0.243333",
       "deviation": "-150000000"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "1300000000",
       "actual_to_date": "1138800000",
       "open_commitment": "113880000",
       "available": "3947320000",
       "forecast": "4917900000",
       "realization": "0.876000",
       "absorption": "0.219000",
       "deviation": "-161200000"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "60745032697",
       "actual_to_date": "41387615610",
       "open_commitment": "4138761560",
       "available": "197453753618",
       "forecast": "209104650886",
       "realization": "0.681333",
       "absorption": "0.170333",
       "deviation": "-19357417087"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "26019767190",
       "actual_to_date": "10130362691",
       "open_commitment": "1013036268",
       "available": "92935669802",
       "forecast": "76272610887",
       "realization": "0.389333",
       "absorption": "0.097333",
       "deviation": "-15889404499"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "17410996633",
       "actual_to_date": "14404697880",
       "open_commitment": "1440469787",
       "available": "53798818865",
       "forecast": "64382963714",
       "realization": "0.827333",
       "absorption": "0.206833",
       "deviation": "-3006298753"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "125710236520",
       "actual_to_date": "100668757404",
       "open_commitment": "0",
       "available": "402172188677",
       "forecast": "459018357628",
       "realization": "0.800800",
       "absorption": "0.200200",
       "deviation": "-25041479116"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "60745032697",
       "actual_to_date": "41387615610",
       "open_commitment": "4138761560",
       "available": "197453753618",
       "forecast": "209104650886",
       "realization": "0.681333",
       "absorption": "0.170333",
       "deviation": "-19357417087"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "26019767190",
       "actual_to_date": "10130362691",
       "open_commitment": "1013036268",
       "available": "92935669802",
       "forecast": "76272610887",
       "realization": "0.389333",
       "absorption": "0.097333",
       "deviation": "-15889404499"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "17410996633",
       "actual_to_date": "14404697880",
       "open_commitment": "1440469787",
       "available": "53798818865",
       "forecast": "64382963714",
       "realization": "0.827333",
       "absorption": "0.206833",
       "deviation": "-3006298753"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "5300000000",
       "actual_to_date": "3226600000",
       "open_commitment": "322660000",
       "available": "17650740000",
       "forecast": "17571550000",
       "realization": "0.608792",
       "absorption": "0.152198",
       "deviation": "-2073400000"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "60745032697",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "1.680000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "26019767190",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "0.720000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "17410996633",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "1.200000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": "39359834621",
       "expected_use": "48716745507",
       "actual_use": "34324162552"
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "4": {
     "month": 4,
     "period": "1405-04",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.787175",
      "uses_absorption": "0.243552",
      "forecast_balance": "18356545160"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "194866982027",
       "A": "153394432643",
       "F": "515480030441"
      },
      "use": {
       "B": "584600946081",
       "E": "194866982026",
       "A": "142380505547",
       "F": "497123485281"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "167613648694",
       "actual_to_date": "130738645979",
       "open_commitment": "0",
       "available": "372102300102",
       "forecast": "441382608223",
       "realization": "0.780000",
       "absorption": "0.260000",
       "deviation": "-36875002715"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "4000000000",
       "actual_to_date": "2000000000",
       "open_commitment": "0",
       "available": "10000000000",
       "forecast": "8666666667",
       "realization": "0.500000",
       "absorption": "0.166667",
       "deviation": "-2000000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "1920000000",
       "actual_to_date": "1787519999",
       "open_commitment": "0",
       "available": "3972480001",
       "forecast": "5539199998",
       "realization": "0.931000",
       "absorption": "0.310333",
       "deviation": "-132480001"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "6400000000",
       "actual_to_date": "4390400000",
       "open_commitment": "0",
       "available": "14809600000",
       "forecast": "15850666667",
       "realization": "0.686000",
       "absorption": "0.228667",
       "deviation": "-2009600000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "1600000000",
       "actual_to_date": "1411200000",
       "open_commitment": "0",
       "available": "3388800000",
       "forecast": "4485333333",
       "realization": "0.882000",
       "absorption": "0.294000",
       "deviation": "-188800000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "13333333333",
       "actual_to_date": "13066666665",
       "open_commitment": "0",
       "available": "26933333335",
       "forecast": "39555555553",
       "realization": "0.980000",
       "absorption": "0.326667",
       "deviation": "-266666668"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "14078400000",
       "actual_to_date": "14078400000",
       "open_commitment": "1407840000",
       "available": "26748960000",
       "forecast": "42235200000",
       "realization": "1",
       "absorption": "0.333333",
       "deviation": "0"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "21387520000",
       "actual_to_date": "21815270400",
       "open_commitment": "2181527038",
       "available": "40165762562",
       "forecast": "64875477333",
       "realization": "1.020000",
       "absorption": "0.340000",
       "deviation": "427750400"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "4200000000",
       "actual_to_date": "4777500000",
       "open_commitment": "477750000",
       "available": "7344750000",
       "forecast": "13562500000",
       "realization": "1.137500",
       "absorption": "0.379167",
       "deviation": "577500000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "7066666667",
       "actual_to_date": "4331600000",
       "open_commitment": "433160000",
       "available": "16435240000",
       "forecast": "16641555556",
       "realization": "0.612962",
       "absorption": "0.204321",
       "deviation": "-2735066667"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "7500000000",
       "actual_to_date": "7350000000",
       "open_commitment": "735000000",
       "available": "14415000000",
       "forecast": "22250000000",
       "realization": "0.980000",
       "absorption": "0.326667",
       "deviation": "-150000000"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "1733333333",
       "actual_to_date": "1528800000",
       "open_commitment": "152880000",
       "available": "3518320000",
       "forecast": "4859111111",
       "realization": "0.882000",
       "absorption": "0.294000",
       "deviation": "-204533333"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "80993376929",
       "actual_to_date": "55561456572",
       "open_commitment": "5556145656",
       "available": "181862528560",
       "forecast": "200593596859",
       "realization": "0.686000",
       "absorption": "0.228667",
       "deviation": "-25431920357"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "34693022920",
       "actual_to_date": "13599664983",
       "open_commitment": "1359966497",
       "available": "89119437281",
       "forecast": "68923472199",
       "realization": "0.392000",
       "absorption": "0.130667",
       "deviation": "-21093357937"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "23214662177",
       "actual_to_date": "19337813592",
       "open_commitment": "1933781358",
       "available": "48372391582",
       "forecast": "63182572223",
       "realization": "0.833000",
       "absorption": "0.277667",
       "deviation": "-3876848585"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "167613648694",
       "actual_to_date": "130738645979",
       "open_commitment": "0",
       "available": "372102300102",
       "forecast": "441382608223",
       "realization": "0.780000",
       "absorption": "0.260000",
       "deviation": "-36875002715"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "80993376929",
       "actual_to_date": "55561456572",
       "open_commitment": "5556145656",
       "available": "181862528560",
       "forecast": "200593596859",
       "realization": "0.686000",
       "absorption": "0.228667",
       "deviation": "-25431920357"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "34693022920",
       "actual_to_date": "13599664983",
       "open_commitment": "1359966497",
       "available": "89119437281",
       "forecast": "68923472199",
       "realization": "0.392000",
       "absorption": "0.130667",
       "deviation": "-21093357937"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "23214662177",
       "actual_to_date": "19337813592",
       "open_commitment": "1933781358",
       "available": "48372391582",
       "forecast": "63182572223",
       "realization": "0.833000",
       "absorption": "0.277667",
       "deviation": "-3876848585"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "7066666667",
       "actual_to_date": "4331600000",
       "open_commitment": "433160000",
       "available": "16435240000",
       "forecast": "16641555556",
       "realization": "0.612962",
       "absorption": "0.204321",
       "deviation": "-2735066667"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "80993376929",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "1.260000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "34693022920",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "0.540000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "23214662177",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "0.900000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": "39359834621",
       "expected_use": "48716745507",
       "actual_use": "34324162552"
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": "35799221908",
       "expected_use": "48716745507",
       "actual_use": "35420553158"
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "5": {
     "month": 5,
     "period": "1405-05",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.789338",
      "uses_absorption": "0.309086",
      "forecast_balance": "18331582070"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "243583727534",
       "A": "192269974138",
       "F": "503354169870"
      },
      "use": {
       "B": "584600946081",
       "E": "243583727534",
       "A": "180692132830",
       "F": "485022587800"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "209517060867",
       "actual_to_date": "163423307474",
       "open_commitment": "0",
       "available": "339417638607",
       "forecast": "429859169875",
       "realization": "0.780000",
       "absorption": "0.325000",
       "deviation": "-46093753393"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "5000000000",
       "actual_to_date": "2500000000",
       "open_commitment": "0",
       "available": "9500000000",
       "forecast": "8041666667",
       "realization": "0.500000",
       "absorption": "0.208333",
       "deviation": "-2500000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "2400000000",
       "actual_to_date": "2279999999",
       "open_commitment": "0",
       "available": "3480000001",
       "forecast": "5569999998",
       "realization": "0.950000",
       "absorption": "0.395833",
       "deviation": "-120000001"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "8000000000",
       "actual_to_date": "5600000000",
       "open_commitment": "0",
       "available": "13600000000",
       "forecast": "15400000000",
       "realization": "0.700000",
       "absorption": "0.291667",
       "deviation": "-2400000000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "2000000000",
       "actual_to_date": "1800000000",
       "open_commitment": "0",
       "available": "3000000000",
       "forecast": "4483333333",
       "realization": "0.900000",
       "absorption": "0.375000",
       "deviation": "-200000000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "16666666667",
       "actual_to_date": "16666666665",
       "open_commitment": "0",
       "available": "23333333335",
       "forecast": "39999999997",
       "realization": "1",
       "absorption": "0.416667",
       "deviation": "-2"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "17598000000",
       "actual_to_date": "17598000000",
       "open_commitment": "1759800000",
       "available": "22877400000",
       "forecast": "42235200000",
       "realization": "1",
       "absorption": "0.416667",
       "deviation": "0"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "26734400000",
       "actual_to_date": "27269088000",
       "open_commitment": "2726908798",
       "available": "34166563202",
       "forecast": "65009149333",
       "realization": "1.020000",
       "absorption": "0.425000",
       "deviation": "534688000"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "5250000000",
       "actual_to_date": "6093750000",
       "open_commitment": "609375000",
       "available": "5896875000",
       "forecast": "13935937500",
       "realization": "1.160714",
       "absorption": "0.483631",
       "deviation": "843750000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "8833333333",
       "actual_to_date": "5525000000",
       "open_commitment": "552500000",
       "available": "15122500000",
       "forecast": "15961805556",
       "realization": "0.625472",
       "absorption": "0.260613",
       "deviation": "-3308333333"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "9375000000",
       "actual_to_date": "9375000000",
       "open_commitment": "937500000",
       "available": "12187500000",
       "forecast": "22500000000",
       "realization": "1",
       "absorption": "0.416667",
       "deviation": "0"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "2166666667",
       "actual_to_date": "1950000000",
       "open_commitment": "195000000",
       "available": "3055000000",
       "forecast": "4856944444",
       "realization": "0.900000",
       "absorption": "0.375000",
       "deviation": "-216666667"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "101241721162",
       "actual_to_date": "70869204811",
       "open_commitment": "7086920479",
       "available": "165024005498",
       "forecast": "194890313233",
       "realization": "0.700000",
       "absorption": "0.291667",
       "deviation": "-30372516351"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "43366278650",
       "actual_to_date": "17346511458",
       "open_commitment": "1734651144",
       "available": "84997906159",
       "forecast": "62881104040",
       "realization": "0.400000",
       "absorption": "0.166667",
       "deviation": "-26019767192"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "29018327722",
       "actual_to_date": "24665578561",
       "open_commitment": "2466557854",
       "available": "42511850117",
       "forecast": "62752133694",
       "realization": "0.850000",
       "absorption": "0.354167",
       "deviation": "-4352749161"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "209517060867",
       "actual_to_date": "163423307474",
       "open_commitment": "0",
       "available": "339417638607",
       "forecast": "429859169875",
       "realization": "0.780000",
       "absorption": "0.325000",
       "deviation": "-46093753393"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "101241721162",
       "actual_to_date": "70869204811",
       "open_commitment": "7086920479",
       "available": "165024005498",
       "forecast": "194890313233",
       "realization": "0.700000",
       "absorption": "0.291667",
       "deviation": "-30372516351"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "43366278650",
       "actual_to_date": "17346511458",
       "open_commitment": "1734651144",
       "available": "84997906159",
       "forecast": "62881104040",
       "realization": "0.400000",
       "absorption": "0.166667",
       "deviation": "-26019767192"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "29018327722",
       "actual_to_date": "24665578561",
       "open_commitment": "2466557854",
       "available": "42511850117",
       "forecast": "62752133694",
       "realization": "0.850000",
       "absorption": "0.354167",
       "deviation": "-4352749161"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "8833333333",
       "actual_to_date": "5525000000",
       "open_commitment": "552500000",
       "available": "15122500000",
       "forecast": "15961805556",
       "realization": "0.625472",
       "absorption": "0.260613",
       "deviation": "-3308333333"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "101241721162",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "1.008000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "43366278650",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "0.432000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "29018327722",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "0.720000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": "39359834621",
       "expected_use": "48716745507",
       "actual_use": "34324162552"
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": "35799221908",
       "expected_use": "48716745507",
       "actual_use": "35420553158"
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": "38875541495",
       "expected_use": "48716745507",
       "actual_use": "38311627283"
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "6": {
     "month": 6,
     "period": "1405-06",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.797700",
      "uses_absorption": "0.370273",
      "forecast_balance": "25059204157"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "292300473040",
       "A": "233167968551",
       "F": "495902189347"
      },
      "use": {
       "B": "584600946081",
       "E": "292300473040",
       "A": "216461832446",
       "F": "470842985190"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "251420473040",
       "actual_to_date": "198722741888",
       "open_commitment": "0",
       "available": "304118204193",
       "forecast": "423794349352",
       "realization": "0.790400",
       "absorption": "0.395200",
       "deviation": "-52697731152"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "6000000000",
       "actual_to_date": "3040000000",
       "open_commitment": "0",
       "available": "8960000000",
       "forecast": "7560000000",
       "realization": "0.506667",
       "absorption": "0.253333",
       "deviation": "-2960000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "2880000000",
       "actual_to_date": "2717759998",
       "open_commitment": "0",
       "available": "3042240002",
       "forecast": "5516639997",
       "realization": "0.943667",
       "absorption": "0.471833",
       "deviation": "-162240002"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "9600000000",
       "actual_to_date": "6675200000",
       "open_commitment": "0",
       "available": "12524800000",
       "forecast": "14812800000",
       "realization": "0.695333",
       "absorption": "0.347667",
       "deviation": "-2924800000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "2400000000",
       "actual_to_date": "2145600000",
       "open_commitment": "0",
       "available": "2654400000",
       "forecast": "4418400000",
       "realization": "0.894000",
       "absorption": "0.447000",
       "deviation": "-254400000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "20000000000",
       "actual_to_date": "19866666665",
       "open_commitment": "0",
       "available": "20133333335",
       "forecast": "39799999998",
       "realization": "0.993333",
       "absorption": "0.496667",
       "deviation": "-133333335"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "21117600000",
       "actual_to_date": "21399168000",
       "open_commitment": "2139916800",
       "available": "18696115200",
       "forecast": "42657552000",
       "realization": "1.013333",
       "absorption": "0.506667",
       "deviation": "281568000"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "32081280000",
       "actual_to_date": "33159211008",
       "open_commitment": "3315921098",
       "available": "27687427894",
       "forecast": "65779456512",
       "realization": "1.033600",
       "absorption": "0.516800",
       "deviation": "1077931008"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "6300000000",
       "actual_to_date": "7263750000",
       "open_commitment": "726375000",
       "available": "4609875000",
       "forecast": "14045625000",
       "realization": "1.152976",
       "absorption": "0.576488",
       "deviation": "963750000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "10600000000",
       "actual_to_date": "6585800000",
       "open_commitment": "658580000",
       "available": "13955620000",
       "forecast": "15178700000",
       "realization": "0.621302",
       "absorption": "0.310651",
       "deviation": "-4014200000"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "11250000000",
       "actual_to_date": "11175000000",
       "open_commitment": "1117500000",
       "available": "10207500000",
       "forecast": "22387500000",
       "realization": "0.993333",
       "absorption": "0.496667",
       "deviation": "-75000000"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "2600000000",
       "actual_to_date": "2324400000",
       "open_commitment": "232440000",
       "available": "2643160000",
       "forecast": "4786600000",
       "realization": "0.894000",
       "absorption": "0.447000",
       "deviation": "-275600000"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "121490065394",
       "actual_to_date": "84476092135",
       "open_commitment": "8447609211",
       "available": "150056429442",
       "forecast": "187459170900",
       "realization": "0.695333",
       "absorption": "0.347667",
       "deviation": "-37013973259"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "52039534380",
       "actual_to_date": "20677041658",
       "open_commitment": "2067704164",
       "available": "81334322939",
       "forecast": "57035329677",
       "realization": "0.397333",
       "absorption": "0.198667",
       "deviation": "-31362492722"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "34821993266",
       "actual_to_date": "29401369645",
       "open_commitment": "2940136962",
       "available": "37302479925",
       "forecast": "61513051101",
       "realization": "0.844333",
       "absorption": "0.422167",
       "deviation": "-5420623621"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "251420473040",
       "actual_to_date": "198722741888",
       "open_commitment": "0",
       "available": "304118204193",
       "forecast": "423794349352",
       "realization": "0.790400",
       "absorption": "0.395200",
       "deviation": "-52697731152"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "121490065394",
       "actual_to_date": "84476092135",
       "open_commitment": "8447609211",
       "available": "150056429442",
       "forecast": "187459170900",
       "realization": "0.695333",
       "absorption": "0.347667",
       "deviation": "-37013973259"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "52039534380",
       "actual_to_date": "20677041658",
       "open_commitment": "2067704164",
       "available": "81334322939",
       "forecast": "57035329677",
       "realization": "0.397333",
       "absorption": "0.198667",
       "deviation": "-31362492722"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "34821993266",
       "actual_to_date": "29401369645",
       "open_commitment": "2940136962",
       "available": "37302479925",
       "forecast": "61513051101",
       "realization": "0.844333",
       "absorption": "0.422167",
       "deviation": "-5420623621"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "10600000000",
       "actual_to_date": "6585800000",
       "open_commitment": "658580000",
       "available": "13955620000",
       "forecast": "15178700000",
       "realization": "0.621302",
       "absorption": "0.310651",
       "deviation": "-4014200000"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "121490065394",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "0.840000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "52039534381",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "0.360000",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "34821993266",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "0.600000",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": "39359834621",
       "expected_use": "48716745507",
       "actual_use": "34324162552"
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": "35799221908",
       "expected_use": "48716745507",
       "actual_use": "35420553158"
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": "38875541495",
       "expected_use": "48716745507",
       "actual_use": "38311627283"
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    },
    "7": {
     "month": 7,
     "period": "1405-07",
     "cards": {
      "approved_current_uses": "584600946081",
      "sources_realization": "0.793231",
      "uses_absorption": "0.433335",
      "forecast_balance": "24334689080"
     },
     "totals": {
      "source": {
       "B": "584600946081",
       "E": "341017218547",
       "A": "270505350252",
       "F": "484709132663"
      },
      "use": {
       "B": "584600946081",
       "E": "341017218547",
       "A": "253327922667",
       "F": "460374443583"
      }
     },
     "lines": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "293323885214",
       "actual_to_date": "230100016923",
       "open_commitment": "0",
       "available": "272740929158",
       "forecast": "413273799336",
       "realization": "0.784457",
       "absorption": "0.457600",
       "deviation": "-63223868291"
      },
      {
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "chart_code": "1.01.09",
       "title": "وصول معوقات شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "12000000000",
       "expected_to_date": "7000000000",
       "actual_to_date": "3520000000",
       "open_commitment": "0",
       "available": "8480000000",
       "forecast": "7070000000",
       "realization": "0.502857",
       "absorption": "0.293333",
       "deviation": "-3480000000"
      },
      {
       "line_id": "8962974a-7829-4845-9855-6534603e704c",
       "chart_code": "1.02",
       "title": "حق عضویت",
       "kind": "source",
       "class": null,
       "approved_current": "5760000000",
       "expected_to_date": "3360000000",
       "actual_to_date": "3191999998",
       "open_commitment": "0",
       "available": "2568000002",
       "forecast": "5521999997",
       "realization": "0.950000",
       "absorption": "0.554167",
       "deviation": "-168000002"
      },
      {
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "chart_code": "1.03",
       "title": "بهای آب و فاضلاب",
       "kind": "source",
       "class": null,
       "approved_current": "19200000000",
       "expected_to_date": "11200000000",
       "actual_to_date": "7840000000",
       "open_commitment": "0",
       "available": "11360000000",
       "forecast": "14440000000",
       "realization": "0.700000",
       "absorption": "0.408333",
       "deviation": "-3360000000"
      },
      {
       "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
       "chart_code": "1.06",
       "title": "اجاره و درآمد دارایی",
       "kind": "source",
       "class": null,
       "approved_current": "4800000000",
       "expected_to_date": "2800000000",
       "actual_to_date": "2520000000",
       "open_commitment": "0",
       "available": "2280000000",
       "forecast": "4403333333",
       "realization": "0.900000",
       "absorption": "0.525000",
       "deviation": "-280000000"
      },
      {
       "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
       "chart_code": "1.07",
       "title": "کمک شرکت استانی",
       "kind": "source",
       "class": null,
       "approved_current": "40000000000",
       "expected_to_date": "23333333333",
       "actual_to_date": "23333333331",
       "open_commitment": "0",
       "available": "16666666669",
       "forecast": "39999999997",
       "realization": "1",
       "absorption": "0.583333",
       "deviation": "-2"
      },
      {
       "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "kind": "use",
       "class": "opex",
       "approved_current": "42235200000",
       "expected_to_date": "24637200000",
       "actual_to_date": "24777984000",
       "open_commitment": "2477798400",
       "available": "14979417600",
       "forecast": "42434644000",
       "realization": "1.005714",
       "absorption": "0.586667",
       "deviation": "140784000"
      },
      {
       "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "kind": "use",
       "class": "opex",
       "approved_current": "64162560000",
       "expected_to_date": "37428160000",
       "actual_to_date": "38394875904",
       "open_commitment": "3839487587",
       "available": "21928196509",
       "forecast": "65532074197",
       "realization": "1.025829",
       "absorption": "0.598400",
       "deviation": "966715904"
      },
      {
       "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "kind": "use",
       "class": "opex",
       "approved_current": "12600000000",
       "expected_to_date": "7350000000",
       "actual_to_date": "8531250000",
       "open_commitment": "853125000",
       "available": "3215625000",
       "forecast": "14273437500",
       "realization": "1.160714",
       "absorption": "0.677083",
       "deviation": "1181250000"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "12366666667",
       "actual_to_date": "7735000000",
       "open_commitment": "773500000",
       "available": "12691500000",
       "forecast": "14638472222",
       "realization": "0.625472",
       "absorption": "0.364858",
       "deviation": "-4631666667"
      },
      {
       "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "kind": "use",
       "class": "opex",
       "approved_current": "22500000000",
       "expected_to_date": "13125000000",
       "actual_to_date": "13125000000",
       "open_commitment": "1312500000",
       "available": "8062500000",
       "forecast": "22500000000",
       "realization": "1",
       "absorption": "0.583333",
       "deviation": "0"
      },
      {
       "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "kind": "use",
       "class": "opex",
       "approved_current": "5200000000",
       "expected_to_date": "3033333333",
       "actual_to_date": "2730000000",
       "open_commitment": "273000000",
       "available": "2197000000",
       "forecast": "4770277778",
       "realization": "0.900000",
       "absorption": "0.525000",
       "deviation": "-303333333"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "141738409626",
       "actual_to_date": "99216886736",
       "open_commitment": "9921688671",
       "available": "133841555381",
       "forecast": "182741306693",
       "realization": "0.700000",
       "absorption": "0.408333",
       "deviation": "-42521522890"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "60712790111",
       "actual_to_date": "24285116041",
       "open_commitment": "2428511602",
       "available": "77365441118",
       "forecast": "52473197162",
       "realization": "0.400000",
       "absorption": "0.233333",
       "deviation": "-36427674070"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "40625658810",
       "actual_to_date": "34531809986",
       "open_commitment": "3453180996",
       "available": "31658995550",
       "forecast": "61011034031",
       "realization": "0.850000",
       "absorption": "0.495833",
       "deviation": "-6093848824"
      }
     ],
     "top_deviations": [
      {
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "chart_code": "1.01.01",
       "title": "حق شارژ",
       "kind": "source",
       "class": null,
       "approved_current": "502840946081",
       "expected_to_date": "293323885214",
       "actual_to_date": "230100016923",
       "open_commitment": "0",
       "available": "272740929158",
       "forecast": "413273799336",
       "realization": "0.784457",
       "absorption": "0.457600",
       "deviation": "-63223868291"
      },
      {
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "kind": "use",
       "class": "capex",
       "approved_current": "242980130788",
       "expected_to_date": "141738409626",
       "actual_to_date": "99216886736",
       "open_commitment": "9921688671",
       "available": "133841555381",
       "forecast": "182741306693",
       "realization": "0.700000",
       "absorption": "0.408333",
       "deviation": "-42521522890"
      },
      {
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "kind": "use",
       "class": "capex",
       "approved_current": "104079068761",
       "expected_to_date": "60712790111",
       "actual_to_date": "24285116041",
       "open_commitment": "2428511602",
       "available": "77365441118",
       "forecast": "52473197162",
       "realization": "0.400000",
       "absorption": "0.233333",
       "deviation": "-36427674070"
      },
      {
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "kind": "use",
       "class": "capex",
       "approved_current": "69643986532",
       "expected_to_date": "40625658810",
       "actual_to_date": "34531809986",
       "open_commitment": "3453180996",
       "available": "31658995550",
       "forecast": "61011034031",
       "realization": "0.850000",
       "absorption": "0.495833",
       "deviation": "-6093848824"
      },
      {
       "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "kind": "use",
       "class": "opex",
       "approved_current": "21200000000",
       "expected_to_date": "12366666667",
       "actual_to_date": "7735000000",
       "open_commitment": "773500000",
       "available": "12691500000",
       "forecast": "14638472222",
       "realization": "0.625472",
       "absorption": "0.364858",
       "deviation": "-4631666667"
      }
     ],
     "projects": [
      {
       "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "title": "روکش آسفالت ۲ کیلومتر",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "k_y": "242980130788",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "141738409626",
       "ev": "102051654931",
       "ac": "99216886736",
       "spi": "0.720000",
       "cpi": "1.028571",
       "eac": "236230682705"
      },
      {
       "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "title": "دیوار بلوکی ۳ کیلومتر",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "k_y": "104079068761",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "60712790111",
       "ev": "18734232377",
       "ac": "24285116041",
       "spi": "0.308571",
       "cpi": "0.771429",
       "eac": "134917311339"
      },
      {
       "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "title": "ساختمان اداری ۶۰۰ مترمربع",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "k_y": "69643986532",
       "location": {
        "text": "شهرک صنعتی — فاز ۲"
       },
       "pv": "40625658810",
       "ev": "20893195960",
       "ac": "34531809986",
       "spi": "0.514286",
       "cpi": "0.605042",
       "eac": "115106033287"
      }
     ],
     "alerts": [
      {
       "code": "M01",
       "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M01",
       "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
       "severity": "warning",
       "recipient": "finance_manager",
       "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است"
      },
      {
       "code": "M04",
       "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
       "project_id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «روکش آسفالت ۲ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
       "project_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)"
      },
      {
       "code": "M04",
       "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
       "project_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
       "severity": "warning",
       "recipient": "project_owner",
       "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)"
      }
     ],
     "series": [
      {
       "month": 1,
       "period": "1405-01",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 2,
       "period": "1405-02",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 3,
       "period": "1405-03",
       "expected_source": "48716745507",
       "actual_source": "39359834621",
       "expected_use": "48716745507",
       "actual_use": "34324162552"
      },
      {
       "month": 4,
       "period": "1405-04",
       "expected_source": "48716745507",
       "actual_source": "35799221908",
       "expected_use": "48716745507",
       "actual_use": "35420553158"
      },
      {
       "month": 5,
       "period": "1405-05",
       "expected_source": "48716745507",
       "actual_source": "38875541495",
       "expected_use": "48716745507",
       "actual_use": "38311627283"
      },
      {
       "month": 6,
       "period": "1405-06",
       "expected_source": "48716745507",
       "actual_source": "40897994413",
       "expected_use": "48716745507",
       "actual_use": "35769699616"
      },
      {
       "month": 7,
       "period": "1405-07",
       "expected_source": "48716745507",
       "actual_source": "37337381701",
       "expected_use": "48716745507",
       "actual_use": "36866090221"
      },
      {
       "month": 8,
       "period": "1405-08",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 9,
       "period": "1405-09",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 10,
       "period": "1405-10",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 11,
       "period": "1405-11",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      },
      {
       "month": 12,
       "period": "1405-12",
       "expected_source": "48716745507",
       "actual_source": null,
       "expected_use": "48716745507",
       "actual_use": null
      }
     ]
    }
   },
   "alerts": [
    {
     "id": "6a5df04b-ec39-4db6-9842-493772f665ab",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "532c4afc-dd64-4434-94a3-0b3b696c785e",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "18145906-2262-4165-8805-4e64f70e61b1",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «روکش آسفالت ۲ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "8eff4198-b316-4b6c-8080-dd108561561b"
      ]
     }
    },
    {
     "id": "aeff8e24-0677-4026-b08f-8588ea560f0a",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "14e661f5-ae7b-438b-9dd8-23dde9d175e0",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "02318796-37f4-40e1-ad61-ff0485e8940e",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-07",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.570299+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "bb991213-d624-423c-9a0d-526e61a19ddb",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-06",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.466468+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "4208d3aa-c43e-46b8-9c71-5a5b99475113",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-06",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.466468+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "541ebf1e-a0a8-4d5b-b121-93d1ce04ac30",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-06",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.466468+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "dbbf3509-e33f-4f6d-8fd5-5a53af0ff9c7",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-06",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.466468+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "b784992d-3df7-448e-8afd-84de0e1e1b79",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-06",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.466468+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "8b0a9916-6f08-4efb-8aad-781c6e8ef680",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-05",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.352484+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "fda6b15a-e560-470d-9189-a9312519aa2a",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-05",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.352484+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "7f619d2a-0a2e-4278-a3de-7110e2e87ed4",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-05",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.352484+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "a9c1a969-7111-4945-baca-49569b6c7cbe",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-05",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.352484+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "17713942-d549-4aca-ac18-cf09b7f1ef0e",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-05",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.352484+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "1a3d30a3-cf1c-41c6-bf05-46ca602da61e",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-04",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.258054+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "d0fbc3a9-fa09-4d29-be92-8c362e307af5",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-04",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.258054+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "e87ca936-9f9e-41a4-aeff-c62e29615999",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-04",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.258054+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "c2c7c2cd-26a7-4b40-a491-2a060f002cea",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-04",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.258054+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "49cd6e34-b1a5-4888-88c1-32d2eae2f836",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-04",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.258054+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "34f49449-d3db-4e50-b247-383ca9012bd2",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-03",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.164231+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "7bf41c6c-67b5-42eb-8ddd-fba77b3b6ca7",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-03",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.164231+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "ff26f1c3-bfbe-46a9-9de9-a93e668c0d6d",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-03",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.164231+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "36c64c22-11b7-400c-b06b-4077b7e56c7a",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-03",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.164231+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "8bdd6609-a3e2-4739-8c83-3673bc49b11c",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-03",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.164231+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "e146ad6f-dd7e-4bc0-ac79-9461b67687e4",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.09 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-02",
     "resolved_at": null,
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.036373+00:00",
     "change_prefill": {
      "line_ids": [
       "c2671b05-e2d4-42f8-914e-1b519180a138"
      ]
     }
    },
    {
     "id": "934b1ad3-8937-422a-910e-b5db6ffd7678",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-02",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.036373+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "3dad7a5f-7068-4efb-aa28-c8452f9f55b2",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-02",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.036373+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    },
    {
     "id": "2f67a4dd-0f4f-451e-93b8-28055c736a6c",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.03 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-02",
     "resolved_at": null,
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.036373+00:00",
     "change_prefill": {
      "line_ids": [
       "55324f53-d3b6-45ba-8544-70f1ab1a05ec"
      ]
     }
    },
    {
     "id": "af55b421-9f74-4541-a706-20b1a4589085",
     "code": "M01",
     "severity": "warning",
     "message": "تحقق درآمد ردیف 1.01.01 دو ماه پیاپی زیر 85٪ انتظار است",
     "period": "1405-02",
     "resolved_at": null,
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "notified": true,
     "created_at": "2026-10-27T07:29:52.036373+00:00",
     "change_prefill": {
      "line_ids": [
       "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb"
      ]
     }
    },
    {
     "id": "b740d6e9-91ef-4d53-8256-fcb17f372775",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «ساختمان اداری ۶۰۰ مترمربع» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-01",
     "resolved_at": null,
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "notified": true,
     "created_at": "2026-10-27T07:29:51.929029+00:00",
     "change_prefill": {
      "line_ids": [
       "3c81be76-7081-44b1-a424-a9765bc625e4"
      ]
     }
    },
    {
     "id": "ca2e5a29-38d4-4ffd-83e2-3b05329bdf97",
     "code": "M04",
     "severity": "warning",
     "message": "پروژهٔ «دیوار بلوکی ۳ کیلومتر» عقب است (SPI یا CPI زیر آستانه)",
     "period": "1405-01",
     "resolved_at": null,
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "notified": true,
     "created_at": "2026-10-27T07:29:51.929029+00:00",
     "change_prefill": {
      "line_ids": [
       "a564b34c-abb7-4c36-b393-9a2ee788dcb4"
      ]
     }
    }
   ],
   "closing": {
    "budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
    "fiscal_year": 1405,
    "status": "in_execution",
    "rows": [
     {
      "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
      "chart_code": "1.01.01",
      "title": "حق شارژ",
      "kind": "source",
      "approved_initial": "502840946081",
      "changes": "0",
      "approved_final": "502840946081",
      "actual": "230100016923",
      "deviation": "-272740929158",
      "realization_pct": "0.457600",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
      "chart_code": "1.01.09",
      "title": "وصول معوقات شارژ",
      "kind": "source",
      "approved_initial": "12000000000",
      "changes": "0",
      "approved_final": "12000000000",
      "actual": "3520000000",
      "deviation": "-8480000000",
      "realization_pct": "0.293333",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "8962974a-7829-4845-9855-6534603e704c",
      "chart_code": "1.02",
      "title": "حق عضویت",
      "kind": "source",
      "approved_initial": "5760000000",
      "changes": "0",
      "approved_final": "5760000000",
      "actual": "3191999998",
      "deviation": "-2568000002",
      "realization_pct": "0.554167",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
      "chart_code": "1.03",
      "title": "بهای آب و فاضلاب",
      "kind": "source",
      "approved_initial": "19200000000",
      "changes": "0",
      "approved_final": "19200000000",
      "actual": "7840000000",
      "deviation": "-11360000000",
      "realization_pct": "0.408333",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
      "chart_code": "1.06",
      "title": "اجاره و درآمد دارایی",
      "kind": "source",
      "approved_initial": "4800000000",
      "changes": "0",
      "approved_final": "4800000000",
      "actual": "2520000000",
      "deviation": "-2280000000",
      "realization_pct": "0.525000",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
      "chart_code": "1.07",
      "title": "کمک شرکت استانی",
      "kind": "source",
      "approved_initial": "40000000000",
      "changes": "0",
      "approved_final": "40000000000",
      "actual": "23333333331",
      "deviation": "-16666666669",
      "realization_pct": "0.583333",
      "open_commitment": "0",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
      "chart_code": "4.01.01",
      "title": "حقوق اداری",
      "kind": "use",
      "approved_initial": "42235200000",
      "changes": "0",
      "approved_final": "42235200000",
      "actual": "24777984000",
      "deviation": "-17457216000",
      "realization_pct": "0.586667",
      "open_commitment": "2477798400",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
      "chart_code": "4.01.02",
      "title": "حقوق خدماتی و نگهبانی",
      "kind": "use",
      "approved_initial": "64162560000",
      "changes": "0",
      "approved_final": "64162560000",
      "actual": "38394875904",
      "deviation": "-25767684096",
      "realization_pct": "0.598400",
      "open_commitment": "3839487587",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
      "chart_code": "4.02",
      "title": "انرژی و آب مصرفی",
      "kind": "use",
      "approved_initial": "11700000000",
      "changes": "900000000",
      "approved_final": "12600000000",
      "actual": "8531250000",
      "deviation": "-4068750000",
      "realization_pct": "0.677083",
      "open_commitment": "853125000",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
      "chart_code": "4.03",
      "title": "نگهداری و تعمیرات",
      "kind": "use",
      "approved_initial": "22100000000",
      "changes": "-900000000",
      "approved_final": "21200000000",
      "actual": "7735000000",
      "deviation": "-13465000000",
      "realization_pct": "0.364858",
      "open_commitment": "773500000",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
      "chart_code": "4.04",
      "title": "قراردادهای خدماتی",
      "kind": "use",
      "approved_initial": "22500000000",
      "changes": "0",
      "approved_final": "22500000000",
      "actual": "13125000000",
      "deviation": "-9375000000",
      "realization_pct": "0.583333",
      "open_commitment": "1312500000",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
      "chart_code": "4.05",
      "title": "اداری و سایر",
      "kind": "use",
      "approved_initial": "5200000000",
      "changes": "0",
      "approved_final": "5200000000",
      "actual": "2730000000",
      "deviation": "-2470000000",
      "realization_pct": "0.525000",
      "open_commitment": "273000000",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
      "chart_code": "5.01",
      "title": "آسفالت و معابر",
      "kind": "use",
      "approved_initial": "242980130788",
      "changes": "0",
      "approved_final": "242980130788",
      "actual": "99216886736",
      "deviation": "-143763244052",
      "realization_pct": "0.408333",
      "open_commitment": "9921688671",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
      "chart_code": "5.02",
      "title": "دیوار و حصار",
      "kind": "use",
      "approved_initial": "104079068761",
      "changes": "0",
      "approved_final": "104079068761",
      "actual": "24285116041",
      "deviation": "-79793952720",
      "realization_pct": "0.233333",
      "open_commitment": "2428511602",
      "note": null,
      "note_required": true,
      "note_missing": true
     },
     {
      "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
      "chart_code": "5.05",
      "title": "ساختمان اداری",
      "kind": "use",
      "approved_initial": "69643986532",
      "changes": "0",
      "approved_final": "69643986532",
      "actual": "34531809986",
      "deviation": "-35112176546",
      "realization_pct": "0.495833",
      "open_commitment": "3453180996",
      "note": null,
      "note_required": true,
      "note_missing": true
     }
    ],
    "notes_missing": [
     "1.01.01",
     "1.01.09",
     "1.02",
     "1.03",
     "1.06",
     "1.07",
     "4.01.01",
     "4.01.02",
     "4.02",
     "4.03",
     "4.04",
     "4.05",
     "5.01",
     "5.02",
     "5.05"
    ],
    "deviation_limit": "0.10",
    "carry_over": {
     "commitments": [
      {
       "chart_code": "4.01.01",
       "title": "حقوق اداری",
       "amount": "2477798400"
      },
      {
       "chart_code": "4.01.02",
       "title": "حقوق خدماتی و نگهبانی",
       "amount": "3839487587"
      },
      {
       "chart_code": "4.02",
       "title": "انرژی و آب مصرفی",
       "amount": "853125000"
      },
      {
       "chart_code": "4.03",
       "title": "نگهداری و تعمیرات",
       "amount": "773500000"
      },
      {
       "chart_code": "4.04",
       "title": "قراردادهای خدماتی",
       "amount": "1312500000"
      },
      {
       "chart_code": "4.05",
       "title": "اداری و سایر",
       "amount": "273000000"
      },
      {
       "chart_code": "5.01",
       "title": "آسفالت و معابر",
       "amount": "9921688671"
      },
      {
       "chart_code": "5.02",
       "title": "دیوار و حصار",
       "amount": "2428511602"
      },
      {
       "chart_code": "5.05",
       "title": "ساختمان اداری",
       "amount": "3453180996"
      }
     ],
     "arrears": [
      {
       "chart_code": "1.01.01",
       "origin_year": 1405,
       "amount_open": "398451165678"
      },
      {
       "chart_code": "1.01.09",
       "origin_year": 1405,
       "amount_open": "8480000000"
      },
      {
       "chart_code": "1.02",
       "origin_year": 1405,
       "amount_open": "4008000002"
      },
      {
       "chart_code": "1.03",
       "origin_year": 1405,
       "amount_open": "16160000000"
      },
      {
       "chart_code": "1.06",
       "origin_year": 1405,
       "amount_open": "3480000000"
      },
      {
       "chart_code": "1.07",
       "origin_year": 1405,
       "amount_open": "16666666669"
      }
     ],
     "cash_balance": "17177427585",
     "cash_balance_code": "3.03"
    }
   },
   "allotments": [
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-01",
     "amount": "400000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-01",
     "amount": "8673255730"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-01",
     "amount": "20248344232"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-01",
     "amount": "1600000000"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-01",
     "amount": "3519600000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-01",
     "amount": "1000000000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-01",
     "amount": "5346880000"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-01",
     "amount": "1875000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-01",
     "amount": "5803665544"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-01",
     "amount": "3333333333"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-01",
     "amount": "433333333"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-01",
     "amount": "1841666667"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-01",
     "amount": "480000000"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-01",
     "amount": "975000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-01",
     "amount": "41903412173"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-02",
     "amount": "480000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-02",
     "amount": "8673255730"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-02",
     "amount": "1875000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-02",
     "amount": "41903412173"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-02",
     "amount": "20248344232"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-02",
     "amount": "1600000000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-02",
     "amount": "1841666667"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-02",
     "amount": "975000000"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-02",
     "amount": "3519600000"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-02",
     "amount": "400000000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-02",
     "amount": "5346880000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-02",
     "amount": "5803665544"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-02",
     "amount": "3333333333"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-02",
     "amount": "1000000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-02",
     "amount": "433333333"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-03",
     "amount": "433333333"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-03",
     "amount": "975000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-03",
     "amount": "5803665544"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-03",
     "amount": "1000000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-03",
     "amount": "41903412173"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-03",
     "amount": "8673255730"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-03",
     "amount": "480000000"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-03",
     "amount": "1600000000"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-03",
     "amount": "20248344232"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-03",
     "amount": "400000000"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-03",
     "amount": "3333333333"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-03",
     "amount": "1875000000"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-03",
     "amount": "3519600000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-03",
     "amount": "1841666667"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-03",
     "amount": "5346880000"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-04",
     "amount": "975000000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-04",
     "amount": "5346880000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-04",
     "amount": "5803665544"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-04",
     "amount": "3333333333"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-04",
     "amount": "400000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-04",
     "amount": "1000000000"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-04",
     "amount": "1875000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-04",
     "amount": "41903412173"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-04",
     "amount": "20248344232"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-04",
     "amount": "1841666667"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-04",
     "amount": "433333333"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-04",
     "amount": "1600000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-04",
     "amount": "480000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-04",
     "amount": "8673255730"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-04",
     "amount": "3519600000"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-05",
     "amount": "20248344232"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-05",
     "amount": "433333333"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-05",
     "amount": "975000000"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-05",
     "amount": "400000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-05",
     "amount": "480000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-05",
     "amount": "8673255730"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-05",
     "amount": "3333333333"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-05",
     "amount": "1875000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-05",
     "amount": "1000000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-05",
     "amount": "5803665544"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-05",
     "amount": "3519600000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-05",
     "amount": "1841666667"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-05",
     "amount": "5346880000"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-05",
     "amount": "1600000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-05",
     "amount": "41903412173"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-06",
     "amount": "1875000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-06",
     "amount": "433333333"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-06",
     "amount": "3519600000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-06",
     "amount": "5803665544"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-06",
     "amount": "1841666667"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-06",
     "amount": "1600000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-06",
     "amount": "41903412173"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-06",
     "amount": "400000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-06",
     "amount": "1000000000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-06",
     "amount": "5346880000"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-06",
     "amount": "20248344232"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-06",
     "amount": "3333333333"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-06",
     "amount": "975000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-06",
     "amount": "480000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-06",
     "amount": "8673255730"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-07",
     "amount": "5346880000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-07",
     "amount": "41903412173"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-07",
     "amount": "1000000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-07",
     "amount": "480000000"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-07",
     "amount": "1600000000"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-07",
     "amount": "400000000"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-07",
     "amount": "3333333333"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-07",
     "amount": "3519600000"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-07",
     "amount": "975000000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-07",
     "amount": "1841666667"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-07",
     "amount": "1875000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-07",
     "amount": "433333333"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-07",
     "amount": "20248344232"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-07",
     "amount": "8673255730"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-07",
     "amount": "5803665544"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-08",
     "amount": "400000000"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-08",
     "amount": "1600000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-08",
     "amount": "433333333"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-08",
     "amount": "3519600000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-08",
     "amount": "1841666667"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-08",
     "amount": "975000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-08",
     "amount": "1000000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-08",
     "amount": "8673255730"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-08",
     "amount": "5346880000"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-08",
     "amount": "3333333333"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-08",
     "amount": "480000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-08",
     "amount": "5803665544"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-08",
     "amount": "1875000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-08",
     "amount": "41903412173"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-08",
     "amount": "20248344232"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-09",
     "amount": "400000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-09",
     "amount": "1000000000"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-09",
     "amount": "1600000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-09",
     "amount": "5803665544"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-09",
     "amount": "1875000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-09",
     "amount": "433333333"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-09",
     "amount": "975000000"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-09",
     "amount": "3519600000"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-09",
     "amount": "3333333333"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-09",
     "amount": "41903412173"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-09",
     "amount": "5346880000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-09",
     "amount": "1841666667"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-09",
     "amount": "480000000"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-09",
     "amount": "20248344232"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-09",
     "amount": "8673255730"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-10",
     "amount": "400000000"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-10",
     "amount": "3519600000"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-10",
     "amount": "1841666667"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-10",
     "amount": "3333333333"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-10",
     "amount": "1875000000"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-10",
     "amount": "975000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-10",
     "amount": "433333333"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-10",
     "amount": "1600000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-10",
     "amount": "480000000"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-10",
     "amount": "5803665544"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-10",
     "amount": "20248344232"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-10",
     "amount": "1000000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-10",
     "amount": "8673255730"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-10",
     "amount": "41903412173"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-10",
     "amount": "5346880000"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-11",
     "amount": "975000000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-11",
     "amount": "8673255730"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-11",
     "amount": "20248344232"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-11",
     "amount": "1841666667"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-11",
     "amount": "1000000000"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-11",
     "amount": "41903412173"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-11",
     "amount": "3519600000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-11",
     "amount": "433333333"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-11",
     "amount": "3333333333"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-11",
     "amount": "5803665544"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-11",
     "amount": "1600000000"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-11",
     "amount": "400000000"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-11",
     "amount": "1875000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-11",
     "amount": "480000000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-11",
     "amount": "5346880000"
    },
    {
     "line_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "period": "1405-12",
     "amount": "5346880000"
    },
    {
     "line_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "period": "1405-12",
     "amount": "1875000000"
    },
    {
     "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "period": "1405-12",
     "amount": "20248344236"
    },
    {
     "line_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "period": "1405-12",
     "amount": "400000000"
    },
    {
     "line_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "period": "1405-12",
     "amount": "1000000000"
    },
    {
     "line_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "period": "1405-12",
     "amount": "3333333337"
    },
    {
     "line_id": "275db7f1-feed-44d4-8656-8057523986f2",
     "period": "1405-12",
     "amount": "941666663"
    },
    {
     "line_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "period": "1405-12",
     "amount": "3519600000"
    },
    {
     "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "period": "1405-12",
     "amount": "8673255731"
    },
    {
     "line_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "period": "1405-12",
     "amount": "41903412178"
    },
    {
     "line_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "period": "1405-12",
     "amount": "975000000"
    },
    {
     "line_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "period": "1405-12",
     "amount": "433333337"
    },
    {
     "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "period": "1405-12",
     "amount": "5803665548"
    },
    {
     "line_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "period": "1405-12",
     "amount": "1600000000"
    },
    {
     "line_id": "8962974a-7829-4845-9855-6534603e704c",
     "period": "1405-12",
     "amount": "480000000"
    }
   ],
   "compare": {
    "years": [
     {
      "year": 1403,
      "budget_id": null,
      "status": null
     },
     {
      "year": 1404,
      "budget_id": null,
      "status": null
     }
    ],
    "current": {
     "budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
     "fiscal_year": 1405,
     "status": "in_execution",
     "title": "بودجهٔ سال 1405",
     "version_no": 1
    },
    "rows": [
     {
      "code": "1",
      "level": 1,
      "title": "منابع عمومی (درآمدها)",
      "kind": "source",
      "values": {},
      "current": "584600946081"
     },
     {
      "code": "1.01",
      "level": 2,
      "title": "حق شارژ",
      "kind": "source",
      "values": {},
      "current": "514840946081"
     },
     {
      "code": "1.02",
      "level": 2,
      "title": "حق عضویت",
      "kind": "source",
      "values": {},
      "current": "5760000000"
     },
     {
      "code": "1.03",
      "level": 2,
      "title": "بهای آب و فاضلاب",
      "kind": "source",
      "values": {},
      "current": "19200000000"
     },
     {
      "code": "1.06",
      "level": 2,
      "title": "اجاره و درآمد دارایی",
      "kind": "source",
      "values": {},
      "current": "4800000000"
     },
     {
      "code": "1.07",
      "level": 2,
      "title": "کمک شرکت استانی",
      "kind": "source",
      "values": {},
      "current": "40000000000"
     },
     {
      "code": "4",
      "level": 1,
      "title": "هزینه‌های جاری",
      "kind": "use",
      "values": {},
      "current": "167897760000"
     },
     {
      "code": "4.01",
      "level": 2,
      "title": "حقوق و دستمزد",
      "kind": "use",
      "values": {},
      "current": "106397760000"
     },
     {
      "code": "4.02",
      "level": 2,
      "title": "انرژی و آب مصرفی",
      "kind": "use",
      "values": {},
      "current": "12600000000"
     },
     {
      "code": "4.03",
      "level": 2,
      "title": "نگهداری و تعمیرات",
      "kind": "use",
      "values": {},
      "current": "21200000000"
     },
     {
      "code": "4.04",
      "level": 2,
      "title": "قراردادهای خدماتی",
      "kind": "use",
      "values": {},
      "current": "22500000000"
     },
     {
      "code": "4.05",
      "level": 2,
      "title": "اداری و سایر",
      "kind": "use",
      "values": {},
      "current": "5200000000"
     },
     {
      "code": "5",
      "level": 1,
      "title": "تملک دارایی‌های سرمایه‌ای (عمرانی)",
      "kind": "use",
      "values": {},
      "current": "416703186081"
     },
     {
      "code": "5.01",
      "level": 2,
      "title": "آسفالت و معابر",
      "kind": "use",
      "values": {},
      "current": "242980130788"
     },
     {
      "code": "5.02",
      "level": 2,
      "title": "دیوار و حصار",
      "kind": "use",
      "values": {},
      "current": "104079068761"
     },
     {
      "code": "5.05",
      "level": 2,
      "title": "ساختمان اداری",
      "kind": "use",
      "values": {},
      "current": "69643986532"
     }
    ]
   }
  },
  "35f29100-0806-4178-b551-59122dea35c9": {
   "budget": {
    "id": "35f29100-0806-4178-b551-59122dea35c9",
    "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
    "fiscal_year": 1406,
    "version_no": 1,
    "title": "بودجهٔ سال ۱۴۰۶",
    "status": "draft",
    "origin": "copy_approved",
    "is_locked": false,
    "base_budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
    "assumptions": {
     "insurance": "0.23",
     "bonus_months": "2",
     "salary_increase": "0.20",
     "contract_adjustment": "0.25",
     "contractor_inflation": "0.35",
     "energy_tariff_growth": "0.30"
    },
    "approved_at": null,
    "approved_by_body": null,
    "approval_ref": null,
    "submitted_at": null,
    "closed_at": null,
    "row_version": 16,
    "review_log": [],
    "last_validation": null,
    "created_at": "2026-10-27T07:29:52.848003+00:00",
    "lines": [
     {
      "id": "07cc793c-550e-46d6-b709-c8a6998ab3b8",
      "chart_code": "1.01.01",
      "title": "حق شارژ",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "180157141817",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "225196427271",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "230100016923",
        "approved": "502840946081"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "cost_recovery",
       "params": {
        "classes": [
         {
          "area": 400000,
          "name": "صنعتی",
          "weight": 1,
          "occupancy": "0.85"
         },
         {
          "area": 20000,
          "name": "تجاری",
          "weight": "1.5",
          "occupancy": "0.90"
         },
         {
          "area": 180000,
          "name": "زمین خالی",
          "weight": "0.3",
          "occupancy": 1
         }
        ],
        "current_rate": 100000,
        "collection_rate": "0.80"
       },
       "result": {
        "cash": "180157141817",
        "extra": {
         "by_class": [
          {
           "name": "صنعتی",
           "monthly_now": "40000000000",
           "monthly_proposed": "17830279277"
          },
          {
           "name": "تجاری",
           "monthly_now": "3000000000",
           "monthly_proposed": "1337270946"
          },
          {
           "name": "زمین خالی",
           "monthly_now": "5400000000",
           "monthly_proposed": "2407087702"
          }
         ],
         "current_rate": "100000",
         "proposed_rate": "44576",
         "weighted_area": "421000",
         "rate_change_pct": "-0.554243",
         "proposed_rate_exact": "44575.69819304235946159936658749010292953"
        },
        "steps": [
         {
          "label": "هزینهٔ مشترک قابل‌جبران (C)",
          "value": "261917141817",
          "formula": "از بودجه"
         },
         {
          "label": "سایر منابع نقدی (O)",
          "value": "81760000000",
          "formula": "از بودجه"
         },
         {
          "label": "متراژ وزنی فعال",
          "value": "421000",
          "formula": "Σ A·w·u"
         },
         {
          "label": "نرخ پیشنهادی r*",
          "value": "44575.69819304235946159936658749010292953",
          "formula": "(261917141817 − 81760000000) / (12 × 0.80 × 421000.000)"
         },
         {
          "label": "شارژ قابل‌وصول",
          "value": "225196427271.2500000000000000000000000000",
          "formula": "12 × r* × ΣAwu"
         },
         {
          "label": "نقدی بودجه",
          "value": "180157141817",
          "formula": "c × R = 0.80 × R"
         }
        ],
        "method": "cost_recovery",
        "warnings": [],
        "collectible": "225196427271.2500000000000000000000000000",
        "collection_rate": "0.80"
       },
       "computed_at": "2026-10-27T07:29:53.196783+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "4e2cb8aa-d37b-4017-a7e2-2ed95fd56cd5",
      "chart_code": "1.01.09",
      "title": "وصول معوقات شارژ",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "12000000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "12000000000",
      "collection_rate": "1",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "3520000000",
        "approved": "12000000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "arrears",
       "params": {},
       "result": {
        "cash": "12000000000",
        "extra": {},
        "steps": [
         {
          "label": "وصول معوقات",
          "value": "12000000000",
          "formula": "Σ c_j·D_j"
         },
         {
          "label": "نقدی بودجه",
          "value": "12000000000",
          "formula": "c × R = 1.000000 × R"
         }
        ],
        "method": "arrears",
        "warnings": [],
        "collectible": "12000000000",
        "collection_rate": "1"
       },
       "computed_at": "2026-10-27T07:29:53.085917+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "31d77b63-42f3-4d56-9ce0-7e4d2a21362b",
      "chart_code": "1.02",
      "title": "حق عضویت",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "5760000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "7200000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "3191999998",
        "approved": "5760000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "count_x_fee",
       "params": {
        "fee": 30000000,
        "count": 240
       },
       "result": {
        "cash": "5760000000",
        "extra": {},
        "steps": [
         {
          "label": "تعداد × مبلغ",
          "value": "7200000000",
          "formula": "240 × 30000000"
         },
         {
          "label": "نقدی بودجه",
          "value": "5760000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "count_x_fee",
        "warnings": [],
        "collectible": "7200000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:53.095822+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "784c17fc-67bd-499b-85d0-c08df8295fc5",
      "chart_code": "1.03",
      "title": "بهای آب و فاضلاب",
      "kind": "source",
      "class": null,
      "is_sustainable": true,
      "activity_id": null,
      "region": null,
      "amount_proposed": "19200000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "24000000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "7840000000",
        "approved": "19200000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "metered",
       "params": {
        "price": 20000,
        "volume": 1200000
       },
       "result": {
        "cash": "19200000000",
        "extra": {},
        "steps": [
         {
          "label": "جمع قبوض پلکانی",
          "value": "24000000000",
          "formula": "Σ Σ p_i·max(0, min(Q,q_i) − q_{i−1})"
         },
         {
          "label": "نقدی بودجه",
          "value": "19200000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "metered",
        "warnings": [],
        "collectible": "24000000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:53.103938+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "138de7da-b159-4b7f-9f97-7f387d6c1241",
      "chart_code": "1.06",
      "title": "اجاره و درآمد دارایی",
      "kind": "source",
      "class": null,
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "4800000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "6000000000",
      "collection_rate": "0.800000",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "2520000000",
        "approved": "4800000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "growth",
       "params": {
        "growth": 0,
        "actual_prev": 6000000000
       },
       "result": {
        "cash": "4800000000",
        "extra": {
         "realism": {
          "reasons": [
           "نسبت تحقق تاریخی این ردیف پایین است"
          ],
          "optimistic": true,
          "historical_realization": "0.525000"
         }
        },
        "steps": [
         {
          "label": "رشد ساده",
          "value": "6000000000",
          "formula": "6000000000 × (1 + 0)"
         },
         {
          "label": "نقدی بودجه",
          "value": "4800000000",
          "formula": "c × R = 0.800000 × R"
         }
        ],
        "method": "growth",
        "warnings": [],
        "collectible": "6000000000",
        "collection_rate": "0.800000"
       },
       "computed_at": "2026-10-27T07:29:53.111121+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "485249f4-a591-42ca-8e68-a19d1c4007bb",
      "chart_code": "1.07",
      "title": "کمک شرکت استانی",
      "kind": "source",
      "class": null,
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "40000000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": "40000000000",
      "collection_rate": "1",
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "23333333331",
        "approved": "40000000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "fixed",
       "params": {
        "amount": 40000000000
       },
       "result": {
        "cash": "40000000000",
        "extra": {},
        "steps": [
         {
          "label": "مبلغ ثابت",
          "value": "40000000000",
          "formula": "ورودی"
         },
         {
          "label": "نقدی بودجه",
          "value": "40000000000",
          "formula": "c × R = 1.000000 × R"
         }
        ],
        "method": "fixed",
        "warnings": [],
        "collectible": "40000000000",
        "collection_rate": "1"
       },
       "computed_at": "2026-10-27T07:29:53.118791+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "7dbec8db-2a24-4886-8843-838e3451b8c3",
      "chart_code": "4.01.01",
      "title": "حقوق اداری",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "42235200000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "24777984000",
        "approved": "42235200000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "payroll",
       "params": {
        "groups": [
         {
          "headcount": 6,
          "monthly_salary": 350000000
         }
        ]
       },
       "result": {
        "cash": "42235200000",
        "extra": {},
        "steps": [
         {
          "label": "گروه شغلی",
          "value": "42235200000",
          "formula": "6×(1+0)×350000000×(1+0.20)×[12(1+0.23+0)+2]"
         }
        ],
        "method": "payroll",
        "warnings": [],
        "collectible": "42235200000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.125653+00:00"
      },
      "updated_at": "2026-10-27T07:29:52.848003+00:00"
     },
     {
      "id": "da4ce022-f0da-4be8-8299-cff0f7da779c",
      "chart_code": "4.01.02",
      "title": "حقوق خدماتی و نگهبانی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "64162560000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "38394875904",
        "approved": "64162560000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "payroll",
       "params": {
        "groups": [
         {
          "overtime": "0.05",
          "headcount": 14,
          "monthly_salary": 220000000
         }
        ]
       },
       "result": {
        "cash": "64162560000",
        "extra": {},
        "steps": [
         {
          "label": "گروه شغلی",
          "value": "64162560000",
          "formula": "14×(1+0)×220000000×(1+0.20)×[12(1+0.23+0.05)+2]"
         }
        ],
        "method": "payroll",
        "warnings": [],
        "collectible": "64162560000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.132019+00:00"
      },
      "updated_at": "2026-10-27T07:29:52.848003+00:00"
     },
     {
      "id": "ad1cac09-6139-4b1e-a827-cafa582811de",
      "chart_code": "4.02",
      "title": "انرژی و آب مصرفی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "11700000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "8531250000",
        "approved": "12600000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "energy",
       "params": {
        "items": [
         {
          "consumption": 9000000000
         }
        ]
       },
       "result": {
        "cash": "11700000000",
        "extra": {},
        "steps": [
         {
          "label": "حامل",
          "value": "11700000000",
          "formula": "9000000000×1×(1+0.30)"
         }
        ],
        "method": "energy",
        "warnings": [],
        "collectible": "11700000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.137174+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "9417b61d-0815-4d4d-bc37-d5ae1bd42b46",
      "chart_code": "4.03",
      "title": "نگهداری و تعمیرات",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "22100000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "7735000000",
        "approved": "21200000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "maintenance",
       "params": {
        "assets": [
         {
          "type": "asphalt",
          "replacement_value": 400000000000
         },
         {
          "type": "water_sewer",
          "replacement_value": 300000000000
         },
         {
          "type": "building",
          "replacement_value": 60000000000
         },
         {
          "type": "machinery",
          "replacement_value": 40000000000
         }
        ]
       },
       "result": {
        "cash": "22100000000",
        "extra": {},
        "steps": [
         {
          "label": "معابر آسفالتی",
          "value": "12000000000",
          "formula": "400000000000×0.03"
         },
         {
          "label": "شبکهٔ آب و فاضلاب",
          "value": "6000000000",
          "formula": "300000000000×0.02"
         },
         {
          "label": "ساختمان",
          "value": "900000000",
          "formula": "60000000000×0.015"
         },
         {
          "label": "ماشین‌آلات",
          "value": "3200000000",
          "formula": "40000000000×0.08"
         }
        ],
        "method": "maintenance",
        "warnings": [],
        "collectible": "22100000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.145996+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "37591195-0935-4a16-a2b4-02dc069e2307",
      "chart_code": "4.04",
      "title": "قراردادهای خدماتی",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "22500000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "13125000000",
        "approved": "22500000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "service_contract",
       "params": {
        "current_amount": 18000000000
       },
       "result": {
        "cash": "22500000000",
        "extra": {},
        "steps": [
         {
          "label": "قرارداد جاری",
          "value": "22500000000",
          "formula": "18000000000×(1+0.25)×12/12"
         },
         {
          "label": "قرارداد جدید",
          "value": "0",
          "formula": "0×12/12"
         }
        ],
        "method": "service_contract",
        "warnings": [],
        "collectible": "22500000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.154537+00:00"
      },
      "updated_at": "2026-10-27T07:29:52.848003+00:00"
     },
     {
      "id": "6f73a5aa-9cfd-4aae-9620-df092341cff8",
      "chart_code": "4.05",
      "title": "اداری و سایر",
      "kind": "use",
      "class": "opex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "5200000000",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "2730000000",
        "approved": "5200000000"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "growth",
       "params": {
        "growth": "0.30",
        "actual_prev": 4000000000
       },
       "result": {
        "cash": "5200000000",
        "extra": {},
        "steps": [
         {
          "label": "رشد",
          "value": "5200000000",
          "formula": "4000000000×(1+0.30)"
         }
        ],
        "method": "growth",
        "warnings": [],
        "collectible": "5200000000",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.159410+00:00"
      },
      "updated_at": "2026-10-27T07:29:52.848003+00:00"
     },
     {
      "id": "2aaac9b9-7f1a-4c3e-88dc-39d46f653cf5",
      "chart_code": "5.01",
      "title": "آسفالت و معابر",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "0",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "99216886736",
        "approved": "242980130788"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "0",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "0",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "0",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.166921+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "05bba9ae-8849-4f92-a3c5-a495964cdb76",
      "chart_code": "5.02",
      "title": "دیوار و حصار",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "0",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "24285116041",
        "approved": "104079068761"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "0",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "0",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "0",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.177255+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     },
     {
      "id": "2c670ddf-cde1-4711-916c-21a8b6ef4c3e",
      "chart_code": "5.05",
      "title": "ساختمان اداری",
      "kind": "use",
      "class": "capex",
      "is_sustainable": false,
      "activity_id": null,
      "region": null,
      "amount_proposed": "94019381817",
      "amount_approved": null,
      "amount_current": null,
      "amount_collectible": null,
      "collection_rate": null,
      "is_cash": true,
      "is_carry_over": false,
      "funding_line_id": null,
      "seasonality": null,
      "history": [
       {
        "year": 1405,
        "actual": "34531809986",
        "approved": "69643986532"
       }
      ],
      "note": null,
      "closing_note": null,
      "driver": {
       "method": "projects",
       "params": {},
       "result": {
        "cash": "94019381817",
        "extra": {},
        "steps": [
         {
          "label": "جمع K_y پروژه‌های ردیف",
          "value": "94019381817",
          "formula": "Σ K_y"
         }
        ],
        "method": "projects",
        "warnings": [],
        "collectible": "94019381817",
        "collection_rate": null
       },
       "computed_at": "2026-10-27T07:29:53.187938+00:00"
      },
      "updated_at": "2026-10-27T07:29:53.053125+00:00"
     }
    ],
    "totals": {
     "1": "261917141817",
     "1.01": "192157141817",
     "kind:source": "261917141817",
     "1.02": "5760000000",
     "1.03": "19200000000",
     "1.06": "4800000000",
     "1.07": "40000000000",
     "4": "167897760000",
     "4.01": "106397760000",
     "kind:use": "261917141817",
     "class:opex": "167897760000",
     "4.02": "11700000000",
     "4.03": "22100000000",
     "4.04": "22500000000",
     "4.05": "5200000000",
     "5": "94019381817",
     "5.01": "0",
     "class:capex": "94019381817",
     "5.02": "0",
     "5.05": "94019381817"
    }
   },
   "validation": {
    "at": "2026-10-27T07:29:53.336182+00:00",
    "row_version": 16,
    "totals": {
     "total_sources": "261917141817",
     "total_uses": "261917141817",
     "sustainable_revenue": "217117141817",
     "debt_service": "0",
     "shared_opex": "167897760000"
    },
    "results": [
     {
      "code": "B01",
      "title": "توازن منابع و مصارف نقدی",
      "severity": "error",
      "legal_ref": null,
      "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, cash=true)",
        "value": "261917141817"
       },
       {
        "term": "sum(kind=use, cash=true)",
        "value": "261917141817"
       }
      ],
      "sides": {
       "left": "261917141817.000000",
       "right": "261917141817.000000"
      },
      "offenders": []
     },
     {
      "code": "B02",
      "title": "توازن ردیف‌های غیرنقدی",
      "severity": "error",
      "legal_ref": null,
      "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, cash=false)",
        "value": "0"
       },
       {
        "term": "sum(kind=use, cash=false)",
        "value": "0"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.000000"
      },
      "offenders": []
     },
     {
      "code": "B04",
      "title": "جاری از محل درآمد پایدار",
      "severity": "warning",
      "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
      "expr": "sum(class=opex) <= sustainable_revenue",
      "status": "pass",
      "trace": [
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       },
       {
        "term": "sustainable_revenue",
        "value": "217117141817"
       }
      ],
      "sides": {
       "left": "167897760000.000000",
       "right": "217117141817.000000"
      },
      "offenders": []
     },
     {
      "code": "B05",
      "title": "فروش دارایی و وام فقط برای عمرانی",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, code=2*,3*)",
        "value": "0"
       },
       {
        "term": "sum(class=capex)",
        "value": "94019381817"
       },
       {
        "term": "sum(kind=use, code=6*)",
        "value": "0"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "94019381817.000000"
      },
      "offenders": []
     },
     {
      "code": "B06",
      "title": "سقف سهم حقوق از جاری",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
      "status": "fail",
      "trace": [
       {
        "term": "sum(kind=use, code=4.01*)",
        "value": "106397760000"
       },
       {
        "term": "sum(class=opex)",
        "value": "167897760000"
       }
      ],
      "sides": {
       "left": "0.633706",
       "right": "0.600000"
      },
      "offenders": []
     },
     {
      "code": "B07",
      "title": "سقف خدمت بدهی",
      "severity": "warning",
      "legal_ref": null,
      "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
      "status": "pass",
      "trace": [
       {
        "term": "debt_service",
        "value": "0"
       },
       {
        "term": "sum(kind=source, code=1*)",
        "value": "261917141817"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.150000"
      },
      "offenders": []
     },
     {
      "code": "B08",
      "title": "پوشش هزینهٔ مشترک با شارژ",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=source, code=1.01*)",
        "value": "192157141817"
       },
       {
        "term": "shared_opex",
        "value": "167897760000"
       }
      ],
      "sides": {
       "left": "1.144489",
       "right": "1.000000"
      },
      "offenders": []
     },
     {
      "code": "B09",
      "title": "اولویت پروژه‌های ادامه‌دار",
      "severity": "warning",
      "legal_ref": null,
      "expr": "builtin:continuing_projects_first",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B10",
      "title": "پروژهٔ کامل",
      "severity": "error",
      "legal_ref": null,
      "expr": "builtin:project_complete",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B11",
      "title": "نرخ وصول وارد شده",
      "severity": "error",
      "legal_ref": null,
      "expr": "builtin:collection_rate_set",
      "status": "pass",
      "offenders": [],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B12",
      "title": "برآورد خوش‌بینانه",
      "severity": "warning",
      "legal_ref": null,
      "expr": "builtin:optimistic_estimate",
      "status": "fail",
      "offenders": [
       {
        "line_id": "138de7da-b159-4b7f-9f97-7f387d6c1241",
        "code": "1.06",
        "message": "برآورد خوش‌بینانه: نسبت تحقق تاریخی این ردیف پایین است"
       }
      ],
      "trace": [],
      "sides": {}
     },
     {
      "code": "B13",
      "title": "سقف اعتبار پیش‌بینی‌نشده",
      "severity": "warning",
      "legal_ref": null,
      "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
      "status": "pass",
      "trace": [
       {
        "term": "sum(kind=use, code=4.99*)",
        "value": "0"
       },
       {
        "term": "sum(kind=use)",
        "value": "261917141817"
       }
      ],
      "sides": {
       "left": "0.000000",
       "right": "0.030000"
      },
      "offenders": []
     }
    ],
    "can_submit": true,
    "blocking": [],
    "balance_gap": "0"
   },
   "projects": [
    {
     "id": "dc045167-5647-41fc-8dda-c967043ee774",
     "line_id": "2c670ddf-cde1-4711-916c-21a8b6ef4c3e",
     "title": "ساختمان اداری ۶۰۰ مترمربع",
     "location": {
      "text": "شهرک صنعتی — فاز ۲"
     },
     "pattern": "building",
     "inputs": {
      "area": 600,
      "price_per_m2": 180000000
     },
     "start_year": 1405,
     "start_month": 1,
     "duration_months": 24,
     "base_year": 1405,
     "curve": "linear",
     "contingency": null,
     "design": null,
     "site_cost": "0",
     "inflation": null,
     "k0": "119880000000",
     "total_cost": "163663368349",
     "cost_by_year": {
      "1405": "69643986532",
      "1406": "94019381817"
     },
     "boq": [
      {
       "qty": "600",
       "unit": "مترمربع",
       "price": "180000000",
       "title": "ساختمان ()",
       "amount": "108000000000"
      }
     ],
     "progress_pct": "0.000000",
     "is_continuing": true,
     "priority": 100,
     "owner_unit_id": null
    }
   ],
   "changes": [],
   "history": [
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "2aaac9b9-7f1a-4c3e-88dc-39d46f653cf5",
     "action": "compute",
     "field": "amount_proposed",
     "old": "242980130788",
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "ad1cac09-6139-4b1e-a827-cafa582811de",
     "action": "compute",
     "field": "amount_proposed",
     "old": "12600000000",
     "new": "11700000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "9417b61d-0815-4d4d-bc37-d5ae1bd42b46",
     "action": "compute",
     "field": "amount_proposed",
     "old": "21200000000",
     "new": "22100000000",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "07cc793c-550e-46d6-b709-c8a6998ab3b8",
     "action": "compute",
     "field": "amount_proposed",
     "old": "502840946081",
     "new": "180157141817",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "05bba9ae-8849-4f92-a3c5-a495964cdb76",
     "action": "compute",
     "field": "amount_proposed",
     "old": "104079068761",
     "new": "0",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:53.053125+00:00",
     "entity": "line",
     "entity_id": "2c670ddf-cde1-4711-916c-21a8b6ef4c3e",
     "action": "compute",
     "field": "amount_proposed",
     "old": "69643986532",
     "new": "94019381817",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    },
    {
     "at": "2026-10-27T07:29:52.848003+00:00",
     "entity": "budget",
     "entity_id": "35f29100-0806-4178-b551-59122dea35c9",
     "action": "create",
     "field": "origin",
     "old": null,
     "new": "copy_approved",
     "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
     "actor_name": "رضا کریمی"
    }
   ],
   "compare": {
    "years": [
     {
      "year": 1404,
      "budget_id": null,
      "status": null
     },
     {
      "year": 1405,
      "budget_id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
      "status": "in_execution",
      "version_no": 1,
      "has_actual": true
     }
    ],
    "current": {
     "budget_id": "35f29100-0806-4178-b551-59122dea35c9",
     "fiscal_year": 1406,
     "status": "draft",
     "title": "بودجهٔ سال ۱۴۰۶",
     "version_no": 1
    },
    "rows": [
     {
      "code": "1",
      "level": 1,
      "title": "منابع عمومی (درآمدها)",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "584600946081",
        "actual": "270505350252"
       }
      },
      "current": "261917141817"
     },
     {
      "code": "1.01",
      "level": 2,
      "title": "حق شارژ",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "514840946081",
        "actual": "233620016923"
       }
      },
      "current": "192157141817"
     },
     {
      "code": "1.02",
      "level": 2,
      "title": "حق عضویت",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "5760000000",
        "actual": "3191999998"
       }
      },
      "current": "5760000000"
     },
     {
      "code": "1.03",
      "level": 2,
      "title": "بهای آب و فاضلاب",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "19200000000",
        "actual": "7840000000"
       }
      },
      "current": "19200000000"
     },
     {
      "code": "1.06",
      "level": 2,
      "title": "اجاره و درآمد دارایی",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "4800000000",
        "actual": "2520000000"
       }
      },
      "current": "4800000000"
     },
     {
      "code": "1.07",
      "level": 2,
      "title": "کمک شرکت استانی",
      "kind": "source",
      "values": {
       "1405": {
        "approved": "40000000000",
        "actual": "23333333331"
       }
      },
      "current": "40000000000"
     },
     {
      "code": "4",
      "level": 1,
      "title": "هزینه‌های جاری",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "167897760000",
        "actual": "95294109904"
       }
      },
      "current": "167897760000"
     },
     {
      "code": "4.01",
      "level": 2,
      "title": "حقوق و دستمزد",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "106397760000",
        "actual": "63172859904"
       }
      },
      "current": "106397760000"
     },
     {
      "code": "4.02",
      "level": 2,
      "title": "انرژی و آب مصرفی",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "12600000000",
        "actual": "8531250000"
       }
      },
      "current": "11700000000"
     },
     {
      "code": "4.03",
      "level": 2,
      "title": "نگهداری و تعمیرات",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "21200000000",
        "actual": "7735000000"
       }
      },
      "current": "22100000000"
     },
     {
      "code": "4.04",
      "level": 2,
      "title": "قراردادهای خدماتی",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "22500000000",
        "actual": "13125000000"
       }
      },
      "current": "22500000000"
     },
     {
      "code": "4.05",
      "level": 2,
      "title": "اداری و سایر",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "5200000000",
        "actual": "2730000000"
       }
      },
      "current": "5200000000"
     },
     {
      "code": "5",
      "level": 1,
      "title": "تملک دارایی‌های سرمایه‌ای (عمرانی)",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "416703186081",
        "actual": "158033812763"
       }
      },
      "current": "94019381817"
     },
     {
      "code": "5.01",
      "level": 2,
      "title": "آسفالت و معابر",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "242980130788",
        "actual": "99216886736"
       }
      },
      "current": "0"
     },
     {
      "code": "5.02",
      "level": 2,
      "title": "دیوار و حصار",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "104079068761",
        "actual": "24285116041"
       }
      },
      "current": "0"
     },
     {
      "code": "5.05",
      "level": 2,
      "title": "ساختمان اداری",
      "kind": "use",
      "values": {
       "1405": {
        "approved": "69643986532",
        "actual": "34531809986"
       }
      },
      "current": "94019381817"
     }
    ]
   }
  }
 },
 "draft_example": {
  "budget": {
   "id": "6678e8c8-39ad-4a3f-963e-d4409cb922f3",
   "org_id": "f03a88fb-9e6b-4d75-872f-2bbe4b36125a",
   "fiscal_year": 1405,
   "version_no": 1,
   "title": "بودجهٔ سال 1405",
   "status": "draft",
   "origin": "empty",
   "is_locked": false,
   "base_budget_id": null,
   "assumptions": {
    "insurance": "0.23",
    "bonus_months": "2",
    "salary_increase": "0.20",
    "contract_adjustment": "0.25",
    "contractor_inflation": "0.35",
    "energy_tariff_growth": "0.30"
   },
   "approved_at": null,
   "approved_by_body": null,
   "approval_ref": null,
   "submitted_at": null,
   "closed_at": null,
   "row_version": 34,
   "review_log": [],
   "last_validation": null,
   "created_at": "2026-10-27T07:29:45.952420+00:00",
   "lines": [
    {
     "id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
     "chart_code": "1.01.01",
     "title": "حق شارژ",
     "kind": "source",
     "class": null,
     "is_sustainable": true,
     "activity_id": null,
     "region": null,
     "amount_proposed": "502840946081",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "628551182601",
     "collection_rate": "0.800000",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "cost_recovery",
      "params": {
       "classes": [
        {
         "area": 400000,
         "name": "صنعتی",
         "weight": 1,
         "occupancy": "0.85"
        },
        {
         "area": 20000,
         "name": "تجاری",
         "weight": "1.5",
         "occupancy": "0.90"
        },
        {
         "area": 180000,
         "name": "زمین خالی",
         "weight": "0.3",
         "occupancy": 1
        }
       ],
       "current_rate": 100000,
       "collection_rate": "0.80"
      },
      "result": {
       "cash": "502840946081",
       "extra": {
        "by_class": [
         {
          "name": "صنعتی",
          "monthly_now": "40000000000",
          "monthly_proposed": "49766522771"
         },
         {
          "name": "تجاری",
          "monthly_now": "3000000000",
          "monthly_proposed": "3732489208"
         },
         {
          "name": "زمین خالی",
          "monthly_now": "5400000000",
          "monthly_proposed": "6718480574"
         }
        ],
        "current_rate": "100000",
        "proposed_rate": "124416",
        "weighted_area": "421000",
        "rate_change_pct": "0.244163",
        "proposed_rate_exact": "124416.3069281967537608867775138558986540"
       },
       "steps": [
        {
         "label": "هزینهٔ مشترک قابل‌جبران (C)",
         "value": "584600946081",
         "formula": "از بودجه"
        },
        {
         "label": "سایر منابع نقدی (O)",
         "value": "81760000000",
         "formula": "از بودجه"
        },
        {
         "label": "متراژ وزنی فعال",
         "value": "421000",
         "formula": "Σ A·w·u"
        },
        {
         "label": "نرخ پیشنهادی r*",
         "value": "124416.3069281967537608867775138558986540",
         "formula": "(584600946081 − 81760000000) / (12 × 0.80 × 421000.000)"
        },
        {
         "label": "شارژ قابل‌وصول",
         "value": "628551182601.2500000000000000000000000000",
         "formula": "12 × r* × ΣAwu"
        },
        {
         "label": "نقدی بودجه",
         "value": "502840946081",
         "formula": "c × R = 0.80 × R"
        }
       ],
       "method": "cost_recovery",
       "warnings": [],
       "collectible": "628551182601.2500000000000000000000000000",
       "collection_rate": "0.80"
      },
      "computed_at": "2026-10-27T07:29:49.356729+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "c2671b05-e2d4-42f8-914e-1b519180a138",
     "chart_code": "1.01.09",
     "title": "وصول معوقات شارژ",
     "kind": "source",
     "class": null,
     "is_sustainable": true,
     "activity_id": null,
     "region": null,
     "amount_proposed": "12000000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "12000000000",
     "collection_rate": "1",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "arrears",
      "params": {},
      "result": {
       "cash": "12000000000",
       "extra": {},
       "steps": [
        {
         "label": "وصول معوقات",
         "value": "12000000000",
         "formula": "Σ c_j·D_j"
        },
        {
         "label": "نقدی بودجه",
         "value": "12000000000",
         "formula": "c × R = 1 × R"
        }
       ],
       "method": "arrears",
       "warnings": [],
       "collectible": "12000000000",
       "collection_rate": "1"
      },
      "computed_at": "2026-10-27T07:29:49.206371+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "8962974a-7829-4845-9855-6534603e704c",
     "chart_code": "1.02",
     "title": "حق عضویت",
     "kind": "source",
     "class": null,
     "is_sustainable": true,
     "activity_id": null,
     "region": null,
     "amount_proposed": "5760000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "7200000000",
     "collection_rate": "0.800000",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "count_x_fee",
      "params": {
       "fee": 30000000,
       "count": 240
      },
      "result": {
       "cash": "5760000000",
       "extra": {},
       "steps": [
        {
         "label": "تعداد × مبلغ",
         "value": "7200000000",
         "formula": "240 × 30000000"
        },
        {
         "label": "نقدی بودجه",
         "value": "5760000000",
         "formula": "c × R = 0.800000 × R"
        }
       ],
       "method": "count_x_fee",
       "warnings": [],
       "collectible": "7200000000",
       "collection_rate": "0.800000"
      },
      "computed_at": "2026-10-27T07:29:49.222267+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
     "chart_code": "1.03",
     "title": "بهای آب و فاضلاب",
     "kind": "source",
     "class": null,
     "is_sustainable": true,
     "activity_id": null,
     "region": null,
     "amount_proposed": "19200000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "24000000000",
     "collection_rate": "0.800000",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "metered",
      "params": {
       "price": 20000,
       "volume": 1200000
      },
      "result": {
       "cash": "19200000000",
       "extra": {},
       "steps": [
        {
         "label": "جمع قبوض پلکانی",
         "value": "24000000000",
         "formula": "Σ Σ p_i·max(0, min(Q,q_i) − q_{i−1})"
        },
        {
         "label": "نقدی بودجه",
         "value": "19200000000",
         "formula": "c × R = 0.800000 × R"
        }
       ],
       "method": "metered",
       "warnings": [],
       "collectible": "24000000000",
       "collection_rate": "0.800000"
      },
      "computed_at": "2026-10-27T07:29:49.234545+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
     "chart_code": "1.06",
     "title": "اجاره و درآمد دارایی",
     "kind": "source",
     "class": null,
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "4800000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "6000000000",
     "collection_rate": "0.800000",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "growth",
      "params": {
       "growth": 0,
       "actual_prev": 6000000000
      },
      "result": {
       "cash": "4800000000",
       "extra": {
        "realism": {
         "reasons": [],
         "optimistic": false,
         "historical_realization": null
        }
       },
       "steps": [
        {
         "label": "رشد ساده",
         "value": "6000000000",
         "formula": "6000000000 × (1 + 0)"
        },
        {
         "label": "نقدی بودجه",
         "value": "4800000000",
         "formula": "c × R = 0.800000 × R"
        }
       ],
       "method": "growth",
       "warnings": [],
       "collectible": "6000000000",
       "collection_rate": "0.800000"
      },
      "computed_at": "2026-10-27T07:29:49.247309+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "6b94679e-66a7-4a58-9070-94c4b3272098",
     "chart_code": "1.07",
     "title": "کمک شرکت استانی",
     "kind": "source",
     "class": null,
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "40000000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": "40000000000",
     "collection_rate": "1",
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "fixed",
      "params": {
       "amount": 40000000000
      },
      "result": {
       "cash": "40000000000",
       "extra": {},
       "steps": [
        {
         "label": "مبلغ ثابت",
         "value": "40000000000",
         "formula": "ورودی"
        },
        {
         "label": "نقدی بودجه",
         "value": "40000000000",
         "formula": "c × R = 1 × R"
        }
       ],
       "method": "fixed",
       "warnings": [],
       "collectible": "40000000000",
       "collection_rate": "1"
      },
      "computed_at": "2026-10-27T07:29:49.260360+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
     "chart_code": "4.01.01",
     "title": "حقوق اداری",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "42235200000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "payroll",
      "params": {
       "groups": [
        {
         "headcount": 6,
         "monthly_salary": 350000000
        }
       ]
      },
      "result": {
       "cash": "42235200000",
       "extra": {},
       "steps": [
        {
         "label": "گروه شغلی",
         "value": "42235200000",
         "formula": "6×(1+0)×350000000×(1+0.20)×[12(1+0.23+0)+2]"
        }
       ],
       "method": "payroll",
       "warnings": [],
       "collectible": "42235200000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.271444+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
     "chart_code": "4.01.02",
     "title": "حقوق خدماتی و نگهبانی",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "64162560000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "payroll",
      "params": {
       "groups": [
        {
         "overtime": "0.05",
         "headcount": 14,
         "monthly_salary": 220000000
        }
       ]
      },
      "result": {
       "cash": "64162560000",
       "extra": {},
       "steps": [
        {
         "label": "گروه شغلی",
         "value": "64162560000",
         "formula": "14×(1+0)×220000000×(1+0.20)×[12(1+0.23+0.05)+2]"
        }
       ],
       "method": "payroll",
       "warnings": [],
       "collectible": "64162560000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.281770+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
     "chart_code": "4.02",
     "title": "انرژی و آب مصرفی",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "11700000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "energy",
      "params": {
       "items": [
        {
         "consumption": 9000000000
        }
       ]
      },
      "result": {
       "cash": "11700000000",
       "extra": {},
       "steps": [
        {
         "label": "حامل",
         "value": "11700000000",
         "formula": "9000000000×1×(1+0.30)"
        }
       ],
       "method": "energy",
       "warnings": [],
       "collectible": "11700000000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.290855+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "275db7f1-feed-44d4-8656-8057523986f2",
     "chart_code": "4.03",
     "title": "نگهداری و تعمیرات",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "22100000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "maintenance",
      "params": {
       "assets": [
        {
         "type": "asphalt",
         "replacement_value": 400000000000
        },
        {
         "type": "water_sewer",
         "replacement_value": 300000000000
        },
        {
         "type": "building",
         "replacement_value": 60000000000
        },
        {
         "type": "machinery",
         "replacement_value": 40000000000
        }
       ]
      },
      "result": {
       "cash": "22100000000",
       "extra": {},
       "steps": [
        {
         "label": "معابر آسفالتی",
         "value": "12000000000",
         "formula": "400000000000×0.03"
        },
        {
         "label": "شبکهٔ آب و فاضلاب",
         "value": "6000000000",
         "formula": "300000000000×0.02"
        },
        {
         "label": "ساختمان",
         "value": "900000000",
         "formula": "60000000000×0.015"
        },
        {
         "label": "ماشین‌آلات",
         "value": "3200000000",
         "formula": "40000000000×0.08"
        }
       ],
       "method": "maintenance",
       "warnings": [],
       "collectible": "22100000000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.299302+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
     "chart_code": "4.04",
     "title": "قراردادهای خدماتی",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "22500000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "service_contract",
      "params": {
       "current_amount": 18000000000
      },
      "result": {
       "cash": "22500000000",
       "extra": {},
       "steps": [
        {
         "label": "قرارداد جاری",
         "value": "22500000000",
         "formula": "18000000000×(1+0.25)×12/12"
        },
        {
         "label": "قرارداد جدید",
         "value": "0",
         "formula": "0×12/12"
        }
       ],
       "method": "service_contract",
       "warnings": [],
       "collectible": "22500000000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.309109+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
     "chart_code": "4.05",
     "title": "اداری و سایر",
     "kind": "use",
     "class": "opex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "5200000000",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "growth",
      "params": {
       "growth": "0.30",
       "actual_prev": 4000000000
      },
      "result": {
       "cash": "5200000000",
       "extra": {},
       "steps": [
        {
         "label": "رشد",
         "value": "5200000000",
         "formula": "4000000000×(1+0.30)"
        }
       ],
       "method": "growth",
       "warnings": [],
       "collectible": "5200000000",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.319658+00:00"
     },
     "updated_at": "2026-10-27T07:29:49.162123+00:00"
    },
    {
     "id": "8eff4198-b316-4b6c-8080-dd108561561b",
     "chart_code": "5.01",
     "title": "آسفالت و معابر",
     "kind": "use",
     "class": "capex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "242980130788",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "projects",
      "params": {},
      "result": {
       "cash": "242980130788",
       "extra": {},
       "steps": [
        {
         "label": "جمع K_y پروژه‌های ردیف",
         "value": "242980130788",
         "formula": "Σ K_y"
        }
       ],
       "method": "projects",
       "warnings": [],
       "collectible": "242980130788",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.333760+00:00"
     },
     "updated_at": "2026-10-27T07:29:47.579042+00:00"
    },
    {
     "id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
     "chart_code": "5.02",
     "title": "دیوار و حصار",
     "kind": "use",
     "class": "capex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "104079068761",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "projects",
      "params": {},
      "result": {
       "cash": "104079068761",
       "extra": {},
       "steps": [
        {
         "label": "جمع K_y پروژه‌های ردیف",
         "value": "104079068761",
         "formula": "Σ K_y"
        }
       ],
       "method": "projects",
       "warnings": [],
       "collectible": "104079068761",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.342898+00:00"
     },
     "updated_at": "2026-10-27T07:29:47.759274+00:00"
    },
    {
     "id": "3c81be76-7081-44b1-a424-a9765bc625e4",
     "chart_code": "5.05",
     "title": "ساختمان اداری",
     "kind": "use",
     "class": "capex",
     "is_sustainable": false,
     "activity_id": null,
     "region": null,
     "amount_proposed": "69643986532",
     "amount_approved": null,
     "amount_current": null,
     "amount_collectible": null,
     "collection_rate": null,
     "is_cash": true,
     "is_carry_over": false,
     "funding_line_id": null,
     "seasonality": null,
     "history": null,
     "note": null,
     "closing_note": null,
     "driver": {
      "method": "projects",
      "params": {},
      "result": {
       "cash": "69643986532",
       "extra": {},
       "steps": [
        {
         "label": "جمع K_y پروژه‌های ردیف",
         "value": "69643986532",
         "formula": "Σ K_y"
        }
       ],
       "method": "projects",
       "warnings": [],
       "collectible": "69643986532",
       "collection_rate": null
      },
      "computed_at": "2026-10-27T07:29:49.350863+00:00"
     },
     "updated_at": "2026-10-27T07:29:47.909464+00:00"
    }
   ],
   "totals": {
    "1": "584600946081",
    "1.01": "514840946081",
    "kind:source": "584600946081",
    "1.02": "5760000000",
    "1.03": "19200000000",
    "1.06": "4800000000",
    "1.07": "40000000000",
    "4": "167897760000",
    "4.01": "106397760000",
    "kind:use": "584600946081",
    "class:opex": "167897760000",
    "4.02": "11700000000",
    "4.03": "22100000000",
    "4.04": "22500000000",
    "4.05": "5200000000",
    "5": "416703186081",
    "5.01": "242980130788",
    "class:capex": "416703186081",
    "5.02": "104079068761",
    "5.05": "69643986532"
   }
  },
  "validation": {
   "at": "2026-10-27T07:29:49.494243+00:00",
   "row_version": 34,
   "totals": {
    "total_sources": "584600946081",
    "total_uses": "584600946081",
    "sustainable_revenue": "539800946081",
    "debt_service": "0",
    "shared_opex": "167897760000"
   },
   "results": [
    {
     "code": "B01",
     "title": "توازن منابع و مصارف نقدی",
     "severity": "error",
     "legal_ref": null,
     "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)",
     "status": "pass",
     "trace": [
      {
       "term": "sum(kind=source, cash=true)",
       "value": "584600946081"
      },
      {
       "term": "sum(kind=use, cash=true)",
       "value": "584600946081"
      }
     ],
     "sides": {
      "left": "584600946081.000000",
      "right": "584600946081.000000"
     },
     "offenders": []
    },
    {
     "code": "B02",
     "title": "توازن ردیف‌های غیرنقدی",
     "severity": "error",
     "legal_ref": null,
     "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)",
     "status": "pass",
     "trace": [
      {
       "term": "sum(kind=source, cash=false)",
       "value": "0"
      },
      {
       "term": "sum(kind=use, cash=false)",
       "value": "0"
      }
     ],
     "sides": {
      "left": "0.000000",
      "right": "0.000000"
     },
     "offenders": []
    },
    {
     "code": "B04",
     "title": "جاری از محل درآمد پایدار",
     "severity": "warning",
     "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)",
     "expr": "sum(class=opex) <= sustainable_revenue",
     "status": "pass",
     "trace": [
      {
       "term": "sum(class=opex)",
       "value": "167897760000"
      },
      {
       "term": "sustainable_revenue",
       "value": "539800946081"
      }
     ],
     "sides": {
      "left": "167897760000.000000",
      "right": "539800946081.000000"
     },
     "offenders": []
    },
    {
     "code": "B05",
     "title": "فروش دارایی و وام فقط برای عمرانی",
     "severity": "warning",
     "legal_ref": null,
     "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
     "status": "pass",
     "trace": [
      {
       "term": "sum(kind=source, code=2*,3*)",
       "value": "0"
      },
      {
       "term": "sum(class=capex)",
       "value": "416703186081"
      },
      {
       "term": "sum(kind=use, code=6*)",
       "value": "0"
      }
     ],
     "sides": {
      "left": "0.000000",
      "right": "416703186081.000000"
     },
     "offenders": []
    },
    {
     "code": "B06",
     "title": "سقف سهم حقوق از جاری",
     "severity": "warning",
     "legal_ref": null,
     "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60",
     "status": "fail",
     "trace": [
      {
       "term": "sum(kind=use, code=4.01*)",
       "value": "106397760000"
      },
      {
       "term": "sum(class=opex)",
       "value": "167897760000"
      }
     ],
     "sides": {
      "left": "0.633706",
      "right": "0.600000"
     },
     "offenders": []
    },
    {
     "code": "B07",
     "title": "سقف خدمت بدهی",
     "severity": "warning",
     "legal_ref": null,
     "expr": "debt_service / sum(kind=source, code=1*) <= 0.15",
     "status": "pass",
     "trace": [
      {
       "term": "debt_service",
       "value": "0"
      },
      {
       "term": "sum(kind=source, code=1*)",
       "value": "584600946081"
      }
     ],
     "sides": {
      "left": "0.000000",
      "right": "0.150000"
     },
     "offenders": []
    },
    {
     "code": "B08",
     "title": "پوشش هزینهٔ مشترک با شارژ",
     "severity": "warning",
     "legal_ref": null,
     "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00",
     "status": "pass",
     "trace": [
      {
       "term": "sum(kind=source, code=1.01*)",
       "value": "514840946081"
      },
      {
       "term": "shared_opex",
       "value": "167897760000"
      }
     ],
     "sides": {
      "left": "3.066396",
      "right": "1.000000"
     },
     "offenders": []
    },
    {
     "code": "B09",
     "title": "اولویت پروژه‌های ادامه‌دار",
     "severity": "warning",
     "legal_ref": null,
     "expr": "builtin:continuing_projects_first",
     "status": "pass",
     "offenders": [],
     "trace": [],
     "sides": {}
    },
    {
     "code": "B10",
     "title": "پروژهٔ کامل",
     "severity": "error",
     "legal_ref": null,
     "expr": "builtin:project_complete",
     "status": "pass",
     "offenders": [],
     "trace": [],
     "sides": {}
    },
    {
     "code": "B11",
     "title": "نرخ وصول وارد شده",
     "severity": "error",
     "legal_ref": null,
     "expr": "builtin:collection_rate_set",
     "status": "pass",
     "offenders": [],
     "trace": [],
     "sides": {}
    },
    {
     "code": "B12",
     "title": "برآورد خوش‌بینانه",
     "severity": "warning",
     "legal_ref": null,
     "expr": "builtin:optimistic_estimate",
     "status": "pass",
     "offenders": [],
     "trace": [],
     "sides": {}
    },
    {
     "code": "B13",
     "title": "سقف اعتبار پیش‌بینی‌نشده",
     "severity": "warning",
     "legal_ref": null,
     "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03",
     "status": "pass",
     "trace": [
      {
       "term": "sum(kind=use, code=4.99*)",
       "value": "0"
      },
      {
       "term": "sum(kind=use)",
       "value": "584600946081"
      }
     ],
     "sides": {
      "left": "0.000000",
      "right": "0.030000"
     },
     "offenders": []
    }
   ],
   "can_submit": true,
   "blocking": [],
   "balance_gap": "0"
  },
  "projects": [
   {
    "id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
    "line_id": "8eff4198-b316-4b6c-8080-dd108561561b",
    "title": "روکش آسفالت ۲ کیلومتر",
    "location": {
     "text": "شهرک صنعتی — فاز ۲"
    },
    "pattern": "overlay",
    "inputs": {
     "width": 12,
     "length": 2000,
     "thickness": "0.05",
     "milling_price": "800000",
     "price_per_ton": 60000000
    },
    "start_year": 1405,
    "start_month": 1,
    "duration_months": 12,
    "base_year": 1405,
    "curve": "linear",
    "contingency": null,
    "design": null,
    "site_cost": "0",
    "inflation": null,
    "k0": "209124000000",
    "total_cost": "242980130788",
    "cost_by_year": {
     "1405": "242980130788"
    },
    "boq": [
     {
      "qty": "2820.0000",
      "unit": "تن",
      "price": "60000000",
      "title": "آسفالت",
      "amount": "169200000000"
     },
     {
      "qty": "24000",
      "unit": "مترمربع",
      "price": "800000",
      "title": "تراش",
      "amount": "19200000000"
     }
    ],
    "progress_pct": "0.000000",
    "is_continuing": false,
    "priority": 100,
    "owner_unit_id": null
   },
   {
    "id": "465baea8-19fc-4960-a8b9-b35582226dd2",
    "line_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
    "title": "دیوار بلوکی ۳ کیلومتر",
    "location": {
     "text": "شهرک صنعتی — فاز ۲"
    },
    "pattern": "wall",
    "inputs": {
     "doors": 4,
     "height": "2.5",
     "length": 3000,
     "door_price": 300000000,
     "price_per_m2": 9000000,
     "footing_price": 4000000
    },
    "start_year": 1405,
    "start_month": 1,
    "duration_months": 12,
    "base_year": 1405,
    "curve": "linear",
    "contingency": null,
    "design": null,
    "site_cost": "0",
    "inflation": null,
    "k0": "89577000000",
    "total_cost": "104079068761",
    "cost_by_year": {
     "1405": "104079068761"
    },
    "boq": [
     {
      "qty": "7500.0",
      "unit": "مترمربع",
      "price": "9000000",
      "title": "دیوار (بلوکی)",
      "amount": "67500000000"
     },
     {
      "qty": "3000",
      "unit": "متر",
      "price": "4000000",
      "title": "پی",
      "amount": "12000000000"
     },
     {
      "qty": "4",
      "unit": "عدد",
      "price": "300000000",
      "title": "درب",
      "amount": "1200000000"
     }
    ],
    "progress_pct": "0.000000",
    "is_continuing": false,
    "priority": 100,
    "owner_unit_id": null
   },
   {
    "id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
    "line_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
    "title": "ساختمان اداری ۶۰۰ مترمربع",
    "location": {
     "text": "شهرک صنعتی — فاز ۲"
    },
    "pattern": "building",
    "inputs": {
     "area": 600,
     "price_per_m2": 180000000
    },
    "start_year": 1405,
    "start_month": 1,
    "duration_months": 24,
    "base_year": 1405,
    "curve": "linear",
    "contingency": null,
    "design": null,
    "site_cost": "0",
    "inflation": null,
    "k0": "119880000000",
    "total_cost": "163663368349",
    "cost_by_year": {
     "1405": "69643986532",
     "1406": "94019381817"
    },
    "boq": [
     {
      "qty": "600",
      "unit": "مترمربع",
      "price": "180000000",
      "title": "ساختمان ()",
      "amount": "108000000000"
     }
    ],
    "progress_pct": "0.000000",
    "is_continuing": false,
    "priority": 100,
    "owner_unit_id": null
   }
  ],
  "changes": [],
  "history": [
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "12000000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "502840946081",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "5200000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "22500000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "22100000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "11700000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "64162560000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "d7ae5cef-de50-4ce6-b7b3-5ec7b8cf4eb8",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "42235200000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "40000000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "4800000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "19200000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:49.162123+00:00",
    "entity": "line",
    "entity_id": "8962974a-7829-4845-9855-6534603e704c",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "5760000000",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.947714+00:00",
    "entity": "line",
    "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.01.01",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.947714+00:00",
    "entity": "line",
    "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.947714+00:00",
    "entity": "driver",
    "entity_id": "4b507f5b-6a3b-4c06-b761-96cdf40ee2eb",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'cost_recovery', 'params': {'classes': [{'name': 'صنعتی', 'area': 400000, 'weight': 1, 'occupancy': '0.85'}, {'name': 'تجاری', 'area': 20000, 'weight': '1.5', 'occupancy': '0.90'}, {'name': 'زمین خالی', 'area': 180000, 'weight': '0.3', 'occupancy': 1}], 'collection_rate': '0.80', 'current_rate': 100000}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.765842+00:00",
    "entity": "line",
    "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.01.09",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.765842+00:00",
    "entity": "line",
    "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.765842+00:00",
    "entity": "driver",
    "entity_id": "c2671b05-e2d4-42f8-914e-1b519180a138",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'arrears', 'params': {}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.548471+00:00",
    "entity": "line",
    "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.07",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.548471+00:00",
    "entity": "line",
    "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.548471+00:00",
    "entity": "driver",
    "entity_id": "6b94679e-66a7-4a58-9070-94c4b3272098",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'fixed', 'params': {'amount': 40000000000}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.353868+00:00",
    "entity": "line",
    "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.06",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.353868+00:00",
    "entity": "line",
    "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.353868+00:00",
    "entity": "driver",
    "entity_id": "401cf485-db1d-41c9-8a0b-27aa9b31edcf",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'growth', 'params': {'actual_prev': 6000000000, 'growth': 0}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.209072+00:00",
    "entity": "line",
    "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.03",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.209072+00:00",
    "entity": "line",
    "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.209072+00:00",
    "entity": "driver",
    "entity_id": "55324f53-d3b6-45ba-8544-70f1ab1a05ec",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'metered', 'params': {'volume': 1200000, 'price': 20000}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.029651+00:00",
    "entity": "line",
    "entity_id": "8962974a-7829-4845-9855-6534603e704c",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "1.02",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.029651+00:00",
    "entity": "line",
    "entity_id": "8962974a-7829-4845-9855-6534603e704c",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:48.029651+00:00",
    "entity": "driver",
    "entity_id": "8962974a-7829-4845-9855-6534603e704c",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'count_x_fee', 'params': {'count': 240, 'fee': 30000000}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.909464+00:00",
    "entity": "line",
    "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "69643986532",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.909464+00:00",
    "entity": "driver",
    "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'projects', 'params': {}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.909464+00:00",
    "entity": "project",
    "entity_id": "3da62c45-8b3e-47b7-80b1-afc6e8e4b6a9",
    "action": "save",
    "field": "total_cost",
    "old": null,
    "new": "163663368349",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.759274+00:00",
    "entity": "project",
    "entity_id": "465baea8-19fc-4960-a8b9-b35582226dd2",
    "action": "save",
    "field": "total_cost",
    "old": null,
    "new": "104079068761",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.759274+00:00",
    "entity": "line",
    "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "104079068761",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.759274+00:00",
    "entity": "driver",
    "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'projects', 'params': {}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.579042+00:00",
    "entity": "driver",
    "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'projects', 'params': {}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.579042+00:00",
    "entity": "project",
    "entity_id": "ef85da79-7fd8-45c8-98cf-ce901a1692bf",
    "action": "save",
    "field": "total_cost",
    "old": null,
    "new": "242980130788",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.579042+00:00",
    "entity": "line",
    "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
    "action": "compute",
    "field": "amount_proposed",
    "old": "0",
    "new": "242980130788",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.409004+00:00",
    "entity": "line",
    "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.409004+00:00",
    "entity": "line",
    "entity_id": "3c81be76-7081-44b1-a424-a9765bc625e4",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "5.05",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.247953+00:00",
    "entity": "line",
    "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.247953+00:00",
    "entity": "line",
    "entity_id": "a564b34c-abb7-4c36-b393-9a2ee788dcb4",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "5.02",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.084782+00:00",
    "entity": "line",
    "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:47.084782+00:00",
    "entity": "line",
    "entity_id": "8eff4198-b316-4b6c-8080-dd108561561b",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "5.01",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.958873+00:00",
    "entity": "line",
    "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "4.05",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.958873+00:00",
    "entity": "line",
    "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.958873+00:00",
    "entity": "driver",
    "entity_id": "11d0649f-aad5-4703-aab0-67bcca9fef07",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'growth', 'params': {'actual_prev': 4000000000, 'growth': '0.30'}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.811255+00:00",
    "entity": "line",
    "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "4.04",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.811255+00:00",
    "entity": "line",
    "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.811255+00:00",
    "entity": "driver",
    "entity_id": "23eeab24-7f70-49e6-8c9a-5c2b4f50b603",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'service_contract', 'params': {'current_amount': 18000000000}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.649817+00:00",
    "entity": "line",
    "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "4.03",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.649817+00:00",
    "entity": "line",
    "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.649817+00:00",
    "entity": "driver",
    "entity_id": "275db7f1-feed-44d4-8656-8057523986f2",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'maintenance', 'params': {'assets': [{'type': 'asphalt', 'replacement_value': 400000000000}, {'type': 'water_sewer', 'replacement_value': 300000000000}, {'type': 'building', 'replacement_value': 60000000000}, {'type': 'machinery', 'replacement_value': 40000000000}]}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.511445+00:00",
    "entity": "line",
    "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "4.02",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.511445+00:00",
    "entity": "line",
    "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.511445+00:00",
    "entity": "driver",
    "entity_id": "18735dd1-891e-4811-b14e-80fe381b4ed9",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'energy', 'params': {'items': [{'consumption': 9000000000}]}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.207700+00:00",
    "entity": "line",
    "entity_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
    "action": "create",
    "field": "chart_code",
    "old": null,
    "new": "4.01.02",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.207700+00:00",
    "entity": "line",
    "entity_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
    "action": "create",
    "field": "amount_proposed",
    "old": null,
    "new": "0",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   },
   {
    "at": "2026-10-27T07:29:46.207700+00:00",
    "entity": "driver",
    "entity_id": "f14b09ba-edfe-4d9b-943e-0993b32fafd8",
    "action": "set",
    "field": "driver",
    "old": null,
    "new": "{'method': 'payroll', 'params': {'groups': [{'headcount': 14, 'monthly_salary': 220000000, 'overtime': '0.05'}]}}",
    "actor_id": "c0b7b3f7-4557-461d-92a6-da6e16107aad",
    "actor_name": "رضا کریمی"
   }
  ]
 }
};
