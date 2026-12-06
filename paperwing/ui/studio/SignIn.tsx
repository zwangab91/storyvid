import { useState } from 'react';
import { api, type Auth } from './api';
import { Button, Modal, Notice } from './ui';

export default function SignIn({
  title,
  modal,
  onDone,
  onClose,
}: {
  title: string;
  modal?: boolean;
  onDone: (a: Auth) => void;
  onClose?: () => void;
}) {
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const form = (
    <form
      className="flex flex-col gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          const r = await api.login(password);
          onDone(r.auth);
        } catch (err) {
          setError((err as Error).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Studio password
        <input
          type="password"
          autoFocus
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="rounded-[10px] border border-[#D6D3CD] bg-white px-3 py-2 font-normal focus:border-[#18181B] focus:outline-none"
        />
      </label>
      {error && <Notice tone="error">{error}</Notice>}
      <div className="flex justify-end gap-2">
        {onClose && (
          <Button kind="ghost" onClick={onClose}>
            Cancel
          </Button>
        )}
        <Button kind="dark" type="submit" busy={busy} disabled={!password}>
          Sign in
        </Button>
      </div>
    </form>
  );
  if (modal) {
    return (
      <Modal title={title} onClose={onClose ?? (() => null)}>
        {form}
      </Modal>
    );
  }
  return (
    <div className="rounded-2xl border border-[#E4E1DA] bg-white p-6">
      <h1 className="mb-4 font-display text-2xl font-semibold">{title}</h1>
      {form}
    </div>
  );
}
