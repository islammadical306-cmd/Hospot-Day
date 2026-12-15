# Hotspot Day — Full Windows Foundation (v0.1)

এটি আপনার নির্বাচিত **Full + Windows** সংস্করণের প্রথম runnable foundation।

## চালানোর নিয়ম
1. Windows 10/11-এ Python 3.10+ ইনস্টল করুন (PATH-এ `py`/`python` চালু রাখুন)।
2. ZIP Extract করুন।
3. `run_backend.bat` চালু রাখুন। প্রথমবার Python package ইনস্টল হবে; API চলবে `http://127.0.0.1:8765`-এ।
4. এরপর `run_desktop.bat` চালু করুন।
5. API ডকুমেন্টেশন দেখতে ব্রাউজারে `http://127.0.0.1:8765/docs` খুলুন।

## বর্তমানে বাস্তবে কাজ করে
- SQLite ডেটাবেস তৈরি ও সংরক্ষণ
- Hosts, Access Points, Plans-এর API
- Dashboard summary
- Payment intent-এর pending record ও idempotency key
- Audit log
- Windows Tkinter Desktop UI থেকে API data পড়া
- নিরাপত্তার কারণে router provision না হলে sharing enable প্রত্যাখ্যান
- payment provider যাচাই না হওয়া পর্যন্ত internet access grant না করা

## এখনো সংযুক্ত নয় — production-এ যাওয়ার আগে আবশ্যক
1. **Router integration agent:** সমর্থিত রাউটারের সঠিক firmware/API, device onboarding, VLAN/SSID, client isolation, rate-limit, accounting। শুধু ব্র্যান্ডের নাম দেখে সব মডেল compatible ধরে নেওয়া যাবে না।
2. **Captive portal + RADIUS/AAA:** Guest Wi-Fi login, session authorization, bandwidth/data/time quota, disconnect ও usage accounting।
3. **SMS OTP:** বাংলাদেশি SMS provider account, sender ID approval, rate limiting, OTP expiry ও abuse protection।
4. **Payments:** bKash/Nagad/Rocket/card-এর merchant onboarding, official checkout API, signed webhook verification, refund এবং reconciliation। কখনোই client-side success message দেখে paid ধরা যাবে না।
5. **Security & operations:** HTTPS, admin authentication + MFA, role permissions, encrypted secrets, database backup, monitoring, incident response, retention policy এবং load testing।
6. **Legal/ISP readiness:** বাংলাদেশের ISP/টেলিযোগাযোগ, গ্রাহক পরিচয়/লগ, গোপনীয়তা, ভোক্তা ও পেমেন্ট-সংক্রান্ত প্রযোজ্য নিয়ম এবং ISP-এর চুক্তি যাচাই। হোস্টকে স্বয়ংক্রিয়ভাবে আইনি দায়মুক্ত বলা যায় না।

## গুরুত্বপূর্ণ
এটি একটি runnable development foundation, production-ready nationwide service নয়। ডেমো ডেটা বা API endpoint তৈরি হলেই বাস্তব Wi-Fi, payment settlement বা SMS কাজ করে না। বাস্তব deployment-এর আগে security review ও provider/router integration test আবশ্যক।

## Cudy WR1200 Router Adapter (প্রাথমিক নিরাপদ সংস্করণ)
- `run_cudy_assistant.bat` চালালে Cudy WR1200 Setup Assistant খুলবে।
- লোকাল gateway IP-তে TCP web-port reachability পরীক্ষা করবে।
- Hardware version, firmware version, router mode এবং নিরাপত্তা checklist পূরণ করে JSON report সংরক্ষণ করবে।
- Desktop app-এর `Cudy WR1200 Setup` মেনু থেকেও চালানো যাবে।

### কেন এখনই auto-configure নয়?
Cudy WR1200-এর অফিসিয়াল গাইডে Guest Network, Wi-Fi settings, QoS, Wi-Fi Schedule এবং TR-069 মেনুর উল্লেখ আছে। তবে নির্দিষ্ট Hardware Revision/Firmware-এর জন্য public, stable configuration API/endpoint নিশ্চিত করা যায়নি। তাই এই build কোনো অনুমানভিত্তিক login endpoint বা undocumented API ব্যবহার করে রাউটারের সেটিংস বদলায় না। ভুল automation-এ মালিকের Wi-Fi/ISP সংযোগ বিচ্ছিন্ন হতে পারে।

### Cudy WR1200-এর পরবর্তী integration gate
রাউটারের নিচের লেবেল থেকে Hardware Version (যেমন EU 2.0/2.1) এবং Admin UI থেকে Firmware Version সংগ্রহ করুন। Official firmware page-এ version অনুযায়ী আলাদা firmware রয়েছে—ভুল revision-এর firmware কখনো ইনস্টল করবেন না। এরপর ওই নির্দিষ্ট revision-এ Guest Network isolation, LAN isolation, guest speed cap, captive portal/RADIUS বা supported management API যাচাই করে provisioning adapter চূড়ান্ত করতে হবে।
