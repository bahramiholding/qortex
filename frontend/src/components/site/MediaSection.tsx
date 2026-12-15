'use client';
/* بخش «ویدیو و آموزش» سایت — پخش‌کننده + لیست پخش با فیلتر + مستندات.

   ══ چرا این بخش ساخته شد ══

   دموی مرجع این بخش را داشت (`#catalog` در
   `demo/dist/qortex-website.html`): فیلم معرفی، آموزش‌های ویدیویی با
   فیلتر دسته و جست‌وجو، و فهرست مستندات. سایت Next.js فقط فیلدِ
   `catalog` را در مدلِ محتوا داشت و هیچ‌جا رندرش نمی‌کرد — یعنی طبق
   قانون ۳ پروژه («دمو مرجع رفتاری است») یک باگ، نه یک تصمیم.

   ══ چرا فیلتر لازم است ══

   با پنج‌شش ویدیو فهرست خام قابل‌تحمل است؛ با بیست ویدیو نه. دمو هم
   همین را دیده بود و در v0.25.4 فیلتر را اضافه کرد.

   ══ نکتهٔ حالت «به‌زودی» ══

   ویدیویی که مدیر هنوز نشانی‌اش را نگذاشته، حذف نمی‌شود: با نشانِ
   «به‌زودی» دیده می‌شود. اگر حذفش کنیم، مدیر هرگز نمی‌فهمد کجا باید
   نشانی بگذارد و کاربر هم نمی‌داند چه آموزشی در راه است. */
import { useMemo, useRef, useState } from 'react';
import { Icon } from '@/components/ui/Icon';
import type { SiteContent } from '@/lib/site-content';
import { filterPlaylist, playlistCategories, videoEmbedUrl, videoKind } from '@/lib/site-media';

export function MediaSection({ c, n, tx }: {
  c: SiteContent;
  n: (v: number | string) => string;
  tx: (fa: string, en: string) => string;
}) {
  const cat = c.catalog;
  const videos = cat.videos ?? [];
  const [group, setGroup] = useState('all');
  const [q, setQ] = useState('');
  /* ویدیوی در حال پخش. `null` = فیلم اصلی معرفی.
     اندیس نگه داشته می‌شود نه خودِ شیء، تا با تغییر فیلتر هم بدانیم
     کدام کارت «روشن» است. */
  const [playing, setPlaying] = useState<number | null>(null);
  /* شمارندهٔ «توقف». کلیدِ قاب را عوض می‌کند تا React آن را از نو
     بسازد — تنها راهِ واقعیِ متوقف‌کردنِ یک iframe یوتیوب/آپارات از
     بیرون؛ نه postMessage لازم دارد نه دسترسی به داخلِ قاب. */
  const [stopGen, setStopGen] = useState(0);
  const frameRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  const groups = useMemo(() => playlistCategories(videos), [videos]);
  const shown = useMemo(() => filterPlaylist(videos, group, q), [videos, group, q]);

  const current = playing != null ? videos[playing] : undefined;
  const url = current?.url || cat.videoUrl || '';
  const kind = videoKind(url);
  const label = (key: string) => cat.catLabels?.[key] ?? key;

  const toggleFullscreen = () => {
    const el = frameRef.current;
    if (!el) return;
    if (document.fullscreenElement) void document.exitFullscreen?.();
    else void el.requestFullscreen?.().catch(() => { /* مرورگر اجازه نداد — بی‌صدا بگذر */ });
  };

  const stop = () => {
    videoRef.current?.pause();
    setPlaying(null);
    setStopGen((g) => g + 1);
  };

  return (
    <div className="grid gap-3 media-grid">
      {/* ── پخش‌کننده (ستون اول = سمت راست در جریان راست‌چین) ── */}
      <div className="glass site-card p-2">
        <div className="media-player" ref={frameRef}>
          {kind === 'embed' && (
            <iframe key={`e${stopGen}-${url}`} src={videoEmbedUrl(url)} title={current?.title ?? cat.videoTitle ?? ''}
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; picture-in-picture; fullscreen"
              allowFullScreen />
          )}
          {kind === 'file' && <video key={`v${stopGen}-${url}`} ref={videoRef} src={url} controls playsInline />}
          {kind === 'none' && (
            <div className="media-player-empty">
              <span className="media-play" aria-hidden><Icon name="play" size={20} /></span>
              <div>
                <div className="font-bold text-sm">{cat.videoTitle}</div>
                {cat.videoNote && <p className="text-xs text-muted mt-1">{cat.videoNote}</p>}
              </div>
            </div>
          )}
        </div>
        {/* کنترل‌های بیرونی. `<video controls>` خودش تمام‌صفحه و توقف
            دارد، ولی قابِ جاسازی‌شده ندارد و کاربر راهی نداشت. این نوار
            برای هر دو حالت یکسان کار می‌کند. */}
        <div className="media-controls flex gap-1 flex-wrap items-center mt-2">
          <button type="button" className="btn btn-sm" onClick={toggleFullscreen} disabled={kind === 'none'}>
            <Icon name="maximize" size={14} />
            <span>{tx('تمام‌صفحه', 'Fullscreen')}</span>
          </button>
          <button type="button" className="btn btn-sm" onClick={stop} disabled={kind === 'none'}>
            <Icon name="square" size={14} />
            <span>{tx('توقف', 'Stop')}</span>
          </button>
          {playing != null && (
            <button type="button" className="btn btn-sm btn-ghost" onClick={() => setPlaying(null)}>
              <Icon name="film" size={14} />
              <span>{tx('فیلم معرفی', 'Intro film')}</span>
            </button>
          )}
        </div>

        {(current?.title || cat.videoTitle) && (
          <div className="mt-2 px-1">
            <div className="font-bold text-sm">{current?.title ?? cat.videoTitle}</div>
            {current?.duration && <div className="text-xs text-muted num">{n(current.duration)}</div>}
          </div>
        )}
      </div>

      {/* ── لیست پخش (ستون دوم = سمت چپ) ──
          پوششِ بیرونی ارتفاع ذاتی ندارد تا ارتفاعِ ردیف را فقط
          پخش‌کننده تعیین کند؛ جزئیاتش کنار `.media-side-wrap`. */}
      <div className="media-side-wrap">
        <div className="glass site-card p-2 grid gap-2 media-side">
          <h3 className="font-extrabold text-sm">{tx('لیست پخش آموزش‌ها', 'Tutorial playlist')}</h3>

          <div className="flex gap-1 flex-wrap" role="tablist" aria-label={tx('دستهٔ آموزش', 'Tutorial category')}>
            {groups.map((g) => (
              <button key={g} type="button" role="tab" aria-selected={g === group}
                className={`btn btn-sm${g === group ? ' btn-primary' : ''}`}
                onClick={() => setGroup(g)}>{label(g)}</button>
            ))}
          </div>

          <input className="input" type="search" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder={tx('جست‌وجو در فیلم‌ها…', 'Search the films…')}
            aria-label={tx('جست‌وجو در فیلم‌ها', 'Search the films')} />

          {shown.length === 0 ? (
            <p className="text-xs text-muted p-2 text-center">
              {tx('با این فیلتر ویدیویی پیدا نشد.', 'No film matches this filter.')}
            </p>
          ) : (
            <ul className="media-list">
              {shown.map(({ video, index }) => {
                const ready = Boolean(video.url);
                return (
                  <li key={`${index}-${video.title}`}>
                    <button type="button" disabled={!ready}
                      aria-current={playing === index ? 'true' : undefined}
                      className={`media-item${playing === index ? ' on' : ''}`}
                      onClick={() => setPlaying(index)}>
                      <span className="media-thumb" aria-hidden>
                        <Icon name={ready ? 'play' : 'clock'} size={13} />
                      </span>
                      <span className="min-w-0 text-start">
                        <span className="block font-bold text-sm truncate">{video.title}</span>
                        <span className="block text-xs text-muted">
                          {video.duration && <span className="num">{n(video.duration)}</span>}
                          {!ready && <span>{video.duration ? ' · ' : ''}{tx('به‌زودی', 'coming soon')}</span>}
                          {' · '}<span>{label(video.cat || 'other')}</span>
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>

      {/* ── مستندات ── */}
      {cat.files.length > 0 && (
        <div className="grid gap-1 content-start" style={{ gridColumn: '1 / -1' }}>
          <h3 className="font-extrabold text-sm mb-1">{tx('مستندات و کاتالوگ', 'Documents and catalogue')}</h3>
          <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
            {cat.files.map((f) => {
              const ready = Boolean(f.href);
              /* سندِ بی‌نشانی لینک نمی‌شود — لینکِ به «#» کاربر را بالای
                 صفحه می‌پراند و شبیه خرابی به نظر می‌رسد. */
              const inner = (
                <>
                  <Icon name={ready ? 'download' : 'clock'} size={15} />
                  <span className="min-w-0 truncate">{f.label}</span>
                  {!ready && <span className="text-xs text-muted shrink-0">{tx('به‌زودی', 'soon')}</span>}
                </>
              );
              return ready ? (
                <a key={f.label} className="glass-sm p-2 flex items-center gap-2 text-sm"
                  href={f.href} target="_blank" rel="noopener">{inner}</a>
              ) : (
                <div key={f.label} className="glass-sm p-2 flex items-center gap-2 text-sm opacity-70">{inner}</div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
