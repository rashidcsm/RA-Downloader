[app]
title = RA Downloader
package.name = radownloader
package.domain = org.ra
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 1.01.12.26
requirements = python3,kivy==2.3.0,yt-dlp,certifi,openssl,sqlite3
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
