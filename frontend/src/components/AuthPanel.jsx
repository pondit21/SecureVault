import Icon from "./Icon.jsx";

const INPUT_CLASS = "w-full rounded-xl border border-white/10 bg-slate-950/70 px-3.5 py-3 text-sm focus:border-teal-300/50";

export default function AuthPanel({
  mode,
  setMode,
  username,
  setUsername,
  loginPassword,
  setLoginPassword,
  masterPassword,
  setMasterPassword,
  masterConfirm,
  setMasterConfirm,
  onModeChange,
  busy,
  onSubmit,
}) {
  const isRegister = mode === "register";

  function switchMode() {
    setMode(isRegister ? "login" : "register");
    setMasterPassword("");
    setMasterConfirm("");
    onModeChange?.();
  }

  return (
    <div className="mx-auto grid max-w-4xl items-center gap-12 lg:grid-cols-[1.1fr_0.9fr]">
      <section className="py-4">
        <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-teal-300/20 bg-teal-300/5 px-3 py-1.5 text-xs text-teal-100">
          <Icon name="lock" className="h-3.5 w-3.5" /> Browser-side encryption
        </div>
        <h2 className="max-w-xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
          আপনার গোপন তথ্য,
          <br />
          <span className="text-teal-200">আপনার নিয়ন্ত্রণে।</span>
        </h2>
        <p className="mt-5 max-w-lg text-base leading-7 text-slate-400">
          Vault-এর তথ্য browser-এই encrypt হয়। Server শুধু encrypted data পায়;
          vault master password server-এ পাঠানো হয় না।
        </p>
        <div className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-sm text-slate-400">
          <span className="inline-flex items-center gap-2">
            <Icon name="shield" className="h-4 w-4 text-teal-200" /> AES-256-GCM
          </span>
          <span className="inline-flex items-center gap-2">
            <Icon name="lock" className="h-4 w-4 text-teal-200" /> Key stays in this browser
          </span>
        </div>
      </section>

      <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 shadow-2xl shadow-black/20 backdrop-blur sm:p-8">
        <div className="mb-6">
          <h3 className="text-xl font-semibold">
            {isRegister ? "নতুন account তৈরি" : "আপনার vault খুলুন"}
          </h3>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            {isRegister
              ? "দুটি আলাদা password ব্যবহার করুন। Master password হারালে vault ফেরত পাওয়া যাবে না।"
              : "Login password account-এ প্রবেশের জন্য। Vault master password আলাদা।"}
          </p>
        </div>

        <form onSubmit={onSubmit} className="space-y-4">
          <label className="block">
            <span className="mb-1.5 block text-sm text-slate-300">Username</span>
            <input
              required
              minLength={3}
              maxLength={64}
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              className={INPUT_CLASS}
              placeholder="আপনার username"
            />
          </label>

          <label className="block">
            <span className="mb-1.5 block text-sm text-slate-300">Login password</span>
            <input
              required
              minLength={isRegister ? 12 : 1}
              maxLength={128}
              type="password"
              autoComplete={isRegister ? "new-password" : "current-password"}
              value={loginPassword}
              onChange={(event) => setLoginPassword(event.target.value)}
              className={INPUT_CLASS}
            />
          </label>

          <label className="block">
            <span className="mb-1.5 block text-sm text-slate-300">Vault master password</span>
            <input
              required
              minLength={12}
              maxLength={128}
              type="password"
              autoComplete="off"
              value={masterPassword}
              onChange={(event) => setMasterPassword(event.target.value)}
              className={INPUT_CLASS}
            />
          </label>

          {isRegister && (
            <label className="block">
              <span className="mb-1.5 block text-sm text-slate-300">
                Master password আবার লিখুন
              </span>
              <input
                required
                minLength={12}
                maxLength={128}
                type="password"
                autoComplete="off"
                value={masterConfirm}
                onChange={(event) => setMasterConfirm(event.target.value)}
                className={INPUT_CLASS}
              />
            </label>
          )}

          <button
            disabled={busy}
            className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-teal-300 px-4 py-3 font-semibold text-slate-950 transition hover:bg-teal-200 disabled:cursor-wait disabled:opacity-60"
          >
            {busy ? "একটু অপেক্ষা করুন…" : isRegister ? "Account তৈরি করুন" : "Vault খুলুন"}
            {!busy && <Icon name="arrow" className="h-4 w-4" />}
          </button>
        </form>

        <div className="mt-5 border-t border-white/10 pt-5 text-center text-sm text-slate-400">
          {isRegister ? "আগে থেকেই account আছে?" : "নতুন এখানে?"}
          <button
            type="button"
            onClick={switchMode}
            className="ml-1 font-medium text-teal-200 hover:text-teal-100"
          >
            {isRegister ? "Login করুন" : "Account তৈরি করুন"}
          </button>
        </div>
      </section>
    </div>
  );
}
