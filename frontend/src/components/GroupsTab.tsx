'use client';

import { FormEvent, useEffect, useState } from 'react';
import { adApi, ApiError } from '@/lib/api';
import type { ADGroup, OrganizationalUnit } from '@/types/ad';

function getErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (Array.isArray(err.details) && err.details.length > 0) {
      const detailMessages = err.details
        .map((item) => {
          if (item && typeof item === 'object' && 'msg' in item) {
            return String((item as { msg: unknown }).msg);
          }
          return null;
        })
        .filter((msg): msg is string => Boolean(msg));
      if (detailMessages.length > 0) {
        return `${err.message}: ${detailMessages.join(' · ')}`;
      }
    }
    return err.message;
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

function extractCnFromDn(dn: string): string {
  const match = dn.match(/(?:^|,)\s*CN=([^,]+)/i);
  return match ? match[1].trim() : dn;
}

export default function GroupsTab() {
  const [groups, setGroups] = useState<ADGroup[]>([]);
  const [ous, setOus] = useState<OrganizationalUnit[]>([]);
  const [refreshTick, setRefreshTick] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Membership form state
  const [selectedGroupDn, setSelectedGroupDn] = useState('');
  const [username, setUsername] = useState('');
  const [action, setAction] = useState<'add' | 'remove'>('add');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;

    Promise.all([adApi.getGroups(), adApi.getOUs()])
      .then(([groupsRes, ousRes]) => {
        if (!active) return;
        setGroups(groupsRes.groups);
        setOus(ousRes.ous);
        setSelectedGroupDn((prev) =>
          prev && groupsRes.groups.some((g) => g.dn === prev)
            ? prev
            : groupsRes.groups[0]?.dn || ''
        );
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) return;
        setError(
          getErrorMessage(
            err,
            'Error al cargar grupos y Unidades Organizativas.'
          )
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [refreshTick]);

  function triggerReload() {
    setLoading(true);
    setRefreshTick((prev) => prev + 1);
  }

  async function handleManageMember(e: FormEvent) {
    e.preventDefault();
    if (!selectedGroupDn || !username.trim()) return;

    setError(null);
    setFeedback(null);
    setSubmitting(true);

    try {
      const res = await adApi.manageGroupMember(
        selectedGroupDn,
        username.trim(),
        action
      );
      setFeedback(res.message);
      setUsername('');
      triggerReload();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setError(
        getErrorMessage(err, 'No se pudo actualizar la membresía del grupo.')
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-8">
      {/* Formulario de gestión de miembros */}
      <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              Gestionar membresía de grupos
            </h2>
            <p className="text-xs text-slate-400">
              Agrega o remueve un usuario (sAMAccountName) de un grupo de
              seguridad.
            </p>
          </div>
          <button
            type="button"
            onClick={triggerReload}
            disabled={loading}
            className="self-start rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50 sm:self-auto"
          >
            {loading ? 'Actualizando...' : 'Actualizar datos'}
          </button>
        </div>

        <form
          onSubmit={handleManageMember}
          className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-12 md:items-end"
        >
          <div className="md:col-span-5">
            <label
              htmlFor="group-select"
              className="block text-xs font-medium text-slate-300"
            >
              Grupo de seguridad
            </label>
            <select
              id="group-select"
              required
              disabled={loading || groups.length === 0}
              value={selectedGroupDn}
              onChange={(e) => setSelectedGroupDn(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none disabled:opacity-60"
            >
              {groups.length === 0 ? (
                <option value="">
                  {loading
                    ? 'Cargando grupos...'
                    : 'No hay grupos disponibles'}
                </option>
              ) : (
                groups.map((group) => (
                  <option key={group.dn} value={group.dn}>
                    {group.name} ({group.sam_account_name})
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="md:col-span-3">
            <label
              htmlFor="member-username"
              className="block text-xs font-medium text-slate-300"
            >
              Usuario (sAMAccountName)
            </label>
            <input
              id="member-username"
              type="text"
              required
              minLength={2}
              maxLength={20}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="jperez"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 font-mono text-sm text-white placeholder:text-slate-500 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="md:col-span-2">
            <label
              htmlFor="member-action"
              className="block text-xs font-medium text-slate-300"
            >
              Acción
            </label>
            <select
              id="member-action"
              value={action}
              onChange={(e) => setAction(e.target.value as 'add' | 'remove')}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
            >
              <option value="add">Agregar</option>
              <option value="remove">Remover</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={submitting || !selectedGroupDn || !username.trim()}
              className={`w-full rounded-lg px-4 py-2 text-sm font-medium text-white transition-colors disabled:opacity-50 ${
                action === 'add'
                  ? 'bg-blue-600 hover:bg-blue-500'
                  : 'bg-red-600 hover:bg-red-500'
              }`}
            >
              {submitting
                ? 'Aplicando...'
                : action === 'add'
                  ? 'Agregar'
                  : 'Remover'}
            </button>
          </div>
        </form>

        {feedback && (
          <div
            role="status"
            className="mt-4 flex items-center justify-between gap-3 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300"
          >
            <span>{feedback}</span>
            <button
              type="button"
              onClick={() => setFeedback(null)}
              className="text-xs text-emerald-200 hover:underline"
            >
              Cerrar
            </button>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-center justify-between gap-3 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-300"
          >
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-xs text-red-200 hover:underline"
            >
              Cerrar
            </button>
          </div>
        )}
      </section>

      {/* Tabla de Grupos de Seguridad */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-100">
            Grupos de Seguridad
          </h2>
          <span className="text-xs text-slate-400">
            {groups.length} {groups.length === 1 ? 'grupo' : 'grupos'}
          </span>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/40">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-900 text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Nombre</th>
                <th className="px-4 py-3">Descripción</th>
                <th className="px-4 py-3 text-center">Miembros</th>
                <th className="px-4 py-3">Integrantes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {loading && groups.length === 0 ? (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-8 text-center text-sm text-slate-400"
                  >
                    Cargando grupos de seguridad...
                  </td>
                </tr>
              ) : groups.length === 0 ? (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-8 text-center text-sm text-slate-400"
                  >
                    No se encontraron grupos de seguridad.
                  </td>
                </tr>
              ) : (
                groups.map((group) => (
                  <tr
                    key={group.dn}
                    className="align-top transition-colors hover:bg-slate-900/70"
                  >
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-100">
                        {group.name}
                      </div>
                      <div className="font-mono text-xs text-slate-500">
                        {group.sam_account_name}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-300">
                      {group.description || '—'}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <span className="inline-flex min-w-7 justify-center rounded-full bg-slate-800 px-2.5 py-0.5 text-xs font-medium text-slate-200">
                        {group.members_count}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {group.members.length === 0 ? (
                        <span className="text-xs text-slate-500">
                          Sin miembros
                        </span>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          {group.members.map((memberDn) => (
                            <span
                              key={memberDn}
                              title={memberDn}
                              className="rounded-md border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-xs text-slate-200"
                            >
                              {extractCnFromDn(memberDn)}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Grid de Unidades Organizativas (OUs) */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-100">
            Unidades Organizativas (OUs)
          </h2>
          <span className="text-xs text-slate-400">
            {ous.length} {ous.length === 1 ? 'unidad' : 'unidades'}
          </span>
        </div>

        {loading && ous.length === 0 ? (
          <p className="text-sm text-slate-400">
            Cargando Unidades Organizativas...
          </p>
        ) : ous.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-6 text-center text-sm text-slate-400">
            No se encontraron Unidades Organizativas.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {ous.map((ou) => (
              <div
                key={ou.dn}
                className="rounded-xl border border-slate-800 bg-slate-900 p-4 transition-colors hover:border-slate-700"
              >
                <p className="text-sm font-semibold text-slate-100">{ou.ou}</p>
                <p className="mt-1.5 break-all font-mono text-xs text-slate-400">
                  {ou.dn}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
