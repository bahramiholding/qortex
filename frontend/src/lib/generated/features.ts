// ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
// منبع: app.js › ORG_FEATURES / NAV / ROLE_LABEL
// بازتولید: node scripts/codegen.mjs
/* eslint-disable */

export type Role = 'super_admin' | 'org_admin' | 'project_manager' | 'analyst' | 'viewer';
export type OrgRole = 'org_admin' | 'project_manager' | 'analyst' | 'viewer';

export interface Feature {
  key: string; hash: string; label: string; icon: string;
  baseline: Role[]; grantable: boolean; grantableTo?: Role[]; note?: string;
}
export interface NavItem { hash: string; label: string; icon: string }

export const ROLES: Role[] = [
  "super_admin",
  "org_admin",
  "project_manager",
  "analyst",
  "viewer"
];
export const ORG_ROLES: OrgRole[] = [
  "org_admin",
  "project_manager",
  "analyst",
  "viewer"
];
export const ROLE_LABEL: Record<Role, string> = {
  "super_admin": "سوپرادمین (پنل لایسنس)",
  "org_admin": "مدیر سازمان",
  "project_manager": "مدیر پروژه",
  "analyst": "کارشناس",
  "viewer": "ناظر"
};
export const ROLE_PANEL: Record<Role, 'license' | 'admin'> = {
  "super_admin": "license",
  "org_admin": "admin",
  "project_manager": "admin",
  "analyst": "admin",
  "viewer": "admin"
};
export const ORG_FEATURES: Feature[] = [
  {
    "key": "dashboard",
    "hash": "#/dashboard",
    "label": "داشبورد",
    "icon": "dashboard",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "proposals",
    "hash": "#/proposals",
    "label": "طرح‌ها",
    "icon": "file",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "compare",
    "hash": "#/compare",
    "label": "مقایسه طرح‌ها",
    "icon": "trend",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "tickets",
    "hash": "#/tickets",
    "label": "تیکت‌های پشتیبانی",
    "icon": "message",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "profile",
    "hash": "#/profile",
    "label": "پروفایل من",
    "icon": "users",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "notifications",
    "hash": "#/notifications",
    "label": "نوتیفیکیشن‌ها",
    "icon": "bell",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "currency",
    "hash": "#/currency",
    "label": "ارز",
    "icon": "currency",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "settings",
    "hash": "#/settings",
    "label": "تنظیمات من",
    "icon": "settings",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": false
  },
  {
    "key": "users",
    "hash": "#/users",
    "label": "کاربران و دسترسی‌ها",
    "icon": "users",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "مشاهده و ویرایش اعضای سازمان و مجوزهایشان"
  },
  {
    "key": "roles",
    "hash": "#/roles",
    "label": "نقش‌ها و مجوزها",
    "icon": "lock",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "تعریف نقش سفارشی و ماتریس مجوزها"
  },
  {
    "key": "pipelines",
    "hash": "#/pipelines",
    "label": "خطوط نظارت و تأیید",
    "icon": "workflow",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "ساخت مراحل بررسی، انتخاب بازبین و مسیریابی طرح‌ها"
  },
  {
    "key": "teamTools",
    "hash": "#/team-tools",
    "label": "دپارتمان و دعوت و API",
    "icon": "cpu",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "دپارتمان‌ها، لینک دعوت، کلید API و نقش تیکت"
  },
  {
    "key": "orgHierarchy",
    "hash": "#/org-hierarchy",
    "label": "ارتباط سازمانی",
    "icon": "building",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "سلسله‌مراتب و ارتباط با سازمان‌های دیگر"
  },
  {
    "key": "backup",
    "hash": "#/backup",
    "label": "پشتیبان‌گیری",
    "icon": "download",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "گرفتن و دانلود نسخهٔ پشتیبان سازمان"
  },
  {
    "key": "myOrgs",
    "hash": "#/my-orgs",
    "label": "سازمان‌های من",
    "icon": "building2",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "عضویت‌های چندسازمانی و مدیریت اعضا"
  },
  {
    "key": "orgActivity",
    "hash": "#/org-activity",
    "label": "فعالیت اعضا",
    "icon": "shield",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "لاگ فعالیت اعضای سازمان"
  },
  {
    "key": "purchase",
    "hash": "#/purchase",
    "label": "خرید و تمدید لایسنس",
    "icon": "card",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "خرید پلن، پرداخت و تمدید — تصمیم مالی"
  },
  {
    "key": "trash",
    "hash": "#/trash",
    "label": "سطل‌زباله",
    "icon": "trash",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager",
      "analyst"
    ],
    "note": "بازیابی طرح‌های حذف‌شده"
  },
  {
    "key": "reports",
    "hash": "#/reports",
    "label": "گزارش‌گیری",
    "icon": "report",
    "baseline": [
      "org_admin"
    ],
    "grantable": true,
    "grantableTo": [
      "project_manager"
    ],
    "note": "گزارش از کاربران، طرح‌ها، خریدها و لایسنس‌ها با خروجی اکسل و PDF"
  },
  {
    "key": "budget",
    "hash": "#/budget",
    "label": "بودجهٔ سالانه",
    "icon": "wallet",
    "baseline": [
      "org_admin",
      "project_manager",
      "analyst",
      "viewer"
    ],
    "grantable": true,
    "grantableTo": [],
    "note": "منابع و مصارف، تصویب، پایش ماهانه و تفریغ — نیازمند اتصال به سرور"
  },
  {
    "key": "validation",
    "hash": "#/validation",
    "label": "قوانین اعتبارسنجی",
    "icon": "check",
    "baseline": [
      "org_admin"
    ],
    "grantable": false,
    "note": "طبق تصمیم محصولی فقط سوپرادمین و مدیر سازمان"
  }
];
export const SUPERADMIN_NAV: NavItem[] = [
  {
    "hash": "#/dashboard",
    "label": "داشبورد لایسنس",
    "icon": "dashboard"
  },
  {
    "hash": "#/licenses",
    "label": "مدیریت لایسنس‌ها",
    "icon": "key"
  },
  {
    "hash": "#/add-panel",
    "label": "افزودن پنل با کد",
    "icon": "cpu"
  },
  {
    "hash": "#/orgs",
    "label": "سازمان‌ها",
    "icon": "building"
  },
  {
    "hash": "#/api-access",
    "label": "دسترسی API سازمان‌ها",
    "icon": "cpu"
  },
  {
    "hash": "#/validation",
    "label": "قوانین اعتبارسنجی",
    "icon": "check"
  },
  {
    "hash": "#/platform-users",
    "label": "مدیریت کاربران",
    "icon": "users"
  },
  {
    "hash": "#/site",
    "label": "مدیریت سایت معرفی",
    "icon": "globe"
  },
  {
    "hash": "#/security",
    "label": "وضعیت امنیتی",
    "icon": "shield"
  },
  {
    "hash": "#/tenancy",
    "label": "استقرار و دامنه",
    "icon": "building2"
  },
  {
    "hash": "#/tickets",
    "label": "تیکت‌های پشتیبانی",
    "icon": "message"
  },
  {
    "hash": "#/backup",
    "label": "پشتیبان‌گیری",
    "icon": "download"
  },
  {
    "hash": "#/currency",
    "label": "مدیریت نرخ ارز",
    "icon": "currency"
  },
  {
    "hash": "#/reports",
    "label": "گزارش‌گیری",
    "icon": "report"
  },
  {
    "hash": "#/audit",
    "label": "لاگ حسابرسی",
    "icon": "shield"
  },
  {
    "hash": "#/notifications",
    "label": "نوتیفیکیشن‌ها",
    "icon": "bell"
  },
  {
    "hash": "#/toggles",
    "label": "کلید قابلیت‌ها",
    "icon": "lock"
  },
  {
    "hash": "#/settings",
    "label": "تنظیمات سیستم",
    "icon": "settings"
  }
];
export const ORG_NAV_ORDER: string[] = [
  "dashboard",
  "proposals",
  "compare",
  "budget",
  "reports",
  "trash",
  "users",
  "roles",
  "pipelines",
  "validation",
  "teamTools",
  "orgActivity",
  "purchase",
  "myOrgs",
  "orgHierarchy",
  "tickets",
  "backup",
  "profile",
  "notifications",
  "currency",
  "settings"
];
