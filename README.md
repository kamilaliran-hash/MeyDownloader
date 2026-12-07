# MeyDownloader

**Owner / Developer:** Kamil  ·  © 2026 Kamil. All rights reserved.

Download video as **MP4** at any available resolution, or audio as **MP3** at 128, 192 or 320 kbps, from:

**YouTube · Facebook · X/Twitter · Instagram · TikTok · Reddit · Vimeo · Threads · Dailymotion · SoundCloud · Twitch · Bilibili · Pinterest · LinkedIn**, plus 1000+ other sites supported by yt-dlp.

One Kivy codebase runs on Windows and Android.

## Features
- Paste a link and the app shows which site it's from (e.g. "Detected: Instagram")
- Lists the real resolutions each video has, with estimated file sizes, plus a "Best available" option
- Audio-only links such as SoundCloud switch to MP3 automatically
- **Private or login-only posts:**
  - Windows: under "Login cookies", pick the browser you're logged in with. Firefox is the most reliable, because Chrome and Edge lock their cookies while they're running.
  - Both platforms: put an exported `cookies.txt` (Netscape format) in `%USERPROFILE%\MeyDownloader\` on Windows, or in `Download/MeyDownloader/` on Android
- **Android:** use the Share button in YouTube, Facebook, X, Instagram or TikTok, choose MeyDownloader, and the link is fetched automatically

## Browser grabber (for sites that aren't directly supported)
1. Tap **Browser grabber**. In the menu, paste the page link (**Paste** button), or leave it empty to search on Google.
2. Choose **Normal browsing** (uses your Log in, for private or friends-only videos) or **Private browsing** (no login, no cookies, nothing saved; your saved logins aren't used for that download either).
3. The page opens inside the app with an **address bar**. Paste another link or type a search, then tap **Go**. **Press play on the video** and wait a few seconds.
4. Android: tap **Use videos (N)**. Windows: click the purple button, or just close the window.
5. Pick a result. **HLS/DASH streams** usually give the best quality. "Embedded player" entries run through the normal Fetch.
6. Choose MP4 or MP3 and download as usual.

The grabber shares your in-app login, so pages you're logged in to stay logged in. Copy-protected (DRM) services such as Netflix, Disney+, Prime Video and Spotify can't be grabbed.

## Download engine updates (no rebuild needed)
Sites like Facebook change their pages often. MeyDownloader checks for a new yt-dlp once a day and downloads it into its own storage. The update takes effect the next time you open the app.
- To update by hand: **About → Update download engine**, then restart the app.
- If an update misbehaves: **About → Reset** goes back to the version built into the app.

## Facebook tips
- If a link fails, the app automatically retries other forms of the same link (reel, watch and mobile versions).
- Private, group or friends-only videos need you to be logged in.
  - **Android:** tap **Log in**, choose Facebook (or Instagram, X or TikTok), sign in, then tap **Done** at the top. **Log out** removes the saved logins. **Import file** still accepts a cookies.txt file.
  - **Windows:** click **Log in** and choose a site. A small login window opens (it uses Microsoft Edge WebView2, which is built into Windows 10 and 11). Sign in, and the window closes by itself and saves the login. You can also pick a browser under "Or use cookies from browser".

## Get the builds (GitHub Actions)
1. Push this folder to the `main` branch of a GitHub repo.
2. Open the **Actions** tab and wait for "Build MeyDownloader" to finish.
3. Download the artifacts:
   - `windows`: `MeyDownloader.exe` (portable, single file) and `MeyDownloader-Setup.exe` (installer, recommended because it starts faster)
   - `android`: `meydownloader-1.6.0-arm64-v8a-debug.apk`
4. To publish a GitHub Release, run `git tag v1.6.0 && git push --tags`.

## Build locally
- **Windows:** install Python 3.11 (64-bit) and Inno Setup 6, then run `windows\build_windows.bat`.
- **Android (Linux/WSL):** see the `android` job in `.github/workflows/build.yml`, then run `buildozer android debug`.

## App size
- **Slim ffmpeg** (`tools/build_ffmpeg_slim.sh`): the app only converts audio to MP3 and copies video streams into MP4 (it never re-encodes video). So ffmpeg is built with just those parts, making it about 3–6 MB instead of about 80–130 MB, with the same speed.
- **The installer uses folder mode**, so the app no longer unpacks itself to a temp folder on every launch. Startup is faster than with the single-file exe.
- **Unused Python and Kivy modules are excluded**, and the installer uses maximum LZMA compression.
- **No UPX packing.** It saves little and often triggers antivirus false alarms.
- If a site ever fails because a codec is missing, rerun the workflow from the Actions tab with **ffmpeg = full**.

## Logo
The `assets/` folder holds `icon.png` (1024 px), `icon512.png`, `icon.ico` and `presplash.png`.

## Android troubleshooting
- If something goes wrong at start-up, the app now shows the error on screen with a **Copy error** button instead of closing.
- Files are prepared in the app's private storage, then saved to **Download/MeyDownloader** through Android's MediaStore. That needs no storage permission on Android 10 and newer.
- Logs and `cookies.txt` live in `Android/data/com.meydownloader.meydownloader/files/`.

## Notes
- Sites change often. Rebuild every so often to pick up the latest yt-dlp.
- Instagram photo-only posts aren't supported (yt-dlp downloads video and audio only).
- The APK is debug-signed, so allow "Install unknown apps" to sideload it.
- Only download content you own or have permission to download.
