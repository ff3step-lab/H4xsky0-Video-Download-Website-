# H4xsky0 Video Downloader

A simple responsive website for downloading direct video-file URLs.

## Files
- `index.html` — page structure
- `style.css` — responsive design and light/dark theme
- `app.js` — URL validation, browser download request, and local download history

## Run
Open `index.html` in a modern browser, or upload all three files to a static web host using HTTPS.

## Supported input
Direct `http://` or `https://` video-file URLs that the remote server permits the browser to access.

## Important browser limitation
A website cannot directly invoke Android's native `DownloadManager` API. This website asks the browser to download the URL using a normal download link. The browser or WebView decides how to handle it. Some servers ignore the `download` attribute or open the video instead; this is controlled by the remote server's headers and browser behavior.

For a true Android APK with native `DownloadManager`, create a small Android WebView wrapper and handle download requests in Kotlin/Java. The wrapper must request the appropriate download permissions and use Android's DownloadManager. This ZIP is the website version, not an APK.

## Privacy
The site does not upload URLs to a backend. Recent URLs are stored in the browser's localStorage on that device. Clearing browser site data removes the history.

## Responsible use
Download only content you own or have permission to save. This tool does not bypass DRM, login restrictions, or platform protections.
