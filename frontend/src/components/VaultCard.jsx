import { useState } from "react";
import Icon from "./Icon.jsx";

export default function VaultCard({ item, onEdit, onDelete, onCopy }) {
  const [visible, setVisible] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const updatedAt = new Date(item.updated_at).toLocaleString();

  return (
    <article className="rounded-2xl border border-white/10 bg-slate-900/60 p-5 transition hover:border-white/15">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="break-words font-semibold">{item.data.title}</h3>
          <p className="mt-1 text-xs text-slate-500">সর্বশেষ পরিবর্তন: {updatedAt}</p>
        </div>
        <span
          className="mt-1 h-2 w-2 shrink-0 rounded-full bg-teal-300"
          title="Encrypted"
        />
      </div>

      <div className="mt-4 flex gap-2">
        <input
          aria-label="Vault secret"
          readOnly
          type={visible ? "text" : "password"}
          value={item.data.secret}
          className="min-w-0 flex-1 rounded-xl border border-white/10 bg-slate-950/70 px-3 py-2.5 text-sm"
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? "গোপন তথ্য লুকান" : "গোপন তথ্য দেখান"}
          title={visible ? "লুকান" : "দেখুন"}
          className="rounded-xl border border-white/10 px-3 text-slate-300 hover:bg-white/5"
        >
          <Icon name="eye" className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={onCopy}
          aria-label="গোপন তথ্য copy করুন"
          title="Copy"
          className="rounded-xl border border-white/10 px-3 text-slate-300 hover:bg-white/5"
        >
          <Icon name="copy" className="h-4 w-4" />
        </button>
      </div>

      {item.data.notes && (
        <div className="mt-3">
          <button
            type="button"
            onClick={() => setNotesOpen((current) => !current)}
            className="text-xs text-slate-400 hover:text-slate-200"
          >
            {notesOpen ? "নোট লুকান" : "নোট দেখুন"}
          </button>
          {notesOpen && (
            <p className="mt-2 whitespace-pre-wrap break-words rounded-xl bg-black/20 p-3 text-sm leading-6 text-slate-300">
              {item.data.notes}
            </p>
          )}
        </div>
      )}

      <div className="mt-4 flex gap-2 border-t border-white/5 pt-3">
        <button
          type="button"
          onClick={onEdit}
          className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs text-slate-400 hover:bg-white/5 hover:text-slate-100"
        >
          <Icon name="edit" className="h-3.5 w-3.5" /> Edit
        </button>
        <button
          type="button"
          onClick={onDelete}
          className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-xs text-slate-400 hover:bg-rose-400/10 hover:text-rose-200"
        >
          <Icon name="trash" className="h-3.5 w-3.5" /> Delete
        </button>
      </div>
    </article>
  );
}
