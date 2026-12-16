'use client';
/* یک هوک برای «این سازمان چه چیزی دارد؟» در هر دو حالت.
   حالت api: پاسخ `/entitlements/me` (تا رسیدن پاسخ null است — منو را خالی نمی‌پراند).
   حالت نمایشی: محاسبهٔ محلی با همان قواعد سرور (local-entitlement.ts). */
import { useEffect, useState } from 'react';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { entitlementIsLive, getEntitlement, type Entitlement } from './entitlement-service';
import { useLocalEntitlement } from './local-entitlement';

export function useEntitlement(): { ent: Entitlement | null; reload: () => void } {
  const local = useLocalEntitlement();
  const session = useAppStore((s) => s.session);
  const scope = useLocalScope();
  const [remote, setRemote] = useState<Entitlement | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!entitlementIsLive || !session) return;
    let alive = true;
    void getEntitlement().then((e) => { if (alive) setRemote(e); }).catch(() => { /* سرور نبود — قفلی نشان نمی‌دهیم */ });
    return () => { alive = false; };
  }, [session?.userId, scope.orgId, tick]);
  return { ent: entitlementIsLive ? remote : local, reload: () => setTick((t) => t + 1) };
}

/** بخش‌هایی که بدون لایسنس فعال هم در منو می‌مانند: راه خرید، پشتیبانی و حساب کاربری. */
export const LICENSE_FREE_NAV = new Set(['dashboard', 'purchase', 'tickets', 'profile', 'notifications', 'settings', 'myOrgs', 'currency']);

/** دلیل بسته‌بودن ثبت طرح، یا null اگر آزاد است */
export function proposalBlock(ent: Entitlement | null): string | null {
  if (!ent || ent.unlimited) return null;
  if (!ent.hasLicense) return 'برای ثبت طرح، ابتدا لایسنس تهیه کنید؛ پس از تأیید، این بخش باز می‌شود.';
  if (ent.status === 'expired') return 'لایسنس سازمان منقضی شده است؛ برای ثبت طرح آن را تمدید کنید.';
  if (!ent.active) return 'لایسنس سازمان غیرفعال است.';
  if ((ent.proposalsLeft ?? 1) <= 0) return `سهمیهٔ طرح لایسنس تمام شده است (${ent.proposalsUsed} از ${ent.maxProposals}).`;
  return null;
}

/** دلیل بسته‌بودن دعوت عضو تازه، یا null */
export function inviteBlock(ent: Entitlement | null): string | null {
  if (!ent || ent.unlimited) return null;
  if (!ent.active) return 'دعوت اعضا پس از فعال‌شدن لایسنس ممکن است.';
  if ((ent.seatsLeft ?? 1) <= 0) return `ظرفیت کاربران لایسنس پر است (${ent.usersCount} از ${ent.maxUsers}).`;
  return null;
}
