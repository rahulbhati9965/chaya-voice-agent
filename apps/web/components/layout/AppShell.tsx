"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LogOut, Mic, LayoutDashboard, Briefcase, CheckSquare } from "lucide-react";

import { fetchCurrentUser } from "@/lib/api-client";
import {
  clearAuthSession,
  getStoredToken,
  getStoredUser,
  setAuthSession,
  type AuthUser,
} from "@/lib/auth";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/voice", label: "Voice", icon: Mic },
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/applications", label: "Applications", icon: Briefcase },
  { href: "/follow-ups", label: "Follow-ups", icon: CheckSquare },
];

export function AppShell({
  children,
}: {
  children: (ctx: { token: string; user: AuthUser }) => React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken) {
      router.replace("/login");
      return;
    }

    const cachedUser = getStoredUser();
    if (cachedUser) {
      setToken(storedToken);
      setUser(cachedUser);
    }

    fetchCurrentUser(storedToken)
      .then((freshUser) => {
        setAuthSession(storedToken, freshUser);
        setToken(storedToken);
        setUser(freshUser);
        setChecking(false);
      })
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      });
  }, [router]);

  const handleLogout = () => {
    clearAuthSession();
    router.replace("/login");
  };

  if (checking && (!token || !user)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-600">
        Verifying your ApplyMate session...
      </div>
    );
  }

  if (!token || !user) {
    return null;
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-6">
            <Link href="/voice" className="text-lg font-bold tracking-tight text-slate-900">
              ApplyMate
            </Link>
            <nav className="flex items-center gap-1">
              {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
                const active = pathname === href;
                return (
                  <Link
                    key={href}
                    href={href}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                      active
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    <span>{label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-3 text-xs sm:text-sm">
            <div className="hidden text-right sm:block">
              <p className="font-medium text-slate-800">{user.email}</p>
              <p className="text-xs text-slate-500">{user.timezone}</p>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {children({ token, user })}
      </main>
    </div>
  );
}
