import Icon from "./Icon.jsx";

const INPUT_CLASS = "w-full rounded-xl border border-white/10 bg-slate-950/70 px-3.5 py-3 text-sm focus:border-teal-300/50";

export default function VaultEditor({ form, setForm, editing, busy, onSubmit, onCancel }) {
  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  return (
    <form
      onSubmit={onSubmit}
      className="h-fit rounded-3xl border border-white/10 bg-slate-900/70 p-6 shadow-xl shadow-black/10 sm:p-7"
    >
      <div className="mb-5 flex items-center gap-3">
        <div className="grid h-10 w-10 place-items-center rounded-xl bg-teal-300/10 text-teal-200">
          <Icon name="plus" />
        </div>
        <h3 className="text-lg font-semibold">
          {editing ? "তথ্য পরিবর্তন" : "নতুন তথ্য যোগ করুন"}
        </h3>
      </div>

      <label className="mb-4 block">
        <span className="mb-1.5 block text-sm text-slate-300">শিরোনাম</span>
        <input
          required
          maxLength={200}
          value={form.title}
          onChange={(event) => updateField("title", event.target.value)}
          className={INPUT_CLASS}
          placeholder="যেমন: Email account"
        />
      </label>

      <label className="mb-4 block">
        <span className="mb-1.5 block text-sm text-slate-300">
          Password বা গোপন তথ্য
        </span>
        <textarea
          required
          rows={3}
          maxLength={10_000}
          value={form.secret}
          onChange={(event) => updateField("secret", event.target.value)}
          className={`${INPUT_CLASS} resize-y`}
        />
      </label>

      <label className="mb-5 block">
        <span className="mb-1.5 block text-sm text-slate-300">
          নোট <span className="text-slate-500">(ঐচ্ছিক)</span>
        </span>
        <textarea
          rows={2}
          maxLength={10_000}
          value={form.notes}
          onChange={(event) => updateField("notes", event.target.value)}
          className={`${INPUT_CLASS} resize-y`}
        />
      </label>

      <div className="flex gap-2">
        <button
          disabled={busy}
          className="flex-1 rounded-xl bg-teal-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-teal-200 disabled:opacity-60"
        >
          {busy ? "সংরক্ষণ হচ্ছে…" : editing ? "Encrypt করে update করুন" : "Encrypt করে সংরক্ষণ"}
        </button>
        {editing && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-xl border border-white/10 px-4 py-3 text-sm text-slate-300 hover:bg-white/5"
          >
            বাতিল
          </button>
        )}
      </div>
    </form>
  );
}
