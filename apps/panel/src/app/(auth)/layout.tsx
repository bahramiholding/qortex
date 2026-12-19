import { GuestLangToggle } from '@/components/shell/GuestLangToggle';

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh grid place-items-center p-3">
      <GuestLangToggle />
      {children}
    </div>
  );
}
