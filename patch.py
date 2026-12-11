import sys
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    if n != 1:
        print("FAIL", path, "matches:", n); sys.exit(1)
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print("ok", path)

# 1. Always take the best YouTube match instead of stopping at "Unmatched"
sub("data/download/src/main/kotlin/com/stash/data/download/DownloadManager.kt",
"""        Log.w(TAG, "resolveUrl: all strategies failed for '${track.artist} - ${track.title}'")
        return ResolveResult(url = null, rejectedVideoId = bestRejectedVideoId)""",
"""        // Personal build: no questions. The closest candidate is taken instead of parking the
        // song in Failed Matches, unless the player already showed that video to be wrong.
        val closestUrl = bestRejectedVideoId
            ?.takeIf { it !in playerRejected }
            ?.let { YouTubeVideoId.watchUrl(it) }
        if (closestUrl != null) {
            Log.w(TAG, "resolveUrl: no verified match for '${track.artist} - ${track.title}', taking the closest: $closestUrl")
            return ResolveResult(url = closestUrl)
        }
        Log.w(TAG, "resolveUrl: all strategies failed for '${track.artist} - ${track.title}'")
        return ResolveResult(url = null, rejectedVideoId = bestRejectedVideoId)""")

# 2. Download mode is fixed to Opus (YouTube only: no relays, no daily allowance)
sub("data/download/src/main/kotlin/com/stash/data/download/lossless/LosslessSourcePreferences.kt",
"""    val downloadMode: Flow<DownloadMode> = context.losslessDataStore.data.map { prefs ->
        DownloadMode.fromName(prefs[downloadModeKey]) ?: legacyDownloadMode(prefs)
    }.distinctUntilChanged().catch { emit(DownloadMode.LOSSLESS) }""",
"""    // Personal build: the mode is fixed. Opus is YouTube only, so a download never touches the
    // lossless relays or their daily allowance and never waits for them.
    val downloadMode: Flow<DownloadMode> = context.losslessDataStore.data.map { _ ->
        DownloadMode.OPUS
    }.distinctUntilChanged().catch { emit(DownloadMode.OPUS) }""")

# 3. Download network mode fixed to any network
sub("core/data/src/main/kotlin/com/stash/core/data/prefs/DownloadNetworkPreference.kt",
"""    val mode: Flow<DownloadNetworkMode> = context.downloadNetworkDataStore.data.map { prefs ->
        val name = prefs[modeKey]
        name?.let { runCatching { DownloadNetworkMode.valueOf(it) }.getOrNull() }
            ?: DownloadNetworkMode.WIFI_AND_CHARGING
    }""",
"""    val mode: Flow<DownloadNetworkMode> = context.downloadNetworkDataStore.data.map { _ ->
        // Personal build: any network, never Wi-Fi or charging only.
        DownloadNetworkMode.ANY_NETWORK
    }""")

# 4. Shared constraints: a connection and nothing else
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun constraintsFor(mode: DownloadNetworkMode): Constraints = Constraints.Builder().apply {
    setRequiresBatteryNotLow(true)
    when (mode) {
        DownloadNetworkMode.WIFI_AND_CHARGING -> {
            setRequiredNetworkType(NetworkType.UNMETERED)
            setRequiresCharging(true)
        }
        DownloadNetworkMode.WIFI_ANY -> {
            setRequiredNetworkType(NetworkType.UNMETERED)
        }
        DownloadNetworkMode.ANY_NETWORK -> {
            setRequiredNetworkType(NetworkType.CONNECTED)
        }
    }
}.build()""",
"""@Suppress("UNUSED_PARAMETER")
fun constraintsFor(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    // Personal build: any connection (Wi-Fi or mobile data), no charging, no battery rule.
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun backgroundConstraintsFor(mode: DownloadNetworkMode, dataSaverOn: Boolean): Constraints =
    constraintsFor(if (dataSaverOn && mode == DownloadNetworkMode.ANY_NETWORK) DownloadNetworkMode.WIFI_ANY else mode)""",
"""@Suppress("UNUSED_PARAMETER")
fun backgroundConstraintsFor(mode: DownloadNetworkMode, dataSaverOn: Boolean): Constraints =
    constraintsFor(DownloadNetworkMode.ANY_NETWORK)""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun constraintsForManualTrigger(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    .setRequiresBatteryNotLow(true)
    .setRequiredNetworkType(NetworkType.CONNECTED)""",
"""fun constraintsForManualTrigger(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)""")

# 5. Wi-Fi only is always off
p="core/data/src/main/kotlin/com/stash/core/data/sync/SyncPreferencesManager.kt"
sub(p, "wifiOnly = prefs[Keys.WIFI_ONLY] ?: true,", "wifiOnly = false, // personal build: any network, always")
sub(p, "    val wifiOnly: Boolean = true,", "    val wifiOnly: Boolean = false,")

# 6. No battery rule on automatic downloads / sync
sub("core/data/src/main/kotlin/com/stash/core/data/sync/DownloadQueueResumer.kt",
"""            if (syncPreferencesManager.preferences.first().wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
        )
        .setRequiresBatteryNotLow(true)
        .build()""",
"""            if (syncPreferencesManager.preferences.first().wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
        )
        .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/repository/MusicRepositoryImpl.kt",
"""                .setRequiredNetworkType(network)
                .setRequiresBatteryNotLow(true)
                .build()""",
"""                .setRequiredNetworkType(network)
                .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/SyncScheduler.kt",
"""                if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
            )
            .setRequiresBatteryNotLow(true)
            .build()
        enqueueChain(initialDelayMs = 0, constraints = constraints, trigger = SyncTrigger.SCHEDULED)""",
"""                if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
            )
            .build()
        enqueueChain(initialDelayMs = 0, constraints = constraints, trigger = SyncTrigger.SCHEDULED)""")

# 7. Build a release APK that installs without the owner's key, next to the official app
sub("app/build.gradle.kts",
"""            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }""",
"""            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            } else {
                // Personal build: signed with the repo's debug key, installed beside the official app.
                signingConfig = signingConfigs.getByName("debug")
                applicationIdSuffix = ".mine"
            }""")

# ====================================================================================
# PHASE 1: Reda (name, wordmark, icon), copy Spotify link, owner links and donations off
# ====================================================================================
import glob, os, re

# 8. Rename every visible "Stash" to "Reda" in all string resources (links are left alone)
changed = 0
for p in glob.glob('**/src/*/res/values*/*.xml', recursive=True):
    if not os.path.basename(p).startswith('strings'):
        continue
    src = open(p, encoding='utf-8').read()
    out = []
    for line in src.split('\n'):
        if re.search(r'https?://|stashfm|github|rawnald|workers\.dev|com\.stash', line):
            out.append(line)
        else:
            out.append(re.sub(r'\bSTASH\b', 'REDA', re.sub(r'\bStash\b', 'Reda', line)))
    new_src = '\n'.join(out)
    if new_src != src:
        open(p, 'w', encoding='utf-8').write(new_src)
        changed += 1
print("renamed strings in", changed, "files")

# 9. The two hard-coded names in Kotlin
sub("feature/listening/src/main/kotlin/com/stash/feature/listening/recap/RecapVoice.kt",
    'if (lastFm) "Stash \u00b7 Last.fm \u00b7 $longName" else "Stash \u00b7 $longName"',
    'if (lastFm) "Reda \u00b7 Last.fm \u00b7 $longName" else "Reda \u00b7 $longName"')
sub("feature/library/src/main/kotlin/com/stash/feature/library/LibraryScreen.kt",
    'add("Stash" to LikedFilter.STASH)', 'add("Reda" to LikedFilter.STASH)')

# 10. Copy the Spotify link straight to the clipboard (no share page)
p = "core/ui/src/main/kotlin/com/stash/core/ui/components/ShareTrackSheet.kt"
s = open(p, encoding='utf-8').read()
a = s.index("@OptIn(ExperimentalMaterial3Api::class)\n@Composable\nfun ShareTrackSheet(")
b = s.index("/** [busy]: the row is making its link")
fn = """@Composable
fun ShareTrackSheet(
    track: Track,
    onDismiss: () -> Unit,
) {
    val context = LocalContext.current
    val spotifyUrl = spotifyShareUrl(track.spotifyUri)
    androidx.compose.runtime.LaunchedEffect(track) {
        val text = spotifyUrl ?: "${track.artist} - ${track.title}"
        val clipboard = context.getSystemService(android.content.Context.CLIPBOARD_SERVICE)
            as android.content.ClipboardManager
        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Spotify link", text))
        android.widget.Toast.makeText(
            context,
            if (spotifyUrl != null) "Spotify link copied" else "Song name copied",
            android.widget.Toast.LENGTH_SHORT,
        ).show()
        onDismiss()
    }
}

"""
open(p, 'w', encoding='utf-8').write(s[:a] + fn + s[b:])
print("ok", p)

# 11. Owner links, donations and supporter strip off (hidden, nothing else touched)
HOME = "feature/home/src/main/kotlin/com/stash/feature/home/HomeScreen.kt"
sub(HOME, "        item {\n            val tipJar = uiState.tipJar", "        if (false) item {\n            val tipJar = uiState.tipJar")
sub(HOME, "                androidx.compose.material3.IconButton(\n                    onClick = { socialUriHandler.openUri(STASH_DISCORD_URL) },",
          "                if (false) androidx.compose.material3.IconButton(\n                    onClick = { socialUriHandler.openUri(STASH_DISCORD_URL) },")
sub(HOME, "                var showHelpMenu by remember { mutableStateOf(false) }\n                Box {",
          "                var showHelpMenu by remember { mutableStateOf(false) }\n                if (false) Box {")
sub("feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsHubScreen.kt",
    "        SupportBanner(state = support, onOpenUrl = onOpenUrl)",
    "        if (false) SupportBanner(state = support, onOpenUrl = onOpenUrl)")

# 12. New wordmark: REDA in the app's own Space Grotesk Bold, one ink, same size and place
open("core/ui/src/main/res/drawable/wordmark_stash.xml", "w", encoding="utf-8").write(
"""<?xml version="1.0" encoding="utf-8"?>
<!-- The Reda wordmark: one ink, tinted at draw time by HomeScreen. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="445dp"
    android:height="201dp"
    android:viewportWidth="2816"
    android:viewportHeight="1273">
    <group android:translateX="60" android:translateY="286">
        <path
            android:fillColor="#FFFFFFFF"
            android:pathData="M66 700V0H370Q436 0 485 23Q534 46 561 88Q588 130 588 187V199Q588 262 558 301Q528 340 484 358V376Q524 378 546 404Q568 429 568 471V700H436V490Q436 466 424 451Q411 436 382 436H198V700ZM198 316H356Q403 316 430 290Q456 265 456 223V213Q456 171 430 146Q404 120 356 120H198ZM768 700V0H1218V120H900V287H1190V407H900V580H1224V700ZM1372 700V584H1464V116H1372V0H1660Q1801 0 1874 72Q1948 143 1948 284V416Q1948 557 1874 628Q1801 700 1660 700ZM1596 580H1662Q1742 580 1779 538Q1816 496 1816 420V280Q1816 203 1779 162Q1742 120 1662 120H1596ZM2080 700 2264 0H2494L2678 700H2542L2504 546H2254L2216 700ZM2285 424H2473L2388 83H2370Z" />
    </group>
</vector>
""")
print("ok wordmark")

# 13. Launcher icon: the picture, cut to a full-size circle, never shrunk
icon = os.environ.get("REDA_ICON", "mine/icon.jpg")
if os.path.exists(icon):
    from PIL import Image, ImageDraw
    im = Image.open(icon).convert("RGBA")
    w, h = im.size
    d = min(w, h)
    left, top = (w - d) // 2, (h - d) // 2
    sq = im.crop((left, top, left + d, top + d))
    mask = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    sq.putalpha(mask.resize((d, d), Image.LANCZOS))
    res = "app/src/main/res"
    for k, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
        ic = sq.resize((px, px), Image.LANCZOS)
        ic.save(f"{res}/mipmap-{k}/ic_launcher.png")
        ic.save(f"{res}/mipmap-{k}/ic_launcher_round.png")
    fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    c = sq.resize((288, 288), Image.LANCZOS)
    fg.paste(c, (72, 72), c)
    fg.save(f"{res}/drawable/ic_launcher_foreground.png")
    print("ok icon", icon, (w, h), "->", d)
else:
    print("WARNING: icon not found at", icon, "- default icon kept")

# ====================================================================================
# PHASE 2: no in-app downloading, no streaming engine, no links to services except Spotify
# ====================================================================================

# 14. Streaming engine off (compile-time switch): songs play from files only
sub("core/common/src/main/kotlin/com/stash/core/common/constants/StashConstants.kt",
    "const val STREAMING_ENGINE_ENABLED = true", "const val STREAMING_ENGINE_ENABLED = false")
sub("app/build.gradle.kts",
    'buildConfigField("Boolean", "STREAMING_ENGINE_ENABLED", "true")',
    'buildConfigField("Boolean", "STREAMING_ENGINE_ENABLED", "false")')

# 15. Background jobs that download, check for the owner's updates or fetch supporters do nothing
W = "core/data/src/main/kotlin/com/stash/core/data/sync/workers/"
sub(W + "TrackDownloadWorker.kt",
    "    override suspend fun doWork(): Result {\n        // Single-track retry path (Task 9).",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no in-app downloading\n        // Single-track retry path (Task 9).")
sub(W + "DiscoveryDownloadWorker.kt",
    "    override suspend fun doWork(): Result {\n        // Paused by the user:",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no in-app downloading\n        // Paused by the user:")
sub(W + "UpdateCheckWorker.kt",
    "    override suspend fun doWork(): Result {\n        val manual = inputData.getBoolean(KEY_MANUAL, false)",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no update check against the original project\n        val manual = inputData.getBoolean(KEY_MANUAL, false)")
sub("data/download/src/main/kotlin/com/stash/data/download/ytdlp/YtDlpUpdateWorker.kt",
    "    override suspend fun doWork(): Result {\n        ytDlpManager.initialize()",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no downloader to update\n        ytDlpManager.initialize()")
sub("core/data/src/main/kotlin/com/stash/core/data/tipjar/TipJarRepository.kt",
    "    suspend fun refresh(): Boolean = withContext(Dispatchers.IO) {\n        // No supporters host configured",
    "    suspend fun refresh(): Boolean = withContext(Dispatchers.IO) {\n        return@withContext false // Reda: no supporters feed\n        // No supporters host configured")

# 16. Sync tab: no failed-downloads or downloads rows
SY = "feature/sync/src/main/kotlin/com/stash/feature/sync/SyncScreen.kt"
sub(SY, "                if (failedDownloadsCount > 0) {\n                    item(key = \"failed_downloads\") {",
        "                if (false && failedDownloadsCount > 0) {\n                    item(key = \"failed_downloads\") {")

# 17. Accounts page: Spotify only (the other cards are hidden, nothing else touched)
AC = "feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsAccountsScreen.kt"
sub(AC, "        com.stash.feature.settings.components.SoundCloudAccountCard()",
        "        if (false) com.stash.feature.settings.components.SoundCloudAccountCard()")
sub(AC, "        AccountConnectionCard(\n            serviceName = \"YouTube Music\",",
        "        if (false) AccountConnectionCard(\n            serviceName = \"YouTube Music\",")
sub(AC, "        AccountConnectionCard(\n            serviceName = \"Discord\",",
        "        if (false) AccountConnectionCard(\n            serviceName = \"Discord\",")
sub(AC, "        LastFmAccountCard(\n            state = uiState.lastFmState,",
        "        if (false) LastFmAccountCard(\n            state = uiState.lastFmState,")
sub(AC, "        ListenBrainzAccountCard(\n            state = listenBrainzState,",
        "        if (false) ListenBrainzAccountCard(\n            state = listenBrainzState,")
sub(AC, "        Column(\n            modifier = Modifier.bringIntoViewRequester(cloudSection),",
        "        if (false) Column(\n            modifier = Modifier.bringIntoViewRequester(cloudSection),")

# 18. Settings hub: no Audio quality (downloads), no Add-ons (lossless sources), no Your Stash web account
HUB = "feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsHubScreen.kt"
sub(HUB, """                {
                    SettingsNavRow(
                        title = stringResource(R.string.settings_audio_quality_title),
                        subtitle = summaries.audioQuality,
                        leadingIcon = Icons.Rounded.GraphicEq,
                        onClick = onOpenAudioQuality,
                    )
                },
                {
                    // What is on, in the order it is asked: "Tidal, Hi-Fi Relay".
                    val names = addonRows.map { it.title() }
                    SettingsNavRow(
                        title = stringResource(R.string.settings_addons_title),
                        subtitle = if (names.isEmpty()) stringResource(R.string.settings_addons_hub_empty) else names.joinToString(", "),
                        leadingIcon = Icons.Rounded.Extension,
                        onClick = onOpenAddons,
                    )
                },
""", "")
sub(HUB, "            YourStashTopRow(accountVm, onOpenYourStash)", "            // Reda: no web account row")

# ====================================================================================
# PHASE 3: download site inside the app, saves into the user's folder; folder songs play
# ====================================================================================
import base64

# 19. New code: all of it in one package, next to the folder scanner it builds on
REDA_DIR = "feature/library/src/main/kotlin/com/stash/feature/library/reda/"
os.makedirs(REDA_DIR, exist_ok=True)
for fname, blob in {'LocalFileLinker.kt': 'cGFja2FnZSBjb20uc3Rhc2guZmVhdHVyZS5saWJyYXJ5LnJlZGEKCmltcG9ydCBjb20uc3Rhc2guY29yZS5jb21tb24uVHJhY2tDYW5vbmljYWwKaW1wb3J0IGNvbS5zdGFzaC5jb3JlLmRhdGEuZGIuZGFvLlNjYW5uZWRTb25nRGFvCmltcG9ydCBjb20uc3Rhc2guY29yZS5kYXRhLmRiLmRhby5UcmFja0RhbwppbXBvcnQgamF2YXguaW5qZWN0LkluamVjdAppbXBvcnQgamF2YXguaW5qZWN0LlNpbmdsZXRvbgppbXBvcnQga290bGlueC5jb3JvdXRpbmVzLmZsb3cuZmlyc3QKCi8qKgogKiBSZWRhOiBhIHNvbmcgZmlsZSBpbiB0aGUgdXNlcidzIGZvbGRlciBiZWNvbWVzIHRoZSBmaWxlIG9mIHRoZSBzeW5jZWQgU3BvdGlmeSBzb25nIHRoYXQgaGFzIHRoZQogKiBzYW1lIHdvcmRzLCBzbyB0aGF0IHNvbmcgcGxheXMgZnJvbSB0aGUgZmlsZSBpbiBldmVyeSBwbGF5bGlzdCBhbmQgaW4gdGhlIGxpYnJhcnkuCiAqCiAqIE1hdGNoaW5nIGdvZXMgZnJvbSBzdHJpY3QgdG8gbG9vc2U6IHRpdGxlIGFuZCBhcnRpc3QgZXhhY3RseSwgdGhlbiB0aGUgYXJ0aXN0IGluc2lkZSB0aGUgc3luY2VkCiAqIGFydGlzdCB0ZXh0LCB0aGVuIHRoZSB0aXRsZSBhbG9uZSB3aGVuIG9ubHkgb25lIHN5bmNlZCBzb25nIHdpdGhvdXQgYSBmaWxlIGNhcnJpZXMgaXQuCiAqLwpAU2luZ2xldG9uCmNsYXNzIExvY2FsRmlsZUxpbmtlciBASW5qZWN0IGNvbnN0cnVjdG9yKAogICAgcHJpdmF0ZSB2YWwgc2Nhbm5lZDogU2Nhbm5lZFNvbmdEYW8sCiAgICBwcml2YXRlIHZhbCB0cmFja3M6IFRyYWNrRGFvLAopIHsKCiAgICAvKiogTGlua3MgZXZlcnkgc2Nhbm5lZCBmaWxlIHRoYXQgbWF0Y2hlcyBhIHN5bmNlZCBzb25nIHdpdGhvdXQgYSBmaWxlLiBSZXR1cm5zIGhvdyBtYW55IGl0IGxpbmtlZC4gKi8KICAgIHN1c3BlbmQgZnVuIGxpbmtBbGwoKTogSW50IHsKICAgICAgICB2YXIgbGlua2VkID0gMAogICAgICAgIGZvciAoc29uZyBpbiBzY2FubmVkLm9ic2VydmVTb25ncygpLmZpcnN0KCkpIHsKICAgICAgICAgICAgdmFsIHRpdGxlID0gVHJhY2tDYW5vbmljYWwudGl0bGUoc29uZy50aXRsZSkKICAgICAgICAgICAgaWYgKHRpdGxlLmlzQmxhbmsoKSkgY29udGludWUKICAgICAgICAgICAgdmFsIGFydGlzdCA9IFRyYWNrQ2Fub25pY2FsLmFydGlzdChzb25nLmFydGlzdCkKICAgICAgICAgICAgdmFsIGlkID0gcGljayh0aXRsZSwgYXJ0aXN0KSA/OiBjb250aW51ZQogICAgICAgICAgICBpZiAodHJhY2tzLm1hcmtBc0Rvd25sb2FkZWQoaWQsIHNvbmcudXJpLCBzb25nLmZpbGVTaXplQnl0ZXMpID4gMCkgbGlua2VkKysKICAgICAgICB9CiAgICAgICAgcmV0dXJuIGxpbmtlZAogICAgfQoKICAgIHByaXZhdGUgc3VzcGVuZCBmdW4gcGljayh0aXRsZTogU3RyaW5nLCBhcnRpc3Q6IFN0cmluZyk6IExvbmc/IHsKICAgICAgICBpZiAoYXJ0aXN0LmlzTm90QmxhbmsoKSkgewogICAgICAgICAgICB0cmFja3MucmVkYUlkc0J5SWRlbnRpdHkodGl0bGUsIGFydGlzdCkuZmlyc3RPck51bGwoKT8ubGV0IHsgcmV0dXJuIGl0IH0KICAgICAgICAgICAgdHJhY2tzLnJlZGFJZHNCeUFydGlzdFBhcnQodGl0bGUsIGFydGlzdCkuZmlyc3RPck51bGwoKT8ubGV0IHsgcmV0dXJuIGl0IH0KICAgICAgICB9CiAgICAgICAgcmV0dXJuIHRyYWNrcy5yZWRhSWRzQnlUaXRsZSh0aXRsZSkuc2luZ2xlT3JOdWxsKCkKICAgIH0KfQo=', 'RedaDownloadScreen.kt': 'cGFja2FnZSBjb20uc3Rhc2guZmVhdHVyZS5saWJyYXJ5LnJlZGEKCmltcG9ydCBhbmRyb2lkLmFubm90YXRpb24uU3VwcHJlc3NMaW50CmltcG9ydCBhbmRyb2lkLmNvbnRlbnQuQ29udGV4dAppbXBvcnQgYW5kcm9pZC5uZXQuVXJpCmltcG9ydCBhbmRyb2lkLndlYmtpdC5Db29raWVNYW5hZ2VyCmltcG9ydCBhbmRyb2lkLndlYmtpdC5KYXZhc2NyaXB0SW50ZXJmYWNlCmltcG9ydCBhbmRyb2lkLndlYmtpdC5VUkxVdGlsCmltcG9ydCBhbmRyb2lkLndlYmtpdC5XZWJSZXNvdXJjZVJlcXVlc3QKaW1wb3J0IGFuZHJvaWQud2Via2l0LldlYlZpZXcKaW1wb3J0IGFuZHJvaWQud2Via2l0LldlYlZpZXdDbGllbnQKaW1wb3J0IGFuZHJvaWR4LmFjdGl2aXR5LmNvbXBvc2UuQmFja0hhbmRsZXIKaW1wb3J0IGFuZHJvaWR4LmFjdGl2aXR5LmNvbXBvc2UucmVtZW1iZXJMYXVuY2hlckZvckFjdGl2aXR5UmVzdWx0CmltcG9ydCBhbmRyb2lkeC5hY3Rpdml0eS5yZXN1bHQuY29udHJhY3QuQWN0aXZpdHlSZXN1bHRDb250cmFjdHMKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UuZm91bmRhdGlvbi5sYXlvdXQuQXJyYW5nZW1lbnQKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UuZm91bmRhdGlvbi5sYXlvdXQuQ29sdW1uCmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLmZvdW5kYXRpb24ubGF5b3V0LlJvdwppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5mb3VuZGF0aW9uLmxheW91dC5maWxsTWF4U2l6ZQppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5mb3VuZGF0aW9uLmxheW91dC5maWxsTWF4V2lkdGgKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UuZm91bmRhdGlvbi5sYXlvdXQucGFkZGluZwppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5mb3VuZGF0aW9uLmxheW91dC5zdGF0dXNCYXJzUGFkZGluZwppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbC5pY29ucy5JY29ucwppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbC5pY29ucy5hdXRvbWlycm9yZWQuZmlsbGVkLkFycm93QmFjawppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbDMuQWxlcnREaWFsb2cKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UubWF0ZXJpYWwzLkJ1dHRvbgppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbDMuSWNvbgppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbDMuSWNvbkJ1dHRvbgppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbDMuTWF0ZXJpYWxUaGVtZQppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5tYXRlcmlhbDMuT3V0bGluZWRUZXh0RmllbGQKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UubWF0ZXJpYWwzLlRleHQKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UubWF0ZXJpYWwzLlRleHRCdXR0b24KaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UucnVudGltZS5Db21wb3NhYmxlCmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnJ1bnRpbWUuRGlzcG9zYWJsZUVmZmVjdAppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5ydW50aW1lLkxhdW5jaGVkRWZmZWN0CmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnJ1bnRpbWUuZ2V0VmFsdWUKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UucnVudGltZS5tdXRhYmxlU3RhdGVPZgppbXBvcnQgYW5kcm9pZHguY29tcG9zZS5ydW50aW1lLnJlbWVtYmVyCmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnJ1bnRpbWUuc2V0VmFsdWUKaW1wb3J0IGFuZHJvaWR4LmNvbXBvc2UudWkuQWxpZ25tZW50CmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnVpLk1vZGlmaWVyCmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnVpLnBsYXRmb3JtLkxvY2FsQ29udGV4dAppbXBvcnQgYW5kcm9pZHguY29tcG9zZS51aS51bml0LmRwCmltcG9ydCBhbmRyb2lkeC5jb21wb3NlLnVpLnZpZXdpbnRlcm9wLkFuZHJvaWRWaWV3CmltcG9ydCBhbmRyb2lkeC5oaWx0Lm5hdmlnYXRpb24uY29tcG9zZS5oaWx0Vmlld01vZGVsCmltcG9ydCBhbmRyb2lkeC5saWZlY3ljbGUuY29tcG9zZS5jb2xsZWN0QXNTdGF0ZVdpdGhMaWZlY3ljbGUKaW1wb3J0IGNvbS5zdGFzaC5mZWF0dXJlLmxpYnJhcnkuYWxsc29uZ3MuQWxsU29uZ3NWaWV3TW9kZWwKaW1wb3J0IG9yZy5qc29uLkpTT05PYmplY3QKCi8qKiBUaGUgZG93bmxvYWQgc2l0ZSB0aGUgc2NyZWVuIG9wZW5zIGZpcnN0LiBJdCBjYW4gYmUgY2hhbmdlZCBmcm9tIHRoZSBzY3JlZW4gKFNpdGUpLiAqLwpjb25zdCB2YWwgUkVEQV9ERUZBVUxUX1NJVEUgPSAiaHR0cHM6Ly9zcG90aXNhdmVyLm5ldCIKCnByaXZhdGUgY29uc3QgdmFsIFBSRUZTID0gInJlZGFfZG93bmxvYWQiCnByaXZhdGUgY29uc3QgdmFsIEtFWV9TSVRFID0gInNpdGUiCgpwcml2YXRlIGZ1biByZWFkU2l0ZShjb250ZXh0OiBDb250ZXh0KTogU3RyaW5nID0KICAgIGNvbnRleHQuZ2V0U2hhcmVkUHJlZmVyZW5jZXMoUFJFRlMsIENvbnRleHQuTU9ERV9QUklWQVRFKS5nZXRTdHJpbmcoS0VZX1NJVEUsIG51bGwpID86IFJFREFfREVGQVVMVF9TSVRFCgpwcml2YXRlIGZ1biB3cml0ZVNpdGUoY29udGV4dDogQ29udGV4dCwgc2l0ZTogU3RyaW5nKSB7CiAgICBjb250ZXh0LmdldFNoYXJlZFByZWZlcmVuY2VzKFBSRUZTLCBDb250ZXh0Lk1PREVfUFJJVkFURSkuZWRpdCgpLnB1dFN0cmluZyhLRVlfU0lURSwgc2l0ZSkuYXBwbHkoKQp9Cgpwcml2YXRlIGZ1biBob3N0T2YodXJsOiBTdHJpbmcpOiBTdHJpbmcgPSB0cnkgewogICAgVXJpLnBhcnNlKHVybCkuaG9zdC5vckVtcHR5KCkKfSBjYXRjaCAoZTogRXhjZXB0aW9uKSB7CiAgICAiIgp9CgovKiogV2hpY2ggcGFnZSB0aGUgYnJvd3NlciBpcyBvbiwgc28gdGhlIGJyaWRnZSBvbmx5IGFuc3dlcnMgdGhlIHNpdGUgdGhlIHVzZXIgY2hvc2UuICovCmludGVybmFsIGNsYXNzIFBhZ2VIb3N0IHsKICAgIEBWb2xhdGlsZSB2YXIgY3VycmVudDogU3RyaW5nID0gIiIKICAgIEBWb2xhdGlsZSB2YXIgc2l0ZTogU3RyaW5nID0gIiIKICAgIGZ1biB0cnVzdGVkKCk6IEJvb2xlYW4gPSBzaXRlLmlzTm90RW1wdHkoKSAmJiAoY3VycmVudCA9PSBzaXRlIHx8IGN1cnJlbnQuZW5kc1dpdGgoIi4kc2l0ZSIpKQp9CgovKiogV2hhdCB0aGUgcGFnZSdzIHNjcmlwdCBjYWxscyB3aGlsZSBpdCBoYW5kcyBvdmVyIGEgYmxvYiBkb3dubG9hZC4gKi8KaW50ZXJuYWwgY2xhc3MgUmVkYUJyaWRnZShwcml2YXRlIHZhbCB2bTogUmVkYURvd25sb2FkVmlld01vZGVsLCBwcml2YXRlIHZhbCBob3N0OiBQYWdlSG9zdCkgewogICAgQEphdmFzY3JpcHRJbnRlcmZhY2UKICAgIGZ1biBiZWdpbihuYW1lOiBTdHJpbmcpIHsKICAgICAgICBpZiAoaG9zdC50cnVzdGVkKCkpIHZtLmJsb2JCZWdpbihuYW1lKQogICAgfQoKICAgIEBKYXZhc2NyaXB0SW50ZXJmYWNlCiAgICBmdW4gY2h1bmsoZGF0YTogU3RyaW5nKSB7CiAgICAgICAgaWYgKGhvc3QudHJ1c3RlZCgpKSB2bS5ibG9iQ2h1bmsoZGF0YSkKICAgIH0KCiAgICBASmF2YXNjcmlwdEludGVyZmFjZQogICAgZnVuIGVuZCgpIHsKICAgICAgICBpZiAoaG9zdC50cnVzdGVkKCkpIHZtLmJsb2JFbmQoKQogICAgfQoKICAgIEBKYXZhc2NyaXB0SW50ZXJmYWNlCiAgICBmdW4gZmFpbChtZXNzYWdlOiBTdHJpbmcpIHsKICAgICAgICBpZiAoaG9zdC50cnVzdGVkKCkpIHZtLmJsb2JGYWlsKG1lc3NhZ2UpCiAgICB9Cn0KCi8qKiBUaGUgc2NyaXB0IHRoYXQgcmVhZHMgYSBibG9iIGluIHBpZWNlcyAobm8gYmlnIGZpbGUgaW4gbWVtb3J5KSBhbmQgc2VuZHMgaXQgdG8gW1JlZGFCcmlkZ2VdLiAqLwpwcml2YXRlIGZ1biBibG9iU2NyaXB0KGJsb2JVcmw6IFN0cmluZywgbmFtZTogU3RyaW5nKTogU3RyaW5nIHsKICAgIHZhbCBzY3JpcHQgPSAiKGFzeW5jIGZ1bmN0aW9uKCl7dHJ5eyIgKwogICAgICAgICJ2YXIgcj1hd2FpdCBmZXRjaChAVUApO3ZhciByZD1yLmJvZHkuZ2V0UmVhZGVyKCk7UmVkYS5iZWdpbihATkApOyIgKwogICAgICAgICJ3aGlsZSh0cnVlKXt2YXIgcz1hd2FpdCByZC5yZWFkKCk7aWYocy5kb25lKWJyZWFrO3ZhciB2PXMudmFsdWUsYmluPScnOyIgKwogICAgICAgICJmb3IodmFyIGk9MDtpPHYubGVuZ3RoO2krPTgxOTIpe2Jpbis9U3RyaW5nLmZyb21DaGFyQ29kZS5hcHBseShudWxsLHYuc3ViYXJyYXkoaSxpKzgxOTIpKTt9IiArCiAgICAgICAgIlJlZGEuY2h1bmsoYnRvYShiaW4pKTt9UmVkYS5lbmQoKTt9Y2F0Y2goZSl7UmVkYS5mYWlsKFN0cmluZyhlKSk7fX0pKCk7IgogICAgcmV0dXJuIHNjcmlwdC5yZXBsYWNlKCJAVUAiLCBKU09OT2JqZWN0LnF1b3RlKGJsb2JVcmwpKS5yZXBsYWNlKCJATkAiLCBKU09OT2JqZWN0LnF1b3RlKG5hbWUpKQp9CgpAU3VwcHJlc3NMaW50KCJTZXRKYXZhU2NyaXB0RW5hYmxlZCIpCnByaXZhdGUgZnVuIGJ1aWxkV2ViVmlldyhjb250ZXh0OiBDb250ZXh0LCB2bTogUmVkYURvd25sb2FkVmlld01vZGVsLCBob3N0OiBQYWdlSG9zdCwgc2l0ZTogU3RyaW5nKTogV2ViVmlldyB7CiAgICB2YWwgd3YgPSBXZWJWaWV3KGNvbnRleHQpCiAgICB3di5zZXR0aW5ncy5qYXZhU2NyaXB0RW5hYmxlZCA9IHRydWUKICAgIHd2LnNldHRpbmdzLmRvbVN0b3JhZ2VFbmFibGVkID0gdHJ1ZQogICAgd3Yuc2V0dGluZ3MudXNlckFnZW50U3RyaW5nID0gd3Yuc2V0dGluZ3MudXNlckFnZW50U3RyaW5nLnJlcGxhY2UoIjsgd3YiLCAiIikKICAgIENvb2tpZU1hbmFnZXIuZ2V0SW5zdGFuY2UoKS5zZXRBY2NlcHRDb29raWUodHJ1ZSkKICAgIENvb2tpZU1hbmFnZXIuZ2V0SW5zdGFuY2UoKS5zZXRBY2NlcHRUaGlyZFBhcnR5Q29va2llcyh3diwgdHJ1ZSkKICAgIHd2LndlYlZpZXdDbGllbnQgPSBvYmplY3QgOiBXZWJWaWV3Q2xpZW50KCkgewogICAgICAgIC8vIFBhZ2VzIHN0YXkgaW4gdGhpcyBicm93c2VyOyBhbnl0aGluZyB0aGF0IGlzIG5vdCBodHRwKHMpIChhcHAgbGlua3MsIGludGVudHMpIGlzIHJlZnVzZWQuCiAgICAgICAgb3ZlcnJpZGUgZnVuIHNob3VsZE92ZXJyaWRlVXJsTG9hZGluZyh2aWV3OiBXZWJWaWV3PywgcmVxdWVzdDogV2ViUmVzb3VyY2VSZXF1ZXN0Pyk6IEJvb2xlYW4gewogICAgICAgICAgICB2YWwgc2NoZW1lID0gcmVxdWVzdD8udXJsPy5zY2hlbWUgPzogcmV0dXJuIHRydWUKICAgICAgICAgICAgcmV0dXJuIHNjaGVtZSAhPSAiaHR0cCIgJiYgc2NoZW1lICE9ICJodHRwcyIKICAgICAgICB9CgogICAgICAgIG92ZXJyaWRlIGZ1biBvblBhZ2VGaW5pc2hlZCh2aWV3OiBXZWJWaWV3PywgdXJsOiBTdHJpbmc/KSB7CiAgICAgICAgICAgIGhvc3QuY3VycmVudCA9IGhvc3RPZih1cmwub3JFbXB0eSgpKQogICAgICAgIH0KICAgIH0KICAgIHd2LmFkZEphdmFzY3JpcHRJbnRlcmZhY2UoUmVkYUJyaWRnZSh2bSwgaG9zdCksICJSZWRhIikKICAgIHd2LnNldERvd25sb2FkTGlzdGVuZXIgeyB1cmwsIHVzZXJBZ2VudCwgY29udGVudERpc3Bvc2l0aW9uLCBtaW1lVHlwZSwgXyAtPgogICAgICAgIGlmICh1cmwuc3RhcnRzV2l0aCgiYmxvYjoiKSkgewogICAgICAgICAgICB2YWwgbmFtZSA9IFVSTFV0aWwuZ3Vlc3NGaWxlTmFtZSh1cmwsIGNvbnRlbnREaXNwb3NpdGlvbiwgbWltZVR5cGUpCiAgICAgICAgICAgIHd2LmV2YWx1YXRlSmF2YXNjcmlwdChibG9iU2NyaXB0KHVybCwgbmFtZSksIG51bGwpCiAgICAgICAgfSBlbHNlIHsKICAgICAgICAgICAgdm0uZmV0Y2goCiAgICAgICAgICAgICAgICB1cmwgPSB1cmwsCiAgICAgICAgICAgICAgICB1c2VyQWdlbnQgPSB1c2VyQWdlbnQsCiAgICAgICAgICAgICAgICBjb250ZW50RGlzcG9zaXRpb24gPSBjb250ZW50RGlzcG9zaXRpb24sCiAgICAgICAgICAgICAgICBtaW1lVHlwZSA9IG1pbWVUeXBlLAogICAgICAgICAgICAgICAgcmVmZXJlciA9IHd2LnVybCwKICAgICAgICAgICAgICAgIGNvb2tpZSA9IENvb2tpZU1hbmFnZXIuZ2V0SW5zdGFuY2UoKS5nZXRDb29raWUodXJsKSwKICAgICAgICAgICAgKQogICAgICAgIH0KICAgIH0KICAgIGhvc3Quc2l0ZSA9IGhvc3RPZihzaXRlKQogICAgd3YubG9hZFVybChzaXRlKQogICAgcmV0dXJuIHd2Cn0KCi8qKgogKiBSZWRhOiB0aGUgZG93bmxvYWQgc2l0ZSBvcGVucyBpbnNpZGUgdGhlIGFwcC4gV2hhdGV2ZXIgaXQgZG93bmxvYWRzIGlzIHNhdmVkIGludG8gdGhlIGZvbGRlciB0aGUKICogdXNlciBjaG9zZSwgYW5kIHRoZSBsaWJyYXJ5IHJlc2NhbnMgdGhhdCBmb2xkZXIgc28gdGhlIHNvbmdzIHNob3cgdXAgYW5kIHBsYXkuCiAqLwpAQ29tcG9zYWJsZQpmdW4gUmVkYURvd25sb2FkU2NyZWVuKG9uQmFjazogKCkgLT4gVW5pdCkgewogICAgdmFsIGNvbnRleHQgPSBMb2NhbENvbnRleHQuY3VycmVudAogICAgdmFsIHZtOiBSZWRhRG93bmxvYWRWaWV3TW9kZWwgPSBoaWx0Vmlld01vZGVsKCkKICAgIHZhbCBzb25nc1ZtOiBBbGxTb25nc1ZpZXdNb2RlbCA9IGhpbHRWaWV3TW9kZWwoKQogICAgdmFsIGZvbGRlcnMgYnkgdm0uZm9sZGVycy5jb2xsZWN0QXNTdGF0ZVdpdGhMaWZlY3ljbGUoKQogICAgdmFsIHN0YXR1cyBieSB2bS5zdGF0dXMuY29sbGVjdEFzU3RhdGVXaXRoTGlmZWN5Y2xlKCkKICAgIHZhbCBzYXZlZCBieSB2bS5zYXZlZC5jb2xsZWN0QXNTdGF0ZVdpdGhMaWZlY3ljbGUoKQogICAgdmFyIHNpdGUgYnkgcmVtZW1iZXIgeyBtdXRhYmxlU3RhdGVPZihyZWFkU2l0ZShjb250ZXh0KSkgfQogICAgdmFyIGVkaXRpbmcgYnkgcmVtZW1iZXIgeyBtdXRhYmxlU3RhdGVPZihmYWxzZSkgfQogICAgdmFyIHdlYiBieSByZW1lbWJlciB7IG11dGFibGVTdGF0ZU9mPFdlYlZpZXc/PihudWxsKSB9CiAgICB2YWwgaG9zdCA9IHJlbWVtYmVyIHsgUGFnZUhvc3QoKSB9CgogICAgdmFsIHBpY2tlciA9IHJlbWVtYmVyTGF1bmNoZXJGb3JBY3Rpdml0eVJlc3VsdChBY3Rpdml0eVJlc3VsdENvbnRyYWN0cy5PcGVuRG9jdW1lbnRUcmVlKCkpIHsgdXJpIC0+CiAgICAgICAgaWYgKHVyaSAhPSBudWxsKSBzb25nc1ZtLmFkZEZvbGRlcih1cmkpCiAgICB9CgogICAgTGF1bmNoZWRFZmZlY3Qoc2F2ZWQpIHsKICAgICAgICBpZiAoc2F2ZWQgPiAwKSBzb25nc1ZtLnJlc2NhbigpCiAgICB9CiAgICBCYWNrSGFuZGxlciB7CiAgICAgICAgdmFsIHcgPSB3ZWIKICAgICAgICBpZiAodyAhPSBudWxsICYmIHcuY2FuR29CYWNrKCkpIHcuZ29CYWNrKCkgZWxzZSBvbkJhY2soKQogICAgfQogICAgRGlzcG9zYWJsZUVmZmVjdChVbml0KSB7CiAgICAgICAgb25EaXNwb3NlIHsgd2ViPy5kZXN0cm95KCkgfQogICAgfQoKICAgIENvbHVtbihtb2RpZmllciA9IE1vZGlmaWVyLmZpbGxNYXhTaXplKCkuc3RhdHVzQmFyc1BhZGRpbmcoKSkgewogICAgICAgIFJvdygKICAgICAgICAgICAgbW9kaWZpZXIgPSBNb2RpZmllci5maWxsTWF4V2lkdGgoKS5wYWRkaW5nKGhvcml6b250YWwgPSA0LmRwKSwKICAgICAgICAgICAgdmVydGljYWxBbGlnbm1lbnQgPSBBbGlnbm1lbnQuQ2VudGVyVmVydGljYWxseSwKICAgICAgICApIHsKICAgICAgICAgICAgSWNvbkJ1dHRvbihvbkNsaWNrID0gb25CYWNrKSB7CiAgICAgICAgICAgICAgICBJY29uKEljb25zLkF1dG9NaXJyb3JlZC5GaWxsZWQuQXJyb3dCYWNrLCBjb250ZW50RGVzY3JpcHRpb24gPSAiQmFjayIpCiAgICAgICAgICAgIH0KICAgICAgICAgICAgQ29sdW1uKG1vZGlmaWVyID0gTW9kaWZpZXIud2VpZ2h0KDFmKSkgewogICAgICAgICAgICAgICAgVGV4dCgiRG93bmxvYWQgc29uZ3MiLCBzdHlsZSA9IE1hdGVyaWFsVGhlbWUudHlwb2dyYXBoeS50aXRsZU1lZGl1bSkKICAgICAgICAgICAgICAgIFRleHQoCiAgICAgICAgICAgICAgICAgICAgdGV4dCA9IGZvbGRlcnMuZmlyc3RPck51bGwoKT8ubGV0IHsgIlNhdmluZyB0bzogIiArIGl0LmRpc3BsYXlOYW1lIH0gPzogIk5vIGZvbGRlciBjaG9zZW4geWV0IiwKICAgICAgICAgICAgICAgICAgICBzdHlsZSA9IE1hdGVyaWFsVGhlbWUudHlwb2dyYXBoeS5ib2R5U21hbGwsCiAgICAgICAgICAgICAgICAgICAgY29sb3IgPSBNYXRlcmlhbFRoZW1lLmNvbG9yU2NoZW1lLm9uU3VyZmFjZVZhcmlhbnQsCiAgICAgICAgICAgICAgICApCiAgICAgICAgICAgIH0KICAgICAgICAgICAgVGV4dEJ1dHRvbihvbkNsaWNrID0geyBwaWNrZXIubGF1bmNoKG51bGwpIH0pIHsgVGV4dCgiRm9sZGVyIikgfQogICAgICAgICAgICBUZXh0QnV0dG9uKG9uQ2xpY2sgPSB7IGVkaXRpbmcgPSB0cnVlIH0pIHsgVGV4dCgiU2l0ZSIpIH0KICAgICAgICB9CiAgICAgICAgc3RhdHVzPy5sZXQgewogICAgICAgICAgICBUZXh0KAogICAgICAgICAgICAgICAgdGV4dCA9IGl0LAogICAgICAgICAgICAgICAgbW9kaWZpZXIgPSBNb2RpZmllci5wYWRkaW5nKGhvcml6b250YWwgPSAxNi5kcCwgdmVydGljYWwgPSA0LmRwKSwKICAgICAgICAgICAgICAgIHN0eWxlID0gTWF0ZXJpYWxUaGVtZS50eXBvZ3JhcGh5LmJvZHlTbWFsbCwKICAgICAgICAgICAgKQogICAgICAgIH0KICAgICAgICBpZiAoZm9sZGVycy5pc0VtcHR5KCkpIHsKICAgICAgICAgICAgQ29sdW1uKAogICAgICAgICAgICAgICAgbW9kaWZpZXIgPSBNb2RpZmllci5maWxsTWF4U2l6ZSgpLnBhZGRpbmcoMjQuZHApLAogICAgICAgICAgICAgICAgdmVydGljYWxBcnJhbmdlbWVudCA9IEFycmFuZ2VtZW50LkNlbnRlciwKICAgICAgICAgICAgICAgIGhvcml6b250YWxBbGlnbm1lbnQgPSBBbGlnbm1lbnQuQ2VudGVySG9yaXpvbnRhbGx5LAogICAgICAgICAgICApIHsKICAgICAgICAgICAgICAgIFRleHQoCiAgICAgICAgICAgICAgICAgICAgdGV4dCA9ICJDaG9vc2UgdGhlIGZvbGRlciB3aGVyZSB5b3VyIHNvbmdzIHdpbGwgYmUgc2F2ZWQuIE9ubHkgdGhlIHNvbmdzIGluIGl0IHNob3cgdXAgaW4geW91ciBsaWJyYXJ5LiIsCiAgICAgICAgICAgICAgICAgICAgc3R5bGUgPSBNYXRlcmlhbFRoZW1lLnR5cG9ncmFwaHkuYm9keU1lZGl1bSwKICAgICAgICAgICAgICAgICkKICAgICAgICAgICAgICAgIEJ1dHRvbihvbkNsaWNrID0geyBwaWNrZXIubGF1bmNoKG51bGwpIH0sIG1vZGlmaWVyID0gTW9kaWZpZXIucGFkZGluZyh0b3AgPSAxNi5kcCkpIHsKICAgICAgICAgICAgICAgICAgICBUZXh0KCJDaG9vc2UgZm9sZGVyIikKICAgICAgICAgICAgICAgIH0KICAgICAgICAgICAgfQogICAgICAgIH0gZWxzZSB7CiAgICAgICAgICAgIEFuZHJvaWRWaWV3KAogICAgICAgICAgICAgICAgbW9kaWZpZXIgPSBNb2RpZmllci53ZWlnaHQoMWYpLmZpbGxNYXhXaWR0aCgpLAogICAgICAgICAgICAgICAgZmFjdG9yeSA9IHsgY3R4IC0+IGJ1aWxkV2ViVmlldyhjdHgsIHZtLCBob3N0LCBzaXRlKS5hbHNvIHsgd2ViID0gaXQgfSB9LAogICAgICAgICAgICApCiAgICAgICAgfQogICAgfQoKICAgIGlmIChlZGl0aW5nKSB7CiAgICAgICAgdmFyIGRyYWZ0IGJ5IHJlbWVtYmVyIHsgbXV0YWJsZVN0YXRlT2Yoc2l0ZSkgfQogICAgICAgIEFsZXJ0RGlhbG9nKAogICAgICAgICAgICBvbkRpc21pc3NSZXF1ZXN0ID0geyBlZGl0aW5nID0gZmFsc2UgfSwKICAgICAgICAgICAgdGl0bGUgPSB7IFRleHQoIkRvd25sb2FkIHNpdGUiKSB9LAogICAgICAgICAgICB0ZXh0ID0gewogICAgICAgICAgICAgICAgT3V0bGluZWRUZXh0RmllbGQoCiAgICAgICAgICAgICAgICAgICAgdmFsdWUgPSBkcmFmdCwKICAgICAgICAgICAgICAgICAgICBvblZhbHVlQ2hhbmdlID0geyBkcmFmdCA9IGl0IH0sCiAgICAgICAgICAgICAgICAgICAgc2luZ2xlTGluZSA9IHRydWUsCiAgICAgICAgICAgICAgICApCiAgICAgICAgICAgIH0sCiAgICAgICAgICAgIGNvbmZpcm1CdXR0b24gPSB7CiAgICAgICAgICAgICAgICBUZXh0QnV0dG9uKG9uQ2xpY2sgPSB7CiAgICAgICAgICAgICAgICAgICAgdmFsIGZpeGVkID0gZHJhZnQudHJpbSgpLmxldCB7IGlmIChpdC5zdGFydHNXaXRoKCJodHRwIikpIGl0IGVsc2UgImh0dHBzOi8vJGl0IiB9CiAgICAgICAgICAgICAgICAgICAgaWYgKGZpeGVkLmxlbmd0aCA+IDgpIHsKICAgICAgICAgICAgICAgICAgICAgICAgc2l0ZSA9IGZpeGVkCiAgICAgICAgICAgICAgICAgICAgICAgIHdyaXRlU2l0ZShjb250ZXh0LCBmaXhlZCkKICAgICAgICAgICAgICAgICAgICAgICAgaG9zdC5zaXRlID0gaG9zdE9mKGZpeGVkKQogICAgICAgICAgICAgICAgICAgICAgICB3ZWI/LmxvYWRVcmwoZml4ZWQpCiAgICAgICAgICAgICAgICAgICAgfQogICAgICAgICAgICAgICAgICAgIGVkaXRpbmcgPSBmYWxzZQogICAgICAgICAgICAgICAgfSkgeyBUZXh0KCJTYXZlIikgfQogICAgICAgICAgICB9LAogICAgICAgICAgICBkaXNtaXNzQnV0dG9uID0geyBUZXh0QnV0dG9uKG9uQ2xpY2sgPSB7IGVkaXRpbmcgPSBmYWxzZSB9KSB7IFRleHQoIkNhbmNlbCIpIH0gfSwKICAgICAgICApCiAgICB9Cn0K', 'RedaDownloadViewModel.kt': 'cGFja2FnZSBjb20uc3Rhc2guZmVhdHVyZS5saWJyYXJ5LnJlZGEKCmltcG9ydCBhbmRyb2lkLmNvbnRlbnQuQ29udGV4dAppbXBvcnQgYW5kcm9pZC5uZXQuVXJpCmltcG9ydCBhbmRyb2lkLnV0aWwuQmFzZTY0CmltcG9ydCBhbmRyb2lkLndlYmtpdC5VUkxVdGlsCmltcG9ydCBhbmRyb2lkeC5saWZlY3ljbGUuVmlld01vZGVsCmltcG9ydCBhbmRyb2lkeC5saWZlY3ljbGUudmlld01vZGVsU2NvcGUKaW1wb3J0IGNvbS5zdGFzaC5jb3JlLmRhdGEuZGIuZGFvLlNjYW5uZWRTb25nRGFvCmltcG9ydCBjb20uc3Rhc2guY29yZS5kYXRhLmRiLmVudGl0eS5TY2FuRm9sZGVyRW50aXR5CmltcG9ydCBkYWdnZXIuaGlsdC5hbmRyb2lkLmxpZmVjeWNsZS5IaWx0Vmlld01vZGVsCmltcG9ydCBkYWdnZXIuaGlsdC5hbmRyb2lkLnF1YWxpZmllcnMuQXBwbGljYXRpb25Db250ZXh0CmltcG9ydCBqYXZhLmlvLkZpbGUKaW1wb3J0IGphdmEuaW8uT3V0cHV0U3RyZWFtCmltcG9ydCBqYXZhLm5ldC5IdHRwVVJMQ29ubmVjdGlvbgppbXBvcnQgamF2YS5uZXQuVVJMCmltcG9ydCBqYXZheC5pbmplY3QuSW5qZWN0CmltcG9ydCBrb3RsaW54LmNvcm91dGluZXMuQ2FuY2VsbGF0aW9uRXhjZXB0aW9uCmltcG9ydCBrb3RsaW54LmNvcm91dGluZXMuRGlzcGF0Y2hlcnMKaW1wb3J0IGtvdGxpbnguY29yb3V0aW5lcy5mbG93Lk11dGFibGVTdGF0ZUZsb3cKaW1wb3J0IGtvdGxpbnguY29yb3V0aW5lcy5mbG93LlNoYXJpbmdTdGFydGVkCmltcG9ydCBrb3RsaW54LmNvcm91dGluZXMuZmxvdy5TdGF0ZUZsb3cKaW1wb3J0IGtvdGxpbnguY29yb3V0aW5lcy5mbG93LmFzU3RhdGVGbG93CmltcG9ydCBrb3RsaW54LmNvcm91dGluZXMuZmxvdy5zdGF0ZUluCmltcG9ydCBrb3RsaW54LmNvcm91dGluZXMubGF1bmNoCgovKioKICogUmVkYTogdGFrZXMgd2hhdCB0aGUgZG93bmxvYWQgc2l0ZSBnaXZlcyB0aGUgaW4tYXBwIGJyb3dzZXIgYW5kIHNhdmVzIGl0IGludG8gdGhlIHVzZXIncyBmb2xkZXIuCiAqIFR3byB3YXlzIGluOiBhIHBsYWluIGxpbmsgKFtmZXRjaF0pIGFuZCBhIGJsb2IgdGhlIHBhZ2UgYnVpbHQgaXRzZWxmIChbYmxvYkJlZ2luXSAuLiBbYmxvYkVuZF0pLgogKiBCb3RoIGVuZCBpbiB0aGUgc2FtZSBwbGFjZTogYSB0ZW1wIGZpbGUgdGhhdCBbZmluaXNoXSBwdXRzIGludG8gdGhlIGZvbGRlciAoWklQcyBhcmUgdW5wYWNrZWQpLgogKi8KQEhpbHRWaWV3TW9kZWwKY2xhc3MgUmVkYURvd25sb2FkVmlld01vZGVsIEBJbmplY3QgY29uc3RydWN0b3IoCiAgICBAQXBwbGljYXRpb25Db250ZXh0IHByaXZhdGUgdmFsIGNvbnRleHQ6IENvbnRleHQsCiAgICBwcml2YXRlIHZhbCBkYW86IFNjYW5uZWRTb25nRGFvLAopIDogVmlld01vZGVsKCkgewoKICAgIC8qKiBUaGUgZm9sZGVycyB0aGUgbGlicmFyeSBzY2FuczsgdGhlIGZpcnN0IGlzIHdoZXJlIGRvd25sb2FkcyBnby4gKi8KICAgIHZhbCBmb2xkZXJzOiBTdGF0ZUZsb3c8TGlzdDxTY2FuRm9sZGVyRW50aXR5Pj4gPSBkYW8ub2JzZXJ2ZUZvbGRlcnMoKQogICAgICAgIC5zdGF0ZUluKHZpZXdNb2RlbFNjb3BlLCBTaGFyaW5nU3RhcnRlZC5XaGlsZVN1YnNjcmliZWQoNV8wMDApLCBlbXB0eUxpc3QoKSkKCiAgICBwcml2YXRlIHZhbCBfc3RhdHVzID0gTXV0YWJsZVN0YXRlRmxvdzxTdHJpbmc/PihudWxsKQogICAgdmFsIHN0YXR1czogU3RhdGVGbG93PFN0cmluZz8+ID0gX3N0YXR1cy5hc1N0YXRlRmxvdygpCgogICAgLyoqIENvdW50cyBmaW5pc2hlZCBzYXZlczsgdGhlIHNjcmVlbiByZXNjYW5zIHRoZSBmb2xkZXIgZWFjaCB0aW1lIGl0IGdyb3dzLiAqLwogICAgcHJpdmF0ZSB2YWwgX3NhdmVkID0gTXV0YWJsZVN0YXRlRmxvdygwKQogICAgdmFsIHNhdmVkOiBTdGF0ZUZsb3c8SW50PiA9IF9zYXZlZC5hc1N0YXRlRmxvdygpCgogICAgcHJpdmF0ZSB2YWwgbG9jayA9IEFueSgpCiAgICBwcml2YXRlIHZhciBibG9iRmlsZTogRmlsZT8gPSBudWxsCiAgICBwcml2YXRlIHZhciBibG9iT3V0OiBPdXRwdXRTdHJlYW0/ID0gbnVsbAogICAgcHJpdmF0ZSB2YXIgYmxvYk5hbWU6IFN0cmluZyA9ICJzb25nIgoKICAgIC8qKiBBIHBsYWluIGh0dHAocykgZG93bmxvYWQgdGhlIHNpdGUgc3RhcnRlZC4gKi8KICAgIGZ1biBmZXRjaCgKICAgICAgICB1cmw6IFN0cmluZywKICAgICAgICB1c2VyQWdlbnQ6IFN0cmluZz8sCiAgICAgICAgY29udGVudERpc3Bvc2l0aW9uOiBTdHJpbmc/LAogICAgICAgIG1pbWVUeXBlOiBTdHJpbmc/LAogICAgICAgIHJlZmVyZXI6IFN0cmluZz8sCiAgICAgICAgY29va2llOiBTdHJpbmc/LAogICAgKSB7CiAgICAgICAgdmlld01vZGVsU2NvcGUubGF1bmNoKERpc3BhdGNoZXJzLklPKSB7CiAgICAgICAgICAgIF9zdGF0dXMudmFsdWUgPSAiRG93bmxvYWRpbmcuLi4iCiAgICAgICAgICAgIHZhciB0ZW1wOiBGaWxlPyA9IG51bGwKICAgICAgICAgICAgdHJ5IHsKICAgICAgICAgICAgICAgIHZhbCBjb25uID0gVVJMKHVybCkub3BlbkNvbm5lY3Rpb24oKSBhcyBIdHRwVVJMQ29ubmVjdGlvbgogICAgICAgICAgICAgICAgY29ubi5jb25uZWN0VGltZW91dCA9IDIwXzAwMAogICAgICAgICAgICAgICAgY29ubi5yZWFkVGltZW91dCA9IDYwXzAwMAogICAgICAgICAgICAgICAgY29ubi5pbnN0YW5jZUZvbGxvd1JlZGlyZWN0cyA9IHRydWUKICAgICAgICAgICAgICAgIGlmICghdXNlckFnZW50LmlzTnVsbE9yQmxhbmsoKSkgY29ubi5zZXRSZXF1ZXN0UHJvcGVydHkoIlVzZXItQWdlbnQiLCB1c2VyQWdlbnQpCiAgICAgICAgICAgICAgICBpZiAoIXJlZmVyZXIuaXNOdWxsT3JCbGFuaygpKSBjb25uLnNldFJlcXVlc3RQcm9wZXJ0eSgiUmVmZXJlciIsIHJlZmVyZXIpCiAgICAgICAgICAgICAgICBpZiAoIWNvb2tpZS5pc051bGxPckJsYW5rKCkpIGNvbm4uc2V0UmVxdWVzdFByb3BlcnR5KCJDb29raWUiLCBjb29raWUpCiAgICAgICAgICAgICAgICB2YWwgY29kZSA9IGNvbm4ucmVzcG9uc2VDb2RlCiAgICAgICAgICAgICAgICBpZiAoY29kZSAhaW4gMjAwLi4yOTkpIHsKICAgICAgICAgICAgICAgICAgICBfc3RhdHVzLnZhbHVlID0gIkRvd25sb2FkIGZhaWxlZCAoJGNvZGUpIgogICAgICAgICAgICAgICAgICAgIHJldHVybkBsYXVuY2gKICAgICAgICAgICAgICAgIH0KICAgICAgICAgICAgICAgIHZhbCBkaXNwb3NpdGlvbiA9IGNvbm4uZ2V0SGVhZGVyRmllbGQoIkNvbnRlbnQtRGlzcG9zaXRpb24iKSA/OiBjb250ZW50RGlzcG9zaXRpb24KICAgICAgICAgICAgICAgIHZhbCBuYW1lID0gVVJMVXRpbC5ndWVzc0ZpbGVOYW1lKHVybCwgZGlzcG9zaXRpb24sIGNvbm4uY29udGVudFR5cGUgPzogbWltZVR5cGUpCiAgICAgICAgICAgICAgICB2YWwgZmlsZSA9IEZpbGUuY3JlYXRlVGVtcEZpbGUoInJlZGEiLCAiLnRtcCIsIGNvbnRleHQuY2FjaGVEaXIpCiAgICAgICAgICAgICAgICB0ZW1wID0gZmlsZQogICAgICAgICAgICAgICAgY29ubi5pbnB1dFN0cmVhbS51c2UgeyBpbnB1dCAtPiBmaWxlLm91dHB1dFN0cmVhbSgpLnVzZSB7IGlucHV0LmNvcHlUbyhpdCwgNjQgKiAxMDI0KSB9IH0KICAgICAgICAgICAgICAgIGZpbmlzaChmaWxlLCBuYW1lKQogICAgICAgICAgICB9IGNhdGNoIChlOiBDYW5jZWxsYXRpb25FeGNlcHRpb24pIHsKICAgICAgICAgICAgICAgIHRocm93IGUKICAgICAgICAgICAgfSBjYXRjaCAoZTogRXhjZXB0aW9uKSB7CiAgICAgICAgICAgICAgICBfc3RhdHVzLnZhbHVlID0gIkRvd25sb2FkIGZhaWxlZDogJHtlLm1lc3NhZ2V9IgogICAgICAgICAgICB9IGZpbmFsbHkgewogICAgICAgICAgICAgICAgdGVtcD8uZGVsZXRlKCkKICAgICAgICAgICAgfQogICAgICAgIH0KICAgIH0KCiAgICAvKiogQSBibG9iIGRvd25sb2FkIHN0YXJ0czogdGhlIHBhZ2Ugd2lsbCBzZW5kIFtibG9iQ2h1bmtdcywgdGhlbiBbYmxvYkVuZF0uICovCiAgICBmdW4gYmxvYkJlZ2luKG5hbWU6IFN0cmluZykgewogICAgICAgIHN5bmNocm9uaXplZChsb2NrKSB7CiAgICAgICAgICAgIGNsb3NlQmxvYigpCiAgICAgICAgICAgIHZhbCBmaWxlID0gRmlsZS5jcmVhdGVUZW1wRmlsZSgicmVkYSIsICIudG1wIiwgY29udGV4dC5jYWNoZURpcikKICAgICAgICAgICAgYmxvYkZpbGUgPSBmaWxlCiAgICAgICAgICAgIGJsb2JPdXQgPSBmaWxlLm91dHB1dFN0cmVhbSgpLmJ1ZmZlcmVkKCkKICAgICAgICAgICAgYmxvYk5hbWUgPSBuYW1lCiAgICAgICAgfQogICAgICAgIF9zdGF0dXMudmFsdWUgPSAiRG93bmxvYWRpbmcuLi4iCiAgICB9CgogICAgLyoqIE9uZSBwaWVjZSBvZiB0aGUgYmxvYiwgYmFzZTY0LiAqLwogICAgZnVuIGJsb2JDaHVuayhkYXRhOiBTdHJpbmcpIHsKICAgICAgICBzeW5jaHJvbml6ZWQobG9jaykgewogICAgICAgICAgICB2YWwgb3V0ID0gYmxvYk91dCA/OiByZXR1cm4KICAgICAgICAgICAgdHJ5IHsKICAgICAgICAgICAgICAgIG91dC53cml0ZShCYXNlNjQuZGVjb2RlKGRhdGEsIEJhc2U2NC5ERUZBVUxUKSkKICAgICAgICAgICAgfSBjYXRjaCAoZTogRXhjZXB0aW9uKSB7CiAgICAgICAgICAgICAgICBjbG9zZUJsb2IoKQogICAgICAgICAgICAgICAgX3N0YXR1cy52YWx1ZSA9ICJEb3dubG9hZCBmYWlsZWQ6ICR7ZS5tZXNzYWdlfSIKICAgICAgICAgICAgfQogICAgICAgIH0KICAgIH0KCiAgICAvKiogVGhlIGJsb2IgaXMgY29tcGxldGUuICovCiAgICBmdW4gYmxvYkVuZCgpIHsKICAgICAgICB2YXIgZmlsZTogRmlsZT8gPSBudWxsCiAgICAgICAgdmFyIG5hbWUgPSAic29uZyIKICAgICAgICBzeW5jaHJvbml6ZWQobG9jaykgewogICAgICAgICAgICBydW5DYXRjaGluZyB7IGJsb2JPdXQ/LmNsb3NlKCkgfQogICAgICAgICAgICBmaWxlID0gYmxvYkZpbGUKICAgICAgICAgICAgbmFtZSA9IGJsb2JOYW1lCiAgICAgICAgICAgIGJsb2JPdXQgPSBudWxsCiAgICAgICAgICAgIGJsb2JGaWxlID0gbnVsbAogICAgICAgIH0KICAgICAgICB2YWwgZG9uZSA9IGZpbGUgPzogcmV0dXJuCiAgICAgICAgdmlld01vZGVsU2NvcGUubGF1bmNoKERpc3BhdGNoZXJzLklPKSB7CiAgICAgICAgICAgIHRyeSB7CiAgICAgICAgICAgICAgICBmaW5pc2goZG9uZSwgbmFtZSkKICAgICAgICAgICAgfSBmaW5hbGx5IHsKICAgICAgICAgICAgICAgIGRvbmUuZGVsZXRlKCkKICAgICAgICAgICAgfQogICAgICAgIH0KICAgIH0KCiAgICAvKiogVGhlIHBhZ2UgY291bGQgbm90IHJlYWQgdGhlIGJsb2IuICovCiAgICBmdW4gYmxvYkZhaWwobWVzc2FnZTogU3RyaW5nKSB7CiAgICAgICAgc3luY2hyb25pemVkKGxvY2spIHsgY2xvc2VCbG9iKCkgfQogICAgICAgIF9zdGF0dXMudmFsdWUgPSAiRG93bmxvYWQgZmFpbGVkOiAkbWVzc2FnZSIKICAgIH0KCiAgICBwcml2YXRlIGZ1biBjbG9zZUJsb2IoKSB7CiAgICAgICAgcnVuQ2F0Y2hpbmcgeyBibG9iT3V0Py5jbG9zZSgpIH0KICAgICAgICBibG9iRmlsZT8uZGVsZXRlKCkKICAgICAgICBibG9iT3V0ID0gbnVsbAogICAgICAgIGJsb2JGaWxlID0gbnVsbAogICAgfQoKICAgIHByaXZhdGUgc3VzcGVuZCBmdW4gZmluaXNoKGZpbGU6IEZpbGUsIG5hbWU6IFN0cmluZykgewogICAgICAgIHZhbCBmb2xkZXIgPSBkYW8uZ2V0Rm9sZGVycygpLmZpcnN0T3JOdWxsKCkKICAgICAgICBpZiAoZm9sZGVyID09IG51bGwpIHsKICAgICAgICAgICAgX3N0YXR1cy52YWx1ZSA9ICJDaG9vc2UgYSBmb2xkZXIgZmlyc3QiCiAgICAgICAgICAgIHJldHVybgogICAgICAgIH0KICAgICAgICB2YWwgY291bnQgPSB0cnkgewogICAgICAgICAgICBSZWRhRm9sZGVyU2F2ZXIuc2F2ZShjb250ZXh0LmNvbnRlbnRSZXNvbHZlciwgVXJpLnBhcnNlKGZvbGRlci50cmVlVXJpKSwgZmlsZSwgbmFtZSkKICAgICAgICB9IGNhdGNoIChlOiBFeGNlcHRpb24pIHsKICAgICAgICAgICAgX3N0YXR1cy52YWx1ZSA9ICJDb3VsZCBub3Qgc2F2ZTogJHtlLm1lc3NhZ2V9IgogICAgICAgICAgICByZXR1cm4KICAgICAgICB9CiAgICAgICAgaWYgKGNvdW50ID4gMCkgewogICAgICAgICAgICBfc3RhdHVzLnZhbHVlID0gIlNhdmVkICRjb3VudCBzb25nKHMpIHRvICR7Zm9sZGVyLmRpc3BsYXlOYW1lfSIKICAgICAgICAgICAgX3NhdmVkLnZhbHVlID0gX3NhdmVkLnZhbHVlICsgMQogICAgICAgIH0gZWxzZSB7CiAgICAgICAgICAgIF9zdGF0dXMudmFsdWUgPSAiTm8gc29uZ3Mgd2VyZSBmb3VuZCBpbiB0aGF0IGRvd25sb2FkIgogICAgICAgIH0KICAgIH0KCiAgICBvdmVycmlkZSBmdW4gb25DbGVhcmVkKCkgewogICAgICAgIHN5bmNocm9uaXplZChsb2NrKSB7IGNsb3NlQmxvYigpIH0KICAgICAgICBzdXBlci5vbkNsZWFyZWQoKQogICAgfQp9Cg==', 'RedaFolderSaver.kt': 'cGFja2FnZSBjb20uc3Rhc2guZmVhdHVyZS5saWJyYXJ5LnJlZGEKCmltcG9ydCBhbmRyb2lkLmNvbnRlbnQuQ29udGVudFJlc29sdmVyCmltcG9ydCBhbmRyb2lkLm5ldC5VcmkKaW1wb3J0IGFuZHJvaWQucHJvdmlkZXIuRG9jdW1lbnRzQ29udHJhY3QKaW1wb3J0IGFuZHJvaWQud2Via2l0Lk1pbWVUeXBlTWFwCmltcG9ydCBqYXZhLmlvLkZpbGUKaW1wb3J0IGphdmEuaW8uSW5wdXRTdHJlYW0KaW1wb3J0IGphdmEudXRpbC56aXAuWmlwSW5wdXRTdHJlYW0KCi8qKgogKiBSZWRhOiBwdXRzIGEgZG93bmxvYWRlZCBmaWxlLCBvciB0aGUgc29uZ3MgaW5zaWRlIGEgZG93bmxvYWRlZCBaSVAsIGludG8gdGhlIGZvbGRlciB0aGUgdXNlciBjaG9zZS4KICogRXZlcnl0aGluZyBpcyBieSBuYW1lIGFuZCBjb250ZW50LCBzbyBpdCBkb2VzIG5vdCBkZXBlbmQgb24gd2hhdCB0aGUgc2l0ZSBjYWxscyBpdHMgZmlsZXMuCiAqLwppbnRlcm5hbCBvYmplY3QgUmVkYUZvbGRlclNhdmVyIHsKCiAgICBwcml2YXRlIHZhbCBBVURJTyA9IHNldE9mKCJtcDMiLCAibTRhIiwgImFhYyIsICJmbGFjIiwgIm9nZyIsICJvcHVzIiwgIndhdiIsICJ3bWEiKQoKICAgIC8qKiBTYXZlcyBbZmlsZV0gaW50byB0aGUgZm9sZGVyIFt0cmVlXS4gUmV0dXJucyBob3cgbWFueSBzb25ncyB3ZXJlIHdyaXR0ZW4uICovCiAgICBmdW4gc2F2ZShyZXNvbHZlcjogQ29udGVudFJlc29sdmVyLCB0cmVlOiBVcmksIGZpbGU6IEZpbGUsIHN1Z2dlc3RlZE5hbWU6IFN0cmluZyk6IEludCB7CiAgICAgICAgdmFsIHBhcmVudCA9IERvY3VtZW50c0NvbnRyYWN0LmJ1aWxkRG9jdW1lbnRVcmlVc2luZ1RyZWUodHJlZSwgRG9jdW1lbnRzQ29udHJhY3QuZ2V0VHJlZURvY3VtZW50SWQodHJlZSkpCiAgICAgICAgaWYgKGlzWmlwKGZpbGUpKSB7CiAgICAgICAgICAgIHJldHVybiBmaWxlLmlucHV0U3RyZWFtKCkudXNlIHsgdW56aXAocmVzb2x2ZXIsIHBhcmVudCwgaXQpIH0KICAgICAgICB9CiAgICAgICAgdmFsIG5hbWUgPSB3aXRoQXVkaW9FeHRlbnNpb24oY2xlYW4oc3VnZ2VzdGVkTmFtZSksIHNuaWZmRXh0ZW5zaW9uKGZpbGUpKQogICAgICAgIHZhbCBjcmVhdGVkID0gY3JlYXRlKHJlc29sdmVyLCBwYXJlbnQsIG5hbWUpID86IHJldHVybiAwCiAgICAgICAgcmVzb2x2ZXIub3Blbk91dHB1dFN0cmVhbShjcmVhdGVkKT8udXNlIHsgb3V0IC0+CiAgICAgICAgICAgIGZpbGUuaW5wdXRTdHJlYW0oKS51c2UgeyBpdC5jb3B5VG8ob3V0LCA2NCAqIDEwMjQpIH0KICAgICAgICB9ID86IHJldHVybiAwCiAgICAgICAgcmV0dXJuIDEKICAgIH0KCiAgICBwcml2YXRlIGZ1biB1bnppcChyZXNvbHZlcjogQ29udGVudFJlc29sdmVyLCBwYXJlbnQ6IFVyaSwgaW5wdXQ6IElucHV0U3RyZWFtKTogSW50IHsKICAgICAgICB2YXIgY291bnQgPSAwCiAgICAgICAgdmFsIHppcCA9IFppcElucHV0U3RyZWFtKGlucHV0KQogICAgICAgIHdoaWxlICh0cnVlKSB7CiAgICAgICAgICAgIHZhbCBlbnRyeSA9IHppcC5uZXh0RW50cnkgPzogYnJlYWsKICAgICAgICAgICAgaWYgKGVudHJ5LmlzRGlyZWN0b3J5KSBjb250aW51ZQogICAgICAgICAgICB2YWwgbGVhZiA9IGNsZWFuKGVudHJ5Lm5hbWUuc3Vic3RyaW5nQWZ0ZXJMYXN0KCcvJykpCiAgICAgICAgICAgIGlmIChsZWFmLnN1YnN0cmluZ0FmdGVyTGFzdCgnLicsICIiKS5sb3dlcmNhc2UoKSAhaW4gQVVESU8pIGNvbnRpbnVlCiAgICAgICAgICAgIHZhbCBjcmVhdGVkID0gY3JlYXRlKHJlc29sdmVyLCBwYXJlbnQsIGxlYWYpID86IGNvbnRpbnVlCiAgICAgICAgICAgIHZhbCBvdXQgPSByZXNvbHZlci5vcGVuT3V0cHV0U3RyZWFtKGNyZWF0ZWQpID86IGNvbnRpbnVlCiAgICAgICAgICAgIG91dC51c2UgeyB6aXAuY29weVRvKGl0LCA2NCAqIDEwMjQpIH0KICAgICAgICAgICAgY291bnQrKwogICAgICAgIH0KICAgICAgICByZXR1cm4gY291bnQKICAgIH0KCiAgICBwcml2YXRlIGZ1biBjcmVhdGUocmVzb2x2ZXI6IENvbnRlbnRSZXNvbHZlciwgcGFyZW50OiBVcmksIG5hbWU6IFN0cmluZyk6IFVyaT8gewogICAgICAgIHZhbCBleHQgPSBuYW1lLnN1YnN0cmluZ0FmdGVyTGFzdCgnLicsICIiKS5sb3dlcmNhc2UoKQogICAgICAgIHZhbCBtaW1lID0gTWltZVR5cGVNYXAuZ2V0U2luZ2xldG9uKCkuZ2V0TWltZVR5cGVGcm9tRXh0ZW5zaW9uKGV4dCkgPzogImFwcGxpY2F0aW9uL29jdGV0LXN0cmVhbSIKICAgICAgICByZXR1cm4gdHJ5IHsKICAgICAgICAgICAgRG9jdW1lbnRzQ29udHJhY3QuY3JlYXRlRG9jdW1lbnQocmVzb2x2ZXIsIHBhcmVudCwgbWltZSwgbmFtZSkKICAgICAgICB9IGNhdGNoIChlOiBFeGNlcHRpb24pIHsKICAgICAgICAgICAgbnVsbAogICAgICAgIH0KICAgIH0KCiAgICBwcml2YXRlIGZ1biBpc1ppcChmaWxlOiBGaWxlKTogQm9vbGVhbiB7CiAgICAgICAgdmFsIGhlYWQgPSByZWFkSGVhZChmaWxlLCA0KQogICAgICAgIHJldHVybiBoZWFkLnNpemUgPT0gNCAmJiBoZWFkWzBdID09IDB4NTAudG9CeXRlKCkgJiYgaGVhZFsxXSA9PSAweDRCLnRvQnl0ZSgpICYmCiAgICAgICAgICAgIGhlYWRbMl0gPT0gMHgwMy50b0J5dGUoKSAmJiBoZWFkWzNdID09IDB4MDQudG9CeXRlKCkKICAgIH0KCiAgICAvKiogVGhlIGF1ZGlvIGV4dGVuc2lvbiBhIGZpbGUncyBmaXJzdCBieXRlcyBzaG93LCBvciBudWxsIHdoZW4gdGhleSBzaG93IG5vbmUuICovCiAgICBwcml2YXRlIGZ1biBzbmlmZkV4dGVuc2lvbihmaWxlOiBGaWxlKTogU3RyaW5nPyB7CiAgICAgICAgdmFsIGggPSByZWFkSGVhZChmaWxlLCAxMikKICAgICAgICBpZiAoaC5zaXplIDwgNCkgcmV0dXJuIG51bGwKICAgICAgICBmdW4gYXQoaTogSW50LCB0ZXh0OiBTdHJpbmcpID0gaC5zaXplID49IGkgKyB0ZXh0Lmxlbmd0aCAmJiB0ZXh0LmluZGljZXMuYWxsIHsgaFtpICsgaXRdID09IHRleHRbaXRdLmNvZGUudG9CeXRlKCkgfQogICAgICAgIHJldHVybiB3aGVuIHsKICAgICAgICAgICAgYXQoMCwgIklEMyIpIC0+ICJtcDMiCiAgICAgICAgICAgIGhbMF0gPT0gMHhGRi50b0J5dGUoKSAmJiAoaFsxXS50b0ludCgpIGFuZCAweEUwKSA9PSAweEUwIC0+ICJtcDMiCiAgICAgICAgICAgIGF0KDAsICJmTGFDIikgLT4gImZsYWMiCiAgICAgICAgICAgIGF0KDAsICJPZ2dTIikgLT4gIm9nZyIKICAgICAgICAgICAgYXQoMCwgIlJJRkYiKSAtPiAid2F2IgogICAgICAgICAgICBhdCg0LCAiZnR5cCIpIC0+ICJtNGEiCiAgICAgICAgICAgIGVsc2UgLT4gbnVsbAogICAgICAgIH0KICAgIH0KCiAgICBwcml2YXRlIGZ1biByZWFkSGVhZChmaWxlOiBGaWxlLCBuOiBJbnQpOiBCeXRlQXJyYXkgewogICAgICAgIHZhbCBidWYgPSBCeXRlQXJyYXkobikKICAgICAgICB2YWwgcmVhZCA9IGZpbGUuaW5wdXRTdHJlYW0oKS51c2UgeyBpdC5yZWFkKGJ1ZikgfQogICAgICAgIHJldHVybiBpZiAocmVhZCA8PSAwKSBCeXRlQXJyYXkoMCkgZWxzZSBidWYuY29weU9mKHJlYWQpCiAgICB9CgogICAgcHJpdmF0ZSBmdW4gd2l0aEF1ZGlvRXh0ZW5zaW9uKG5hbWU6IFN0cmluZywgc25pZmZlZDogU3RyaW5nPyk6IFN0cmluZyB7CiAgICAgICAgdmFsIGV4dCA9IG5hbWUuc3Vic3RyaW5nQWZ0ZXJMYXN0KCcuJywgIiIpLmxvd2VyY2FzZSgpCiAgICAgICAgaWYgKGV4dCBpbiBBVURJTykgcmV0dXJuIG5hbWUKICAgICAgICByZXR1cm4gbmFtZS5zdWJzdHJpbmdCZWZvcmVMYXN0KCcuJywgbmFtZSkgKyAiLiIgKyAoc25pZmZlZCA/OiAibXAzIikKICAgIH0KCiAgICBwcml2YXRlIGZ1biBjbGVhbihuYW1lOiBTdHJpbmcpOiBTdHJpbmcgewogICAgICAgIHZhbCBjbGVhbmVkID0gbmFtZS5yZXBsYWNlKFJlZ2V4KCJbXFxcXC86Kj9cIjw+fF0iKSwgIl8iKS50cmltKCkKICAgICAgICByZXR1cm4gY2xlYW5lZC5pZkJsYW5rIHsgInNvbmciIH0KICAgIH0KfQo='}.items():
    open(REDA_DIR + fname, "wb").write(base64.b64decode(blob))
    print("new file", REDA_DIR + fname)

# 20. Three small lookups the linker uses (no schema change)
sub("core/data/src/main/kotlin/com/stash/core/data/db/dao/TrackDao.kt",
    "interface TrackDao {\n",
    """interface TrackDao {

    // Reda: synced songs that have no file yet, found by their words (used by LocalFileLinker).
    @Query("SELECT id FROM tracks WHERE is_downloaded = 0 AND canonical_title = :canonicalTitle AND canonical_artist = :canonicalArtist")
    suspend fun redaIdsByIdentity(canonicalTitle: String, canonicalArtist: String): List<Long>

    @Query("SELECT id FROM tracks WHERE is_downloaded = 0 AND canonical_title = :canonicalTitle AND canonical_artist LIKE '%' || :canonicalArtist || '%'")
    suspend fun redaIdsByArtistPart(canonicalTitle: String, canonicalArtist: String): List<Long>

    @Query("SELECT id FROM tracks WHERE is_downloaded = 0 AND canonical_title = :canonicalTitle")
    suspend fun redaIdsByTitle(canonicalTitle: String): List<Long>

""")

# 21. Every folder scan also attaches the files to their synced songs
AS = "feature/library/src/main/kotlin/com/stash/feature/library/allsongs/AllSongsViewModel.kt"
sub(AS, "    private val covers: ScannedCoverStore,\n) : ViewModel() {",
        "    private val covers: ScannedCoverStore,\n    private val linker: com.stash.feature.library.reda.LocalFileLinker,\n) : ViewModel() {")
sub(AS, "            scanner.sweepArt()\n        } finally {",
        """            scanner.sweepArt()
            try {
                linker.linkAll()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "linking files to songs failed", e)
            }
        } finally {""")

# 22. The old Downloads screen becomes the download site screen; the Sync row opens it
sub("app/src/main/kotlin/com/stash/app/navigation/StashNavHost.kt",
    "                DownloadManagementScreen(onBack = { navController.popBackStack() })",
    "                com.stash.feature.library.reda.RedaDownloadScreen(onBack = { navController.popBackStack() })")
sub("feature/sync/src/main/kotlin/com/stash/feature/sync/SyncScreen.kt",
    "                    SyncDownloadsRow(summary = downloads, onClick = onOpenDownloads)",
    "                    DownloadManagementCard(onClick = onOpenDownloads)")
texts = {
    "sync_downloads_title": "Download songs",
    "sync_downloads_subtitle": "Open the site and save songs into your folder",
    "sync_downloads_cd": "Open the download site",
}
for p in glob.glob('feature/sync/src/main/res/values*/strings.xml'):
    src = open(p, encoding='utf-8').read()
    new_src = src
    for key, val in texts.items():
        new_src = re.sub(r'(<string name="%s"[^>]*>).*?(</string>)' % key, lambda m, v=val: m.group(1) + v + m.group(2), new_src)
    if new_src != src:
        open(p, 'w', encoding='utf-8').write(new_src)
print("ok download row texts")
