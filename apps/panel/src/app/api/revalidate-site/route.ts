/* پاک‌کردن فوریِ کش سایت معرفی.

   ══ چرا لازم شد ══

   مالک در «مدیریت محتوای سایت» ذخیره می‌کرد و روی سایت هیچ تغییری
   نمی‌دید. علتش دو سقفِ ناهماهنگ بود: صفحهٔ سایت `revalidate = 60`
   داشت، ولی خودِ `fetch` به `/site/content` با `revalidate: 300`
   کش می‌شد. یعنی حتی وقتی صفحه بازتولید می‌شد، همان محتوای پنج
   دقیقه پیش را می‌گرفت. عملاً تا پنج دقیقه هیچ اثری دیده نمی‌شد.

   حالا هر دو `fetch` برچسب دارند و این مسیر برچسب‌ها را باطل می‌کند،
   پس ذخیره در پنل بلافاصله روی سایت دیده می‌شود.

   ⚠️ این مسیر داده‌ای را عوض نمی‌کند — فقط کش را باطل می‌کند. پس
   بدترین سوءاستفادهٔ ممکن این است که سایت یک بار زودتر از سرور
   بازخوانی شود. با این حال فقط POST را می‌پذیرد تا با یک لینک ساده
   یا پیش‌واکشی مرورگر تصادفی صدا زده نشود. */
import { NextResponse } from 'next/server';
import { revalidatePath, revalidateTag } from 'next/cache';

export async function POST() {
  revalidateTag('site-content');
  revalidateTag('site-plans');
  revalidatePath('/');
  return NextResponse.json({ ok: true, revalidatedAt: new Date().toISOString() });
}
