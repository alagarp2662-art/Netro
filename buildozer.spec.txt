[app]
title = NitroGen
package.name = nitrogen
package.domain = org.killer
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
version = 1.0
requirements = python3,kivy==2.3.0,requests,certifi,urllib3,charset-normalizer,idna
orientation = portrait
android.permissions = INTERNET,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,FOREGROUND_SERVICE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = True
android.release_artifact = apk
fullscreen = 0

[buildozer]
log_level = 2
warn_on_root = 1
