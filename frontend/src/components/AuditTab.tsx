'use client';

import { useEffect, useState } from 'react';
import { adApi, ApiError } from '@/lib/api';
import type { AuditLog } from '@/types/ad';

const AUDIT_ACTIONS = [
  'LOGIN',
  'CREATE_USER',
  'DISABLE_USER',
  'ENABLE_USER',
  'RESET_PASSWORD',
  'ADD_GROUP_MEMBER',
  'REMOVE_GROUP_MEMBER',
] as const;

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('es-ES', {
    dateStyle: 'short',
    timeStyle: 'medium',
  }).format(date);
}

export default function AuditTab() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [actionFilter, setActionFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [refreshTick, setRefreshTick] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    adApi
      .getAuditLogs({
        action: actionFilter || undefined,
        status: statusFilter || undefined,
        limit: 100,
      })
      .then((res) => {
        if (!active) return;
        setLogs(res.logs);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) return;
        setError(
          err instanceof Error
            ? err.message
            : 'Error al cargar los registros de auditoría.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [actionFilter, statusFilter, refreshTick]);

  function handleActionChange(value: string) {
    setActionFilter(value);
    setLoading(true);
  }

  function handleStatusChange(value: string) {
    setStatusFilter(value);
    setLoading(true);
  }

  function handleRefresh() {
    setLoading(true);
    setRefreshTick((prev) => prev + 1);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">
            Auditoría Forense
          </h2>
          <p className="text-xs text-slate-400">
            {loading
              ? 'Consultando registros...'
              : `${logs.length} ${logs.length === 1 ? 'evento registrado' : 'eventos registrados'}`}
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label
              htmlFor="audit-action-filter"
              className="block text-xs font-medium text-slate-400"
            >
              Acción
            </label>
            <select
              id="audit-action-filter"
              value={actionFilter}
              onChange={(e) => handleActionChange(e.target.value)}
              className="mt-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
            >
              <option value="">Todas las acciones</option>
              {AUDIT_ACTIONS.map((action) => (
                <option key={action} value={action}>
                  {action}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="audit-status-filter"
              className="block text-xs font-medium text-slate-400"
            >
              Estado
            </label>
            <select
              id="audit-status-filter"
              value={statusFilter}
              onChange={(e) => handleStatusChange(e.target.value)}
              className="mt-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
            >
              <option value="">Todos</option>
              <option value="SUCCESS">SUCCESS</option>
              <option value="FAILED">FAILED</option>
            </select>
          </div>

          <button
            type="button"
            onClick={handleRefresh}
            disabled={loading}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50"
          >
            {loading ? 'Actualizando...' : 'Actualizar'}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-300"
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

      <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/40">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-900 text-xs uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3">Fecha</th>
              <th className="px-4 py-3">Administrador</th>
              <th className="px-4 py-3">Acción</th>
              <th className="px-4 py-3">Objetivo</th>
              <th className="px-4 py-3">Estado</th>
              <th className="px-4 py-3">IP</th>
              <th className="px-4 py-3">Detalles</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {loading && logs.length === 0 ? (
              <tr>
                <td
                  colSpan={7}
                  className="px-4 py-8 text-center text-sm text-slate-400"
                >
                  Cargando registros de auditoría...
                </td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td
                  colSpan={7}
                  className="px-4 py-8 text-center text-sm text-slate-400"
                >
                  No hay registros de auditoría para los filtros seleccionados.
                </td>
              </tr>
            ) : (
              logs.map((log) => (
                <tr
                  key={log.id}
                  className="align-top transition-colors hover:bg-slate-900/70"
                >
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-300">
                    {formatDateTime(log.created_at)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-100">
                    {log.admin_user}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <span className="rounded-md border border-slate-700 bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-200">
                      {log.action}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-200">
                    {log.target_object}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        log.status === 'SUCCESS'
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : 'bg-red-500/20 text-red-300'
                      }`}
                    >
                      {log.status}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-slate-400">
                    {log.ip_address || '—'}
                  </td>
                  <td className="max-w-md break-words px-4 py-3 text-xs text-slate-300">
                    {log.details || '—'}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
