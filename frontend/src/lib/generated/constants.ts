// ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
// منبع: app.js › TENANT_MODES / DEPLOY_MODES / STAGE_MODES / VALIDATION_CHECKS
// بازتولید: node scripts/codegen.mjs
/* eslint-disable */

export const TENANT_MODES = {
  "path": {
    "label": "مسیر (path)",
    "hint": "app.دامنه/t/نام"
  },
  "subdomain": {
    "label": "ساب‌دامنه",
    "hint": "نام.دامنه — پیشنهادی"
  },
  "custom_domain": {
    "label": "دامنهٔ اختصاصی مشتری",
    "hint": "CNAME به سمت ما"
  }
} as const;
export const DEPLOY_MODES = {
  "saas": {
    "label": "ابری مشترک (SaaS)",
    "hint": "روی زیرساخت ما"
  },
  "dedicated": {
    "label": "ابری اختصاصی",
    "hint": "سرور جدا، مدیریت با ما"
  },
  "self_hosted": {
    "label": "روی سرور مشتری",
    "hint": "نیازمند کلید لایسنس آفلاین"
  }
} as const;
export const STAGE_MODES = {
  "any": {
    "label": "هر یک نفر کافی است",
    "hint": "اولین بازبینی که تصمیم بگیرد، مرحله را می‌بندد"
  },
  "all": {
    "label": "همه باید تأیید کنند",
    "hint": "مرحله تا امضای همهٔ بازبین‌ها باز می‌ماند"
  }
} as const;
export const VALIDATION_CHECKS = {
  "required": {
    "label": "الزامی",
    "needsParam": false
  },
  "requiredAny": {
    "label": "دست‌کم یکی الزامی",
    "needsParam": false
  },
  "minWords": {
    "label": "حداقل تعداد کلمه",
    "needsParam": "number"
  },
  "minLength": {
    "label": "حداقل تعداد کاراکتر",
    "needsParam": "number"
  },
  "minRows": {
    "label": "حداقل تعداد ردیف",
    "needsParam": "number"
  },
  "sumPositive": {
    "label": "مجموع ستون > صفر",
    "needsParam": false
  },
  "range": {
    "label": "بازهٔ عددی",
    "needsParam": "range"
  },
  "gte": {
    "label": "بزرگ‌تر یا مساوی",
    "needsParam": "number"
  },
  "lte": {
    "label": "کوچک‌تر یا مساوی",
    "needsParam": "number"
  }
} as const;
