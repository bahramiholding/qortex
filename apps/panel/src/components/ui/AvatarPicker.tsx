'use client';
/* انتخاب و آپلود عکس پروفایل.

   قرارداد با بک‌اند (user-mgmt):
     POST   /me/avatar            multipart، فیلد «file»
     DELETE /me/avatar            برداشتن عکس
     GET    /users/{id}/avatar    تصویر — نیازمند احراز هویت

   چرا تصویر با fetch و blob گرفته می‌شود و نه <img src=…>: مسیر آواتار
   توکن Bearer می‌خواهد و مرورگر روی درخواستِ <img> هدر نمی‌گذارد. پس
   یک بار خودمان می‌گیریم و به objectURL تبدیل می‌کنیم.

   محدودیت‌ها همان بک‌اند است و اینجا هم *قبل از* ارسال بررسی می‌شود —
   نه به‌جای آن. سرور مرجع است؛ این فقط کاربر را منتظر آپلودِ محکوم به
   شکست نمی‌گذارد. */
import { useRef, useState } from 'react';
import { Avatar, Button } from './index';
import { Icon } from './Icon';
import { useI18n } from '@/lib/i18n';
import { ApiError, api } from '@/lib/api/client';
import { clearAvatar, setAvatarFromFile, useAvatarUrl } from '@/lib/api/avatar-store';
import { acceptOf, humanSize, uploadProfile, validateUpload } from '@/lib/upload-limits';

/* سقف و فرمت از `lib/upload-limits.ts` — قرینهٔ بک‌اند. قبلاً ۲MB و
   سه فرمت اینجا هاردکد بود و با سرور یکی نبود. */
const AVATAR_PROFILE = uploadProfile('avatar');
/** متن راهنما زیر دکمه — از همان منبع، تا با سقف واقعی یکی بماند */
const AVATAR_HINT = humanSize(AVATAR_PROFILE.maxBytes);

export function AvatarPicker({ userId, name, size = 76, onChange }: {
  userId: string;
  name: string;
  size?: number;
  /** بعد از آپلود یا حذف — تا صفحهٔ والد بتواند وضعیتش را تازه کند */
  onChange?: (hasAvatar: boolean) => void;
}) {
  const { t } = useI18n();
  const fileRef = useRef<HTMLInputElement>(null);
  /* آدرس از کش مشترک می‌آید، نه state محلی — تا آواتار هدر و منو هم
     با همین یک تغییر به‌روز شوند. */
  const url = useAvatarUrl(userId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const pick = () => { setError(''); fileRef.current?.click(); };

  const upload = async (file: File) => {
    setError('');
    /* یک اعتبارسنج مشترک — پیام و عدد از `lib/upload-limits.ts`.
       قبلاً متن «۲ مگابایت» اینجا نوشته شده بود و وقتی سقف عوض شد،
       پیام همان ماند: کاربر «۲ مگابایت» می‌خواند ولی ۵۰۰ کیلوبایت رد
       می‌شد. */
    const err = validateUpload(file, 'avatar');
    if (err) { setError(err); return; }

    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', file);
      await api.upload('/user-mgmt/me/avatar', form);

      /* تصویر تازه در کش مشترک می‌نشیند، پس هدر و منو هم بلافاصله
         عوض می‌شوند — نه فقط این صفحه. */
      setAvatarFromFile(userId, file);
      onChange?.(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'آپلود ناموفق بود.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    setError('');
    try {
      await api.del('/user-mgmt/me/avatar');
      clearAvatar(userId);
      onChange?.(false);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'حذف ناموفق بود.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex items-center gap-3 flex-wrap">
      <button type="button" onClick={pick} disabled={busy}
        className="relative"
        style={{ borderRadius: '50%', border: 'none', background: 'none', padding: 0, cursor: busy ? 'wait' : 'pointer' }}
        title={t('تغییر عکس پروفایل')} aria-label={t('تغییر عکس پروفایل')}>
        <Avatar name={name} id={userId} size={size} src={url} />
        {/* نشانِ دوربین روی گوشه — تا معلوم باشد قابل کلیک است */}
        <span className="grid place-items-center"
          style={{
            position: 'absolute', insetInlineEnd: -2, bottom: -2,
            width: 26, height: 26, borderRadius: '50%',
            background: 'rgb(var(--accent))', color: '#101010',
            border: '2px solid rgb(var(--bg-1))',
          }}>
          <Icon name={busy ? 'loader' : 'upload'} size={13} className={busy ? 'animate-spin' : ''} />
        </span>
      </button>

      <div className="grid gap-1">
        <div className="flex gap-1 flex-wrap">
          <Button size="sm" variant="soft" icon="upload" onClick={pick} disabled={busy}>
            {url ? t('تغییر عکس') : t('افزودن عکس')}
          </Button>
          {url && (
            <Button size="sm" variant="ghost" icon="trash" onClick={remove} disabled={busy}>
              {t('حذف عکس')}
            </Button>
          )}
        </div>
        <span className="text-faint" style={{ fontSize: 11 }}>
          {t('PNG یا JPEG — حداکثر')} <span className="num">{AVATAR_HINT}</span>
        </span>
        {error && (
          <span style={{ fontSize: 11, color: 'rgb(var(--danger))' }} role="alert">{error}</span>
        )}
      </div>

      <input ref={fileRef} type="file" accept={acceptOf(AVATAR_PROFILE)} hidden
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void upload(f);
          // پاک‌کردن مقدار تا انتخاب دوبارهٔ همان فایل هم onChange بدهد
          e.target.value = '';
        }} />
    </div>
  );
}
