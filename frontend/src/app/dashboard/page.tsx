'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  adApi,
  ApiError,
  clearSession,
  getStoredUser,
  getToken,
} from '@/lib/api';
import type { ADUser } from '@/types/ad';

export default function DashboardPage() {
  const router = useRouter();
  const [users, setUsers] = useState<ADUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentUser, setCurrentUser] =
    useState<ReturnType<typeof getStoredUser>>(null);

  useEffect(() => {
    setCurrentUser(getStoredUser());

    if (!getToken()) {
      setLoading(false);
      router.replace('/login');
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadUsers() {
      setLoading(true);
      setError(null);

      try {
        const res = await adApi.getUsers(undefined, controller.signal);
        if (!active) return;
        setUsers(res.users);
        setLoading(false);
      } catch (err) {
        if (!active || controller.signal.aborted) return;
        if (err instanceof DOMException && err.name === 'AbortError') return;

        if (err instanceof ApiError && err.status === 401) {
          return;
        }

        setError(
          err instanceof Error ? err.message : 'Error al cargar usuarios.'
        );
        setLoading(false);
      }
    }

    loadUsers();

    return () => {
      active = false;
      controller.abort();
    };
  }, [router]);

  function handleLogout() {
    clearSession();
    router.replace('/login');
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <header className="mx-auto max-w-5xl flex items-center justify-between border-b border-slate-800 pb-4">
        <div>
          <h1 className="text-xl font-semibold">AD Manager — Panel</h1>
          <p className="text-xs text-slate-400">
            Sesión: {currentUser?.displayName || currentUser?.username}
          </p>
        </div>
        <button
          onClick={handleLogout}
          className="rounded-lg border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
        >
          Cerrar sesión
        </button>
      </header>

      <section className="mx-auto max-w-5xl mt-6">
        <h2 className="text-lg font-medium mb-3">Usuarios en Active Directory</h2>

        {loading && <p className="text-sm text-slate-400">Cargando usuarios...</p>}
        {error && <p className="text-sm text-red-400">{error}</p>}

        {!loading && !error && (
          <div className="overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-900 text-slate-300">
                <tr>
                  <th className="px-4 py-2">Usuario</th>
                  <th className="px-4 py-2">Nombre</th>
                  <th className="px-4 py-2">Correo</th>
                  <th className="px-4 py-2">Estado</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {users.map((u) => (
                  <tr key={u.username} className="hover:bg-slate-900/50">
                    <td className="px-4 py-2 font-mono">{u.username}</td>
                    <td className="px-4 py-2">{u.displayName}</td>
                    <td className="px-4 py-2 text-slate-400">{u.mail}</td>
                    <td className="px-4 py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs ${
                          u.enabled
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-red-500/20 text-red-300'
                        }`}
                      >
                        {u.enabled ? 'Activo' : 'Deshabilitado'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}