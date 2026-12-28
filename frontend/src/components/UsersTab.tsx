'use client';

import { FormEvent, useEffect, useState } from 'react';
import { adApi, ApiError } from '@/lib/api';
import type { ADUser, OrganizationalUnit } from '@/types/ad';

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

interface CreateUserFormState {
  username: string;
  givenName: string;
  sn: string;
  mail: string;
  ou_dn: string;
  initial_password: string;
}

const INITIAL_CREATE_FORM: CreateUserFormState = {
  username: '',
  givenName: '',
  sn: '',
  mail: '',
  ou_dn: '',
  initial_password: '',
};

export default function UsersTab() {
  const [users, setUsers] = useState<ADUser[]>([]);
  const [query, setQuery] = useState('');
  const [refreshTick, setRefreshTick] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [togglingUsername, setTogglingUsername] = useState<string | null>(null);

  // Create user modal state
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createForm, setCreateForm] =
    useState<CreateUserFormState>(INITIAL_CREATE_FORM);
  const [ous, setOus] = useState<OrganizationalUnit[]>([]);
  const [loadingOus, setLoadingOus] = useState(false);
  const [ousError, setOusError] = useState<string | null>(null);
  const [creatingUser, setCreatingUser] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  // Reset password modal state
  const [resetTarget, setResetTarget] = useState<ADUser | null>(null);
  const [newPassword, setNewPassword] = useState('');
  const [mustChange, setMustChange] = useState(true);
  const [resettingPassword, setResettingPassword] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const trimmed = query.trim();

    adApi
      .getUsers(trimmed || undefined, controller.signal)
      .then((res) => {
        if (!active) return;
        setUsers(res.users);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof DOMException && err.name === 'AbortError') return;
        if (err instanceof ApiError && err.status === 401) return;
        setError(getErrorMessage(err, 'Error al cargar los usuarios.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [query, refreshTick]);

  function triggerReload() {
    setLoading(true);
    setRefreshTick((prev) => prev + 1);
  }

  function handleQueryChange(value: string) {
    setQuery(value);
    setLoading(true);
  }

  async function handleToggleUserState(user: ADUser) {
    setError(null);
    setFeedback(null);
    setTogglingUsername(user.username);

    try {
      const res = await adApi.toggleUserState(user.username, !user.enabled);
      setUsers((prev) =>
        prev.map((item) =>
          item.username === user.username ? res.user : item
        )
      );
      setFeedback(res.message);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setError(
        getErrorMessage(
          err,
          `No se pudo actualizar el estado de ${user.username}.`
        )
      );
    } finally {
      setTogglingUsername(null);
    }
  }

  async function openCreateModal() {
    setCreateForm(INITIAL_CREATE_FORM);
    setCreateError(null);
    setOusError(null);
    setShowCreateModal(true);
    setLoadingOus(true);

    try {
      const res = await adApi.getOUs();
      setOus(res.ous);
      if (res.ous.length > 0) {
        setCreateForm((prev) => ({
          ...prev,
          ou_dn: prev.ou_dn || res.ous[0].dn,
        }));
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setOusError(
        getErrorMessage(
          err,
          'No se pudieron cargar las Unidades Organizativas.'
        )
      );
    } finally {
      setLoadingOus(false);
    }
  }

  function closeCreateModal() {
    if (creatingUser) return;
    setShowCreateModal(false);
    setCreateError(null);
  }

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault();
    setCreateError(null);
    setFeedback(null);
    setError(null);
    setCreatingUser(true);

    const trimmedPassword = createForm.initial_password.trim();

    try {
      const res = await adApi.createUser({
        username: createForm.username.trim(),
        givenName: createForm.givenName.trim(),
        sn: createForm.sn.trim(),
        mail: createForm.mail.trim(),
        ou_dn: createForm.ou_dn,
        ...(trimmedPassword ? { initial_password: trimmedPassword } : {}),
      });

      setShowCreateModal(false);
      setCreateForm(INITIAL_CREATE_FORM);
      setFeedback(
        res.email_sent
          ? `${res.message}. Correo de bienvenida enviado.`
          : res.message
      );
      triggerReload();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setCreateError(
        getErrorMessage(err, 'No se pudo crear el usuario en Active Directory.')
      );
    } finally {
      setCreatingUser(false);
    }
  }

  function openResetModal(user: ADUser) {
    setResetTarget(user);
    setNewPassword('');
    setMustChange(true);
    setResetError(null);
  }

  function closeResetModal() {
    if (resettingPassword) return;
    setResetTarget(null);
    setNewPassword('');
    setResetError(null);
  }

  async function handleResetPassword(e: FormEvent) {
    e.preventDefault();
    if (!resetTarget) return;

    setResetError(null);
    setFeedback(null);
    setError(null);
    setResettingPassword(true);

    try {
      const res = await adApi.resetPassword(
        resetTarget.username,
        newPassword,
        mustChange
      );
      setResetTarget(null);
      setNewPassword('');
      setFeedback(res.message);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setResetError(
        getErrorMessage(
          err,
          `No se pudo restablecer la contraseña de ${resetTarget.username}.`
        )
      );
    } finally {
      setResettingPassword(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">
            Usuarios de Active Directory
          </h2>
          <p className="text-xs text-slate-400">
            {loading
              ? 'Consultando directorio...'
              : `${users.length} ${users.length === 1 ? 'usuario encontrado' : 'usuarios encontrados'}`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 sm:w-72 sm:flex-none">
            <input
              type="search"
              value={query}
              onChange={(e) => handleQueryChange(e.target.value)}
              placeholder="Buscar por usuario, nombre o correo..."
              aria-label="Buscar usuarios"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none"
            />
            {query && (
              <button
                type="button"
                onClick={() => handleQueryChange('')}
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded px-1.5 py-0.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              >
                Limpiar
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={triggerReload}
            disabled={loading}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800 disabled:opacity-50"
          >
            Actualizar
          </button>

          <button
            type="button"
            onClick={openCreateModal}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500"
          >
            + Nuevo usuario
          </button>
        </div>
      </div>

      {feedback && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300"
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
              <th className="px-4 py-3">Usuario</th>
              <th className="px-4 py-3">Nombre</th>
              <th className="px-4 py-3">Correo</th>
              <th className="px-4 py-3">Estado</th>
              <th className="px-4 py-3 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {loading && users.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-sm text-slate-400"
                >
                  Cargando usuarios...
                </td>
              </tr>
            ) : users.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-sm text-slate-400"
                >
                  {query.trim()
                    ? `No se encontraron usuarios para "${query.trim()}".`
                    : 'No hay usuarios registrados en el directorio.'}
                </td>
              </tr>
            ) : (
              users.map((user) => {
                const isToggling = togglingUsername === user.username;
                return (
                  <tr
                    key={user.username}
                    className="transition-colors hover:bg-slate-900/70"
                  >
                    <td className="px-4 py-3 font-mono text-slate-100">
                      {user.username}
                    </td>
                    <td className="px-4 py-3 text-slate-200">
                      {user.displayName || '—'}
                    </td>
                    <td className="px-4 py-3 text-slate-400">
                      {user.mail || '—'}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          user.enabled
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-red-500/20 text-red-300'
                        }`}
                      >
                        {user.enabled ? 'Activo' : 'Deshabilitado'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          disabled={isToggling}
                          onClick={() => handleToggleUserState(user)}
                          className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors disabled:opacity-50 ${
                            user.enabled
                              ? 'border-red-500/40 bg-red-500/10 text-red-300 hover:bg-red-500/20'
                              : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20'
                          }`}
                        >
                          {isToggling
                            ? 'Procesando...'
                            : user.enabled
                              ? 'Deshabilitar'
                              : 'Habilitar'}
                        </button>
                        <button
                          type="button"
                          onClick={() => openResetModal(user)}
                          className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
                        >
                          Reset clave
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Modal: Nuevo usuario */}
      {showCreateModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-user-modal-title"
        >
          <div className="w-full max-w-lg rounded-xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3
                id="create-user-modal-title"
                className="text-lg font-semibold text-slate-100"
              >
                Crear nuevo usuario
              </h3>
              <button
                type="button"
                onClick={closeCreateModal}
                disabled={creatingUser}
                className="rounded-md px-2 py-1 text-sm text-slate-400 hover:bg-slate-800 hover:text-slate-200 disabled:opacity-50"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateUser} className="mt-4 space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="create-givenName"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Nombre
                  </label>
                  <input
                    id="create-givenName"
                    type="text"
                    required
                    minLength={2}
                    maxLength={50}
                    value={createForm.givenName}
                    onChange={(e) =>
                      setCreateForm((prev) => ({
                        ...prev,
                        givenName: e.target.value,
                      }))
                    }
                    placeholder="María"
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="create-sn"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Apellido
                  </label>
                  <input
                    id="create-sn"
                    type="text"
                    required
                    minLength={2}
                    maxLength={50}
                    value={createForm.sn}
                    onChange={(e) =>
                      setCreateForm((prev) => ({ ...prev, sn: e.target.value }))
                    }
                    placeholder="González"
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="create-username"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Usuario (sAMAccountName)
                  </label>
                  <input
                    id="create-username"
                    type="text"
                    required
                    minLength={3}
                    maxLength={20}
                    value={createForm.username}
                    onChange={(e) =>
                      setCreateForm((prev) => ({
                        ...prev,
                        username: e.target.value,
                      }))
                    }
                    placeholder="mgonzalez"
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 font-mono text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="create-mail"
                    className="block text-xs font-medium text-slate-300"
                  >
                    Correo electrónico
                  </label>
                  <input
                    id="create-mail"
                    type="email"
                    required
                    value={createForm.mail}
                    onChange={(e) =>
                      setCreateForm((prev) => ({
                        ...prev,
                        mail: e.target.value,
                      }))
                    }
                    placeholder="mgonzalez@empresa.local"
                    className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="create-ou"
                  className="block text-xs font-medium text-slate-300"
                >
                  Unidad Organizativa (OU)
                </label>
                <select
                  id="create-ou"
                  required
                  disabled={loadingOus || ous.length === 0}
                  value={createForm.ou_dn}
                  onChange={(e) =>
                    setCreateForm((prev) => ({
                      ...prev,
                      ou_dn: e.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none disabled:opacity-60"
                >
                  {loadingOus ? (
                    <option value="">Cargando Unidades Organizativas...</option>
                  ) : ous.length === 0 ? (
                    <option value="">No hay OUs disponibles</option>
                  ) : (
                    ous.map((ou) => (
                      <option key={ou.dn} value={ou.dn}>
                        {ou.ou} ({ou.dn})
                      </option>
                    ))
                  )}
                </select>
                {ousError && (
                  <p className="mt-1 text-xs text-red-300">{ousError}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="create-password"
                  className="block text-xs font-medium text-slate-300"
                >
                  Contraseña inicial{' '}
                  <span className="font-normal text-slate-500">(opcional)</span>
                </label>
                <input
                  id="create-password"
                  type="password"
                  minLength={8}
                  maxLength={128}
                  value={createForm.initial_password}
                  onChange={(e) =>
                    setCreateForm((prev) => ({
                      ...prev,
                      initial_password: e.target.value,
                    }))
                  }
                  placeholder="Mínimo 8 caracteres si se especifica"
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                />
              </div>

              {createError && (
                <div
                  role="alert"
                  className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300"
                >
                  {createError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-slate-800 pt-4">
                <button
                  type="button"
                  onClick={closeCreateModal}
                  disabled={creatingUser}
                  className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={creatingUser || loadingOus || !createForm.ou_dn}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50"
                >
                  {creatingUser ? 'Creando...' : 'Crear usuario'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal: Reset clave */}
      {resetTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="reset-password-modal-title"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3
                  id="reset-password-modal-title"
                  className="text-lg font-semibold text-slate-100"
                >
                  Restablecer contraseña
                </h3>
                <p className="text-xs text-slate-400">
                  Usuario:{' '}
                  <span className="font-mono text-slate-200">
                    {resetTarget.username}
                  </span>
                  {resetTarget.displayName
                    ? ` (${resetTarget.displayName})`
                    : ''}
                </p>
              </div>
              <button
                type="button"
                onClick={closeResetModal}
                disabled={resettingPassword}
                className="rounded-md px-2 py-1 text-sm text-slate-400 hover:bg-slate-800 hover:text-slate-200 disabled:opacity-50"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleResetPassword} className="mt-4 space-y-4">
              <div>
                <label
                  htmlFor="reset-new-password"
                  className="block text-xs font-medium text-slate-300"
                >
                  Nueva contraseña
                </label>
                <input
                  id="reset-new-password"
                  type="password"
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="••••••••"
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                />
                <p className="mt-1 text-xs text-slate-500">
                  Mínimo 8 caracteres, incluyendo mayúscula, minúscula y número.
                </p>
              </div>

              <label className="flex items-start gap-2.5 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={mustChange}
                  onChange={(e) => setMustChange(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-600 bg-slate-800 text-blue-600 focus:ring-blue-500"
                />
                <span>
                  Obligar al usuario a cambiar la contraseña en el próximo
                  inicio de sesión
                </span>
              </label>

              {resetError && (
                <div
                  role="alert"
                  className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300"
                >
                  {resetError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-slate-800 pt-4">
                <button
                  type="button"
                  onClick={closeResetModal}
                  disabled={resettingPassword}
                  className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={resettingPassword}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50"
                >
                  {resettingPassword ? 'Guardando...' : 'Actualizar clave'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
