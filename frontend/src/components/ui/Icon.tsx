import type React from 'react';
import { ICON_PATHS } from '@/lib/generated/icon-paths';
import { EXTRA_ICON_PATHS } from '@/lib/generated/extra-icons';

/* مقادیر ICON_PATHS رشتهٔ خودِ attribute d هستند (گاهی چند زیرمسیر با
   فاصله) — یک <path> کافی است و مرورگر خودش تفکیک می‌کند. */
const ALL: Record<string, string> = { ...ICON_PATHS, ...EXTRA_ICON_PATHS };

export const hasIcon = (name: string) => !!ALL[name];

export function Icon({ name, size = 18, className = '', strokeWidth = 1.8, style, title }: {
  name: string; size?: number; className?: string; strokeWidth?: number;
  style?: React.CSSProperties; title?: string;
}) {
  const d = ALL[name];
  if (!d) return null;
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round"
      className={`shrink-0 ${className}`} style={style} focusable="false"
      role={title ? 'img' : undefined} aria-hidden={title ? undefined : 'true'} aria-label={title}>
      {title ? <title>{title}</title> : null}
      <path d={d} />
    </svg>
  );
}
