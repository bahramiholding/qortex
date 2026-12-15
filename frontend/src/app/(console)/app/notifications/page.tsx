'use client';
import { T } from '@/components/ui/T';
import { Button, Card, Empty, Icon } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { fromNow, toFaDigits } from '@/lib/format';

export default function NotificationsPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const items = db.notifications ?? [];
  const unread = items.filter((n: any) => !n.read).length;

  return (
    <div className="grid gap-3">
      <PageHeader icon="bell" title="نوتیفیکیشن‌ها" sub={unread ? `${toFaDigits(unread)} پیام خوانده‌نشده` : 'همه خوانده شده'}
        action={unread > 0 && <Button variant="soft" icon="check" onClick={() => {
          commit((d) => { d.notifications = (d.notifications ?? []).map((n: any) => ({ ...n, read: true })); });
        }}><T>خواندن همه</T></Button>} />
      <Card>
        {items.length ? (
          <div className="grid gap-1">
            {items.map((n: any) => (
              <div key={n.id} className="glass-sm p-2 flex items-start gap-2"
                style={!n.read ? { borderInlineStartWidth: 3, borderInlineStartColor: 'rgb(var(--accent))' } : { opacity: .72 }}>
                <Icon name={n.severity === 'HIGH' ? 'alert' : 'bell'} size={16} className="mt-1" />
                <div className="min-w-0 flex-1">
                  <div className="font-semibold text-sm">{toFaDigits(String(n.title ?? n.message ?? ''))}</div>
                  {n.body && <div className="text-sm text-muted">{toFaDigits(String(n.body))}</div>}
                  <div className="text-xs text-muted">{n.createdAtISO ? fromNow(n.createdAtISO) : ''}</div>
                </div>
                {!n.read && <Button size="sm" variant="ghost" icon="check" onClick={() => {
                  commit((d) => { d.notifications = (d.notifications ?? []).map((x: any) => (x.id === n.id ? { ...x, read: true } : x)); });
                }}><T>خواندم</T></Button>}
              </div>
            ))}
          </div>
        ) : <Empty icon="bell" title="پیامی ندارید" />}
      </Card>
    </div>
  );
}
