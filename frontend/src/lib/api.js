function formatApiError(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((issue) => issue.msg || "Invalid input").join("; ");
  }
  return "Request সম্পন্ন হয়নি। আবার চেষ্টা করুন।";
}

export async function apiRequest(path, token, options = {}) {
  const headers = new Headers(options.headers || {});

  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(path, { ...options, headers });
  if (response.status === 204) {
    if (!response.ok) throw new Error("Request সম্পন্ন হয়নি।");
    return null;
  }

  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("Server থেকে সঠিক JSON response পাওয়া যায়নি।");
  }

  if (!response.ok) {
    const error = new Error(formatApiError(result.detail));
    error.status = response.status;
    throw error;
  }

  return result;
}
