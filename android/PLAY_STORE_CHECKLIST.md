# Publishing SkillSwap Android App (APK & Google Play Store)

Everything in `e:\skill swap\android` is now configured for **release builds** (adaptive launcher icon, HTTPS-only release network config, debug HTTP config for local testing, and a live Privacy Policy page at `/privacy`).

## Step 1: Deploy the Backend for a Live `https://` URL
1. Push `e:\skill swap` to GitHub (`.gitignore` already excludes `venv/`, `skillswap.db`, keystores, and build files).
2. On **https://render.com**, click **New → Blueprint** (it detects `render.yaml` automatically!) or **New → Web Service** with:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
   - **Env Vars:** `FLASK_DEBUG=false`, `SECRET_KEY=<generated random secret>`
3. Copy your live HTTPS URL (for example: `https://skillswap-api.onrender.com/`).
4. Your live **Privacy Policy URL** for Google Play Console is automatically:
   `https://skillswap-api.onrender.com/privacy`

> **Tip:** Before opening to real users, update the contact email inside `backend/templates/privacy.html` and consider attaching a Persistent Disk on Render (or switching to PostgreSQL) so user data persists across redeploys.

## Step 2: Open in Android Studio
1. Install **Android Studio** (https://developer.android.com/studio).
2. Click **Open** → select `e:\skill swap\android`.
3. Wait for Gradle Sync to finish.
4. Set your live HTTPS URL in `android/app/build.gradle.kts` under `releaseUrl`:
   ```kotlin
   val releaseUrl = (project.findProperty("API_URL") as String?)
       ?: "https://YOUR-LIVE-BACKEND.onrender.com/"
   ```

## Step 3A: Fast Share with College Friends (`.apk`)
1. In Android Studio: **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
2. Find the APK in `android\app\build\outputs\apk\debug\app-debug.apk` (or generate a signed release APK).
3. Share via WhatsApp / Google Drive — friends enable *"Install unknown apps"* and install it.

## Step 3B: Publish to Google Play Store (`.aab`)
1. Create a **Google Play Console** account (one-time $25 fee): https://play.google.com/console
2. In Android Studio: **Build → Generate Signed App Bundle / APK → Android App Bundle (.aab)**.
   - Click **Create new...** to create your upload keystore (`.jks`) and **back it up safely** — you need it for every future update!
   - Select the `release` build variant (uses HTTPS-only network security automatically).
3. In Google Play Console → **Create App**:
   - **App Name:** SkillSwap
   - **Store Listing:** Add 512×512 PNG icon, 1024×500 feature graphic, and at least 2 phone screenshots.
   - **App Content → Privacy Policy:** Paste `https://YOUR-LIVE-BACKEND.onrender.com/privacy`.
   - **Data Safety:** Declare Name, Email, optional Phone Number (user-controlled sharing), Messages/Files, and App Activity.
   - **Production / Closed Testing:** Upload your signed `app-release.aab` and submit for review!
   - *(Note: New personal Play Console accounts require a 14-day closed test with 12+ opted-in testers before production access.)*
