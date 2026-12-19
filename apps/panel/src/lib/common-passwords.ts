/* رمزهای رایج و قابل حدس (v8.3.9، ممیزی QX-SEC-14) — همان قاعدهٔ apps/api/app/core/common_passwords.py.
   آزمون test_v839_hardening فهرست و رفتار دو طرف را یکی نگه می‌دارد؛ هر تغییری باید در هر دو باشد.
   رقم و نمادِ دو سرِ رمز کنار می‌رود، جایگزین‌های رایج (P@ssw0rd) برمی‌گردند و فقط حروف لاتین می‌ماند؛ رد می‌شود اگر
   این هسته در فهرست باشد، تکه‌ای ۴+ حرفی از ردیف صفحه‌کلید یا الفبا باشد، یا ۴+ حرف از فقط ۱ یا ۲ حرف متفاوت. */

export const COMMON_BASES: ReadonlySet<string> = new Set(`
  abbas access admin administrator ali amir amirhossein android apple asdf asdfg autumn azerty
  baseball batman bizplan buster changeme charlie comfar company computer cookie daniel default demo
  dragon ermis esfahan farsi fateme fatemeh football freedom ginger google guest hasan hassan hello
  hosein hossein hunter iloveyou internet iphone iran irani iranian isfahan javad jessica jordan
  karaj kerman killer letmein linux login love lovely maggie mahsa maryam mashhad master mehdi
  michael microsoft mohamad mohammad mohammadreza monkey mypass mypassword narges nazanin office
  parsi pass passwd password pepper persia persian princess pwd qazwsx qazxsw qortex qortexai
  qortexplus qwerty qwertz ranger reza robert root saeed samsung sara secret secure security server
  shadow shiraz soccer spring starwars summer sunshine superman system tabriz tehran temp test
  testing thomas trustno user welcome whatever windows winter zahra zaq zaqxsw zxcv
`.split(/\s+/).filter(Boolean));

const LEET: Record<string, string> = { '@': 'a', '4': 'a', '0': 'o', '1': 'i', '!': 'i', '3': 'e', '$': 's', '5': 's', '7': 't', '+': 't' };
const EDGE = new Set('0123456789!@#$%^&*()_+-=.,;:?/\\|~`\'" ');
const ROWS = ['qwertyuiopasdfghjklzxcvbnm', 'abcdefghijklmnopqrstuvwxyz'];

export const COMMON_PASSWORD_MESSAGE = 'رمز بسیار رایج یا قابل حدس است (مثل Password@123)؛ ترکیب دیگری بسازید';

export function passwordCore(p: string): string {
  let s = (p ?? '').trim().toLowerCase();
  let a = 0, b = s.length;
  while (a < b && EDGE.has(s[a])) a++;
  while (b > a && EDGE.has(s[b - 1])) b--;
  s = s.slice(a, b);
  return Array.from(s, (c) => LEET[c] ?? c).filter((c) => c >= 'a' && c <= 'z').join('');
}

export function isCommonPassword(p: string): boolean {
  const c = passwordCore(p);
  if (!c) return false;
  if (COMMON_BASES.has(c)) return true;
  if (c.length >= 4 && ROWS.some((r) => r.includes(c) || [...r].reverse().join('').includes(c))) return true;
  return c.length >= 4 && new Set(c).size <= 2;
}
