const KDF_ITERATIONS = 600_000;
const KEY_CHECK_MARKER = "SecureVault vault key check v1";
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });

function toBase64(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

function fromBase64(value) {
  const binary = atob(value);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

export async function deriveVaultKey(masterPassword, saltB64) {
  if (!window.isSecureContext || !window.crypto?.subtle) {
    throw new Error("Encryption-এর জন্য HTTPS অথবা localhost-এ page খুলুন।");
  }

  const keyMaterial = await crypto.subtle.importKey(
    "raw",
    encoder.encode(masterPassword),
    "PBKDF2",
    false,
    ["deriveKey"],
  );

  return crypto.subtle.deriveKey(
    {
      name: "PBKDF2",
      salt: fromBase64(saltB64),
      iterations: KDF_ITERATIONS,
      hash: "SHA-256",
    },
    keyMaterial,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
}

export async function encryptRecord(record, key) {
  const nonce = crypto.getRandomValues(new Uint8Array(12));
  const plaintext = encoder.encode(JSON.stringify(record));
  const ciphertext = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv: nonce },
    key,
    plaintext,
  );

  return {
    ciphertext_b64: toBase64(new Uint8Array(ciphertext)),
    nonce_b64: toBase64(nonce),
  };
}

export async function decryptRecord(item, key) {
  let plaintext;
  try {
    plaintext = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: fromBase64(item.nonce_b64) },
      key,
      fromBase64(item.ciphertext_b64),
    );
  } catch (error) {
    if (error instanceof DOMException && error.name === "OperationError") {
      throw new Error("Vault master password ভুল, অথবা encrypted data ক্ষতিগ্রস্ত।");
    }
    throw error;
  }

  const record = JSON.parse(decoder.decode(plaintext));
  if (record?.kind === "key-check") {
    if (record.marker !== KEY_CHECK_MARKER) {
      throw new Error("Vault master password সঠিক নয়।");
    }
    return { ...item, data: record, keyCheck: true };
  }

  const isValidRecord = typeof record === "object"
    && record !== null
    && typeof record.title === "string"
    && typeof record.secret === "string"
    && typeof record.notes === "string";
  if (!isValidRecord) {
    throw new Error("Vault-এর encrypted data format সঠিক নয়।");
  }

  return { ...item, data: record };
}

export async function createKeyCheckRecord(key) {
  return encryptRecord(
    { kind: "key-check", marker: KEY_CHECK_MARKER },
    key,
  );
}
