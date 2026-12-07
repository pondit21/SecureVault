import { useRef, useState } from "react";
import AuthPanel from "./components/AuthPanel.jsx";
import Icon from "./components/Icon.jsx";
import StatusMessage from "./components/StatusMessage.jsx";
import VaultCard from "./components/VaultCard.jsx";
import VaultEditor from "./components/VaultEditor.jsx";
import { apiRequest } from "./lib/api.js";
import {
  createKeyCheckRecord,
  decryptRecord,
  deriveVaultKey,
  encryptRecord,
} from "./lib/vaultCrypto.js";

const EMPTY_FORM = { title: "", secret: "", notes: "" };

function errorText(error) {
  return error instanceof Error ? error.message : "অজানা সমস্যা হয়েছে।";
}

export default function App() {
  const tokenRef = useRef(null);
  const keyRef = useRef(null);

  const [authMode, setAuthMode] = useState("login");
  const [username, setUsername] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [masterPassword, setMasterPassword] = useState("");
  const [masterConfirm, setMasterConfirm] = useState("");
  const [activeUser, setActiveUser] = useState(null);
  const [items, setItems] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingId, setEditingId] = useState(null);
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(false);

  async function request(path, options) {
    try {
      return await apiRequest(path, tokenRef.current, options);
    } catch (error) {
      if (error.status === 401 && tokenRef.current) clearLocalVault();
      throw error;
    }
  }

  async function loadVault() {
    const encryptedItems = await request("/vault/items");
    const decryptedItems = await Promise.all(
      encryptedItems.map((item) => decryptRecord(item, keyRef.current)),
    );
    const hasKeyCheck = decryptedItems.some((item) => item.keyCheck);
    setItems(decryptedItems.filter((item) => !item.keyCheck));

    if (!hasKeyCheck) {
      const keyCheckRecord = await createKeyCheckRecord(keyRef.current);
      await request("/vault/items", {
        method: "POST",
        body: JSON.stringify(keyCheckRecord),
      });
    }
  }

  function clearLocalVault() {
    tokenRef.current = null;
    keyRef.current = null;
    setActiveUser(null);
    setItems([]);
    setForm(EMPTY_FORM);
    setEditingId(null);
    setLoginPassword("");
    setMasterPassword("");
    setMasterConfirm("");
  }

  async function openVault(authResult, password) {
    tokenRef.current = authResult.access_token;
    keyRef.current = await deriveVaultKey(password, authResult.vault_salt_b64);
    await loadVault();
    setActiveUser(authResult.username);
  }

  async function handleAuth(event) {
    event.preventDefault();
    setStatus(null);

    if (masterPassword.length < 12) {
      setStatus({ text: "Vault master password কমপক্ষে ১২ অক্ষরের দিন।", error: true });
      return;
    }

    if (authMode === "register") {
      if (masterPassword !== masterConfirm) {
        setStatus({ text: "দুইবার দেওয়া master password মেলেনি।", error: true });
        return;
      }
      if (masterPassword === loginPassword) {
        setStatus({ text: "Login password ও vault master password আলাদা রাখুন।", error: true });
        return;
      }
    }

    setBusy(true);
    try {
      const endpoint = authMode === "register" ? "/auth/register" : "/auth/login";
      const authResult = await request(endpoint, {
        method: "POST",
        body: JSON.stringify({ username: username.trim(), password: loginPassword }),
      });
      await openVault(authResult, masterPassword);
      setStatus({
        text: authMode === "register"
          ? "Account তৈরি হয়েছে; vault key শুধু এই browser-এ আছে।"
          : "Vault browser-এ decrypt করে খোলা হয়েছে।",
      });
    } catch (error) {
      if (tokenRef.current) {
        try {
          await request("/auth/logout", { method: "POST" });
        } catch {
          // The issued token expires automatically if the server is unavailable.
        }
      }
      clearLocalVault();
      const action = authMode === "register" ? "Account তৈরি বা vault খোলা যায়নি" : "Login অথবা vault unlock হয়নি";
      setStatus({ text: `${action}: ${errorText(error)}`, error: true });
    } finally {
      setLoginPassword("");
      setMasterPassword("");
      setMasterConfirm("");
      setBusy(false);
    }
  }

  async function handleSave(event) {
    event.preventDefault();
    setBusy(true);
    setStatus(null);

    try {
      const encryptedRecord = await encryptRecord(form, keyRef.current);
      const isEditing = editingId !== null;
      const path = isEditing
        ? `/vault/items/${encodeURIComponent(editingId)}`
        : "/vault/items";
      await request(path, {
        method: isEditing ? "PUT" : "POST",
        body: JSON.stringify(encryptedRecord),
      });

      setForm(EMPTY_FORM);
      setEditingId(null);
      await loadVault();
      setStatus({ text: "তথ্য encrypt করে সংরক্ষণ করা হয়েছে।" });
    } catch (error) {
      setStatus({ text: `তথ্য সংরক্ষণ করা যায়নি: ${errorText(error)}`, error: true });
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout() {
    try {
      await request("/auth/logout", { method: "POST" });
      setStatus({ text: "Logout হয়েছে; vault key browser memory থেকে সরানো হয়েছে।" });
    } catch (error) {
      setStatus({
        text: `Local vault বন্ধ হয়েছে; server logout নিশ্চিত হয়নি: ${errorText(error)}`,
        error: true,
      });
    } finally {
      clearLocalVault();
    }
  }

  function editItem(item) {
    setEditingId(item.id);
    setForm(item.data);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function deleteItem(item) {
    if (!window.confirm(`“${item.data.title}” মুছে ফেলবেন?`)) return;

    try {
      await request(`/vault/items/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      await loadVault();
      setStatus({ text: "তথ্য মুছে ফেলা হয়েছে।" });
    } catch (error) {
      setStatus({ text: errorText(error), error: true });
    }
  }

  async function copyItem(item) {
    try {
      await navigator.clipboard.writeText(item.data.secret);
      setStatus({ text: "তথ্য clipboard-এ copy হয়েছে।" });
    } catch (error) {
      setStatus({ text: `Clipboard-এ copy করা যায়নি: ${errorText(error)}`, error: true });
    }
  }

  function cancelEdit() {
    setEditingId(null);
    setForm(EMPTY_FORM);
  }

  return (
    <main className="relative min-h-screen overflow-hidden bg-[#09111f] text-slate-100">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_-15%,rgba(31,112,110,0.24),transparent_55%)]" />

      <div className="relative mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 sm:py-12">
        <header className="mb-10 flex items-center justify-between">
          <a href="/ui/" className="flex items-center gap-3 text-inherit no-underline">
            <span className="grid h-11 w-11 place-items-center rounded-2xl border border-teal-300/30 bg-teal-300/10 text-teal-200">
              <Icon name="shield" className="h-6 w-6" />
            </span>
            <span>
              <span className="mb-0.5 block text-xs font-semibold uppercase tracking-[0.22em] text-teal-200">
                Private by design
              </span>
              <span className="block text-xl font-semibold tracking-tight">SecureVault</span>
            </span>
          </a>

          {activeUser && (
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3.5 py-2.5 text-sm text-slate-300 transition hover:bg-white/10"
            >
              <Icon name="logout" className="h-4 w-4" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          )}
        </header>

        <StatusMessage status={status} />

        {!activeUser ? (
          <AuthPanel
            mode={authMode}
            setMode={setAuthMode}
            username={username}
            setUsername={setUsername}
            loginPassword={loginPassword}
            setLoginPassword={setLoginPassword}
            masterPassword={masterPassword}
            setMasterPassword={setMasterPassword}
            masterConfirm={masterConfirm}
            setMasterConfirm={setMasterConfirm}
            onModeChange={() => setStatus(null)}
            busy={busy}
            onSubmit={handleAuth}
          />
        ) : (
          <VaultView
            username={activeUser}
            items={items}
            form={form}
            setForm={setForm}
            editing={editingId !== null}
            busy={busy}
            onSave={handleSave}
            onCancel={cancelEdit}
            onEdit={editItem}
            onDelete={deleteItem}
            onCopy={copyItem}
          />
        )}

        <footer className="mt-12 border-t border-white/10 pt-5 text-xs leading-6 text-slate-500">
          নিরাপত্তা: HTTPS অথবা localhost-এ ব্যবহার করুন। Master password ভুলে গেলে vault
          data উদ্ধার করা যাবে না।
        </footer>
      </div>
    </main>
  );
}

function VaultView({
  username,
  items,
  form,
  setForm,
  editing,
  busy,
  onSave,
  onCancel,
  onEdit,
  onDelete,
  onCopy,
}) {
  return (
    <section>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-[0.2em] text-teal-200">
            Unlocked locally
          </p>
          <h2 className="text-3xl font-semibold tracking-tight">{username}-এর Vault</h2>
          <p className="mt-2 text-sm text-slate-400">{items.length}টি encrypted record</p>
        </div>
      </div>

      <div className="grid gap-7 lg:grid-cols-[0.85fr_1.15fr]">
        <VaultEditor
          form={form}
          setForm={setForm}
          editing={editing}
          busy={busy}
          onSubmit={onSave}
          onCancel={onCancel}
        />
        <VaultList
          items={items}
          onEdit={onEdit}
          onDelete={onDelete}
          onCopy={onCopy}
        />
      </div>
    </section>
  );
}

function VaultList({ items, onEdit, onDelete, onCopy }) {
  if (items.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 px-6 py-14 text-center">
        <div className="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-2xl bg-white/5 text-slate-400">
          <Icon name="lock" className="h-6 w-6" />
        </div>
        <h3 className="font-medium">এখনো কোনো তথ্য নেই</h3>
        <p className="mt-2 text-sm text-slate-400">
          পাশের form দিয়ে প্রথম encrypted record যোগ করুন।
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {items.map((item) => (
        <VaultCard
          key={item.id}
          item={item}
          onEdit={() => onEdit(item)}
          onDelete={() => onDelete(item)}
          onCopy={() => onCopy(item)}
        />
      ))}
    </div>
  );
}
