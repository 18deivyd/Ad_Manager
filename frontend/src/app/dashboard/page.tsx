'use client';

import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useRouter } from 'next/navigation';
import AuditTab from '@/components/AuditTab';
import GroupsTab from '@/components/GroupsTab';
import UsersTab from '@/components/UsersTab';
import { clearSession, getStoredUser, getToken } from '@/lib/api';

type DashboardTab = 'users' | 'groups' | 'audit';

const TABS: { id: DashboardTab; label: string }[] = [
  { id: 'users', label: 'Usuarios' },
  { id: 'groups', label: 'Grupos y OUs' },
  { id: 'audit', label: 'Auditoría' },
];

const emptySubscribe = () => () => {};

export default function DashboardPage() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<DashboardTab>('users');

  const isClient = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );

  const token = isClient ? getToken() : null;
  const currentUser = useMemo(
    () => (isClient ? getStoredUser() : null),
    [isClient]
  );

  useEffect(() => {
    if (isClient && !token) {
      router.replace('/login');
    }
  }, [isClient, token, router]);

  function handleLogout() {
    clearSession();
    router.replace('/login');
  }

  if (!isClient || !token) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-950 p-6 text-slate-400">
        <p className="text-sm">Verificando sesión...</p>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 p-6 text-slate-100">
      <div className="mx-auto max-w-6xl space-y-6">
        <header className="flex flex-col gap-4 border-b border-slate-800 pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-100">
              AD Manager — Panel de Administración
            </h1>
            <p className="mt-0.5 text-xs text-slate-400">
              Sesión activa:{' '}
              <span className="font-medium text-slate-200">
                {currentUser?.displayName || currentUser?.username || 'Administrador'}
              </span>
              {currentUser?.displayName && currentUser?.username
                ? ` (${currentUser.username})`
                : ''}
            </p>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="self-start rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-2 text-sm text-slate-200 transition-colors hover:bg-slate-800 sm:self-auto"
          >
            Cerrar sesión
          </button>
        </header>

        <nav
          role="tablist"
          aria-label="Secciones del panel"
          className="flex flex-wrap gap-2 border-b border-slate-800 pb-3"
        >
          {TABS.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveTab(tab.id)}
                className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'border border-slate-800 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-slate-100'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        <section role="tabpanel">
          {activeTab === 'users' && <UsersTab />}
          {activeTab === 'groups' && <GroupsTab />}
          {activeTab === 'audit' && <AuditTab />}
        </section>
      </div>
    </main>
  );
}
