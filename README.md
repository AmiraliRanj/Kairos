# Kairos — Dynamic Security Code Lab

An educational, local-only simulation of a fictional card issuer, virtual
card and payment gateway, alongside an independent ESP32/Wokwi experiment.
It explores encrypted card provisioning and time-dependent security codes.

**Lab prototype:** synthetic data only. This is not a payment system, a real
bank card, an EMV implementation, a certified security product, or an
implementation of IDEMIA Motion Code or Visa dCVV2. Do not deploy it publicly
or use real cardholder data.

[راهنمای فارسی](#راهنمای-فارسی) · [Protocol](CRYPTO_PROTOCOL.md) ·
[Threat model](THREAT_MODEL.md) · [Wokwi experiment](experiments/kairos-wokwi/README.md) ·
[Project history](docs/PROJECT_HISTORY_FA.md)

## What is implemented

| Component | Status |
| --- | --- |
| Local issuer, card administration, fictional payment gateway and dashboard | Implemented; loopback only |
| Virtual-card activation | X25519 exchange, HKDF-SHA256 and ChaCha20-Poly1305; one-time token |
| Dynamic code | Independently calculated with HMAC-SHA256 by issuer and virtual card |
| ESP32/Wokwi prototype | Separate 30-second experiment with a public synthetic key; not connected to the issuer |
| OLED card presentation | Separate experimental view; execution in Wokwi has not been verified |
| Wireless authenticator provisioning | Research proposal only; not implemented |

The software card uses a different message format and a 60-second interval;
its codes are **not interchangeable** with the Wokwi experiment. The software
accepts the current slot and can accept a replay within it. The separate
Wokwi validator records used slots in memory only, so restarting it resets its
replay and lockout state.

## Quick start

Requires Python 3.11 or later. Run from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/admin/cards`, issue a card using fictional names,
and copy its one-time activation token. In a second terminal:

```bash
source .venv/bin/activate
python client.py activate ACTIVATION_TOKEN
python client.py web
```

Open the virtual card at `http://127.0.0.1:8001`, the fictional checkout at
`http://127.0.0.1:8000/pay`, and the dashboard at
`http://127.0.0.1:8000/admin`. Windows PowerShell instructions are below.

```bash
python -m pytest -q -p no:cacheprovider
```

## Repository guide

- `server.py`, `client.py`, `database.py`: local issuer, client and storage.
- `crypto_protocol.py`, `dynamic_code.py`: provisioning and code calculation.
- `templates/`, `static/`: fictional user interfaces.
- `experiments/kairos-wokwi/`: Wokwi circuit and firmware.
- `experiments/kairos-card-view/`: unverified presentation variant.
- `experiments/kairos-validator/`: separate local validator and test notes.
- `docs/`: compatibility vectors, project history and proposed designs.
- `tests/`: automated cryptographic and application tests.

Secrets are encrypted during provisioning but **not encrypted at rest** in
the local SQLite and JSON files. Base64 is not encryption. POSIX files are
created with mode `0600`; equivalent Windows ACL protection is not
implemented. The local admin has no authentication or CSRF boundary, and a
three-digit code has only 1,000 possibilities. See the [threat model](THREAT_MODEL.md)
before interpreting the results.

## راهنمای فارسی

## دو نمونهٔ مستقل

این مخزن مسیر نرم‌افزاری کارت خیالی و یک آزمایش مستقل Kairos روی ESP32/Wokwi را کنار هم نگه می‌دارد. اتصال بین این دو نمونه و provisioning سخت‌افزاری هنوز پیاده نشده است.

| ویژگی | شبیه‌سازی نرم‌افزاری | آزمایش Kairos |
|---|---|---|
| کد | HMAC-SHA256، شناسهٔ کارت، بازهٔ ۶۰ ثانیه | HMAC-SHA256، شناسهٔ آزمایشی، بازهٔ ۳۰ ثانیه |
| کلید | تصادفی برای هر کارت، انتقال با X25519/HKDF/AEAD | کلید عمومی مصنوعی داخل firmware |
| رابط | صادرکننده، کارت مجازی و درگاه محلی | ESP32، OLED، دکمه، RTC و اعتبارسنج مستقل محلی |
| تکرار | در بازهٔ جاری ممکن است | یک پذیرش در هر بازه، فقط در حافظهٔ فرایند |

نمونه‌ها **با هم سازگار نیستند** و نباید کد یکی را در دیگری وارد کرد. [مشخصات پیشنهادی Kairos](docs/KAIROS_SPEC_V1_FA.md)، [راهنمای مدار Wokwi](experiments/kairos-wokwi/README.md)، [نمای نمایشی کارت](experiments/kairos-card-view/README.md)، [اعتبارسنج Kairos](experiments/kairos-validator/README.md)، [سیر توسعه و نتایج](docs/PROJECT_HISTORY_FA.md) و [یادداشت پژوهشی انتقال بی‌سیم](docs/WIRELESS_AUTHENTICATOR_FA.md) را ببینید. این پروژه صرفاً محلی و آموزشی است؛ هرگز از کلید یا دادهٔ واقعی استفاده نکنید.

این پروژه یک آزمایشگاه آموزشی کاملاً محلی است: صادرکننده یک کارت خیالی با پیش‌شماره رزروشده `9999` می‌سازد، کلاینت آن را با X25519 فعال می‌کند و صادرکننده و کلاینت از دو کپی جداگانه کلید کارت، CVV پویای یکسان می‌سازند.

این نرم‌افزار کارت یا سامانه پرداخت واقعی نیست، به شبکه بانکی متصل نمی‌شود و نباید با اطلاعات واقعی استفاده یا روی اینترنت منتشر شود.

## معماری

- صادرکننده مشخصات کارت، کلید تصادفی ۳۲‌بایتی و توکن فعال‌سازی را می‌سازد.
- فقط SHA-256 توکن در SQLite می‌ماند؛ توکن ۱۰ دقیقه اعتبار دارد و یک‌بارمصرف است.
- کلاینت جفت‌کلید X25519 را محلی می‌سازد و فقط کلید عمومی و توکن را می‌فرستد.
- صادرکننده برای هر فعال‌سازی یک کلید ephemeral تازه می‌سازد، خروجی ECDH را با HKDF-SHA256 و context نسخه‌دار مشتق می‌کند و بسته کارت را با ChaCha20-Poly1305 و AAD رمز می‌کند.
- API فعال‌سازی فقط envelope رمز‌شده را برمی‌گرداند. مقدار داخلی کارت در JSON یا HTML آشکار نمی‌شود.
- CVV سه‌رقمی از HMAC-SHA256، شناسه کارت و slot شصت‌ثانیه‌ای ساخته می‌شود. کلاینت آن را محلی نشان می‌دهد و صادرکننده مستقل محاسبه و با `compare_digest` مقایسه می‌کند.

## نصب در Windows PowerShell

پیش‌نیاز: Python 3.11 یا جدیدتر.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## اجرا

ترمینال اول، صادرکننده و درگاه خیالی:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

در مرورگر `http://127.0.0.1:8000/admin/cards` را باز کنید، نام و نام خانوادگی خیالی وارد کنید و توکن یک‌بارنمایش را بردارید.

ترمینال دوم، فعال‌سازی کلاینت:

```powershell
.\.venv\Scripts\Activate.ps1
python client.py activate ACTIVATION_TOKEN
python client.py web
```

اگر کارت محلی قبلی در صادرکننده لغو شده باشد، فعال‌سازی کارت جدید آن را به‌صورت امن جایگزین می‌کند. برای جایگزینی عمدی یک کارت هنوز فعال، از گزینه زیر استفاده کنید؛ فایل قبلی فقط بعد از دریافت و رمزگشایی موفق کارت جدید بازنویسی می‌شود:

```powershell
python client.py activate ACTIVATION_TOKEN --replace
```

سپس این صفحه‌ها در دسترس‌اند:

- کارت مجازی: `http://127.0.0.1:8001`
- درگاه پرداخت خیالی: `http://127.0.0.1:8000/pay`
- داشبورد صادرکننده: `http://127.0.0.1:8000/admin`
- مدیریت کارت‌ها: `http://127.0.0.1:8000/admin/cards`

برای مشاهده CVV در ترمینال نیز می‌توان اجرا کرد:

```powershell
python client.py show
```

هر دو سرویس فقط روی `127.0.0.1` اجرا می‌شوند. گزینه‌ای برای tunnel یا deployment در پروژه وجود ندارد.

## تست

برای اجرای تست‌ها و اعتبارسنجی بدون ایجاد cache در مخزن، این دستورات PowerShell را در محیط مجازی فعال اجرا کنید:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python -B -m pytest -q -p no:cacheprovider
'{}' | python -B .codex/hooks/validate_on_stop.py
```

تست‌ها مشتق‌سازی ECDH/HKDF، رد کلید all-zero، صحت AEAD/AAD، یک‌بارمصرف و انقضای توکن، بردار HMAC، leading zero، پرداخت موفق/ناموفق، قفل پنج‌تلاشه، لغو کارت و عدم افشای داده حساس را پوشش می‌دهند.

## فایل‌های runtime

- `cards.db`: داده صادرکننده و کپی محلی کلید هر کارت
- `client_data/card_state.json`: کلید خصوصی X25519 کلاینت و بسته فعال‌شده داخلی

این مسیرها در `.gitignore` هستند. آن‌ها secure element یا HSM نیستند و امنیتشان به دسترسی فایل‌های حساب کاربری همین رایانه وابسته است. بدافزاری که به فایل‌های کاربر دسترسی کامل دارد می‌تواند کارت مجازی را کپی کند.

رمزگذاری مربوط به انتقال فعال‌سازی است؛ دادهٔ ذخیره‌شده رمز نشده و Base64 فقط encoding است. فایل دیتابیس و فایل موقت وضعیت در POSIX از ابتدا با مجوز `0600` ساخته می‌شوند. سخت‌سازی ACL ویندوز در این نسخه پیاده نشده است؛ پوشهٔ کاربر باید دسترسی مناسب داشته باشد.

قرارداد مستقل از سخت‌افزار در [docs/EMBEDDED_COMPATIBILITY.md](docs/EMBEDDED_COMPATIBILITY.md) و بردارهای عمومی آزمایشی در [docs/dynamic_code_vectors.json](docs/dynamic_code_vectors.json) قرار دارند. firmware آزمایشی Kairos وجود دارد، اما قرارداد جداگانه‌ای دارد و کانال provisioning سخت‌افزاری پیاده نشده است.

## محدودیت‌های عمدی

- HTTP روی loopback جای TLS احراز‌شده را نمی‌گیرد.
- CVV سه‌رقمی فقط ۱۰۰۰ حالت دارد و در slot جاری قابل replay است.
- CVV به مبلغ، سفارش یا پذیرنده bind نشده است.
- موجودی نامحدود فقط یک marker نمایشی است؛ ledger، settlement و شبکه پرداخت وجود ندارد.
- revocation جلوی پرداخت صادرکننده را می‌گیرد ولی فایل کلاینت را از راه دور پاک نمی‌کند.
