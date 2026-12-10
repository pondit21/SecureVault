# SecureVault API

## Code structure

- `backend/app/main.py`: FastAPI app, lifecycle, routers, static UI, health routes.
- `backend/app/config.py`: `.env` settings and required database name.
- `backend/app/database.py`: PostgreSQL schema setup and database-name check.
- `backend/app/schemas.py`: REST request validation models.
- `backend/app/security.py`: password hashing, JWT creation/verification, auth dependency.
- `backend/app/routes/auth.py`: register, login, and logout endpoints.
- `backend/app/routes/vault.py`: encrypted vault item endpoints.
- `frontend/src/App.jsx`: frontend state and vault actions.
- `frontend/src/components/`: authentication form, vault editor, cards, and messages.
- `frontend/src/lib/`: API client and browser encryption helpers.

এই API PostgreSQL ব্যবহার করে। `securevault` schema-তে Alembic migration দিয়ে
`users`, `sessions`, `login_attempts`, এবং `vault_items` table তৈরি হয়। আগের
`securevault.db` SQLite file স্বয়ংক্রিয়ভাবে migrate বা পড়া হয় না।

## Frontend

Frontend React ও Tailwind CSS দিয়ে তৈরি। Project root থেকে dependency install
এবং production bundle তৈরি করুন:

```powershell
cd frontend
npm install
npm run build
cd ..
```

Build output `backend/app/static`-এ যায়, তাই FastAPI `/ui/` route থেকে UI serve করে।
Development-এর জন্য `cd frontend; npm run dev` চালান; Vite `/auth` ও `/vault`
request backend-এর `http://127.0.0.1:8000`-এ proxy করে।

## PostgreSQL-এ চালানো

নতুন `Vault_db` PostgreSQL database এবং আপনার login role ব্যবহার করুন। Role-টির
database-এ connect করার এবং `securevault` schema-তে table তৈরি করার অধিকার
লাগবে। Role-টি schema তৈরি করতে না পারলে database owner/admin দিয়ে একবার চালান
(নিজের role name বসাবেন):

```sql
CREATE SCHEMA securevault AUTHORIZATION your_pg_user;
GRANT USAGE, CREATE ON SCHEMA securevault TO your_pg_user;
```

Server চালুর সময় SecureVault PostgreSQL-এর সঙ্গে যুক্ত হয়ে নিশ্চিত করবে যে
database-এর নাম `Vault_db`; ভুল database-এ সংযুক্ত হলে startup বন্ধ হবে।

Project root-এর `.env` ফাইলে `DATABASE_URL` নামে connection URL রাখুন। নিচের
`YOUR_PG_USER` ও `YOUR_URL_ENCODED_PASSWORD` নিজের connection অনুযায়ী বদলাবেন।
এর সঙ্গে অন্তত ৩২ অক্ষরের `JWT_SECRET_KEY`-ও রাখুন। এটি নিজের কম্পিউটারে তৈরি
করতে PowerShell-এ `python -c "import secrets; print(secrets.token_urlsafe(48))"`
চালিয়ে পাওয়া মানটি `.env`-তে বসান। আসল password বা signing key chat-এ বা tracked
source code-এ দেবেন না; `.env` ফাইলটি gitignore-এ রয়েছে।

```dotenv
DATABASE_URL=postgresql://YOUR_PG_USER:YOUR_URL_ENCODED_PASSWORD@localhost:5432/Vault_db
JWT_SECRET_KEY=PASTE_YOUR_RANDOM_SECRET_HERE
```

এরপর VS Code-এর PowerShell terminal-এ চালান:

```powershell
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --reload
```

আগের version চালিয়ে tables তৈরি করা database-এও প্রথমবার `alembic -c backend/alembic.ini upgrade head`
চালান। Initial migration existing SecureVault tables রেখে Alembic revision
record তৈরি করে। পরের schema change-গুলো নতুন migration দিয়ে প্রয়োগ করুন; API
startup-এ migration চালায় না, শুধু schema আছে কি না যাচাই করে।

Password-এ `@`, `:`, `/`, `#`, বা `%` থাকলে URL-এ ব্যবহার করার আগে encode
করতে হবে। PostgreSQL connection না হলে বা permission না থাকলে server startup
error দেখাবে; `DATABASE_URL` ও database permission ঠিক করে আবার চালান।
Neon connection URL-এর `sslmode` Alembic migration-এর সময় asyncpg-এর `ssl`
parameter-এ রূপান্তরিত হয়। SQLAlchemy asyncpg dialect-এর অসামঞ্জস্যের কারণে
migration-এর URL থেকে `channel_binding` বাদ যায়; `ssl=require` দিয়ে TLS থাকে।

তারপর browser UI খুলুন `http://127.0.0.1:8000/ui/`-এ, অথবা API documentation
দেখুন `http://127.0.0.1:8000/docs`-এ। নতুন PostgreSQL schema-তে account fresh
ভাবে তৈরি হবে। পুরোনো SQLite database চাইলে পরে আলাদা করে migrate করতে হবে।

## API

- `POST /auth/register`: username ও আলাদা login password দিয়ে account তৈরি।
- `POST /auth/login`: এক ঘণ্টার JWT bearer token এবং `vault_salt_b64` ফেরত দেয়।
- `POST /auth/logout`: বর্তমান JWT বাতিল করে; session table-এ token-এর hash রাখা হয়।
- `POST /vault/items`: encrypted item সংরক্ষণ করে।
- `GET /vault/items`: account-এর encrypted item ফেরত দেয়।
- `PUT /vault/items/{item_id}`: encrypted item বদলায়।
- `DELETE /vault/items/{item_id}`: item মুছে।

UI-তে তথ্য লেখার পর browser Web Crypto API দিয়ে AES-256-GCM encrypt করে,
তারপর শুধু `ciphertext_b64` ও 12-byte `nonce_b64` backend-এ পাঠায়। প্রতিটি
save/edit-এ নতুন nonce তৈরি হয়। Encryption key browser-এ PBKDF2-HMAC-SHA-256
এবং account-এর public `vault_salt_b64` দিয়ে derive হয় (600,000 iterations);
login password ও vault master password আলাদা। Master password backend-এ পাঠানো
বা browser storage-এ রাখা হয় না। `/vault/items` API ব্যবহার করলেও client-কে
একই encryption format প্রয়োগ করতে হবে। Master password ঠিক কি না বোঝাতে একটি
ছোট key-check record-ও vault-এ encrypt করে রাখা হয়; এটি UI-তে দেখানো হয় না।
JWT verify করার signing key `JWT_SECRET_KEY`; এটি একই রাখুন, বদলালে আগে ইস্যু করা
token আর কাজ করবে না।

Login endpoint প্রতি client IP-তে ১৫ মিনিটে ১০টি attempt অনুমোদন করে; limit পেরোলে
`429` ও `Retry-After` ফেরত দেয়। Registration endpoint প্রতি client IP-তে এক
ঘণ্টায় ৫টি attempt অনুমোদন করে। Reverse proxy ব্যবহার করলে app proxy-এর IP দেখতে
পারে, তাই proxy setup অনুযায়ী এই limit যাচাই করুন এবং forwarded IP header কেবল
বিশ্বস্ত proxy থেকে গ্রহণ করুন।

Master password বা recovery key হারালে backend থেকে vault data উদ্ধার করা
যাবে না। UI-তে এখন recovery ব্যবস্থা নেই। Public deployment-এর আগে HTTPS,
proxy স্তরের rate limiting, database backup/restore, dependency/code review,
এবং server-এ সরবরাহ করা JavaScript-কে বিশ্বাস করার ঝুঁকি মূল্যায়ন করতে হবে। Local
development-এ ছাড়া plaintext secret পাঠাবেন না।

## Test

PowerShell-এ project root থেকে চালান:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\mypy.exe backend/app backend/migrations tests
```
