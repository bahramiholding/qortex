// ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
// منبع: excel/generator/qortex_schema.py › SHEETS + app.js › WIZ_STEPS
// بازتولید: node scripts/codegen.mjs
/* eslint-disable */

export type FieldType = 'text' | 'number' | 'percent' | 'area' | 'bool' | 'date';

/** گزینهٔ فهرست — یا رشتهٔ ساده (مقدار = برچسب)، یا جفت مقدار/برچسب.
    شکل دوم لازم شد چون مقدارهای ذخیره‌شده انگلیسی‌اند («lean»، «bmc»)
    و کاربر فارسی نباید آن‌ها را ببیند. */
export type WizOpt = string | { value: string; label: string };

/** نمایش مشروط بلوک — بلوک فقط وقتی دیده می‌شود که فیلدِ نام‌برده
    برابر این مقدار باشد. مرحلهٔ «بوم» بدون این، هر دو بوم را همزمان
    نشان می‌داد و از کاربر برای هر دو داده می‌خواست. */
export interface WizShowIf { key: string; equals: string }

export interface WizField  { kind: 'field'; key: string; label: string; type: FieldType; hint?: string; opts?: WizOpt[] | null; showIf?: WizShowIf }
export interface WizSection{ kind: 'section'; title: string; showIf?: WizShowIf }
export interface WizNote   { kind: 'note'; text: string; showIf?: WizShowIf }
export interface WizColumn { key: string; label: string; type: FieldType; hint?: string; opts?: WizOpt[] | null }
export interface WizTable  { kind: 'table'; path: string; title: string; cols: WizColumn[]; rows: number; hint?: string; showIf?: WizShowIf }
export type WizBlock = WizField | WizSection | WizNote | WizTable;

export interface WizStep {
  key: string; label: string; icon: string;
  sheetId: string | null; title: string; desc: string; blocks: WizBlock[];
}

/** 21 مرحله · 205 فیلد · 17 جدول — دقیقاً منطبق بر قالب اکسل */
export const WIZ_STEPS: WizStep[] = [
  {
    "key": "general",
    "label": "مشخصات کلی",
    "icon": "file",
    "sheetId": "۰۱_کلیات",
    "title": "۱. مشخصات کلی",
    "desc": "هویت طرح — همان مرحلهٔ اول ویزارد.",
    "blocks": [
      {
        "kind": "field",
        "key": "general.title",
        "label": "عنوان طرح",
        "type": "text",
        "hint": "اجباری — حداقل ۳ کاراکتر",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.projectType",
        "label": "نوع طرح",
        "type": "text",
        "hint": "",
        "opts": [
          {
            "value": "production",
            "label": "تولیدی / صنعتی"
          },
          {
            "value": "service",
            "label": "خدماتی"
          },
          {
            "value": "agriculture",
            "label": "کشاورزی"
          },
          {
            "value": "tech",
            "label": "فناوری / نرم‌افزار"
          }
        ]
      },
      {
        "kind": "field",
        "key": "general.productName",
        "label": "نام محصول/خدمت اصلی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.industry",
        "label": "صنعت / حوزه فعالیت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.trl",
        "label": "سطح آمادگی فناوری TRL",
        "type": "number",
        "hint": "عدد ۱ تا ۹",
        "opts": null
      },
      {
        "kind": "section",
        "title": "متن‌های تشریحی"
      },
      {
        "kind": "field",
        "key": "general.execSummary",
        "label": "خلاصه مدیریتی",
        "type": "area",
        "hint": "حداقل ۵۰ کلمه توصیه می‌شود",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.objectives",
        "label": "اهداف طرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.innovations",
        "label": "نوآوری‌ها",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.problems",
        "label": "مسائلی که حل می‌کند",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.uvp",
        "label": "ارزش پیشنهادی یکتا (UVP)",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "general.missionVisionValues",
        "label": "مأموریت، چشم‌انداز و ارزش‌ها",
        "type": "area",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "canvas",
    "label": "بوم مدل کسب‌وکار",
    "icon": "building2",
    "sheetId": "۰۲_بوم",
    "title": "۲. بوم مدل کسب‌وکار",
    "desc": "یکی از دو بوم را انتخاب و همان را پر کنید؛ بومِ انتخاب‌نشده خالی بماند.",
    "blocks": [
      {
        "kind": "field",
        "key": "canvas.mode",
        "label": "بوم انتخابی",
        "type": "text",
        "hint": "یکی را انتخاب کنید؛ فقط فیلدهای همان بوم نشان داده می‌شود.",
        "opts": [
          {
            "value": "lean",
            "label": "بوم ناب (Lean Canvas)"
          },
          {
            "value": "bmc",
            "label": "بوم استاندارد (Business Model Canvas)"
          }
        ]
      },
      {
        "kind": "section",
        "title": "بوم ناب (Lean Canvas)",
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.problem",
        "label": "مسئله",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.solution",
        "label": "راه‌حل",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.keyMetrics",
        "label": "شاخص‌های کلیدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.uvp",
        "label": "ارزش پیشنهادی یکتا",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.unfairAdvantage",
        "label": "مزیت رقابتی پایدار",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.channels",
        "label": "کانال‌ها",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.customerSegments",
        "label": "بخش‌های مشتری",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.costStructure",
        "label": "ساختار هزینه",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "field",
        "key": "canvas.lean.revenueStreams",
        "label": "جریان‌های درآمدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "lean"
        }
      },
      {
        "kind": "section",
        "title": "بوم استاندارد (Business Model Canvas)",
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.customerSegments",
        "label": "بخش‌های مشتری",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.valueProp",
        "label": "ارزش پیشنهادی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.channels",
        "label": "کانال‌های توزیع",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.customerRelationships",
        "label": "روابط با مشتری",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.revenueStreams",
        "label": "جریان‌های درآمدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.keyResources",
        "label": "منابع کلیدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.keyActivities",
        "label": "فعالیت‌های کلیدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.keyPartners",
        "label": "شرکای کلیدی",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      },
      {
        "kind": "field",
        "key": "canvas.bmc.costStructure",
        "label": "ساختار هزینه",
        "type": "area",
        "hint": "",
        "opts": null,
        "showIf": {
          "key": "canvas.mode",
          "equals": "bmc"
        }
      }
    ]
  },
  {
    "key": "applicant",
    "label": "مشخصات متقاضی",
    "icon": "card",
    "sheetId": "۰۳_متقاضی",
    "title": "۳. مشخصات متقاضی",
    "desc": "بسته به حقیقی یا حقوقی بودن، فقط بخش مربوطه را پر کنید.",
    "blocks": [
      {
        "kind": "field",
        "key": "applicant.personType",
        "label": "نوع شخصیت",
        "type": "text",
        "hint": "",
        "opts": [
          {
            "value": "individual",
            "label": "شخص حقیقی"
          },
          {
            "value": "legal",
            "label": "شخص حقوقی"
          }
        ]
      },
      {
        "kind": "section",
        "title": "شخص حقیقی"
      },
      {
        "kind": "field",
        "key": "applicant.individual.firstName",
        "label": "نام",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.lastName",
        "label": "نام خانوادگی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.fatherName",
        "label": "نام پدر",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.nationalId",
        "label": "شماره ملی",
        "type": "text",
        "hint": "۱۰ رقم",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.educationDegree",
        "label": "آخرین مدرک",
        "type": "text",
        "hint": "",
        "opts": [
          "دیپلم",
          "کاردانی",
          "کارشناسی",
          "کارشناسی ارشد",
          "دکترا"
        ]
      },
      {
        "kind": "field",
        "key": "applicant.individual.educationField",
        "label": "رشته تحصیلی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.experienceField",
        "label": "زمینهٔ تجربه کاری",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.individual.experienceOrg",
        "label": "سازمان محل تجربه",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "شخص حقوقی"
      },
      {
        "kind": "field",
        "key": "applicant.legal.companyName",
        "label": "نام شرکت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.legal.companyType",
        "label": "نوع شرکت",
        "type": "text",
        "hint": "",
        "opts": [
          "سهامی خاص",
          "سهامی عام",
          "مسئولیت محدود",
          "تعاونی",
          "تضامنی"
        ]
      },
      {
        "kind": "field",
        "key": "applicant.legal.regNumber",
        "label": "شماره ثبت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.legal.regPlace",
        "label": "محل ثبت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.legal.regDate",
        "label": "تاریخ ثبت",
        "type": "text",
        "hint": "مثال: ۱۴۰۲/۰۵/۱۲",
        "opts": null
      },
      {
        "kind": "section",
        "title": "اطلاعات تماس"
      },
      {
        "kind": "field",
        "key": "applicant.contact.phone",
        "label": "تلفن ثابت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.contact.mobile",
        "label": "تلفن همراه",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.contact.email",
        "label": "پست الکترونیک",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "محل اجرای طرح"
      },
      {
        "kind": "field",
        "key": "applicant.location.province",
        "label": "استان",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.location.county",
        "label": "شهرستان",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.location.mainStreet",
        "label": "نشانی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "applicant.location.postalCode",
        "label": "کد پستی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "table",
        "path": "applicant.managers",
        "title": "مدیران و اعضای هیئت‌مدیره",
        "cols": [
          {
            "key": "name",
            "label": "نام",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "family",
            "label": "نام خانوادگی",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "position",
            "label": "سمت",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "sharePercent",
            "label": "درصد سهم",
            "type": "number",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      }
    ]
  },
  {
    "key": "products",
    "label": "محصولات و ظرفیت",
    "icon": "target",
    "sheetId": "۰۴_محصولات",
    "title": "۴. محصولات و ظرفیت",
    "desc": "ظرفیت و قیمت هر محصول. مقادیر سالانه برای ۵ سال اول.",
    "blocks": [
      {
        "kind": "field",
        "key": "costingMode",
        "label": "روش هزینه‌یابی",
        "type": "text",
        "hint": "تجمیعی: یک ردیف هزینه برای کل طرح · به تفکیک محصول: هزینه برای هر محصول جدا",
        "opts": [
          {
            "value": "aggregate",
            "label": "تجمیعی"
          },
          {
            "value": "perProduct",
            "label": "به تفکیک محصول"
          }
        ]
      },
      {
        "kind": "field",
        "key": "currencyUnit",
        "label": "واحد مبالغ ورودی",
        "type": "text",
        "hint": "همهٔ مبالغ این طرح با این واحد وارد می‌شوند.",
        "opts": [
          {
            "value": "rial",
            "label": "ریال"
          },
          {
            "value": "million",
            "label": "میلیون ریال"
          }
        ]
      },
      {
        "kind": "table",
        "path": "products",
        "title": "محصولات و خدمات",
        "cols": [
          {
            "key": "name",
            "label": "نام محصول/خدمت",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "unit",
            "label": "واحد شمارش",
            "type": "text",
            "hint": "واحدی که مقدار را با آن می‌شمارید — تن، عدد، متر، لیتر، نفرساعت",
            "opts": null
          },
          {
            "key": "nominalCapacity",
            "label": "ظرفیت اسمی سالانه",
            "type": "number",
            "hint": "حداکثر تولید روی کاغذ، در همان واحد شمارش",
            "opts": null
          },
          {
            "key": "practicalCapacity",
            "label": "ظرفیت عملی سالانه",
            "type": "number",
            "hint": "تولید واقعی با احتساب توقف و ضایعات — مبنای درآمد همین است",
            "opts": null
          },
          {
            "key": "price",
            "label": "قیمت واحد",
            "type": "number",
            "hint": "ریال به‌ازای یک واحد — نه میلیون ریال",
            "opts": null
          },
          {
            "key": "minPrice",
            "label": "حداقل قیمت",
            "type": "number",
            "hint": "ریال — کف قیمت در بدترین حالت بازار",
            "opts": null
          },
          {
            "key": "maxPrice",
            "label": "حداکثر قیمت",
            "type": "number",
            "hint": "ریال — سقف قیمت در بهترین حالت بازار",
            "opts": null
          },
          {
            "key": "yearlyQty[0]",
            "label": "مقدار سال ۱",
            "type": "number",
            "hint": "مقدار فروش سال اول، در همان واحد شمارش",
            "opts": null
          },
          {
            "key": "yearlyQty[1]",
            "label": "مقدار سال ۲",
            "type": "number",
            "hint": "خالی بگذارید تا از درصد بهره‌برداری محاسبه شود",
            "opts": null
          },
          {
            "key": "yearlyQty[2]",
            "label": "مقدار سال ۳",
            "type": "number",
            "hint": "خالی بگذارید تا از درصد بهره‌برداری محاسبه شود",
            "opts": null
          },
          {
            "key": "yearlyQty[3]",
            "label": "مقدار سال ۴",
            "type": "number",
            "hint": "خالی بگذارید تا از درصد بهره‌برداری محاسبه شود",
            "opts": null
          },
          {
            "key": "yearlyQty[4]",
            "label": "مقدار سال ۵",
            "type": "number",
            "hint": "خالی بگذارید تا از درصد بهره‌برداری محاسبه شود",
            "opts": null
          }
        ],
        "rows": 12,
        "hint": "مبلغ‌ها به ریال وارد می‌شوند؛ گزارش نهایی خودش به میلیون ریال تبدیل می‌کند."
      }
    ]
  },
  {
    "key": "technical",
    "label": "مطالعه فنی",
    "icon": "cpu",
    "sheetId": "۰۵_فنی",
    "title": "۵. مطالعه فنی",
    "desc": "ماشین‌آلات، مواد اولیه، فرآیند تولید و زمین.",
    "blocks": [
      {
        "kind": "table",
        "path": "technical.machinery",
        "title": "ماشین‌آلات و تجهیزات",
        "cols": [
          {
            "key": "name",
            "label": "نام دستگاه",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "qty",
            "label": "تعداد",
            "type": "number",
            "hint": "چند دستگاه از این مورد",
            "opts": null
          },
          {
            "key": "unitPrice",
            "label": "قیمت واحد",
            "type": "number",
            "hint": "ریال برای یک دستگاه — تعداد × قیمت وارد سرمایهٔ ثابت می‌شود",
            "opts": null
          },
          {
            "key": "supplier",
            "label": "تأمین‌کننده",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "origin",
            "label": "مبدأ",
            "type": "text",
            "hint": "",
            "opts": [
              "داخلی",
              "خارجی"
            ]
          }
        ],
        "rows": 12,
        "hint": "جمع «تعداد × قیمت واحد» مستقیم به سرمایهٔ ثابت طرح اضافه می‌شود."
      },
      {
        "kind": "table",
        "path": "technical.materials",
        "title": "مواد اولیه",
        "cols": [
          {
            "key": "name",
            "label": "نام ماده",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "annualQty",
            "label": "مصرف سالانه",
            "type": "number",
            "hint": "مقدار مصرف در یک سال، در ظرفیت ۱۰۰٪",
            "opts": null
          },
          {
            "key": "unit",
            "label": "واحد",
            "type": "text",
            "hint": "واحد اندازه‌گیری همین ماده — کیلوگرم، تن، لیتر، متر، عدد",
            "opts": null
          },
          {
            "key": "unitPrice",
            "label": "قیمت واحد",
            "type": "number",
            "hint": "ریال برای یک واحد از همین ماده",
            "opts": null
          }
        ],
        "rows": 12,
        "hint": "این‌ها هزینهٔ متغیرند: با درصد بهره‌برداری هر سال بالا و پایین می‌روند."
      },
      {
        "kind": "section",
        "title": "فرآیند و کیفیت"
      },
      {
        "kind": "field",
        "key": "technical.process",
        "label": "شرح فرآیند تولید",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "technical.quality",
        "label": "کنترل کیفیت و استانداردها",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "زمین و محل"
      },
      {
        "kind": "field",
        "key": "technical.land.area",
        "label": "مساحت زمین (متر مربع)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "technical.land.ownership",
        "label": "نوع مالکیت",
        "type": "text",
        "hint": "",
        "opts": [
          "ملکی",
          "استیجاری",
          "واگذاری"
        ]
      },
      {
        "kind": "field",
        "key": "technical.land.location",
        "label": "موقعیت مکانی",
        "type": "text",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "personnel",
    "label": "نیروی انسانی",
    "icon": "users",
    "sheetId": "۰۶_پرسنل",
    "title": "۶. نیروی انسانی",
    "desc": "ترکیب نیروی انسانی و حقوق ماهانه.",
    "blocks": [
      {
        "kind": "table",
        "path": "personnel",
        "title": "پرسنل",
        "cols": [
          {
            "key": "position",
            "label": "سمت",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "count",
            "label": "تعداد",
            "type": "number",
            "hint": "چند نفر با همین سمت",
            "opts": null
          },
          {
            "key": "salary",
            "label": "حقوق ماهانه",
            "type": "number",
            "hint": "ریال برای *یک نفر* در *یک ماه* — نه سالانه و نه جمع تیم",
            "opts": null
          },
          {
            "key": "level",
            "label": "سطح تحصیلات",
            "type": "text",
            "hint": "",
            "opts": [
              "دیپلم",
              "کاردانی",
              "کارشناسی",
              "کارشناسی ارشد",
              "دکترا"
            ]
          }
        ],
        "rows": 15,
        "hint": "حقوق سالانه خودکار حساب می‌شود: حقوق ماهانه × ۱۲ + بیمه + عیدی."
      }
    ]
  },
  {
    "key": "costs",
    "label": "هزینه‌های تفصیلی",
    "icon": "briefcase",
    "sheetId": "۰۷_هزینه‌ها",
    "title": "۷. هزینه‌های تفصیلی",
    "desc": "هزینه‌های مستقیم، انرژی و نرخ‌های سربار.",
    "blocks": [
      {
        "kind": "table",
        "path": "costs.direct",
        "title": "هزینه‌های مستقیم تولید",
        "cols": [
          {
            "key": "name",
            "label": "شرح هزینه",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "annualQty",
            "label": "مصرف سالانه",
            "type": "number",
            "hint": "مقدار مصرف در یک سال، در ظرفیت ۱۰۰٪",
            "opts": null
          },
          {
            "key": "unit",
            "label": "واحد",
            "type": "text",
            "hint": "واحد اندازه‌گیری همین قلم — کیلوگرم، لیتر، متر، عدد، نفرساعت",
            "opts": null
          },
          {
            "key": "unitCost",
            "label": "هزینه واحد",
            "type": "number",
            "hint": "ریال برای یک واحد از همین قلم",
            "opts": null
          }
        ],
        "rows": 12,
        "hint": "هزینهٔ متغیر: با درصد بهره‌برداری هر سال تغییر می‌کند."
      },
      {
        "kind": "table",
        "path": "costs.energy",
        "title": "انرژی و حامل‌ها",
        "cols": [
          {
            "key": "item",
            "label": "نوع حامل",
            "type": "text",
            "hint": "برق، گاز، آب، سوخت",
            "opts": null
          },
          {
            "key": "annualCost",
            "label": "هزینه سالانه",
            "type": "number",
            "hint": "ریال در یک سال، در ظرفیت ۱۰۰٪",
            "opts": null
          },
          {
            "key": "variablePortion",
            "label": "سهم متغیر",
            "type": "percent",
            "hint": "چه کسری از این هزینه با تولید بالا و پایین می‌رود — ۰ یعنی کاملاً ثابت، ۱ یعنی کاملاً متغیر",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      },
      {
        "kind": "section",
        "title": "نرخ‌های سربار"
      },
      {
        "kind": "field",
        "key": "costs.annualRent",
        "label": "اجارهٔ سالانه",
        "type": "number",
        "hint": "ریال در یک سال — اگر ملک خودتان است صفر بگذارید",
        "opts": null
      },
      {
        "kind": "field",
        "key": "costs.insuranceRate",
        "label": "نرخ بیمه",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.23",
        "opts": null
      },
      {
        "kind": "field",
        "key": "costs.bonusMonths",
        "label": "عیدی و پاداش (ماه)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "costs.maintenanceRate",
        "label": "نرخ تعمیر و نگهداری",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.03",
        "opts": null
      },
      {
        "kind": "field",
        "key": "costs.depreciationRate",
        "label": "نرخ استهلاک",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.10",
        "opts": null
      }
    ]
  },
  {
    "key": "legal",
    "label": "مجوزها و تضمین‌ها",
    "icon": "lock",
    "sheetId": "۰۸_مجوزها",
    "title": "۸. مجوزها و تضمین‌ها",
    "desc": "مجوزهای لازم و تضامین قابل ارائه.",
    "blocks": [
      {
        "kind": "table",
        "path": "legal.licenses",
        "title": "مجوزها",
        "cols": [
          {
            "key": "name",
            "label": "نام مجوز",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "authority",
            "label": "مرجع صدور",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "cost",
            "label": "هزینه",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "validUntil",
            "label": "اعتبار تا",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "status",
            "label": "وضعیت",
            "type": "text",
            "hint": "",
            "opts": [
              "نیاز است",
              "در حال اخذ",
              "اخذشده"
            ]
          }
        ],
        "rows": 10,
        "hint": ""
      },
      {
        "kind": "table",
        "path": "legal.guarantees",
        "title": "تضمین‌ها",
        "cols": [
          {
            "key": "type",
            "label": "نوع تضمین",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "amount",
            "label": "مبلغ",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "provider",
            "label": "ارائه‌دهنده",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      }
    ]
  },
  {
    "key": "market",
    "label": "مطالعه بازار",
    "icon": "trend",
    "sheetId": "۰۹_بازار",
    "title": "۹. مطالعه بازار",
    "desc": "بازار هدف، رقبا و تحلیل‌های PESTEL، پنج نیروی پورتر و آمیخته بازاریابی.",
    "blocks": [
      {
        "kind": "field",
        "key": "market.targetMarket",
        "label": "بازار هدف",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.supplyDemand",
        "label": "وضعیت عرضه و تقاضا",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketSizeAnnual",
        "label": "اندازه بازار سالانه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.targetSharePercent",
        "label": "سهم بازار هدف (٪)",
        "type": "number",
        "hint": "عدد بین ۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.growthRatePercent",
        "label": "نرخ رشد سالانه بازار (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "اندازه بازار — TAM / SAM / SOM"
      },
      {
        "kind": "field",
        "key": "market.tam",
        "label": "TAM — کل بازار قابل دسترس",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.sam",
        "label": "SAM — بازار قابل خدمت‌رسانی",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.som",
        "label": "SOM — سهم قابل کسب",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "table",
        "path": "market.competitors",
        "title": "رقبای اصلی",
        "cols": [
          {
            "key": "name",
            "label": "نام رقیب",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "share",
            "label": "سهم بازار (٪)",
            "type": "number",
            "hint": "عدد بین ۰ تا ۱۰۰ — مثلاً ۲۵",
            "opts": null
          },
          {
            "key": "strengths",
            "label": "نقاط قوت",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "weaknesses",
            "label": "نقاط ضعف",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      },
      {
        "kind": "section",
        "title": "تحلیل PESTEL"
      },
      {
        "kind": "field",
        "key": "market.pestel.political",
        "label": "سیاسی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.pestel.economic",
        "label": "اقتصادی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.pestel.social",
        "label": "اجتماعی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.pestel.technological",
        "label": "فناورانه",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.pestel.environmental",
        "label": "زیست‌محیطی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.pestel.legal",
        "label": "قانونی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "پنج نیروی پورتر"
      },
      {
        "kind": "field",
        "key": "market.porter.newEntrants",
        "label": "تهدید تازه‌واردان",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.porter.suppliers",
        "label": "قدرت چانه‌زنی تأمین‌کنندگان",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.porter.buyers",
        "label": "قدرت چانه‌زنی خریداران",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.porter.substitutes",
        "label": "تهدید محصولات جایگزین",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.porter.rivalry",
        "label": "شدت رقابت درون صنعت",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "آمیخته بازاریابی (7P)"
      },
      {
        "kind": "field",
        "key": "market.marketingMix.product",
        "label": "محصول",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.price",
        "label": "قیمت",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.place",
        "label": "مکان و توزیع",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.promotion",
        "label": "ترویج",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.people",
        "label": "کارکنان",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.process",
        "label": "فرآیند",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "market.marketingMix.physicalEvidence",
        "label": "شواهد فیزیکی",
        "type": "area",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "bcg",
    "label": "ماتریس BCG",
    "icon": "gauge",
    "sheetId": "۱۰_BCG",
    "title": "۱۰. ماتریس BCG",
    "desc": "این مرحله ورودی ندارد. جایگاه طرح از «سهم بازار هدف» و «نرخ رشد بازار» شیت ۰۹ و سهم رقبا محاسبه می‌شود.",
    "blocks": [
      {
        "kind": "note",
        "text": "ورودی ندارد — خروجی این ماتریس در شیت «۲۱_خروجی» و در خودِ سامانه دیده می‌شود."
      }
    ]
  },
  {
    "key": "risk",
    "label": "ریسک و SWOT",
    "icon": "alert",
    "sheetId": "۱۱_ریسک",
    "title": "۱۱. ریسک و SWOT",
    "desc": "تحلیل SWOT و فهرست ریسک‌ها با راهکار کاهش.",
    "blocks": [
      {
        "kind": "field",
        "key": "risk.swot.strengths",
        "label": "نقاط قوت",
        "type": "area",
        "hint": "هر مورد در یک خط",
        "opts": null
      },
      {
        "kind": "field",
        "key": "risk.swot.weaknesses",
        "label": "نقاط ضعف",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "risk.swot.opportunities",
        "label": "فرصت‌ها",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "risk.swot.threats",
        "label": "تهدیدها",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "table",
        "path": "risk.risks",
        "title": "ریسک‌ها",
        "cols": [
          {
            "key": "type",
            "label": "نوع ریسک",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "level",
            "label": "سطح",
            "type": "text",
            "hint": "",
            "opts": [
              "کم",
              "متوسط",
              "زیاد"
            ]
          },
          {
            "key": "mitigation",
            "label": "راهکار کاهش",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 10,
        "hint": ""
      }
    ]
  },
  {
    "key": "valueChain",
    "label": "زنجیره ارزش",
    "icon": "workflow",
    "sheetId": "۱۲_زنجیره‌ارزش",
    "title": "۱۲. زنجیره ارزش",
    "desc": "برای هر فعالیت: شرح، هزینهٔ تخمینی و ارزش‌آفرینی.",
    "blocks": [
      {
        "kind": "section",
        "title": "فعالیت‌های اصلی"
      },
      {
        "kind": "field",
        "key": "valueChain.primary.inboundLogistics.desc",
        "label": "لجستیک ورودی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.inboundLogistics.cost",
        "label": "لجستیک ورودی — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.inboundLogistics.value",
        "label": "لجستیک ورودی — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.operations.desc",
        "label": "عملیات — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.operations.cost",
        "label": "عملیات — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.operations.value",
        "label": "عملیات — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.outboundLogistics.desc",
        "label": "لجستیک خروجی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.outboundLogistics.cost",
        "label": "لجستیک خروجی — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.outboundLogistics.value",
        "label": "لجستیک خروجی — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.marketingSales.desc",
        "label": "بازاریابی و فروش — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.marketingSales.cost",
        "label": "بازاریابی و فروش — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.marketingSales.value",
        "label": "بازاریابی و فروش — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.service.desc",
        "label": "خدمات پس از فروش — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.service.cost",
        "label": "خدمات پس از فروش — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.primary.service.value",
        "label": "خدمات پس از فروش — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "فعالیت‌های پشتیبان"
      },
      {
        "kind": "field",
        "key": "valueChain.support.infrastructure.desc",
        "label": "زیرساخت سازمانی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.infrastructure.cost",
        "label": "زیرساخت سازمانی — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.infrastructure.value",
        "label": "زیرساخت سازمانی — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.hr.desc",
        "label": "منابع انسانی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.hr.cost",
        "label": "منابع انسانی — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.hr.value",
        "label": "منابع انسانی — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.techDevelopment.desc",
        "label": "توسعه فناوری — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.techDevelopment.cost",
        "label": "توسعه فناوری — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.techDevelopment.value",
        "label": "توسعه فناوری — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.procurement.desc",
        "label": "تدارکات — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.procurement.cost",
        "label": "تدارکات — هزینه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "valueChain.support.procurement.value",
        "label": "تدارکات — ارزش‌آفرینی",
        "type": "area",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "finance",
    "label": "سرمایه و تأمین مالی",
    "icon": "currency",
    "sheetId": "۱۳_مالی",
    "title": "۱۳. سرمایه و تأمین مالی",
    "desc": "سرمایه‌گذاری ثابت، ساختار مالکیت و منابع تأمین مالی.",
    "blocks": [
      {
        "kind": "section",
        "title": "سرمایه‌گذاری ثابت"
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.land",
        "label": "زمین",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.sitePrep",
        "label": "آماده‌سازی زمین",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.building",
        "label": "ساختمان",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.installations",
        "label": "تأسیسات",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.labEquipment",
        "label": "تجهیزات آزمایشگاهی",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.vehicles",
        "label": "وسایل نقلیه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.fixedCapitalItems.officeFurniture",
        "label": "اثاثه اداری",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.contingencyRate",
        "label": "نرخ پیش‌بینی نشده",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.05",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.workingCapitalOverride",
        "label": "سرمایه در گردش (دستی)",
        "type": "number",
        "hint": "خالی = محاسبهٔ خودکار سامانه",
        "opts": null
      },
      {
        "kind": "section",
        "title": "مالکیت و تأمین مالی"
      },
      {
        "kind": "field",
        "key": "finance.ownershipType",
        "label": "نوع مالکیت",
        "type": "text",
        "hint": "",
        "opts": [
          {
            "value": "company",
            "label": "شرکتی"
          },
          {
            "value": "individual",
            "label": "انفرادی"
          },
          {
            "value": "cooperative",
            "label": "تعاونی"
          }
        ]
      },
      {
        "kind": "field",
        "key": "finance.companyRegNumber",
        "label": "شماره ثبت شرکت",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.loanRate",
        "label": "نرخ سود تسهیلات (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.loanYears",
        "label": "مدت بازپرداخت (سال)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "finance.equityRatio",
        "label": "نسبت آورده (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "table",
        "path": "finance.shareholders",
        "title": "سهامداران",
        "cols": [
          {
            "key": "name",
            "label": "نام",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "sharePercent",
            "label": "درصد سهم",
            "type": "number",
            "hint": "عدد بین ۰ تا ۱۰۰ — جمع سهم همهٔ سهامداران باید ۱۰۰ شود",
            "opts": null
          },
          {
            "key": "amount",
            "label": "مبلغ آورده",
            "type": "number",
            "hint": "ریال — آوردهٔ نقدی یا غیرنقدی همین سهامدار",
            "opts": null
          }
        ],
        "rows": 10,
        "hint": ""
      },
      {
        "kind": "table",
        "path": "finance.financingSources",
        "title": "منابع تأمین مالی",
        "cols": [
          {
            "key": "source",
            "label": "منبع",
            "type": "text",
            "hint": "",
            "opts": [
              "آورده متقاضی",
              "تسهیلات بانکی",
              "سرمایه‌گذار",
              "کمک بلاعوض"
            ]
          },
          {
            "key": "amount",
            "label": "مبلغ",
            "type": "number",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      },
      {
        "kind": "table",
        "path": "finance.teamMembers",
        "title": "تیم اجرایی",
        "cols": [
          {
            "key": "name",
            "label": "نام",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "role",
            "label": "نقش",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      }
    ]
  },
  {
    "key": "exitStrategy",
    "label": "استراتژی خروج",
    "icon": "arrowUp",
    "sheetId": "۱۴_خروج",
    "title": "۱۴. استراتژی خروج",
    "desc": "مسیرهای خروج سرمایه‌گذار و دورهای تأمین مالی.",
    "blocks": [
      {
        "kind": "table",
        "path": "exitStrategy.routes",
        "title": "مسیرهای احتمالی خروج",
        "cols": [
          {
            "key": "type",
            "label": "نوع مسیر",
            "type": "text",
            "hint": "",
            "opts": [
              "عرضه اولیه سهام (IPO)",
              "فروش به شرکت بزرگ‌تر (M&A)",
              "بازخرید توسط بنیان‌گذاران",
              "فروش به سرمایه‌گذار دیگر (Secondary Sale)"
            ]
          },
          {
            "key": "timeline",
            "label": "افق زمانی (سال)",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "likelihood",
            "label": "احتمال وقوع",
            "type": "text",
            "hint": "",
            "opts": [
              "بالا",
              "متوسط",
              "پایین"
            ]
          },
          {
            "key": "note",
            "label": "شرح / پیش‌نیازها",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 6,
        "hint": ""
      },
      {
        "kind": "table",
        "path": "exitStrategy.fundingRounds",
        "title": "جدول سرمایه (Cap Table)",
        "cols": [
          {
            "key": "roundName",
            "label": "نام دور",
            "type": "text",
            "hint": "",
            "opts": [
              "Pre-Seed",
              "Seed",
              "Series A",
              "Series B",
              "Series C+"
            ]
          },
          {
            "key": "amountRial",
            "label": "مبلغ جذب‌شده",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "preMoneyValuation",
            "label": "ارزش‌گذاری پیش از سرمایه",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "equityPct",
            "label": "سهم واگذارشده (٪)",
            "type": "number",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 8,
        "hint": ""
      },
      {
        "kind": "section",
        "title": "پارامترهای ارزش‌گذاری"
      },
      {
        "kind": "field",
        "key": "exitStrategy.initialInvestment",
        "label": "سرمایه‌گذاری اولیه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "exitStrategy.investorEquityPct",
        "label": "سهم سرمایه‌گذار (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "exitStrategy.basisType",
        "label": "مبنای ارزش‌گذاری",
        "type": "text",
        "hint": "",
        "opts": [
          {
            "value": "revenue",
            "label": "درآمد"
          },
          {
            "value": "ebitda",
            "label": "EBITDA"
          },
          {
            "value": "netProfit",
            "label": "سود خالص"
          }
        ]
      },
      {
        "kind": "field",
        "key": "exitStrategy.exitYearBasis",
        "label": "سال مبنای خروج",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "exitStrategy.valuationMultiple",
        "label": "ضریب ارزش‌گذاری",
        "type": "number",
        "hint": "مثلاً 4.5",
        "opts": null
      }
    ]
  },
  {
    "key": "esg",
    "label": "ارزیابی ESG",
    "icon": "shield",
    "sheetId": "۱۵_ESG",
    "title": "۱۵. ارزیابی ESG",
    "desc": "برای هر شاخص: شرح اقدامات و امتیاز از ۰ تا ۱۰۰.",
    "blocks": [
      {
        "kind": "section",
        "title": "زیست‌محیطی (Environmental)"
      },
      {
        "kind": "field",
        "key": "esg.environmental.resourceEfficiency.desc",
        "label": "بهره‌وری منابع — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.environmental.resourceEfficiency.score",
        "label": "بهره‌وری منابع — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.environmental.biodiversity.desc",
        "label": "تنوع زیستی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.environmental.biodiversity.score",
        "label": "تنوع زیستی — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.environmental.wasteEmissions.desc",
        "label": "پسماند و انتشار — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.environmental.wasteEmissions.score",
        "label": "پسماند و انتشار — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "section",
        "title": "اجتماعی (Social)"
      },
      {
        "kind": "field",
        "key": "esg.social.laborConditions.desc",
        "label": "شرایط کار — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.laborConditions.score",
        "label": "شرایط کار — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.communityHealth.desc",
        "label": "سلامت جامعه — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.communityHealth.score",
        "label": "سلامت جامعه — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.landResettlement.desc",
        "label": "زمین و جابه‌جایی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.landResettlement.score",
        "label": "زمین و جابه‌جایی — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.culturalHeritage.desc",
        "label": "میراث فرهنگی — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.social.culturalHeritage.score",
        "label": "میراث فرهنگی — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "section",
        "title": "حاکمیت شرکتی (Governance)"
      },
      {
        "kind": "field",
        "key": "esg.governance.riskManagementSystem.desc",
        "label": "نظام مدیریت ریسک — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.governance.riskManagementSystem.score",
        "label": "نظام مدیریت ریسک — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.governance.transparencyAntiCorruption.desc",
        "label": "شفافیت و مبارزه با فساد — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.governance.transparencyAntiCorruption.score",
        "label": "شفافیت و مبارزه با فساد — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.governance.boardOversight.desc",
        "label": "نظارت هیئت‌مدیره — شرح",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "esg.governance.boardOversight.score",
        "label": "نظارت هیئت‌مدیره — امتیاز",
        "type": "number",
        "hint": "۰ تا ۱۰۰",
        "opts": null
      }
    ]
  },
  {
    "key": "timeline",
    "label": "زمان‌بندی اجرا",
    "icon": "clock",
    "sheetId": "۱۶_زمان‌بندی",
    "title": "۱۶. زمان‌بندی اجرا",
    "desc": "مراحل اجرای طرح تا بهره‌برداری.",
    "blocks": [
      {
        "kind": "table",
        "path": "timeline",
        "title": "مراحل اجرا",
        "cols": [
          {
            "key": "activity",
            "label": "شرح فعالیت",
            "type": "text",
            "hint": "",
            "opts": null
          },
          {
            "key": "startMonth",
            "label": "ماه شروع",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "duration",
            "label": "مدت (ماه)",
            "type": "number",
            "hint": "",
            "opts": null
          },
          {
            "key": "responsible",
            "label": "مسئول",
            "type": "text",
            "hint": "",
            "opts": null
          }
        ],
        "rows": 15,
        "hint": ""
      }
    ]
  },
  {
    "key": "achievements",
    "label": "نتایج و دستاوردها",
    "icon": "sparkles",
    "sheetId": "۱۷_دستاوردها",
    "title": "۱۷. نتایج و دستاوردها",
    "desc": "اشتغال‌زایی، صادرات و سایر دستاوردها.",
    "blocks": [
      {
        "kind": "field",
        "key": "achievements.jobsDirect",
        "label": "اشتغال مستقیم (نفر)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "achievements.jobsIndirect",
        "label": "اشتغال غیرمستقیم (نفر)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "achievements.exportValue",
        "label": "ارزش صادرات سالانه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "achievements.exportMarkets",
        "label": "بازارهای صادراتی هدف",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "achievements.otherAchievements",
        "label": "سایر دستاوردها",
        "type": "area",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "research",
    "label": "سوابق و مراجع علمی",
    "icon": "search",
    "sheetId": "۱۸_سوابق",
    "title": "۱۸. سوابق و مراجع علمی",
    "desc": "سوابق تحصیلی و اجرایی، پژوهش‌های پیشین و مراجع.",
    "blocks": [
      {
        "kind": "field",
        "key": "research.education",
        "label": "سوابق تحصیلی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.executiveBackground",
        "label": "سوابق اجرایی",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.priorResearch",
        "label": "پژوهش‌های پیشین مرتبط",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.priorNonResearch",
        "label": "فعالیت‌های غیرپژوهشی مرتبط",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.requestingOrg",
        "label": "سازمان درخواست‌کننده",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.supportingOrg",
        "label": "سازمان حامی",
        "type": "text",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "research.references",
        "label": "مراجع علمی",
        "type": "area",
        "hint": "هر مرجع در یک خط",
        "opts": null
      }
    ]
  },
  {
    "key": "assumptions",
    "label": "فرضیات مالی",
    "icon": "percent",
    "sheetId": "۱۹_فرضیات",
    "title": "۱۹. فرضیات مالی",
    "desc": "مهم‌ترین شیت — همهٔ محاسبات سامانه روی این اعداد انجام می‌شود.",
    "blocks": [
      {
        "kind": "field",
        "key": "assumptions.capacity",
        "label": "ظرفیت تولید سالانه",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.price",
        "label": "قیمت فروش هر واحد",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.invest",
        "label": "کل سرمایه‌گذاری (ریال)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.costRatio",
        "label": "نسبت هزینه به درآمد",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.6",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.inflation",
        "label": "نرخ تورم سالانه",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.2",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.discount",
        "label": "نرخ تنزیل",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.25",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.taxRate",
        "label": "نرخ مالیات",
        "type": "percent",
        "hint": "اعشاری — مثلاً 0.25",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.projectLifetimeYears",
        "label": "طول عمر پروژه (سال)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.workingCapitalMonths",
        "label": "دورهٔ سرمایه در گردش (ماه)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "ضریب بهره‌برداری ظرفیت"
      },
      {
        "kind": "field",
        "key": "assumptions.utilization[0]",
        "label": "سال ۱",
        "type": "percent",
        "hint": "اعشاری بین ۰ تا ۱",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.utilization[1]",
        "label": "سال ۲",
        "type": "percent",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.utilization[2]",
        "label": "سال ۳",
        "type": "percent",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.utilization[3]",
        "label": "سال ۴",
        "type": "percent",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.utilization[4]",
        "label": "سال ۵",
        "type": "percent",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "تحلیل حساسیت"
      },
      {
        "kind": "field",
        "key": "assumptions.sensitivity.optimisticRevenueAdj",
        "label": "خوش‌بینانه — تغییر درآمد (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.sensitivity.optimisticCostAdj",
        "label": "خوش‌بینانه — تغییر هزینه (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.sensitivity.pessimisticRevenueAdj",
        "label": "بدبینانه — تغییر درآمد (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "assumptions.sensitivity.pessimisticCostAdj",
        "label": "بدبینانه — تغییر هزینه (٪)",
        "type": "number",
        "hint": "",
        "opts": null
      }
    ]
  },
  {
    "key": "storytelling",
    "label": "روایت و داستان‌سرایی",
    "icon": "message",
    "sheetId": "۲۰_روایت",
    "title": "۲۰. روایت و داستان‌سرایی",
    "desc": "چارچوب SCR و هشت پرسش روایت.",
    "blocks": [
      {
        "kind": "section",
        "title": "چارچوب SCR"
      },
      {
        "kind": "field",
        "key": "storytelling.scr.situation",
        "label": "وضعیت (Situation)",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.scr.complication",
        "label": "چالش (Complication)",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.scr.resolution",
        "label": "راه‌حل (Resolution)",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "هشت پرسش روایت"
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.whoWeAre",
        "label": "ما که هستیم؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.problemWeSee",
        "label": "چه مسئله‌ای می‌بینیم؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.whyItMatters",
        "label": "چرا اهمیت دارد؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.ourSolution",
        "label": "راه‌حل ما چیست؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.whyBetter",
        "label": "چرا بهتر است؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.howReachCustomer",
        "label": "چگونه به مشتری می‌رسیم؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.costRevenue",
        "label": "هزینه و درآمد چگونه است؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "field",
        "key": "storytelling.narrative.whyTrustUs",
        "label": "چرا به ما اعتماد کنند؟",
        "type": "area",
        "hint": "",
        "opts": null
      },
      {
        "kind": "section",
        "title": "بازبینی اصول روایت"
      },
      {
        "kind": "field",
        "key": "storytelling.principlesCheck.customerHero",
        "label": "مشتری قهرمان داستان است",
        "type": "bool",
        "hint": "",
        "opts": [
          "بله",
          "خیر"
        ]
      },
      {
        "kind": "field",
        "key": "storytelling.principlesCheck.movementNotProduct",
        "label": "یک حرکت است نه فقط محصول",
        "type": "bool",
        "hint": "",
        "opts": [
          "بله",
          "خیر"
        ]
      },
      {
        "kind": "field",
        "key": "storytelling.principlesCheck.narrativeAndEconomics",
        "label": "روایت و اقتصاد هم‌راستا هستند",
        "type": "bool",
        "hint": "",
        "opts": [
          "بله",
          "خیر"
        ]
      },
      {
        "kind": "field",
        "key": "storytelling.principlesCheck.tangibleVision",
        "label": "چشم‌انداز ملموس است",
        "type": "bool",
        "hint": "",
        "opts": [
          "بله",
          "خیر"
        ]
      },
      {
        "kind": "field",
        "key": "storytelling.principlesCheck.noJumping",
        "label": "بدون پرش منطقی",
        "type": "bool",
        "hint": "",
        "opts": [
          "بله",
          "خیر"
        ]
      }
    ]
  },
  {
    "key": "review",
    "label": "بازبینی نهایی",
    "icon": "check",
    "sheetId": null,
    "title": "بازبینی نهایی",
    "desc": "",
    "blocks": []
  }
];

export const WIZ_STEP_KEYS = WIZ_STEPS.map((s) => s.key);
export const WIZ_FIELD_COUNT = 205;
export const WIZ_TABLE_COUNT = 17;
export const PROJECT_TYPES = {
  "production": {
    "label": "تولیدی/صنعتی",
    "itemLabel": "محصول",
    "itemNoun": "محصول",
    "unitLabel": "واحد شمارش (عدد/تن/...)",
    "capLabel": "ظرفیت اسمی سالانه",
    "capLabel2": "ظرفیت عملی سالانه",
    "priceLabel": "قیمت هر واحد محصول (ریال)",
    "directCostLabel": "مواد اولیه و مواد مصرفی",
    "directItemLabel": "نام ماده اولیه"
  },
  "service": {
    "label": "خدماتی",
    "itemLabel": "خدمت",
    "itemNoun": "خدمت",
    "unitLabel": "واحد ارائه (نفر-ساعت/پرونده/مشترک/...)",
    "capLabel": "ظرفیت اسمی ارائه سالانه",
    "capLabel2": "ظرفیت عملی ارائه سالانه",
    "priceLabel": "قیمت هر واحد خدمت (ریال)",
    "directCostLabel": "هزینه‌های مستقیم خدمت‌رسانی",
    "directItemLabel": "شرح هزینه مستقیم"
  },
  "knowledge": {
    "label": "دانش‌بنیان/فناوری (اشتراکی)",
    "itemLabel": "محصول/پلن",
    "itemNoun": "اشتراک",
    "unitLabel": "واحد (کاربر/مشترک/لایسنس)",
    "capLabel": "سقف ظرفیت فنی مشترکین",
    "capLabel2": "مشترکین هدف سالانه",
    "priceLabel": "قیمت اشتراک سالانه هر کاربر (ریال)",
    "directCostLabel": "هزینه‌های مستقیم پشتیبانی و میزبانی",
    "directItemLabel": "شرح هزینه مستقیم"
  }
} as const;
export const CURRENCY_UNITS = {
  "rial": {
    "label": "ریال",
    "factor": 1
  },
  "toman": {
    "label": "تومان",
    "factor": 10
  },
  "millionRial": {
    "label": "میلیون ریال",
    "factor": 1000000
  },
  "millionToman": {
    "label": "میلیون تومان",
    "factor": 10000000
  }
} as const;
export type CurrencyUnit = keyof typeof CURRENCY_UNITS;
