/* آزمون واحد ثبت‌نام و ورود با پیامک و ۲FA مستقل از زبان (v8.3) — کد واقعی src/lib/api/auth-service.ts و
   src/lib/auth.ts روی fetch ساختگی که قرارداد سرور را بازی می‌کند (کدهای وضعیت، سرآیندها، بدنه):
     node /opt/npm-tools/node_modules/tsx/dist/cli.mjs tests_predeploy/sms-auth.test.mts */
import assert from 'node:assert/strict';

const results: { name: string; ok: boolean; err?: string }[] = [];
async function test(name: string, fn: () => Promise<void> | void) {
  try { await fn(); results.push({ name, ok: true }); } catch (e) { results.push({ name, ok: false, err: (e as Error).stack }); }
}

const store = new Map<string, string>();
const g = globalThis as any;
g.window = g;
g.localStorage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } };
g.location = { origin: 'https://qortex.test', pathname: '/login', search: '' };
process.env.NEXT_PUBLIC_DATA_MODE = 'api';
process.env.NEXT_PUBLIC_API_BASE = '/api/v1';

const b64 = (o: object) => Buffer.from(JSON.stringify(o)).toString('base64url');
const jwt = (sub = 'u1') => `${b64({ alg: 'HS512' })}.${b64({ sub, exp: Math.floor(Date.now() / 1000) + 900 })}.sig`;

/* ── سرور ساختگی با همان قرارداد backend v8.3 ── */
type Call = { url: string; method: string; body: any; headers: Headers };
let calls: Call[] = [];
const SMS = { phone: '09121234567', code: '482913', has2fa: false, totp: '111222', lang: 'fa' as 'fa' | 'en' };
let otpRequired = true;
let issuedTicket = '';
const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } });

g.fetch = async (url: string, init: RequestInit = {}) => {
  const path = new URL(url).pathname.replace('/api/v1', '');
  const body = init.body ? JSON.parse(String(init.body)) : null;
  calls.push({ url: path, method: init.method ?? 'GET', body, headers: new Headers(init.headers) });
  const twoFaMsg = SMS.lang === 'en' ? 'A two-factor authentication code is required' : 'کد احراز هویت دو مرحله‌ای الزامی است';
  switch (path) {
    case '/auth/reset-methods':
      return json(200, { email: false, sms: true, sms_login: true, register_otp: otpRequired });
    case '/licensing/auth/sms/request-otp':
      if (!body.captcha_token) return json(428, { detail: 'برای ادامه، پاسخ سؤال امنیتی را وارد کنید' }, { 'X-Captcha-Required': '1' });
      if (body.phone === '09350000000') return json(502, { detail: 'ارسال پیامک ناموفق بود؛ چند دقیقه‌ی دیگر دوباره تلاش کنید.' });
      if (body.purpose === 'register' && body.email === 'taken@x.ir') return json(409, { detail: 'این ایمیل قبلاً ثبت شده است.' });
      return json(200, { message: body.purpose === 'login' ? 'اگر این شماره در سامانه ثبت باشد، کد ورود پیامک می‌شود.' : 'کد تأیید پیامک شد.', expires_in_seconds: 300 });
    case '/licensing/auth/sms/verify-otp':
      if (body.code !== SMS.code) return json(400, { detail: 'کد نادرست است.' });
      issuedTicket = 'ticket-' + body.phone;
      return json(200, { verified: true, verification_ticket: issuedTicket, ticket_expires_in_seconds: 900 });
    case '/licensing/auth/sms/login':
      if (body.phone !== SMS.phone || body.code !== SMS.code) return json(400, { detail: 'کد نادرست است.' });
      if (SMS.has2fa && !body.totp_code && !body.recovery_code) return json(400, { detail: twoFaMsg }, { 'X-2FA-Required': '1' });
      if (SMS.has2fa && body.totp_code !== SMS.totp) return json(401, { detail: 'کد احراز هویت نامعتبر است' });
      return json(200, { access_token: jwt('sms-user'), refresh_token: '', token_type: 'bearer' });
    case '/auth/login':
      if (!body.totp_code) return json(400, { detail: twoFaMsg }, { 'X-2FA-Required': '1' });
      return json(200, { access_token: jwt('mail-user'), refresh_token: '' });
    case '/user-mgmt/register':
      if (otpRequired && !body.verification_ticket) {
        if (!body.captcha_token) return json(428, { detail: 'برای ادامه، پاسخ سؤال امنیتی را وارد کنید' });
        return json(400, { detail: 'ابتدا شمارهٔ موبایل را با کد پیامکی تأیید کنید.' }, { 'X-Phone-OTP-Required': '1' });
      }
      if (body.verification_ticket && body.verification_ticket !== issuedTicket) return json(400, { detail: 'تأیید موبایل نامعتبر یا منقضی است؛ دوباره کد بگیرید.' });
      return json(201, { access_token: jwt('new-user'), refresh_token: '', joined_org_id: null });
    case '/auth/me': {
      const sub = JSON.parse(Buffer.from(String(new Headers(init.headers).get('Authorization')).split('.')[1], 'base64url').toString()).sub;
      return json(200, { user_id: sub, email: `${sub}@x.ir`, full_name: sub, role: 'viewer', org_id: null, is_2fa_enabled: SMS.has2fa });
    }
  }
  return json(404, { detail: 'not found' });
};

const auth = await import('../src/lib/auth');
const svc = await import('../src/lib/api/auth-service');
const { ApiError } = await import('../src/lib/api/client');

/* ── شماره و کد ── */
await test('موبایل با ارقام فارسی، عربی، +98، 0098، 98 و فاصله پذیرفته و یکسان می‌شود', () => {
  for (const raw of ['۰۹۱۲۱۲۳۴۵۶۷', '٠٩١٢١٢٣٤٥٦٧', '+989121234567', '00989121234567', '989121234567', '9121234567', ' 0912 123 4567 ', '0912-123-4567']) {
    assert.equal(auth.normalizeIranMobile(raw), '09121234567', raw);
    assert.equal(auth.isValidIranMobile(raw), true, raw);
  }
  for (const bad of ['', '0912123456', '091212345678', '08121234567', 'abc', '۰۹۱۲۱۲۳']) {
    assert.equal(auth.normalizeIranMobile(bad), '', bad);
    assert.equal(auth.isValidIranMobile(bad), false, bad);
  }
});

await test('کد شش‌رقمی با ارقام فارسی/عربی و فاصله؛ پنج یا هفت رقم رد', () => {
  assert.equal(auth.normalizeOtp('۴۸۲۹۱۳'), '482913');
  assert.equal(auth.normalizeOtp('٤٨٢ ٩١٣'), '482913');
  assert.equal(auth.normalizeOtp('48291'), '');
  assert.equal(auth.normalizeOtp('4829130'), '');
});

/* ── روش‌ها ── */
await test('روش‌های فعال از سرور خوانده می‌شوند', async () => {
  assert.deepEqual(await svc.authMethods(), { email: false, sms: true, smsLogin: true, registerOtp: true });
});

/* ── ۲FA مستقل از زبان ── */
await test('ورود با ایمیل در رابط انگلیسی: سرآیند X-2FA-Required فرم کد را می‌آورد (باگ v8.2)', async () => {
  SMS.lang = 'en';
  const r = await svc.signIn('a@x.ir', 'Pw!12345a');
  assert.equal(r.ok && r.kind, '2fa');
  SMS.lang = 'fa';
});

await test('needsTotp: سرآیند اولویت دارد؛ متن انگلیسی هم به‌عنوان پشتیبان شناخته می‌شود', () => {
  const h = new Headers({ 'X-2FA-Required': '1' });
  assert.equal(svc.needsTotp(new ApiError(400, 'anything', {}, h)), true);
  assert.equal(svc.needsTotp(new ApiError(400, 'A two-factor authentication code is required')), true);
  assert.equal(svc.needsTotp(new ApiError(401, 'ایمیل یا رمز عبور اشتباه است')), false);
});

/* ── ورود با پیامک ── */
await test('درخواست کد ورود: بدنهٔ درست، بدون ایمیل، با کپچا', async () => {
  calls = [];
  const r = await svc.requestSmsCode(SMS.phone, 'login', { token: 't', answer: '7' });
  assert.equal(r.ok, true);
  const c = calls.find((x) => x.url === '/licensing/auth/sms/request-otp')!;
  assert.deepEqual(c.body, { phone: SMS.phone, purpose: 'login', captcha_token: 't', captcha_answer: '7' });
  assert.equal(c.headers.get('Authorization'), null, 'درخواست بی‌نام است');
});

await test('درخواست کد بدون کپچا → captchaRequired؛ خطای ارسال پیامک پیام سرور را نشان می‌دهد', async () => {
  const a = await svc.requestSmsCode(SMS.phone, 'login', null);
  assert.equal(!a.ok && a.captchaRequired, true);
  const b = await svc.requestSmsCode('09350000000', 'login', { token: 't', answer: '7' });
  assert.equal(!b.ok && b.error.includes('ارسال پیامک ناموفق'), true);
});

await test('ورود با کد پیامکی درست → نشست', async () => {
  SMS.has2fa = false;
  const r = await svc.signInWithSms(SMS.phone, SMS.code);
  assert.equal(r.ok && r.kind === 'session' && r.user.id, 'sms-user');
});

await test('کد پیامکی نادرست → خطای سرور، بدون نشست', async () => {
  const r = await svc.signInWithSms(SMS.phone, '000000');
  assert.equal(!r.ok && r.error, 'کد نادرست است.');
});

await test('حساب دارای ۲FA: اول kind=2fa، سپس با کد اپ نشست؛ کد اپ غلط خطا', async () => {
  SMS.has2fa = true; SMS.lang = 'en';
  const a = await svc.signInWithSms(SMS.phone, SMS.code);
  assert.equal(a.ok && a.kind, '2fa');
  const bad = await svc.signInWithSms(SMS.phone, SMS.code, { totpCode: '999999' });
  assert.equal(bad.ok, false);
  calls = [];
  const b = await svc.signInWithSms(SMS.phone, SMS.code, { totpCode: SMS.totp });
  assert.equal(b.ok && b.kind === 'session' && b.user.id, 'sms-user');
  assert.deepEqual(calls[0].body, { phone: SMS.phone, code: SMS.code, totp_code: SMS.totp, recovery_code: null });
  SMS.has2fa = false; SMS.lang = 'fa';
});

await test('کد «تغییر شماره» (پروفایل) با توکن کاربر می‌رود؛ کد ورود بی‌نام', async () => {
  const { tokens } = await import('../src/lib/api/client');
  tokens.set(jwt('sms-user'));
  calls = [];
  await svc.requestSmsCode('09125550000', 'phone_change', { token: 't', answer: '7' });
  await svc.requestSmsCode(SMS.phone, 'login', { token: 't', answer: '7' });
  const [change, login] = calls.filter((x) => x.url === '/licensing/auth/sms/request-otp');
  assert.ok(change.headers.get('Authorization')?.startsWith('Bearer '), 'تغییر شماره بدون توکن رفت');
  assert.equal(change.body.purpose, 'phone_change');
  assert.equal(login.headers.get('Authorization'), null, 'ورود نباید توکن بفرستد');
});

/* ── ثبت‌نام با کد پیامکی ── */
await test('ثبت‌نام: کد با ایمیل درخواست می‌شود؛ ایمیل تکراری پیش از پیامک رد می‌شود', async () => {
  calls = [];
  const ok = await svc.requestSmsCode(SMS.phone, 'register', { token: 't', answer: '7' }, ' New@X.ir ');
  assert.equal(ok.ok, true);
  assert.equal(calls[0].body.email, 'new@x.ir');
  const dup = await svc.requestSmsCode(SMS.phone, 'register', { token: 't', answer: '7' }, 'taken@x.ir');
  assert.equal(!dup.ok && dup.error, 'این ایمیل قبلاً ثبت شده است.');
});

await test('ثبت‌نام: کد → تیکت → حساب با تیکت و بدون کپچا', async () => {
  const v = await svc.verifySmsCode(SMS.phone, 'register', SMS.code);
  assert.equal(v.ok, true);
  calls = [];
  const r = await svc.signUp({ fullName: 'علی', email: 'new@x.ir', password: 'Pw!12345a', mobile: SMS.phone,
    acceptedTerms: true, captcha: null, verificationTicket: v.ok ? v.ticket : '' });
  assert.equal(r.ok && r.user.id, 'new-user');
  const c = calls.find((x) => x.url === '/user-mgmt/register')!;
  assert.equal(c.body.verification_ticket, 'ticket-' + SMS.phone);
  assert.equal(c.body.captcha_token, null);
});

await test('ثبت‌نام بی‌تیکت وقتی سرور کد می‌خواهد → phoneOtpRequired (سرآیند X-Phone-OTP-Required)', async () => {
  const r = await svc.signUp({ fullName: 'علی', email: 'b@x.ir', password: 'Pw!12345a', mobile: SMS.phone,
    acceptedTerms: true, captcha: { token: 't', answer: '7' } });
  assert.equal(!r.ok && r.phoneOtpRequired, true);
});

await test('کد تأیید نادرست در ثبت‌نام → پیام سرور، بدون تیکت', async () => {
  const v = await svc.verifySmsCode(SMS.phone, 'register', '000000');
  assert.equal(!v.ok && v.error, 'کد نادرست است.');
});

await test('سرور بدون الزام کد: ثبت‌نام با کپچا مثل قبل', async () => {
  otpRequired = false;
  const r = await svc.signUp({ fullName: 'علی', email: 'c@x.ir', password: 'Pw!12345a', mobile: SMS.phone,
    acceptedTerms: true, captcha: { token: 't', answer: '7' } });
  assert.equal(r.ok, true);
  otpRequired = true;
});

for (const r of results) console.log(`${r.ok ? '✓' : '✗'} ${r.name}${r.ok ? '' : `\n${r.err}`}`);
const failed = results.filter((r) => !r.ok).length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
