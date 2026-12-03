# Kairos experimental validator

This standalone local application validates only the Wokwi experiment and its public synthetic key. It is not connected to the software payment application or its 60-second protocol.

From the repository root, on Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe experiments\kairos-validator\app.py
```

On macOS or Linux:

```sh
.venv/bin/python experiments/kairos-validator/app.py
```

Open http://127.0.0.1:8002. Ensure the computer clock is correct. Near a rollover, wait for the next code. One code is accepted per slot; five invalid attempts trigger a 60-second lock. Enter exactly three ASCII digits.

State exists only in one process's memory and is lost on restart. Clock synchronization, persistence, real payments and production security are not implemented.
