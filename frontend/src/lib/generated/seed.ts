// ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
// منبع: app.js › seedState()
// بازتولید: node scripts/codegen.mjs
/* eslint-disable */

/** دادهٔ نمونهٔ کامل — سوخت بک‌اند شبیه‌سازی‌شده. ساختار = پاسخ API واقعی. */
export const SEED = {
  "schemaVersion": 22,
  "addOnRates": {
    "proposal": 2.5,
    "user": 4,
    "features": {
      "users": 12,
      "roles": 5,
      "pipelines": 8,
      "teamTools": 9,
      "backup": 6,
      "orgHierarchy": 7,
      "myOrgs": 3,
      "orgActivity": 4,
      "trash": 0,
      "purchase": 0,
      "budget": 15
    },
    "volumeTiers": [
      {
        "minQty": 10,
        "discountPct": 5
      },
      {
        "minQty": 25,
        "discountPct": 10
      },
      {
        "minQty": 50,
        "discountPct": 15
      }
    ],
    "vatPct": 10
  },
  "addOnCart": {
    "proposals": 0,
    "users": 0,
    "features": []
  },
  "platformToggles": {
    "features": {},
    "wizardSteps": {}
  },
  "theme": "light",
  "lang": "fa",
  "sidebarCollapsed": false,
  "accent": "1E6BFF",
  "accent2": "22C8FF",
  "primary": "0B1A33",
  "fontScale": 1,
  "sessionMinutes": 60,
  "loginAttempts": {},
  "otpChallenges": {},
  "pending2fa": null,
  "purchaseRequests": [
    {
      "id": "pr1",
      "subjectType": "organization",
      "subjectId": "o2",
      "subjectName": "صنایع غذایی بهار",
      "planId": "pl3",
      "discountCode": null,
      "amountRial": 35000000,
      "status": "paid",
      "paymentRef": "ZP-90114522",
      "requestedByName": "مدیر صنایع غذایی بهار",
      "createdAtISO": "2026-08-14",
      "reviewedByName": null,
      "reviewNote": null
    }
  ],
  "detailDisplayCurrency": "IRR",
  "reportBuilder": {},
  "savedReports": [],
  "orgs": [
    {
      "id": "o1",
      "name": "شرکت فناوران ارمیس",
      "type": "org",
      "parent": null,
      "plan": "حرفه‌ای",
      "usersCount": 6
    },
    {
      "id": "o2",
      "name": "صنایع غذایی بهار",
      "type": "org",
      "parent": null,
      "plan": "استاندارد",
      "usersCount": 3
    },
    {
      "id": "o3",
      "name": "استارتاپ نوین‌کالا",
      "type": "org",
      "parent": null,
      "plan": "پایه",
      "usersCount": 2
    },
    {
      "id": "o4",
      "name": "گروه صنعتی الماس",
      "type": "org",
      "parent": null,
      "plan": "سازمانی",
      "usersCount": 50
    }
  ],
  "users": [
    {
      "id": "u0",
      "displayId": "QX-100001",
      "avatar": null,
      "name": "مدیر پلتفرم",
      "email": "admin@qortex.ir",
      "mobile": "09120000000",
      "role": "super_admin",
      "orgId": null,
      "active": true,
      "twoFactorEnabled": true,
      "departmentId": null,
      "ticket": {
        "enabled": true,
        "roleId": "tr1",
        "categoryIds": []
      },
      "passwordHash": "0bf8cd791fbf5958aceb410e16599338249099d940f1a466f3aa6ef89c496d97"
    },
    {
      "id": "u1",
      "displayId": "QX-100002",
      "avatar": null,
      "name": "علی محمدی",
      "email": "ali@ermis.ir",
      "mobile": "09121234567",
      "role": "org_admin",
      "orgId": "o1",
      "active": true,
      "twoFactorEnabled": false,
      "departmentId": "d1",
      "ticket": {
        "enabled": true,
        "roleId": "tr2",
        "categoryIds": [
          "tc1",
          "tc2",
          "tc3",
          "tc4"
        ]
      },
      "passwordHash": "f9ffc5ae6b091862b6b4e16e65e82ab98fe2dd6f19be49928d54f5d22bb5884e"
    },
    {
      "id": "u2",
      "displayId": "QX-100003",
      "avatar": null,
      "name": "سارا احمدی",
      "email": "sara@ermis.ir",
      "mobile": "09121112233",
      "role": "project_manager",
      "orgId": "o1",
      "active": true,
      "customPermissions": {},
      "twoFactorEnabled": false,
      "departmentId": null,
      "ticket": {
        "enabled": true,
        "roleId": null,
        "categoryIds": [
          "tc3"
        ]
      },
      "passwordHash": "0d3db44f915c71a1a6ce4c1490c520f2c20ced1d5935e89088da7eb910aa6ecf"
    },
    {
      "id": "u3",
      "displayId": "QX-100004",
      "avatar": null,
      "name": "رضا کریمی",
      "email": "reza@ermis.ir",
      "mobile": "09124445566",
      "role": "analyst",
      "orgId": "o1",
      "active": true,
      "customPermissions": {
        "can_delete": true
      },
      "twoFactorEnabled": false,
      "departmentId": "d2",
      "ticket": {
        "enabled": true,
        "roleId": "tr3",
        "categoryIds": [
          "tc1"
        ]
      },
      "passwordHash": "8cd8195cfb2be16bfdcbd186ba3d10bff99422a1b02fe05d5283c67ac94a9a6c"
    },
    {
      "id": "u4",
      "displayId": "QX-100005",
      "avatar": null,
      "name": "مریم رضایی",
      "email": "maryam@ermis.ir",
      "mobile": "09127778899",
      "role": "viewer",
      "orgId": "o1",
      "active": true,
      "twoFactorEnabled": false,
      "departmentId": null,
      "ticket": {
        "enabled": false,
        "roleId": null,
        "categoryIds": []
      },
      "passwordHash": "74cd1f56fe3ebf99c15a8442e918f524f2756d51fe4dde24c14d56b666101501"
    }
  ],
  "proposals": [
    {
      "id": "p1",
      "title": "کاتالوگ دیجیتال AR-VR",
      "orgId": "o1",
      "status": "در حال بررسی",
      "npv": 61507,
      "irr": 166.1,
      "bep": 30.17,
      "invest": 8500,
      "updated": "۱۴۰۴/۰۴/۲۰",
      "growthRate": 22,
      "marketShare": 8,
      "competitorMaxShare": 15
    },
    {
      "id": "p2",
      "title": "خط تولید بسته‌بندی هوشمند",
      "orgId": "o1",
      "status": "تأییدشده",
      "npv": 124300,
      "irr": 88.4,
      "bep": 41.2,
      "invest": 21000,
      "updated": "۱۴۰۴/۰۴/۱۵",
      "growthRate": 18,
      "marketShare": 25,
      "competitorMaxShare": 20
    },
    {
      "id": "p3",
      "title": "واحد فرآوری لبنیات",
      "orgId": "o2",
      "status": "پیش‌نویس",
      "npv": 38900,
      "irr": 52.7,
      "bep": 55.6,
      "invest": 12400,
      "updated": "۱۴۰۴/۰۴/۱۰",
      "growthRate": 6,
      "marketShare": 30,
      "competitorMaxShare": 22
    }
  ],
  "planCategories": [
    {
      "id": "c1",
      "name": "تولیدی",
      "description": "کارخانه، خط تولید، صنایع تبدیلی"
    },
    {
      "id": "c2",
      "name": "خدماتی",
      "description": "استارتاپ‌های خدماتی و دیجیتال"
    },
    {
      "id": "c3",
      "name": "کشاورزی و دام‌پروری",
      "description": "طرح‌های کشاورزی، گلخانه، دامداری"
    }
  ],
  "licensePlans": [
    {
      "id": "pl1",
      "name": "پایه (رایگان)",
      "categoryId": "c2",
      "durationDays": 30,
      "priceRial": 0,
      "maxUsers": 1,
      "maxProposals": 1,
      "freeProposalCount": 1,
      "subjectType": "both",
      "isActive": true
    },
    {
      "id": "pl2",
      "name": "استاندارد",
      "categoryId": "c1",
      "durationDays": 365,
      "priceRial": 12000000,
      "maxUsers": 5,
      "maxProposals": 10,
      "freeProposalCount": 1,
      "subjectType": "both",
      "isActive": true
    },
    {
      "id": "pl3",
      "name": "حرفه‌ای",
      "categoryId": "c1",
      "durationDays": 365,
      "priceRial": 35000000,
      "maxUsers": 10,
      "maxProposals": 30,
      "freeProposalCount": 3,
      "subjectType": "organization",
      "isActive": true
    },
    {
      "id": "pl4",
      "name": "سازمانی",
      "categoryId": "c2",
      "durationDays": 365,
      "priceRial": 90000000,
      "maxUsers": 50,
      "maxProposals": 100,
      "freeProposalCount": 5,
      "subjectType": "organization",
      "isActive": true
    },
    {
      "id": "pl6",
      "name": "کورتکس پلاس — طرح و بودجه",
      "categoryId": "c1",
      "durationDays": 365,
      "priceRial": 48000000,
      "maxUsers": 15,
      "maxProposals": 40,
      "freeProposalCount": 3,
      "subjectType": "organization",
      "isActive": true
    },
    {
      "id": "pl5",
      "name": "کشاورزی ویژه",
      "categoryId": "c3",
      "durationDays": 180,
      "priceRial": 8000000,
      "maxUsers": 3,
      "maxProposals": 6,
      "freeProposalCount": 1,
      "subjectType": "both",
      "isActive": true
    }
  ],
  "discountCodes": [
    {
      "id": "d1",
      "code": "QORTEX20",
      "discountType": "percent",
      "value": 20,
      "maxUses": 50,
      "usedCount": 12,
      "validUntilISO": "2026-12-31",
      "isActive": true
    },
    {
      "id": "d2",
      "code": "STARTUP5M",
      "discountType": "fixed",
      "value": 5000000,
      "maxUses": null,
      "usedCount": 3,
      "validUntilISO": "2027-03-01",
      "isActive": true
    }
  ],
  "licenses": [
    {
      "id": "l1",
      "licenseNumber": "QTX-1404-000001",
      "subjectType": "organization",
      "subjectId": "o1",
      "subjectName": "شرکت فناوران ارمیس",
      "planId": "pl3",
      "status": "فعال",
      "isFree": false,
      "pricePaidRial": 35000000,
      "startsAtISO": "2025-02-01",
      "expiresAtISO": "2027-12-31",
      "maxProposals": 30,
      "freeProposalBonus": 3,
      "proposalsUsed": 14,
      "maxUsers": 6
    },
    {
      "id": "l2",
      "licenseNumber": "QTX-1404-000002",
      "subjectType": "organization",
      "subjectId": "o2",
      "subjectName": "صنایع غذایی بهار",
      "planId": "pl2",
      "status": "فعال",
      "isFree": false,
      "pricePaidRial": 12000000,
      "startsAtISO": "2025-11-15",
      "expiresAtISO": "2027-11-15",
      "maxProposals": 10,
      "freeProposalBonus": 1,
      "proposalsUsed": 6,
      "maxUsers": 3
    },
    {
      "id": "l3",
      "licenseNumber": "QTX-1404-000003",
      "subjectType": "organization",
      "subjectId": "o3",
      "subjectName": "استارتاپ نوین‌کالا",
      "planId": "pl1",
      "status": "فعال",
      "isFree": true,
      "pricePaidRial": 0,
      "startsAtISO": "2026-07-20",
      "expiresAtISO": "2026-08-19",
      "maxProposals": 1,
      "freeProposalBonus": 1,
      "proposalsUsed": 1,
      "maxUsers": 1
    },
    {
      "id": "l4",
      "licenseNumber": "QTX-1403-000112",
      "subjectType": "organization",
      "subjectId": "o4",
      "subjectName": "گروه صنعتی الماس",
      "planId": "pl4",
      "status": "غیرفعال",
      "isFree": false,
      "pricePaidRial": 90000000,
      "startsAtISO": "2025-02-10",
      "expiresAtISO": "2026-02-10",
      "maxProposals": 100,
      "freeProposalBonus": 5,
      "proposalsUsed": 41,
      "maxUsers": 50
    },
    {
      "id": "l5",
      "licenseNumber": "QTX-1404-000004",
      "subjectType": "user",
      "subjectId": "u4",
      "subjectName": "مریم رضایی",
      "planId": "pl1",
      "status": "فعال",
      "isFree": true,
      "pricePaidRial": 0,
      "startsAtISO": "2026-06-01",
      "expiresAtISO": "2026-07-01",
      "maxProposals": 1,
      "freeProposalBonus": 1,
      "proposalsUsed": 1,
      "maxUsers": 1
    }
  ],
  "notifications": [
    {
      "id": "n1",
      "type": "license_expiring_30d",
      "title": "لایسنس «QTX-1404-000003» تا ۸ روز دیگر منقضی می‌شود",
      "message": "لایسنسِ استارتاپ نوین‌کالا در تاریخ ۱۴۰۵/۰۵/۲۸ منقضی می‌شود.",
      "isRead": false,
      "createdAtISO": "2026-08-10",
      "forSuperadmin": true
    }
  ],
  "licenseAdminTab": "list",
  "licenseFilters": {
    "q": "",
    "status": "",
    "subjectType": "",
    "minAmount": "",
    "maxAmount": "",
    "totalMin": "",
    "totalMax": "",
    "remMin": "",
    "remMax": "",
    "daysMax": ""
  },
  "permissionCatalog": [
    {
      "code": "proposals.view",
      "label": "مشاهدهٔ طرح‌ها"
    },
    {
      "code": "proposals.create",
      "label": "ایجاد طرح"
    },
    {
      "code": "proposals.edit",
      "label": "ویرایش طرح"
    },
    {
      "code": "proposals.delete",
      "label": "حذف طرح"
    },
    {
      "code": "users.view",
      "label": "مشاهدهٔ کاربران"
    },
    {
      "code": "users.manage",
      "label": "مدیریت کاربران"
    },
    {
      "code": "workflow.approve",
      "label": "تأیید گردش‌کار"
    },
    {
      "code": "tickets.manage",
      "label": "مدیریت تیکت‌ها"
    },
    {
      "code": "backup.trigger",
      "label": "گرفتن بک‌آپ"
    },
    {
      "code": "reports.export",
      "label": "خروجی گزارش"
    }
  ],
  "customRoles": [
    {
      "id": "r1",
      "name": "ناظر مالی",
      "permissions": [
        "proposals.view",
        "reports.export"
      ]
    }
  ],
  "userRoleAssignments": {
    "u1": [
      "r1"
    ]
  },
  "platformDomain": "qortex.ir",
  "userIdCounter": 100006,
  "reviewPipelines": [
    {
      "id": "wp1",
      "orgId": "o1",
      "name": "خط استاندارد طرح‌های تولیدی",
      "isActive": true,
      "isDefault": false,
      "priority": 10,
      "filter": {
        "projectTypes": [
          "production"
        ],
        "creatorUserIds": [],
        "minInvest": "",
        "maxInvest": ""
      },
      "stages": [
        {
          "id": "st1",
          "name": "بررسی کارشناسی",
          "reviewerUserIds": [
            "u3"
          ],
          "mode": "any",
          "canApprove": true,
          "canReject": true,
          "canRequestRevision": true,
          "slaDays": 3
        },
        {
          "id": "st2",
          "name": "تأیید مدیر پروژه",
          "reviewerUserIds": [
            "u2"
          ],
          "mode": "any",
          "canApprove": true,
          "canReject": true,
          "canRequestRevision": true,
          "slaDays": 2
        },
        {
          "id": "st3",
          "name": "تصویب نهایی",
          "reviewerUserIds": [
            "u1"
          ],
          "mode": "any",
          "canApprove": true,
          "canReject": true,
          "canRequestRevision": false,
          "slaDays": 5
        }
      ]
    },
    {
      "id": "wp2",
      "orgId": "o1",
      "name": "خط سریع طرح‌های خدماتی",
      "isActive": true,
      "isDefault": false,
      "priority": 20,
      "filter": {
        "projectTypes": [
          "service"
        ],
        "creatorUserIds": [],
        "minInvest": "",
        "maxInvest": ""
      },
      "stages": [
        {
          "id": "st4",
          "name": "تأیید مدیر سازمان",
          "reviewerUserIds": [
            "u1"
          ],
          "mode": "any",
          "canApprove": true,
          "canReject": true,
          "canRequestRevision": true,
          "slaDays": 2
        }
      ]
    },
    {
      "id": "wp3",
      "orgId": "o1",
      "name": "خط پیش‌فرض بررسی",
      "isActive": true,
      "isDefault": true,
      "priority": 99,
      "filter": {
        "projectTypes": [],
        "creatorUserIds": [],
        "minInvest": "",
        "maxInvest": ""
      },
      "stages": [
        {
          "id": "st5",
          "name": "بررسی و تصویب",
          "reviewerUserIds": [
            "u1"
          ],
          "mode": "any",
          "canApprove": true,
          "canReject": true,
          "canRequestRevision": true,
          "slaDays": 5
        }
      ]
    }
  ],
  "featureGrants": {
    "u2": [
      "users"
    ]
  },
  "userSettings": {},
  "platformSettings": {
    "defaultTheme": "light",
    "forceTheme": false,
    "brandAccent": "1E6BFF",
    "allowUserBranding": true,
    "sessionMinutes": 60,
    "minPasswordLength": 8,
    "maintenanceMode": false,
    "maintenanceMessage": ""
  },
  "platformUserFilters": {
    "q": "",
    "role": "",
    "orgId": "",
    "status": "",
    "sort": "name"
  },
  "tenants": [
    {
      "id": "tn1",
      "orgId": "o1",
      "slug": "ermis",
      "mode": "subdomain",
      "customDomain": null,
      "deployment": "saas",
      "status": "active",
      "sslStatus": "issued",
      "region": "ir-central",
      "createdAtISO": "2025-02-01",
      "dataResidency": "shared",
      "version": "0.19.0",
      "lastHeartbeatISO": "2026-08-17"
    },
    {
      "id": "tn2",
      "orgId": "o2",
      "slug": "bahar-food",
      "mode": "path",
      "customDomain": null,
      "deployment": "saas",
      "status": "active",
      "sslStatus": "issued",
      "region": "ir-central",
      "createdAtISO": "2025-11-15",
      "dataResidency": "shared",
      "version": "0.19.0",
      "lastHeartbeatISO": "2026-08-17"
    },
    {
      "id": "tn3",
      "orgId": "o4",
      "slug": "almas",
      "mode": "custom_domain",
      "customDomain": "tarh.almas-group.ir",
      "deployment": "self_hosted",
      "status": "active",
      "sslStatus": "pending_dns",
      "region": "on-premise",
      "createdAtISO": "2025-02-10",
      "dataResidency": "isolated",
      "version": "0.18.0",
      "lastHeartbeatISO": "2026-08-11"
    }
  ],
  "deploymentLicenses": [
    {
      "id": "dl1",
      "tenantId": "tn3",
      "key": "QTX-ALMAS-7F3K-9QW2-XZ41-B8D6",
      "issuedAtISO": "2025-02-10",
      "expiresAtISO": "2026-02-10",
      "maxUsers": 50,
      "maxProposals": 100,
      "revoked": false,
      "activatedAtISO": "2025-02-12",
      "fingerprint": "srv-almas-01:9f3a2c",
      "graceDays": 14
    }
  ],
  "memberships": [
    {
      "id": "mb1",
      "userId": "u1",
      "orgId": "o1",
      "orgRole": "org_admin",
      "status": "active",
      "joinedAtISO": "2025-02-01"
    },
    {
      "id": "mb2",
      "userId": "u1",
      "orgId": "o4",
      "orgRole": "analyst",
      "status": "active",
      "joinedAtISO": "2026-06-12"
    },
    {
      "id": "mb3",
      "userId": "u2",
      "orgId": "o1",
      "orgRole": "project_manager",
      "status": "active",
      "joinedAtISO": "2025-03-10"
    },
    {
      "id": "mb4",
      "userId": "u3",
      "orgId": "o1",
      "orgRole": "analyst",
      "status": "active",
      "joinedAtISO": "2025-04-02"
    },
    {
      "id": "mb5",
      "userId": "u4",
      "orgId": "o1",
      "orgRole": "viewer",
      "status": "active",
      "joinedAtISO": "2025-05-20"
    },
    {
      "id": "mb6",
      "userId": "u2",
      "orgId": "o2",
      "orgRole": "viewer",
      "status": "invited",
      "joinedAtISO": null,
      "invitedByName": "مدیر صنایع غذایی بهار"
    }
  ],
  "terms": [
    {
      "id": "tm1",
      "version": "1.0",
      "title": "قوانین و مقررات استفاده از سامانه Qortex",
      "publishedAtISO": "2026-01-15",
      "isCurrent": false,
      "requiresReaccept": false,
      "body": "۱. پذیرش شرایط\nبا ثبت‌نام در سامانه Qortex، شما می‌پذیرید که مفاد این سند را خوانده و با آن موافقت کرده‌اید.\n\n۲. حساب کاربری\nمسئولیت حفظ محرمانگی رمز عبور و کلیدهای API بر عهدهٔ کاربر است. هرگونه فعالیت انجام‌شده با حساب شما، متعلق به شما تلقی می‌شود.\n\n۳. مالکیت داده\nداده‌های طرح‌های توجیهی که وارد سامانه می‌کنید متعلق به شما یا سازمان شماست. Qortex صرفاً نگهدارندهٔ فنی این داده‌هاست.\n\n۴. سطح سرویس\nسامانه با تلاش حداکثری در دسترس نگه داشته می‌شود، اما تضمین صددرصدی برای در دسترس بودن پیوسته داده نمی‌شود."
    },
    {
      "id": "tm2",
      "version": "2.0",
      "title": "قوانین و مقررات استفاده از سامانه Qortex",
      "publishedAtISO": "2026-08-01",
      "isCurrent": true,
      "requiresReaccept": true,
      "body": "۱. پذیرش شرایط\nبا ثبت‌نام و استفاده از سامانه Qortex، شما تأیید می‌کنید که این سند را به‌طور کامل مطالعه کرده و با تمام بندهای آن موافق هستید. ادامهٔ استفاده از سامانه به‌منزلهٔ پذیرش نسخه‌های به‌روزشدهٔ این قوانین است.\n\n۲. حساب کاربری و امنیت\nحفظ محرمانگی رمز عبور، کد ورود دومرحله‌ای و کلیدهای API بر عهدهٔ کاربر است. هر فعالیتی که با حساب شما انجام شود، متوجه شماست. در صورت مشکوک شدن به دسترسی غیرمجاز، موظف به اطلاع فوری به پشتیبانی هستید.\n\n۳. مالکیت و محرمانگی داده\nتمام داده‌های طرح توجیهی، اسناد پیوست و اطلاعات مالی که وارد سامانه می‌کنید، متعلق به شما یا سازمان شماست. Qortex این داده‌ها را جز برای ارائهٔ سرویس پردازش نمی‌کند و بدون دستور قضایی در اختیار شخص ثالث قرار نمی‌دهد.\n\n۴. لایسنس و محدودیت‌ها\nاستفاده از سامانه محدود به سقف کاربر، تعداد طرح و مدت اعتبار لایسنس خریداری‌شده است. تلاش برای دور زدن این محدودیت‌ها، اشتراک‌گذاری حساب میان چند سازمان، یا مهندسی معکوس سامانه موجب لغو لایسنس بدون بازپرداخت می‌شود.\n\n۵. سرویس‌های افزوده\nاتصال API، استقرار اختصاصی روی سرور مشتری و دامنهٔ اختصاصی، سرویس‌های جداگانه با هزینهٔ مستقل هستند و صرفاً پس از توافق کتبی و فعال‌سازی توسط مدیر پلتفرم در دسترس قرار می‌گیرند.\n\n۶. صحت محتوای طرح\nمحاسبات مالی سامانه (NPV، IRR، نقطه سربه‌سر و مشابه) بر پایهٔ داده‌های ورودی خودِ کاربر انجام می‌شود. Qortex هیچ مسئولیتی در قبال تصمیم‌های سرمایه‌گذاری مبتنی بر این خروجی‌ها ندارد و جایگزین مشاور مالی نیست.\n\n۷. پشتیبان‌گیری\nمسئولیت نگهداری نسخهٔ پشتیبان از داده‌های حیاتی، در کنار پشتیبان‌گیری خودکار سامانه، بر عهدهٔ سازمان است.\n\n۸. تغییر قوانین\nمدیر پلتفرم می‌تواند این سند را به‌روز کند. در صورت تغییرات اساسی، پذیرش دوبارهٔ شما هنگام ورود درخواست خواهد شد."
    }
  ],
  "termsDraft": {
    "version": "",
    "title": "",
    "body": ""
  },
  "termsAcceptances": [
    {
      "userId": "u1",
      "termsId": "tm1",
      "version": "1.0",
      "atISO": "2025-02-01"
    }
  ],
  "validationRules": [
    {
      "id": "vr1",
      "code": "title.required",
      "label": "عنوان طرح الزامی است",
      "field": "general.title",
      "check": "required",
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۱ — مشخصات کلی",
      "step": 1
    },
    {
      "id": "vr2",
      "code": "summary.minWords",
      "label": "خلاصه مدیریتی حداقل ۵۰ کلمه باشد",
      "field": "general.execSummary",
      "check": "minWords",
      "param": 50,
      "severity": "warning",
      "isActive": true,
      "hint": "مرحله ۱ — خلاصه مدیریتی",
      "step": 1
    },
    {
      "id": "vr3",
      "code": "applicant.nationalId",
      "label": "شماره ملی (حقیقی) یا شماره ثبت (حقوقی) الزامی است",
      "field": "applicant.individual.nationalId, applicant.legal.regNumber",
      "check": "requiredAny",
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۳ — مشخصات متقاضی",
      "step": 3
    },
    {
      "id": "vr4",
      "code": "products.atLeastOne",
      "label": "حداقل یک محصول/خدمت ثبت شود",
      "field": "products",
      "check": "minRows",
      "param": 1,
      "rowKey": "name",
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۴ — محصولات و ظرفیت",
      "step": 4
    },
    {
      "id": "vr5",
      "code": "invest.positive",
      "label": "سرمایه‌گذاری ثابت باید بزرگ‌تر از صفر باشد",
      "field": "finance.fixedCapitalItems",
      "check": "sumPositive",
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۱۳ — سرمایه و تأمین مالی",
      "step": 13
    },
    {
      "id": "vr6",
      "code": "discount.range",
      "label": "نرخ تنزیل باید بین ۵ تا ۶۰ درصد باشد",
      "field": "assumptions.discount",
      "check": "range",
      "param": [
        5,
        60
      ],
      "scale": 100,
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۱۹ — فرضیات مالی",
      "step": 19
    },
    {
      "id": "vr7",
      "code": "inflation.range",
      "label": "نرخ تورم باید بین ۰ تا ۱۰۰ درصد باشد",
      "field": "assumptions.inflation",
      "check": "range",
      "param": [
        0,
        100
      ],
      "scale": 100,
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۱۹ — فرضیات مالی",
      "step": 19
    },
    {
      "id": "vr8",
      "code": "market.share",
      "label": "سهم بازار هدف باید بین ۰ تا ۱۰۰ درصد باشد",
      "field": "market.targetSharePercent",
      "check": "range",
      "param": [
        0,
        100
      ],
      "severity": "error",
      "isActive": true,
      "hint": "مرحله ۹ — مطالعه بازار",
      "step": 9
    },
    {
      "id": "vr9",
      "code": "personnel.atLeastOne",
      "label": "حداقل یک ردیف نیروی انسانی ثبت شود",
      "field": "personnel",
      "check": "minRows",
      "param": 1,
      "rowKey": "position",
      "severity": "warning",
      "isActive": true,
      "hint": "مرحله ۶ — نیروی انسانی",
      "step": 6
    },
    {
      "id": "vr10",
      "code": "npv.nonNegative",
      "label": "NPV منفی — طرح در نرخ تنزیل فعلی توجیه اقتصادی ندارد",
      "field": "__kpi.npv",
      "check": "gte",
      "param": 0,
      "severity": "warning",
      "isActive": true,
      "hint": "مرحله ۱۹ — فرضیات مالی",
      "step": 19
    }
  ],
  "orgValidationOverrides": {
    "o1": {
      "summary.minWords": {
        "disabled": true
      }
    }
  },
  "forcedSubmissions": [],
  "savedFilters": [],
  "orgDepartments": [
    {
      "id": "d1",
      "name": "مالی",
      "memberUserIds": [
        "u1"
      ],
      "managerUserId": "u1",
      "ticketRoleId": "tr2",
      "ticketCategoryIds": [
        "tc2",
        "tc4"
      ]
    },
    {
      "id": "d2",
      "name": "فنی",
      "memberUserIds": [
        "u3"
      ],
      "managerUserId": null,
      "ticketRoleId": "tr3",
      "ticketCategoryIds": [
        "tc1"
      ]
    }
  ],
  "referralLinks": [
    {
      "id": "rl1",
      "code": "INV-QRTX2026",
      "roleAssigned": "analyst",
      "maxUses": 10,
      "usedCount": 2,
      "isActive": true
    }
  ],
  "apiKeys": [
    {
      "id": "ak1",
      "label": "یکپارچه‌سازی حسابداری",
      "scope": "org",
      "orgId": "o1",
      "keyPreview": "qk_live_••••••••a91f",
      "createdAtISO": "2026-07-15",
      "lastUsedAtISO": "2026-08-12",
      "isActive": true
    },
    {
      "id": "ak0",
      "label": "مانیتورینگ داخلی پلتفرم",
      "scope": "platform",
      "orgId": null,
      "keyPreview": "qk_root_••••••••7c20",
      "createdAtISO": "2026-06-02",
      "lastUsedAtISO": "2026-08-16",
      "isActive": true
    }
  ],
  "apiAccessGrants": [
    {
      "orgId": "o1",
      "enabled": true,
      "billing": "paid",
      "monthlyFeeRial": 15000000,
      "rateLimitPerMin": 120,
      "maxKeys": 3,
      "grantedAtISO": "2026-07-10",
      "expiresAtISO": "2027-07-10",
      "note": "قرارداد یکپارچه‌سازی حسابداری"
    }
  ],
  "orgActivityLog": [
    {
      "id": "oa1",
      "action": "membership.added",
      "userLabel": "مریم رضایی",
      "detail": "به سازمان اضافه شد",
      "createdAtISO": "2026-08-01",
      "severity": "low"
    },
    {
      "id": "oa2",
      "action": "proposal.comment",
      "userLabel": "رضا کریمی",
      "detail": "روی طرح «واحد تولید بسته‌بندی هوشمند» کامنت گذاشت",
      "createdAtISO": "2026-08-09",
      "severity": "low"
    },
    {
      "id": "oa3",
      "action": "proposal.updated",
      "userLabel": "مریم رضایی",
      "detail": "بخش مفروضات مالی طرح را ویرایش کرد",
      "createdAtISO": "2026-08-10",
      "severity": "medium"
    }
  ],
  "proposalComments": [
    {
      "id": "cm1",
      "proposalId": "p1",
      "authorName": "مدیر سازمان",
      "isObserver": false,
      "content": "لطفاً بخش فرضیات تورم بازبینی شود.",
      "createdAtISO": "2026-08-09"
    }
  ],
  "ticketCategories": [
    {
      "id": "tc1",
      "name": "فنی/باگ",
      "orgId": null,
      "colorHex": "#e74c3c",
      "isActive": true
    },
    {
      "id": "tc2",
      "name": "مالی/لایسنس",
      "orgId": null,
      "colorHex": "#d4af37",
      "isActive": true
    },
    {
      "id": "tc3",
      "name": "سؤال عمومی",
      "orgId": null,
      "colorHex": "#3498db",
      "isActive": true
    },
    {
      "id": "tc4",
      "name": "درخواست داخلی واحد مالی",
      "orgId": "o1",
      "colorHex": "#2ecc71",
      "isActive": true
    }
  ],
  "ticketRoles": [
    {
      "id": "tr1",
      "name": "کارشناس پشتیبانی پلتفرم",
      "orgId": null,
      "perms": {
        "viewAll": true,
        "reply": true,
        "close": true,
        "assign": true,
        "manageCategories": false
      }
    },
    {
      "id": "tr2",
      "name": "مسئول تیکت سازمان",
      "orgId": "o1",
      "perms": {
        "viewAll": true,
        "reply": true,
        "close": true,
        "assign": true,
        "manageCategories": true
      }
    },
    {
      "id": "tr3",
      "name": "پاسخ‌گوی واحد فنی",
      "orgId": "o1",
      "perms": {
        "viewAll": false,
        "reply": true,
        "close": false,
        "assign": false,
        "manageCategories": false
      }
    }
  ],
  "tickets": [
    {
      "id": "t1",
      "ticketNumber": "TCK-000001",
      "subject": "خطا در محاسبه IRR طرح",
      "categoryId": "tc1",
      "priority": "high",
      "status": "open",
      "orgId": "o1",
      "targetOrgId": null,
      "createdByUserId": "u2",
      "createdByName": "مریم رضایی",
      "createdAtISO": "2026-08-10",
      "lastMessageAtISO": "2026-08-11",
      "messages": [
        {
          "id": "m1",
          "authorName": "مریم رضایی",
          "authorIsAgent": false,
          "content": "در محاسبه IRR طرح شماره ۳ عدد منفی نمایش داده می‌شود.",
          "createdAtISO": "2026-08-10"
        },
        {
          "id": "m2",
          "authorName": "پشتیبانی Qortex",
          "authorIsAgent": true,
          "content": "بررسی شد، در حال رفع است.",
          "createdAtISO": "2026-08-11"
        }
      ]
    },
    {
      "id": "t2",
      "ticketNumber": "TCK-000002",
      "subject": "سؤال دربارهٔ تمدید لایسنس",
      "categoryId": "tc2",
      "priority": "medium",
      "status": "answered",
      "orgId": "o2",
      "targetOrgId": null,
      "createdByUserId": "u3",
      "createdByName": "مدیر صنایع غذایی بهار",
      "createdAtISO": "2026-08-09",
      "lastMessageAtISO": "2026-08-09",
      "messages": []
    }
  ],
  "orgHierarchyLinks": [
    {
      "id": "h1",
      "parentOrgId": "o4",
      "parentOrgName": "گروه صنعتی الماس",
      "childOrgId": "o1",
      "childOrgName": "شرکت فناوران ارمیس",
      "status": "accepted",
      "requestedByOrgId": "o4",
      "createdAtISO": "2026-07-01"
    },
    {
      "id": "h2",
      "parentOrgId": "o2",
      "parentOrgName": "صنایع غذایی بهار",
      "childOrgId": "o1",
      "childOrgName": "شرکت فناوران ارمیس",
      "status": "pending",
      "requestedByOrgId": "o2",
      "createdAtISO": "2026-08-09"
    }
  ],
  "proposalObservers": [
    {
      "id": "ob1",
      "proposalId": "p1",
      "proposalTitle": "واحد تولید بسته‌بندی هوشمند",
      "contactEmail": "nazer@example.com",
      "contactPhone": null,
      "inviteCode": "OBS-A1B2C3D4",
      "status": "active",
      "invitedByName": "مدیر سازمان",
      "createdAtISO": "2026-08-05"
    }
  ],
  "trashedProposals": [
    {
      "id": "tp1",
      "proposalId": "p_old1",
      "title": "طرح آزمایشیِ رهاشده",
      "deletedAtISO": "2026-08-01",
      "deletedByName": "کارشناس تحلیل",
      "deleteReason": "داده اشتباه وارد شده بود",
      "autopurgeAtISO": "2026-09-01"
    }
  ],
  "orgTrashSettings": {
    "retentionDays": 30
  },
  "backupJobs": [
    {
      "id": "bk1",
      "scope": "org",
      "orgId": "o1",
      "triggeredBy": "manual",
      "destination": "local",
      "status": "completed",
      "sizeBytes": 2450000,
      "startedAtISO": "2026-08-10",
      "completedAtISO": "2026-08-10"
    },
    {
      "id": "bk2",
      "scope": "platform",
      "orgId": null,
      "triggeredBy": "auto",
      "destination": "local",
      "status": "completed",
      "sizeBytes": 18900000,
      "startedAtISO": "2026-08-08",
      "completedAtISO": "2026-08-08"
    }
  ],
  "orgBackupConfig": {
    "destination": "local",
    "autoBackupEnabled": false,
    "autoBackupFrequency": "weekly",
    "hasGoogleDriveConnected": false,
    "googleDriveFolder": "Qortex/Org-Backups",
    "retentionCount": 10
  },
  "platformBackupConfig": {
    "destination": "local",
    "autoBackupEnabled": true,
    "autoBackupFrequency": "weekly",
    "hasGoogleDriveConnected": false,
    "googleDriveFolder": "Qortex/Platform-Backups",
    "retentionCount": 20,
    "includeUploads": true,
    "includeAuditLogs": true
  },
  "userProfiles": {
    "u1": {
      "personType": "individual",
      "nationalId": "0012345678",
      "firstName": "علی",
      "lastName": "محمدی",
      "gender": "male",
      "mobile": "09121234567",
      "phone": "",
      "address": "تهران",
      "avatarDataUrl": null,
      "companyName": "",
      "companyRegNumber": "",
      "companyNationalId": ""
    }
  },
  "currencies": [
    {
      "code": "IRR",
      "name": "ریال ایران",
      "rialRate": 1,
      "isBase": true,
      "source": "ثابت"
    },
    {
      "code": "IRT",
      "name": "تومان",
      "rialRate": 10,
      "isBase": false,
      "source": "ثابت (نمایشی)"
    },
    {
      "code": "USD",
      "name": "دلار آمریکا",
      "rialRate": 1870000,
      "isBase": false,
      "source": "دستی (سوپرادمین)"
    },
    {
      "code": "EUR",
      "name": "یورو",
      "rialRate": 2030000,
      "isBase": false,
      "source": "دستی (سوپرادمین)"
    },
    {
      "code": "TRY",
      "name": "لیر ترکیه",
      "rialRate": 46000,
      "isBase": false,
      "source": "دستی (سوپرادمین)"
    },
    {
      "code": "AED",
      "name": "درهم امارات",
      "rialRate": 509000,
      "isBase": false,
      "source": "دستی (سوپرادمین)"
    },
    {
      "code": "GBP",
      "name": "پوند انگلیس",
      "rialRate": 2370000,
      "isBase": false,
      "source": "دستی (سوپرادمین)"
    },
    {
      "code": "GOLD_OUNCE",
      "name": "اونس جهانی طلا",
      "rialRate": 4488000000,
      "isBase": false,
      "source": "API طلا (fallback پیش‌فرض)"
    },
    {
      "code": "GOLD_18K",
      "name": "طلای ۱۸ عیار (هر گرم)",
      "rialRate": 108188556,
      "isBase": false,
      "source": "محاسبه‌شده از اونس"
    }
  ],
  "smsGateway": {
    "provider": "kavenegar",
    "apiKey": "",
    "sender": "",
    "enabled": false
  },
  "paymentGateway": {
    "provider": "zarinpal",
    "merchantId": "",
    "callbackUrl": "",
    "sandbox": true,
    "enabled": false
  },
  "platformPaymentGateway": {
    "provider": "zarinpal",
    "merchantId": "",
    "callbackUrl": "https://app.bizplan.ir/billing/callback",
    "sandbox": true,
    "enabled": false
  },
  "billingTransactions": [
    {
      "id": "t1",
      "org": "شرکت فناوران ارمیس",
      "plan": "حرفه‌ای",
      "amount": 48000000,
      "status": "موفق",
      "date": "۱۴۰۴/۰۴/۱۸",
      "ref": "ZP-88291034"
    },
    {
      "id": "t2",
      "org": "صنایع غذایی بهار",
      "plan": "استاندارد",
      "amount": 24000000,
      "status": "موفق",
      "date": "۱۴۰۴/۰۴/۱۰",
      "ref": "ZP-88204471"
    },
    {
      "id": "t3",
      "org": "استارتاپ نوین‌کالا",
      "plan": "پایه",
      "amount": 9500000,
      "status": "ناموفق",
      "date": "۱۴۰۴/۰۳/۲۸",
      "ref": "ZP-87950012"
    },
    {
      "id": "t4",
      "org": "گروه صنعتی الماس",
      "plan": "سازمانی",
      "amount": 96000000,
      "status": "در انتظار",
      "date": "۱۴۰۴/۰۳/۱۵",
      "ref": "ZP-87801199"
    }
  ],
  "auditLogs": [
    {
      "id": "a1",
      "action": "USER_ROLE_CHANGED",
      "actor": "علی محمدی",
      "org": "شرکت فناوران ارمیس",
      "detail": "دسترسی can_delete برای رضا کریمی به true تغییر کرد",
      "severity": "HIGH",
      "time": "۱۴۰۴/۰۴/۲۰ ۱۴:۲۲"
    },
    {
      "id": "a2",
      "action": "LICENSE_ISSUED",
      "actor": "مدیر پلتفرم",
      "org": "گروه صنعتی الماس",
      "detail": "لایسنس پلن سازمانی صادر شد (۱۲ کاربر)",
      "severity": "MEDIUM",
      "time": "۱۴۰۴/۰۴/۱۹ ۱۰:۰۵"
    },
    {
      "id": "a3",
      "action": "PROPOSAL_DELETED",
      "actor": "سارا احمدی",
      "org": "شرکت فناوران ارمیس",
      "detail": "طرح «نمونه آزمایشی Q2» حذف شد",
      "severity": "HIGH",
      "time": "۱۴۰۴/۰۴/۱۸ ۰۹:۴۰"
    },
    {
      "id": "a4",
      "action": "LOGIN_FAILED",
      "actor": "ناشناس",
      "org": "—",
      "detail": "۳ تلاش ناموفق ورود برای reza@ermis.ir",
      "severity": "MEDIUM",
      "time": "۱۴۰۴/۰۴/۱۷ ۲۳:۱۱"
    },
    {
      "id": "a5",
      "action": "WORKFLOW_APPROVED",
      "actor": "رضا کریمی",
      "org": "شرکت فناوران ارمیس",
      "detail": "مرحله «بررسی فنی» طرح کاتالوگ دیجیتال تأیید شد",
      "severity": "LOW",
      "time": "۱۴۰۴/۰۴/۱۸ ۱۱:۱۵"
    },
    {
      "id": "a6",
      "action": "SETTINGS_CHANGED",
      "actor": "مدیر پلتفرم",
      "org": "—",
      "detail": "نرخ ارز USD به ۵۸۰,۰۰۰ ریال تغییر کرد",
      "severity": "MEDIUM",
      "time": "۱۴۰۴/۰۴/۱۶ ۱۶:۳۰"
    },
    {
      "id": "a7",
      "action": "ORG_CREATED",
      "actor": "مدیر پلتفرم",
      "org": "استارتاپ نوین‌کالا",
      "detail": "سازمان جدید با کد فعال‌سازی BP-XXXX ثبت شد",
      "severity": "LOW",
      "time": "۱۴۰۴/۰۴/۱۰ ۰۸:۵۰"
    }
  ],
  "documents": [
    {
      "id": "d1",
      "proposalId": "p1",
      "name": "مطالعات-بازار-اولیه.pdf",
      "size": 842000,
      "type": "pdf",
      "uploadedBy": "رضا کریمی",
      "uploadedAt": "۱۴۰۴/۰۴/۱۲"
    },
    {
      "id": "d2",
      "proposalId": "p1",
      "name": "برآورد-تجهیزات.xlsx",
      "size": 213000,
      "type": "xlsx",
      "uploadedBy": "علی محمدی",
      "uploadedAt": "۱۴۰۴/۰۴/۱۴"
    },
    {
      "id": "d3",
      "proposalId": "p2",
      "name": "مجوز-محیط‌زیست.pdf",
      "size": 1250000,
      "type": "pdf",
      "uploadedBy": "سارا احمدی",
      "uploadedAt": "۱۴۰۴/۰۴/۰۸"
    }
  ],
  "aiCache": {},
  "proposalVersions": {
    "p1": [
      {
        "version": 3,
        "editedBy": "علی محمدی",
        "date": "۱۴۰۴/۰۴/۲۰",
        "summary": "اصلاح نرخ تورم بر اساس بازخورد بررسی مالی",
        "npv": 61507,
        "irr": 166.1
      },
      {
        "version": 2,
        "editedBy": "سارا احمدی",
        "date": "۱۴۰۴/۰۴/۱۷",
        "summary": "بروزرسانی برآورد سرمایه‌گذاری اولیه",
        "npv": 58200,
        "irr": 158.4
      },
      {
        "version": 1,
        "editedBy": "رضا کریمی",
        "date": "۱۴۰۴/۰۴/۱۲",
        "summary": "نسخه اولیه ثبت‌شده",
        "npv": 52100,
        "irr": 142
      }
    ]
  },
  "proposalLocks": {},
  "workflowByProposal": {
    "p1": {
      "steps": [
        {
          "step": 1,
          "name": "بررسی فنی",
          "role": "analyst",
          "status": "pending",
          "by": null,
          "date": null,
          "comment": null
        },
        {
          "step": 2,
          "name": "بررسی مالی",
          "role": "project_manager",
          "status": "idle",
          "by": null,
          "date": null,
          "comment": null
        },
        {
          "step": 3,
          "name": "تأیید نهایی",
          "role": "org_admin",
          "status": "idle",
          "by": null,
          "date": null,
          "comment": null
        }
      ],
      "history": [
        {
          "text": "طرح در ۱۴۰۴/۰۴/۱۶ برای بررسی ارسال شد",
          "tone": "gold"
        }
      ]
    },
    "p2": {
      "steps": [
        {
          "step": 1,
          "name": "بررسی فنی",
          "role": "analyst",
          "status": "done",
          "by": "رضا کریمی",
          "date": "۱۴۰۴/۰۴/۱۲",
          "comment": null
        },
        {
          "step": 2,
          "name": "بررسی مالی",
          "role": "project_manager",
          "status": "done",
          "by": "سارا احمدی",
          "date": "۱۴۰۴/۰۴/۱۳",
          "comment": null
        },
        {
          "step": 3,
          "name": "تأیید نهایی",
          "role": "org_admin",
          "status": "done",
          "by": "علی محمدی",
          "date": "۱۴۰۴/۰۴/۱۵",
          "comment": null
        }
      ],
      "history": [
        {
          "text": "طرح در ۱۴۰۴/۰۴/۱۵ توسط علی محمدی تأیید نهایی شد",
          "tone": "success"
        },
        {
          "text": "مرحله «بررسی مالی» توسط سارا احمدی تأیید شد",
          "tone": "success"
        },
        {
          "text": "مرحله «بررسی فنی» توسط رضا کریمی تأیید شد",
          "tone": "success"
        },
        {
          "text": "طرح در ۱۴۰۴/۰۴/۱۱ برای بررسی ارسال شد",
          "tone": "gold"
        }
      ]
    },
    "p3": {
      "steps": [
        {
          "step": 1,
          "name": "بررسی فنی",
          "role": "analyst",
          "status": "idle",
          "by": null,
          "date": null,
          "comment": null
        },
        {
          "step": 2,
          "name": "بررسی مالی",
          "role": "project_manager",
          "status": "idle",
          "by": null,
          "date": null,
          "comment": null
        },
        {
          "step": 3,
          "name": "تأیید نهایی",
          "role": "org_admin",
          "status": "idle",
          "by": null,
          "date": null,
          "comment": null
        }
      ],
      "history": []
    }
  }
} as const;
export type Seed = typeof SEED;
export const SCHEMA_VERSION = 22;
export const DEMO_SOURCE_VERSION = '0.25.5-demo';
