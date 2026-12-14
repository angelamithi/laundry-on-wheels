# Laundry on Wheels

Laundry pickup and delivery for Nairobi and Kiambu counties.

| Part | Folder | Who uses it | Address (default) |
|---|---|---|---|
| Installable app (customers + riders) | `app/` | Phones: Android (.apk or website install) and iPhone | `laundry.afrivance.ai` |
| Admin dashboard (web) | `admin/` | You, on a laptop | `laundry-admin.afrivance.ai` |
| Backend API + Postgres | `backend/` | Both of the above | `laundry-api.afrivance.ai` |

It runs on your Angani VPS with Docker, the same way as Afrivance Retail Intelligence.

## What it does

**Customers** create an account with their phone number, choose services (wash & fold, wash & iron,
duvets, blankets, suits, ironing, shoe washing, curtains), **share their exact GPS location (required)**,
pick a day and time for their zone, and book. After the rider weighs the bag, they pay the final bill
with an **M-Pesa STK push** and track the order to delivery. Locations outside Nairobi and Kiambu are refused.

**Riders** sign in to the same app with an account you create in the dashboard. They see the day's
pickups and ready deliveries for their zones, call the customer, open Google Maps directions to the
GPS pin, weigh and photograph the bag (which sends the bill), request payment and mark deliveries.

**Admin dashboard:** numbers for the last 4 weeks, **AI insights** and a question box, orders with
status changes, rider assignment and pickup photos, riders and their zones, the price list and service areas.

## Installing the app on phones

The app is a Progressive Web App, like Duka Mpos. There is no app store step.

- **Android (Chrome):** open `https://laundry.afrivance.ai`, tap **Install** on the banner
  (or Chrome menu ⋮ › **Install app**). It gets its own icon and opens full screen.
- **iPhone (Safari):** open the link in Safari, tap **Share** › **Add to Home Screen** › **Add**.
  The app shows these steps itself when someone taps Install.

GPS works in the installed app because the site is served over HTTPS. If a customer blocked location,
the booking screen explains how to turn it back on for Android and iPhone.

## Android app (.apk), like Duka mPOS

The same app is also wrapped with **Capacitor** into a real Android app (`app/android/`), and
**GitHub Actions builds the .apk in the cloud**. No Android Studio is needed. The .apk uses the phone's
own GPS permission and camera, and the Android back button works.

1. Put this project in a GitHub repository (the workflow is `.github/workflows/build-app-android.yml`).
2. Push to `main` (or open **Actions › Build Android APK › Run workflow**). A build takes about 5 minutes.
3. Open the finished run, download the artifact under **Artifacts**, and unzip it to get the `.apk`.
4. Send it to the phone (WhatsApp, email or USB), tap it, and allow **Install unknown apps** the first time.

The app talks to `https://laundry-api.afrivance.ai`. To use another address, add a repository variable
`API_URL` (Settings › Secrets and variables › Actions › Variables).

**Use a signing key so updates install over the old app.** Without one you get a *debug* APK, and every
build has a different signature: phones must uninstall the old app (and sign in again) before installing
a new one. Make the key once, on your laptop, and keep a copy somewhere safe: if you lose it, phones
can't update and must reinstall.
```bash
keytool -genkey -v -keystore laundry-release.keystore -alias laundry -keyalg RSA -keysize 2048 -validity 10000
base64 -w0 laundry-release.keystore    # copy the output
```
Add four repository **secrets**: `ANDROID_KEYSTORE_BASE64` (that output), `ANDROID_KEYSTORE_PASSWORD`,
`ANDROID_KEY_ALIAS` (`laundry`) and `ANDROID_KEY_PASSWORD`. From then on the workflow builds a signed
`LaundryOnWheels-1.0.N.apk`, and each new one installs over the last.

The .apk is good for riders and for testing. For customers, the website install (above) or a Google
Play listing is easier, because many phones warn against installing an .apk from outside the store.
The same Android project can later be uploaded to Google Play (developer account USD 25 once).

**iPhone:** an .apk only works on Android. iPhone users install from Safari (above). A real App Store
app needs a Mac with Xcode or a cloud Mac build, plus an Apple developer account (USD 99 a year):
run `npx cap add ios` in `app/` when you're ready.

To build the .apk on your own computer instead: `cd app && npm run build:apk && npm run cap:open`
(this opens Android Studio).

## Deploy on the VPS

You need: SSH access to the VPS, Docker with Compose, and three DNS records.

1. **DNS (GoDaddy):** add three `A` records pointing to the VPS IP: `laundry`, `laundry-admin`, `laundry-api`.

2. **Copy the code to the VPS** (git or rsync, as with Retail Intelligence):
   ```bash
   rsync -avz -e "ssh -p 2022" --exclude node_modules --exclude dist --exclude .env \
     ./laundry-on-wheels/ afrivance@<VPS-IP>:~/laundry-on-wheels/
   ```

3. **Settings:** on the VPS
   ```bash
   cd ~/laundry-on-wheels
   cp .env.example .env
   for v in POSTGRES_PASSWORD SECRET_KEY MPESA_CALLBACK_TOKEN; do sed -i "s/^$v=.*/$v=$(openssl rand -hex 32)/" .env; done
   nano .env    # domains, M-Pesa keys, ANTHROPIC_API_KEY
   ```
   The API refuses to start in production with missing secrets or `MPESA_ENV=simulate`.

4. **Start it:**
   ```bash
   docker compose up -d --build
   docker compose ps
   ```

5. **HTTPS with Caddy.** Pick one:
   - **You already run Caddy for Afrivance (in Docker):** connect it to this app's network and add the
     three site blocks from `deploy/Caddyfile` (with your real domains) to your existing Caddyfile:
     ```bash
     docker network connect laundry_web <your-caddy-container-name>
     docker exec <your-caddy-container-name> caddy reload --config /etc/caddy/Caddyfile
     ```
     To make the network survive a re-create, add `laundry_web` as an external network to that Caddy service
     in the Afrivance compose file.
   - **No Caddy on this server yet:** `docker compose --profile caddy up -d` runs one here on ports 80/443.

6. **Create your admin account:**
   ```bash
   docker compose exec api python -m app.cli create-admin --name "Your Name" --phone 07XXXXXXXX
   ```
   Then sign in at `https://laundry-admin.afrivance.ai`, add riders under **Riders**, and check **Prices**.

7. **Backups:** add the nightly backup to crontab, and copy `backups/` off the server regularly:
   ```bash
   crontab -e
   15 2 * * * cd ~/laundry-on-wheels && bash scripts/backup.sh >> backups/backup.log 2>&1
   ```

Updating later: pull or rsync the new code, then `bash scripts/deploy.sh`.

## M-Pesa

1. Get a Lipa na M-Pesa **Till** (Buy Goods) or **Paybill** with **M-Pesa Express (STK push)** enabled.
2. On the Daraja portal (developer.safaricom.co.ke) create an app; put its consumer key and secret in `.env`.
3. Test with `MPESA_ENV=sandbox` (shortcode `174379` and the sandbox passkey from Daraja).
4. Apply to go live. Safaricom gives you the production shortcode and passkey. Set `MPESA_ENV=production`,
   `MPESA_TYPE=till` (or `paybill`), `MPESA_SHORTCODE`, `MPESA_TILL` and `MPESA_PASSKEY`.

The callback URL is set automatically: `https://<API_DOMAIN>/api/payments/mpesa/callback/<MPESA_CALLBACK_TOKEN>`.
A payment only counts when the callback matches a request the app started, for at least the billed amount.
If a callback is lost, the app asks Safaricom for the result after 20 seconds. If a customer pays the till
directly, use **Mark paid** on the order in the dashboard.

## AI insights

Set `ANTHROPIC_API_KEY` in `.env` for AI-written insights and answers. The dashboard sends **totals only**
(orders and revenue by week, county, area, service and weekday, repeat-customer counts): never names,
phone numbers, addresses or GPS pins, in line with Kenya's Data Protection Act. Each admin is limited to
30 AI requests an hour. Without a key, the dashboard shows automatic rule-based summaries.

## Running it on your laptop

```bash
# backend (SQLite by default; set DATABASE_URL for Postgres)
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
ADMIN_PASSWORD=admin-pass-123 python -m app.cli create-admin --name Owner --phone 0700000001
python -m app.cli demo-data        # optional: 4 weeks of sample orders for the dashboard
uvicorn app.main:app --reload      # http://localhost:8000/docs
# app and admin (in two more terminals)
cd app && npm install && npm run dev        # http://localhost:5173
cd admin && npm install && npm run dev      # http://localhost:5174
```
Locally M-Pesa runs in `simulate` mode: payments confirm by themselves after a few seconds.

Tests: `cd backend && pip install pytest && python -m pytest tests` (add `TEST_DATABASE_URL=postgresql://...`
to run them against Postgres).

## Service areas and pickup days

| Zone | Areas | Pickup days |
|---|---|---|
| A | Kilimani, Kileleshwa, Lavington, Westlands (Nairobi) | Mon, Wed, Fri |
| B | Roysambu, Kasarani (Nairobi); Ruiru, Kahawa Wendani (Kiambu) | Tue, Thu, Sat |
| C | Ruaka, Kiambu Town (Kiambu) | Tue, Fri |
| D | South B, Langata, Karen, Embakasi (Nairobi) | Mon, Thu |
| E | Kikuyu, Juja, Thika, Limuru (Kiambu) | Wed, Sat |

Change areas in `backend/app/geo.py` (new ones are added on the next start). Each time slot takes up to
`SLOT_CAPACITY` pickups per zone (default 12).

## Known limits

- Phone + password sign-in. SMS one-time codes (Africa's Talking) are not added yet.
- Push notifications are not added; customers see updates when they open the app (it refreshes every 30 s).
- The database tables are created on start-up. Add Alembic migrations before changing columns on live data.
- The login throttle and AI limit are per API process; keep one worker or move them to Redis if you scale out.
# laundry-on-wheels
