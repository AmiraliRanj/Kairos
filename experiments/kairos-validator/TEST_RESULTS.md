# Kairos manual test results

Date: 2026-12-02. Environment: Wokwi and the local validator on 127.0.0.1:8002.

| Scenario | Observation | Result |
| --- | --- | --- |
| Current display code | Accepted | Pass |
| Same code again in the same slot | Already used | Pass |
| Five consecutive incorrect attempts | Four invalid responses, then locked | Pass |
| Old code after waiting for lockout | Invalid | Pass |
| New display code after lockout | Accepted | Pass |

Manual tests did not measure the exact unlock instant or exact rollover boundary. Automated tests cover the 60-second lock and 30-second slot boundaries; three tests passed at the time of this record.

The key and data are public synthetic values. Validator state is in-memory and single-process and is reset on restart. The fixed firmware clock adjustment depends on the observed Tehran Wokwi environment; a slow simulation can drift. These observations do not establish production security or payment-network compatibility.
