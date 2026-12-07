export default function StatusMessage({ status }) {
  if (!status) return null;

  const tone = status.error
    ? "border-rose-400/25 bg-rose-400/10 text-rose-200"
    : "border-teal-300/20 bg-teal-300/10 text-teal-100";

  return (
    <div
      role={status.error ? "alert" : "status"}
      aria-live="polite"
      className={`mb-6 rounded-xl border px-4 py-3 text-sm ${tone}`}
    >
      {status.text}
    </div>
  );
}
